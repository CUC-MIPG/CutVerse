"""
Word Document Context - 文档快照数据结构

定义 Word 文档的快照数据模型，用于在服务端和客户端之间传递文档结构信息
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any


@dataclass
class ParagraphSnapshot:
    """段落快照"""
    index: int                          # 段落索引 (从 1 开始)
    text: str                           # 段落文本
    style: str                          # 样式名称 (如 "Heading 1", "Normal")
    alignment: str = "Left"             # 对齐方式 ("Left", "Center", "Right", "Justify")
    font_name: Optional[str] = None     # 字体名称
    font_size: Optional[float] = None   # 字体大小 (pt)
    is_bold: bool = False               # 是否加粗
    is_italic: bool = False             # 是否斜体
    is_underline: bool = False          # 是否下划线
    color: Optional[str] = None         # RGB 颜色 (如 "255,0,0")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ParagraphSnapshot:
        """从字典创建"""
        return cls(**data)


@dataclass
class TableCellSnapshot:
    """表格单元格快照"""
    row: int                            # 行索引 (从 1 开始)
    col: int                            # 列索引 (从 1 开始)
    text: str                           # 单元格文本
    is_merged: bool = False             # 是否为合并单元格

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


@dataclass
class TableSnapshot:
    """表格快照"""
    index: int                          # 表格索引 (从 1 开始)
    rows: int                           # 行数
    cols: int                           # 列数
    cells: List[TableCellSnapshot] = field(default_factory=list)  # 单元格列表

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "index": self.index,
            "rows": self.rows,
            "cols": self.cols,
            "cells": [cell.to_dict() for cell in self.cells]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> TableSnapshot:
        """从字典创建"""
        cells = [TableCellSnapshot.from_dict(c) for c in data.get("cells", [])]
        return cls(
            index=data["index"],
            rows=data["rows"],
            cols=data["cols"],
            cells=cells
        )

    def get_cell_text(self, row: int, col: int) -> Optional[str]:
        """获取指定单元格的文本"""
        for cell in self.cells:
            if cell.row == row and cell.col == col:
                return cell.text
        return None


@dataclass
class SectionSnapshot:
    """节快照"""
    index: int                          # 节索引 (从 1 开始)
    header_text: str = ""               # 页眉文本
    footer_text: str = ""               # 页脚文本
    page_orientation: str = "Portrait"  # 页面方向 ("Portrait" / "Landscape")
    page_width: Optional[float] = None  # 页面宽度 (pt)
    page_height: Optional[float] = None # 页面高度 (pt)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SectionSnapshot:
        """从字典创建"""
        return cls(**data)


@dataclass
class DocumentSnapshot:
    """Word 文档快照"""
    file_path: str                      # 文档路径
    total_pages: int = 0                # 总页数
    total_words: int = 0                # 总字数
    total_paragraphs: int = 0           # 总段落数
    paragraphs: List[ParagraphSnapshot] = field(default_factory=list)
    tables: List[TableSnapshot] = field(default_factory=list)
    sections: List[SectionSnapshot] = field(default_factory=list)
    available_styles: List[str] = field(default_factory=list)  # 可用样式列表

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "file_path": self.file_path,
            "total_pages": self.total_pages,
            "total_words": self.total_words,
            "total_paragraphs": self.total_paragraphs,
            "paragraphs": [p.to_dict() for p in self.paragraphs],
            "tables": [t.to_dict() for t in self.tables],
            "sections": [s.to_dict() for s in self.sections],
            "available_styles": self.available_styles
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> DocumentSnapshot:
        """从字典创建"""
        paragraphs = [ParagraphSnapshot.from_dict(p) for p in data.get("paragraphs", [])]
        tables = [TableSnapshot.from_dict(t) for t in data.get("tables", [])]
        sections = [SectionSnapshot.from_dict(s) for s in data.get("sections", [])]

        return cls(
            file_path=data["file_path"],
            total_pages=data.get("total_pages", 0),
            total_words=data.get("total_words", 0),
            total_paragraphs=data.get("total_paragraphs", 0),
            paragraphs=paragraphs,
            tables=tables,
            sections=sections,
            available_styles=data.get("available_styles", [])
        )

    def get_paragraph_by_index(self, index: int) -> Optional[ParagraphSnapshot]:
        """根据索引获取段落"""
        for para in self.paragraphs:
            if para.index == index:
                return para
        return None

    def get_paragraphs_by_style(self, style: str) -> List[ParagraphSnapshot]:
        """根据样式获取段落列表"""
        return [p for p in self.paragraphs if p.style == style]

    def get_table_by_index(self, index: int) -> Optional[TableSnapshot]:
        """根据索引获取表格"""
        for table in self.tables:
            if table.index == index:
                return table
        return None


class DocumentContext:
    """
    文档上下文管理器

    用于将 DocumentSnapshot 压缩成适合 LLM 输入的文本格式
    """

    def __init__(self, max_tokens: int = 8000):
        """
        初始化上下文管理器

        Args:
            max_tokens: 最大 token 数限制
        """
        self.max_tokens = max_tokens

    def compress_document(self, snapshot: DocumentSnapshot) -> str:
        """
        将文档快照压缩成文本描述

        Args:
            snapshot: 文档快照

        Returns:
            压缩后的文本描述
        """
        lines = []

        # 1. 文档基本信息
        lines.append("# Document Information")
        lines.append(f"- File Path: {snapshot.file_path}")
        lines.append(f"- Total Pages: {snapshot.total_pages}")
        lines.append(f"- Total Words: {snapshot.total_words}")
        lines.append(f"- Total Paragraphs: {snapshot.total_paragraphs}")
        lines.append(f"- Total Tables: {len(snapshot.tables)}")
        lines.append("")

        # 2. 可用样式
        if snapshot.available_styles:
            lines.append("# Available Styles")
            lines.append(", ".join(snapshot.available_styles[:20]))  # 限制样式数量
            lines.append("")

        # 3. 节信息 (页眉页脚)
        if snapshot.sections:
            lines.append("# Sections")
            for section in snapshot.sections[:5]:  # 最多显示 5 个节
                lines.append(f"## Section {section.index}")
                lines.append(f"- Orientation: {section.page_orientation}")
                if section.header_text:
                    lines.append(f"- Header: {section.header_text[:100]}")
                if section.footer_text:
                    lines.append(f"- Footer: {section.footer_text[:100]}")
            lines.append("")

        # 4. 段落信息 (采样策略)
        if snapshot.paragraphs:
            lines.append("# Paragraphs (Sample)")

            # 采样策略：显示前 20 个段落 + 每种样式的代表段落
            shown_paragraphs = set()

            # 前 20 个段落
            for para in snapshot.paragraphs[:20]:
                lines.append(self._format_paragraph(para))
                shown_paragraphs.add(para.index)

            # 按样式分组的代表段落
            style_samples = {}
            for para in snapshot.paragraphs:
                if para.style not in style_samples:
                    style_samples[para.style] = para

            if len(shown_paragraphs) < len(snapshot.paragraphs):
                lines.append(f"... ({len(snapshot.paragraphs) - len(shown_paragraphs)} more paragraphs)")
            lines.append("")

        # 5. 表格信息
        if snapshot.tables:
            lines.append("# Tables")
            for table in snapshot.tables[:5]:  # 最多显示 5 个表格
                lines.append(f"## Table {table.index} ({table.rows}x{table.cols})")

                # 显示表格前几行
                for row in range(1, min(4, table.rows + 1)):
                    row_cells = []
                    for col in range(1, min(6, table.cols + 1)):
                        cell_text = table.get_cell_text(row, col) or ""
                        row_cells.append(cell_text[:30])
                    lines.append("| " + " | ".join(row_cells) + " |")

                if table.rows > 3:
                    lines.append(f"... ({table.rows - 3} more rows)")
                lines.append("")

        return "\n".join(lines)

    def _format_paragraph(self, para: ParagraphSnapshot) -> str:
        """格式化段落信息"""
        # 基本信息
        text_preview = para.text[:100] if para.text else "(empty)"
        result = f"[{para.index}] ({para.style}) {text_preview}"

        # 格式信息
        formats = []
        if para.is_bold:
            formats.append("Bold")
        if para.is_italic:
            formats.append("Italic")
        if para.is_underline:
            formats.append("Underline")
        if para.font_name:
            formats.append(f"Font:{para.font_name}")
        if para.font_size:
            formats.append(f"Size:{para.font_size}")

        if formats:
            result += f" [{', '.join(formats)}]"

        return result


def document_snapshot_from_dict(data: Dict[str, Any]) -> DocumentSnapshot:
    """
    辅助函数：将字典转为 DocumentSnapshot

    Args:
        data: 字典数据

    Returns:
        DocumentSnapshot 对象
    """
    return DocumentSnapshot.from_dict(data)
