"""
Computer Use Handler 基类

定义所有 Computer Use 相关 handler 的统一接口规范。
所有 Computer Use handler（GUI, Excel, AutoCAD, Word 等）都应继承此类。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, AsyncGenerator, Optional
from useit_ai_run.utils.logger_utils import LoggerUtils


class BaseComputerUseHandler(ABC):
    """
    Computer Use Handler 基类

    所有 Computer Use handler 必须继承此类并实现主函数接口。
    这样可以确保：
    1. 统一的函数签名
    2. 易于理解的入口点
    3. 规范的错误处理
    """

    def __init__(self):
        self.handler_name = self.__class__.__name__
        self.logger = LoggerUtils(component_name=self.handler_name)

    @abstractmethod
    async def handle_node_streaming(
        self,
        # ==================== 核心参数（必需） ====================
        flow_processor,
        active_node_id: str,
        current_node_dict: Dict[str, Any],
        current_node_state: Dict[str, Any],

        # ==================== 上下文参数（必需） ====================
        query: str,
        task_id: str,
        screenshot_path: str,
        action_history: Dict[str, Any],
        log_folder: str,
        history_md: Optional[str] = None,

        # ==================== 其他可选参数 ====================
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        节点处理主函数（异步流式版本）

        Args:
            flow_processor: 流程处理器
            active_node_id: 当前节点 ID
            current_node_dict: 节点配置字典
            current_node_state: 节点状态字典
            query: 用户查询
            task_id: 任务 ID
            screenshot_path: 截图路径
            action_history: 动作历史
            log_folder: 日志目录
            history_md: 历史 Markdown
            **kwargs: 其他参数

        Yields:
            事件流 (Dict[str, Any])

            标准事件格式：
            - {"type": "node_start", "nodeId": "...", "title": "...", "nodeType": "..."}
            - {"type": "cua_start", "cuaId": "...", "step": 1, "nodeId": "..."}
            - {"type": "cua_delta", "cuaId": "...", "reasoning": "...", "kind": "planner|actor"}
            - {"type": "cua_update", "cuaId": "...", "content": {...}, "kind": "..."}
            - {"type": "cua_end", "cuaId": "...", "status": "completed|error", "action": {...}}
            - {"type": "node_complete", "nodeId": "...", "content": {...}}
            - {"type": "error", "content": "..."}
        """
        pass

    # ==================== 工具方法 ====================

    def _get_node_title(self, node_dict: Dict) -> str:
        """
        提取节点标题

        Args:
            node_dict: 节点配置字典

        Returns:
            节点标题字符串
        """
        title = node_dict.get("title") or node_dict.get("data", {}).get("title")
        if not title:
            desc = node_dict.get("description", "") or node_dict.get("data", {}).get("description", "")
            title = desc[:30] + "..." if len(desc) > 30 else desc
        return title or "Computer Use Operation"

    def _get_node_instruction(self, node_dict: Dict, query: str) -> str:
        """
        提取节点的任务说明

        Args:
            node_dict: 节点配置字典
            query: 用户查询（作为 fallback）

        Returns:
            任务说明字符串
        """
        instruction = (
            node_dict.get("data", {}).get("instruction") or
            node_dict.get("instruction") or
            node_dict.get("data", {}).get("description") or
            node_dict.get("description") or
            query
        )
        return instruction

    def _is_first_call(self, flow_processor, node_id: str) -> bool:
        """
        检查是否是节点的第一次调用

        Args:
            flow_processor: 流程处理器
            node_id: 节点 ID

        Returns:
            True 如果是第一次调用，False 否则
        """
        if node_id not in flow_processor.node_states:
            flow_processor.node_states[node_id] = {}

        node_state = flow_processor.node_states[node_id]
        is_first = not node_state.get("_node_start_sent", False)

        if is_first:
            flow_processor.node_states[node_id]["_node_start_sent"] = True

        return is_first

    def _increment_step_count(self, flow_processor, node_id: str) -> int:
        """
        递增并返回步骤计数

        Args:
            flow_processor: 流程处理器
            node_id: 节点 ID

        Returns:
            当前步骤编号（从 1 开始）
        """
        if node_id not in flow_processor.node_states:
            flow_processor.node_states[node_id] = {}

        node_state = flow_processor.node_states[node_id]
        step_count = node_state.get("_step_count", 0) + 1
        flow_processor.node_states[node_id]["_step_count"] = step_count
        return step_count

    def _clear_real_purpose(self, flow_processor, node_id: str) -> None:
        """
        清除 real_purpose（节点完成时调用）

        Args:
            flow_processor: 流程处理器
            node_id: 节点 ID
        """
        if node_id in flow_processor.node_states:
            if 'real_purpose' in flow_processor.node_states[node_id]:
                del flow_processor.node_states[node_id]['real_purpose']
                self.logger.logger.info(f"Cleared real_purpose for completed node {node_id}")
