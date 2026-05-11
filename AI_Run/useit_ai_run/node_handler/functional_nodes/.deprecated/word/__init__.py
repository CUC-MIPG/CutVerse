"""
Word Automation Node - Word 文档自动化节点

提供完整的 Word 文档自动化能力，支持：
- 文本格式设置
- 段落样式修改
- 查找替换
- 表格操作
- 页眉页脚设置
- 文档结构调整
"""

from .handler import WordCUAHandler, get_word_cua_handler, word_cua_node_inference_streaming
from .context import (
    DocumentSnapshot,
    ParagraphSnapshot,
    TableSnapshot,
    SectionSnapshot,
    DocumentContext,
    document_snapshot_from_dict
)
from .main import (
    PlanningRequest,
    PlanningResult,
    plan_word_document,
    document_snapshot_from_dict as doc_from_dict
)

__all__ = [
    # Handler
    "WordCUAHandler",
    "get_word_cua_handler",
    "word_cua_node_inference_streaming",
    # Context
    "DocumentSnapshot",
    "ParagraphSnapshot",
    "TableSnapshot",
    "SectionSnapshot",
    "DocumentContext",
    "document_snapshot_from_dict",
    # Main
    "PlanningRequest",
    "PlanningResult",
    "plan_word_document",
]
