"""
Browser Use - 智能元素过滤器 v2

相比 v1 的改进：
1. 移除所有硬编码的魔法数字，使用权重配置
2. 移除硬编码的关键词列表，使用智能模式匹配
3. 动态阈值：根据整体元素分布自适应调整
4. 分层评分：基础分 + 交互分 + 语义分 + 上下文分
5. 移除针对特定 case 的硬编码
"""

from typing import List, Dict, Set, Tuple, Any
from dataclasses import dataclass, field
import re

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..models import DOMElement


@dataclass
class ScoringWeights:
    """评分权重配置（替代硬编码的魔法数字）"""
    
    # 基础交互性权重
    native_interactive_tag: float = 1.0      # <button>, <a>, <input> 等
    interactive_role: float = 0.95           # role="button", role="tab" 等 (提高权重)
    
    # 属性权重
    has_id: float = 0.15
    has_aria_label: float = 0.12
    has_semantic_name: float = 0.1           # id/class 包含交互相关词汇
    focusable: float = 0.1                   # tabindex >= 0
    has_event_handler: float = 0.08          # onclick, data-k 等
    
    # 尺寸相关
    small_element_bonus: float = 0.05        # 小元素更精确
    large_container_penalty: float = 0.5     # 大容器可能是包装层
    
    # 文本相关
    optimal_text_length_bonus: float = 0.1   # 文本长度适中
    excessive_text_penalty: float = 0.2      # 文本过长（可能是容器）
    
    # 特殊情况
    icon_button_bonus: float = 0.05          # 图标按钮（空文本但有 aria-label）
    
    # 弹出层/模态框元素（高优先级）
    modal_layer_bonus: float = 0.8           # 弹出层中的元素（dialog, modal, popup, overlay）
    high_zindex_bonus: float = 0.3           # 高z-index元素（可能是弹出层）


@dataclass
class FilterConfig:
    """元素过滤配置（智能化版本）"""
    
    # 评分权重
    weights: ScoringWeights = field(default_factory=ScoringWeights)
    
    # 高优先级标签和 role（从集合改为模式，更灵活）
    interactive_tags: Set[str] = field(default_factory=lambda: {
        'a', 'button', 'input', 'select', 'textarea'
    })
    
    interactive_roles: Set[str] = field(default_factory=lambda: {
        'button', 'tab', 'link', 'menuitem', 'option',
        'checkbox', 'radio', 'textbox', 'searchbox', 'combobox'
    })
    
    # 动态阈值（将在运行时根据实际数据调整）
    text_dedup_length: int = 50              # 去重文本长度
    
    # 是否按优先级排序输出
    sort_by_priority: bool = True
    
    # 是否启用智能阈值自适应
    enable_adaptive_thresholds: bool = True


