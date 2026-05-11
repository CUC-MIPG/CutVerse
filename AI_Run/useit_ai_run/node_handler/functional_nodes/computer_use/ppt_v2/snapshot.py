"""
PowerPoint Agent - 幻灯片快照数据结构

SlideSnapshot 实现了 BaseSnapshot Protocol，
用于表示 PowerPoint 演示文稿的状态。
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

# 导入 toon_format 用于压缩输出
try:
    from toon_format import encode as toon_encode
except ImportError:
    import json
    def toon_encode(obj):
        return json.dumps(obj, ensure_ascii=False, indent=2)


# ==================== 形状信息 ====================

@dataclass
class ShapeInfo:
    """
    形状信息
    """
    id: int                             # 形状 ID
    name: str = ""                      # 形状名称
    shape_type: str = ""                # 形状类型
    left: float = 0                     # 左边距
    top: float = 0                      # 上边距
    width: float = 0                    # 宽度
    height: float = 0                   # 高度
    text: Optional[str] = None          # 文本内容（如果有）
    has_text_frame: bool = False        # 是否有文本框

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "shape_type": self.shape_type,
            "left": self.left,
            "top": self.top,
            "width": self.width,
            "height": self.height,
            "text": self.text,
            "has_text_frame": self.has_text_frame,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShapeInfo":
        return cls(
            id=data.get("id", 0),
            name=data.get("name", ""),
            shape_type=data.get("shape_type", ""),
            left=data.get("left", 0),
            top=data.get("top", 0),
            width=data.get("width", 0),
            height=data.get("height", 0),
            text=data.get("text"),
            has_text_frame=data.get("has_text_frame", False),
        )


# ==================== 幻灯片信息 ====================

@dataclass
class SlideInfo:
    """
    幻灯片信息
    """
    index: int                          # 幻灯片索引 (1-indexed)
    slide_id: int = 0                   # 幻灯片 ID
    layout_name: str = ""               # 版式名称
    shape_count: int = 0                # 形状数量
    shapes: List[ShapeInfo] = field(default_factory=list)
    notes: Optional[str] = None         # 备注

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "slide_id": self.slide_id,
            "layout_name": self.layout_name,
            "shape_count": self.shape_count,
            "shapes": [s.to_dict() for s in self.shapes],
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SlideInfo":
        shapes = []
        for shape_data in data.get("shapes", []):
            shapes.append(ShapeInfo.from_dict(shape_data))
        
        return cls(
            index=data.get("index", 1),
            slide_id=data.get("slide_id", 0),
            layout_name=data.get("layout_name", ""),
            shape_count=data.get("shape_count", 0),
            shapes=shapes,
            notes=data.get("notes"),
        )


# ==================== 演示文稿信息 ====================

@dataclass
class PresentationInfo:
    """
    演示文稿基本信息
    """
    name: str                           # 演示文稿名称
    path: Optional[str] = None          # 完整路径
    saved: bool = True                  # 是否已保存
    slide_count: int = 0                # 幻灯片数量
    current_slide: int = 1              # 当前幻灯片索引

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "path": self.path,
            "saved": self.saved,
            "slide_count": self.slide_count,
            "current_slide": self.current_slide,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PresentationInfo":
        return cls(
            name=data.get("name", "Unknown"),
            path=data.get("path"),
            saved=data.get("saved", True),
            slide_count=data.get("slide_count", 0),
            current_slide=data.get("current_slide", 1),
        )


# ==================== 幻灯片快照 ====================

@dataclass
class SlideSnapshot:
    """
    PowerPoint 幻灯片快照
    
    实现 BaseSnapshot Protocol。
    """
    presentation_info: PresentationInfo
    current_slide: Optional[SlideInfo] = None
    slides: List[SlideInfo] = field(default_factory=list)
    _screenshot: Optional[str] = None

    @property
    def screenshot(self) -> Optional[str]:
        """base64 编码的截图"""
        return self._screenshot

    @property
    def has_data(self) -> bool:
        """是否有有效数据"""
        return self.presentation_info.name != "NO_PRESENTATION"

    @property
    def file_path(self) -> Optional[str]:
        """获取文件路径"""
        return self.presentation_info.path or self.presentation_info.name

    def to_dict(self) -> Dict[str, Any]:
        return {
            "presentation_info": self.presentation_info.to_dict(),
            "current_slide": self.current_slide.to_dict() if self.current_slide else None,
            "slides": [s.to_dict() for s in self.slides],
            "screenshot": self._screenshot,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SlideSnapshot":
        """从字典创建 SlideSnapshot"""
        # 解析 presentation_info
        pres_data = data.get("presentation_info", {})
        presentation_info = PresentationInfo.from_dict(pres_data)
        
        # 解析 current_slide
        current_slide = None
        current_slide_data = data.get("current_slide")
        if current_slide_data:
            current_slide = SlideInfo.from_dict(current_slide_data)
        
        # 解析 slides
        slides = []
        for slide_data in data.get("slides", []):
            slides.append(SlideInfo.from_dict(slide_data))
        
        screenshot = data.get("screenshot")
        
        return cls(
            presentation_info=presentation_info,
            current_slide=current_slide,
            slides=slides,
            _screenshot=screenshot,
        )

    @classmethod
    def empty(cls) -> "SlideSnapshot":
        """创建空的幻灯片快照"""
        return cls(
            presentation_info=PresentationInfo(name="NO_PRESENTATION"),
        )

    def to_context_format(self, max_items: int = 20, max_text_length: int = 100) -> str:
        """
        转换为 LLM 可用的文本格式
        
        Args:
            max_items: 最大幻灯片数量
            max_text_length: 文本最大长度
        
        Returns:
            格式化的文本描述
        """
        result_parts = []
        
        # 1. 演示文稿信息
        result_parts.append("# Presentation Information")
        result_parts.append(toon_encode(self.presentation_info.to_dict()))
        result_parts.append("")
        
        # 2. 当前幻灯片详情
        if self.current_slide:
            result_parts.append("# Current Slide")
            slide_dict = self.current_slide.to_dict()
            
            # 截断形状中的长文本
            if "shapes" in slide_dict:
                for shape in slide_dict["shapes"]:
                    if shape.get("text") and len(shape["text"]) > max_text_length:
                        shape["text"] = shape["text"][:max_text_length] + "..."
            
            result_parts.append(toon_encode(slide_dict))
            result_parts.append("")
        
        # 3. 幻灯片概览
        if self.slides:
            result_parts.append("# Slides Overview")
            
            slides_summary = []
            for slide in self.slides[:max_items]:
                summary = {
                    "index": slide.index,
                    "layout": slide.layout_name,
                    "shapes": slide.shape_count,
                }
                # 提取标题（如果有）
                for shape in slide.shapes:
                    if "title" in shape.name.lower() and shape.text:
                        text = shape.text[:50] + "..." if len(shape.text) > 50 else shape.text
                        summary["title"] = text
                        break
                slides_summary.append(summary)
            
            result_parts.append(toon_encode(slides_summary))
            
            if len(self.slides) > max_items:
                result_parts.append(f"# ... ({len(self.slides) - max_items} more slides)")
            result_parts.append("")
        
        return "\n".join(result_parts)


# ==================== 辅助函数 ====================

def slide_snapshot_from_dict(data: Dict[str, Any]) -> SlideSnapshot:
    """将字典转换为 SlideSnapshot"""
    return SlideSnapshot.from_dict(data)