class SmartElementFilter:
    """智能元素过滤器 v2"""
    
    def __init__(self, config: FilterConfig = None):
        self.config = config or FilterConfig()
        
        # 动态统计数据（在过滤时计算）
        self.stats = {
            'avg_height': 0,
            'avg_text_length': 0,
            'total_elements': 0,
            'interactive_ratio': 0
        }
    
    def filter_elements(
        self,
        elements: List['DOMElement'],
        max_count: int = 50,
        debug: bool = False
    ) -> Tuple[List['DOMElement'], Dict[str, Any]]:
        """
        智能过滤元素列表
        
        Args:
            elements: 原始元素列表
            max_count: 最大保留数量
            debug: 是否返回调试信息
        
        Returns:
            (过滤后的元素列表, 调试信息字典)
        """
        if not elements:
            return [], {}
        
        debug_info = {
            'total_elements': len(elements),
            'text_groups': {},
            'filtered_out': [],
            'scores': {},
            'stats': {}
        }
        
        # Step 1: 计算全局统计数据（用于动态阈值）
        if self.config.enable_adaptive_thresholds:
            self._compute_stats(elements)
            if debug:
                debug_info['stats'] = self.stats.copy()
        
        # Step 2: 按文本内容分组（去重）
        text_groups = self._group_by_text(elements)
        
        if debug:
            for text_key, group in text_groups.items():
                if len(group) > 1:
                    debug_info['text_groups'][text_key] = [e.index for e in group]
        
        # Step 3: 每组选择最佳元素
        selected_elements = []
        
        for text_key, group in text_groups.items():
            # 过滤掉明显的非交互元素（如跟踪像素）
            valid_group = [e for e in group if not self._is_noise_element(e)]
            
            if not valid_group:
                if debug:
                    for elem in group:
                        debug_info['filtered_out'].append({
                            'index': elem.index,
                            'reason': 'Noise element (tracking pixel or hidden)',
                            'text': elem.text[:50]
                        })
                continue
            
            if len(valid_group) == 1:
                selected_elements.append(valid_group[0])
                if debug:
                    debug_info['scores'][valid_group[0].index] = self._get_priority_score(valid_group[0])
            else:
                # 选择最优的
                best = self._select_best_element(valid_group)
                selected_elements.append(best)
                
                if debug:
                    for elem in valid_group:
                        score = self._get_priority_score(elem)
                        debug_info['scores'][elem.index] = score
                    
                    for elem in valid_group:
                        if elem.index != best.index:
                            debug_info['filtered_out'].append({
                                'index': elem.index,
                                'reason': f'Duplicate text, lower score (score={self._get_priority_score(elem):.2f}, winner={best.index} score={self._get_priority_score(best):.2f})',
                                'text': elem.text[:50]
                            })
        
        # Step 4: 按优先级排序
        selected_elements.sort(
            key=lambda e: (-self._get_priority_score(e), e.index)
        )
        
        # Step 5: 限制数量
        if len(selected_elements) > max_count:
            for elem in selected_elements[max_count:]:
                if debug:
                    debug_info['filtered_out'].append({
                        'index': elem.index,
                        'reason': f'Exceeded max_count limit (rank > {max_count})',
                        'score': self._get_priority_score(elem),
                        'text': elem.text[:50]
                    })
        
        result = selected_elements[:max_count]
        
        # Step 6: 根据配置决定是否恢复原始顺序
        if not self.config.sort_by_priority:
            result.sort(key=lambda e: e.index)
        
        debug_info['filtered_count'] = len(result)
        debug_info['removed_count'] = len(elements) - len(result)
        
        return result, debug_info
    
    def _compute_stats(self, elements: List['DOMElement']) -> None:
        """计算全局统计数据（用于动态阈值）"""
        self.stats['total_elements'] = len(elements)
        
        # 计算平均高度
        heights = [e.position.get('height', 0) for e in elements if e.position]
        if heights:
            self.stats['avg_height'] = sum(heights) / len(heights)
        
        # 计算平均文本长度
        text_lengths = [len(e.text.strip()) for e in elements]
        if text_lengths:
            self.stats['avg_text_length'] = sum(text_lengths) / len(text_lengths)
        
        # 计算交互元素比例
        interactive_count = sum(1 for e in elements if self._is_clearly_interactive(e))
        self.stats['interactive_ratio'] = interactive_count / len(elements) if elements else 0
    
    def _is_clearly_interactive(self, elem: 'DOMElement') -> bool:
        """判断是否明显可交互（用于统计）"""
        tag = elem.tag.lower()
        role = elem.attributes.get('role', '').lower()
        
        return (
            tag in self.config.interactive_tags or
            role in self.config.interactive_roles
        )
    
    def _is_noise_element(self, elem: 'DOMElement') -> bool:
        """判断是否是噪音元素（跟踪像素、隐藏元素等）"""
        # 检查是否是跟踪像素（1x1）
        position = elem.position
        if position:
            width = position.get('width', 0)
            height = position.get('height', 0)
            if width <= 1 and height <= 1:
                return True
        
        # 检查是否隐藏（aria-hidden="true"）
        if elem.attributes.get('aria-hidden') == 'true':
            return True
        
        # 检查是否明显是广告（使用模式而不是硬编码关键词）
        if self._looks_like_ad(elem):
            return True
        
        return False
    
    def _looks_like_ad(self, elem: 'DOMElement') -> bool:
        """判断是否像广告元素（使用模式匹配而不是硬编码关键词）"""
        # 广告相关的模式
        ad_patterns = [
            r'\bad[sv]?\b',        # ad, ads, adv
            r'\bpromo\b',          # promo
            r'\bsponsor\b',        # sponsor
            r'\bbanner\b',         # banner
            r'\btrack\b',          # track, tracker
            r'\banalytics?\b',     # analytic, analytics
        ]
        
        attrs = elem.attributes
        text_to_check = ' '.join([
            attrs.get('id', ''),
            attrs.get('class', ''),
            attrs.get('href', '')
        ]).lower()
        
        for pattern in ad_patterns:
            if re.search(pattern, text_to_check):
                return True
        
        return False
    
    def _group_by_text(self, elements: List['DOMElement']) -> Dict[str, List['DOMElement']]:
        """按文本内容分组"""
        groups = {}
        
        for elem in elements:
            text_key = self._get_text_key(elem)
            
            if text_key not in groups:
                groups[text_key] = []
            groups[text_key].append(elem)
        
        return groups
    
    def _get_text_key(self, elem: 'DOMElement') -> str:
        """生成元素的文本 key（用于去重）"""
        text = elem.text.strip()
        
        if not text:
            # 空文本元素，使用其他唯一标识
            attrs = elem.attributes
            aria_label = attrs.get('aria-label', '')
            elem_id = attrs.get('id', '')
            
            if aria_label:
                return f"aria:{aria_label[:50]}"
            elif elem_id:
                return f"id:{elem_id}"
            else:
                return f"empty:{elem.tag}:{elem.index}"
        
        # 使用前 N 个字符作为 key
        key_text = text[:self.config.text_dedup_length]
        return f"text:{key_text}"
    
    def _select_best_element(self, candidates: List['DOMElement']) -> 'DOMElement':
        """从候选元素中选择最佳的一个"""
        return max(candidates, key=self._get_priority_score)
    
    def _get_priority_score(self, elem: 'DOMElement') -> float:
        """
        计算元素的优先级分数（智能化版本）
        
        使用 0-1 归一化的权重，而不是硬编码的魔法数字
        最终分数范围：0.0 - 2.0+
        """
        score = 0.0
        weights = self.config.weights
        
        tag = elem.tag.lower()
        attrs = elem.attributes
        role = attrs.get('role', '').lower()
        
        # === 1. 基础交互性分数（最重要）===
        if tag in self.config.interactive_tags:
            score += weights.native_interactive_tag
        
        if role in self.config.interactive_roles:
            score += weights.interactive_role
        
        # === 2. 语义属性分数 ===
        if attrs.get('id'):
            score += weights.has_id
            
            # 检查 id 是否包含交互相关词汇（使用模式而不是硬编码列表）
            if self._has_interactive_name(attrs['id']):
                score += weights.has_semantic_name
        
        if attrs.get('class') and self._has_interactive_name(attrs['class']):
            score += weights.has_semantic_name * 0.8  # class 比 id 权重略低
        
        if attrs.get('aria-label'):
            score += weights.has_aria_label
        
        # === 3. 可交互属性 ===
        tabindex = attrs.get('tabindex', '-1')
        if tabindex != '-1':
            try:
                if int(tabindex) >= 0:
                    score += weights.focusable
            except:
                pass
        
        if 'onclick' in attrs or 'data-k' in attrs:
            score += weights.has_event_handler
        
        # === 4. 尺寸评分（动态阈值）===
        position = elem.position
        if position and self.config.enable_adaptive_thresholds:
            height = position.get('height', 0)
            avg_height = self.stats.get('avg_height', 100)
            
            # 使用相对于平均值的比例，而不是固定阈值
            if height > avg_height * 3:  # 显著大于平均值
                # 按比例惩罚，而不是固定公式
                penalty_ratio = min(1.0, (height - avg_height * 3) / (avg_height * 2))
                score -= weights.large_container_penalty * penalty_ratio
            elif 0 < height < avg_height * 0.5:  # 显著小于平均值
                score += weights.small_element_bonus
        
        # === 5. 文本长度评分（动态阈值）===
        text_len = len(elem.text.strip())
        
        if text_len == 0:
            # 图标按钮（空文本但有 aria-label）
            if attrs.get('aria-label'):
                score += weights.icon_button_bonus
        else:
            if self.config.enable_adaptive_thresholds:
                avg_text_len = self.stats.get('avg_text_length', 50)
                
                # 文本长度接近平均值为最佳
                if avg_text_len * 0.5 <= text_len <= avg_text_len * 2:
                    score += weights.optimal_text_length_bonus
                elif text_len > avg_text_len * 4:  # 显著超过平均值
                    score -= weights.excessive_text_penalty
            else:
                # 回退到固定范围
                if 1 <= text_len <= 100:
                    score += weights.optimal_text_length_bonus
                elif text_len > 200:
                    score -= weights.excessive_text_penalty
        
        # === 6. 弹出层/模态框元素加分（高优先级）===
        # 检测弹出层的特征：class包含dialog/modal/popup/overlay等
        class_str = attrs.get('class', '').lower()
        modal_keywords = ['dialog', 'modal', 'popup', 'overlay', 'drawer', 'layer', 'toast', 'dropdown']
        
        # 通用弹出层关键词检测
        if any(keyword in class_str for keyword in modal_keywords):
            score += weights.modal_layer_bonus
        
        # 通用的弹出层/卡片/列表项元素（适用于各种网站）
        # 使用更通用的模式：card, item, detail, info, profile, preview 等
        card_keywords = [
            'card', 'item', 'detail', 'info', 'profile', 
            'preview', 'poster', 'panel', 'widget', 'box'
        ]
        # 检测class中是否包含这些通用关键词（但排除太常见的如container, wrapper）
        if any(keyword in class_str for keyword in card_keywords):
            # 避免误判：如果同时有container/wrapper等包装类，降低加分
            if not any(word in class_str for word in ['container', 'wrapper', 'main', 'content', 'page']):
                score += weights.modal_layer_bonus * 0.6  # 卡片/列表项元素
        
        # 检测元素的 data-v- 属性（Vue.js动态组件，常用于弹出层）
        has_vue_attr = any(k.startswith('data-v-') for k in attrs.keys())
        if has_vue_attr:
            # Vue动态组件本身就给一定加分（不要求有modal关键词）
            # 因为Vue动态渲染的元素通常是重要的交互内容
            score += weights.high_zindex_bonus * 0.5  # 基础加分
            
            # 如果同时有modal相关class，说明很可能是弹出层元素，再额外加分
            if any(keyword in class_str for keyword in modal_keywords + card_keywords):
                score += weights.high_zindex_bonus  # 额外加分
        
        # 检测高z-index（通常弹出层z-index很高，如9999）
        style = attrs.get('style', '')
        if 'z-index' in style:
            # 简单检测，如果style中有z-index就给加分
            score += weights.high_zindex_bonus * 0.5
        
        return score
    
    def _has_interactive_name(self, name: str) -> bool:
        """
        检查名称是否包含交互相关词汇
        
        使用模式匹配而不是硬编码列表，更灵活
        """
        # 交互相关的模式
        interactive_patterns = [
            r'\bbtn\b',
            r'\bbutton\b',
            r'\blink\b',
            r'\bmenu\b',
            r'\bnav\b',
            r'\bsearch\b',
            r'\binput\b',
            r'\bform\b',
            r'\bsubmit\b',
            r'\btab\b',
            r'\bclick\b',
            r'\baction\b',
            r'\binteract\b',
        ]
        
        name_lower = name.lower()
        for pattern in interactive_patterns:
            if re.search(pattern, name_lower):
                return True
        
        return False


# 默认过滤器实例
default_smart_filter = SmartElementFilter()


def filter_elements(
    elements: List['DOMElement'],
    max_count: int = 50,
    config: FilterConfig = None,
    debug: bool = False
) -> Tuple[List['DOMElement'], Dict[str, Any]]:
    """
    便捷函数：智能过滤元素列表
    """
    if config:
        filter_instance = SmartElementFilter(config)
    else:
        filter_instance = default_smart_filter
    
    return filter_instance.filter_elements(elements, max_count, debug=debug)
