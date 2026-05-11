"""
Context Manager
上下文管理器

负责管理Sheet内容的上下文，包括：
- Token估算
- 智能分片策略
- 内容压缩
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import statistics

try:
    import tiktoken
    TIKTOKEN_AVAILABLE = True
except ImportError:
    TIKTOKEN_AVAILABLE = False
    print("Warning: tiktoken未安装，将使用简单的字符计数估算token")

from .excel_reader import SheetContent, CellData


@dataclass
class ContentChunk:
    """内容分片"""
    chunk_id: int
    range_description: str  # "A1:Z50"
    row_range: tuple  # (start_row, end_row)
    col_range: tuple  # (start_col, end_col)
    data: List[CellData]
    context_info: str  # 描述这个分片
    estimated_tokens: int


class ContextManager:
    """上下文管理器"""

    def __init__(self, max_tokens: int = 8000, model: str = "gpt-5.1"):
        """
        初始化上下文管理器

        Args:
            max_tokens: 单个分片的最大token数
            model: LLM模型名称（用于token估算）
        """
        self.max_tokens = max_tokens
        self.model = model

        # 初始化tiktoken编码器
        if TIKTOKEN_AVAILABLE:
            try:
                self.encoding = tiktoken.encoding_for_model(model)
            except KeyError:
                # 如果模型不支持，使用默认编码
                self.encoding = tiktoken.get_encoding("cl100k_base")
        else:
            self.encoding = None

    def estimate_tokens(self, text: str) -> int:
        """
        估算文本的token数

        Args:
            text: 要估算的文本

        Returns:
            估算的token数
        """
        if self.encoding:
            return len(self.encoding.encode(text))
        else:
            # 简单估算：英文约4字符=1token，中文约1.5字符=1token
            # 这里使用保守估计：2字符=1token
            return len(text) // 2

    def split_sheet_content(
        self,
        sheet_content: SheetContent,
        strategy: str = "auto"
    ) -> List[ContentChunk]:
        """
        将Sheet内容分片

        Args:
            sheet_content: Sheet内容
            strategy: 分片策略 (auto | by_rows | by_cols | none)

        Returns:
            分片列表
        """
        # 先尝试不分片，看是否能放入一个chunk
        full_compressed = self.compress_content(sheet_content.data, sheet_content)
        full_tokens = self.estimate_tokens(full_compressed)

        if full_tokens <= self.max_tokens:
            # 不需要分片
            return [
                ContentChunk(
                    chunk_id=1,
                    range_description=self._get_range_description(sheet_content.data),
                    row_range=(1, sheet_content.dimensions["rows"]),
                    col_range=(1, sheet_content.dimensions["cols"]),
                    data=sheet_content.data,
                    context_info=f"完整Sheet内容 ({sheet_content.dimensions['rows']}行 x {sheet_content.dimensions['cols']}列)",
                    estimated_tokens=full_tokens
                )
            ]

        # 需要分片，根据策略选择
        if strategy == "auto":
            # 自动选择策略：行数多就按行分，列数多就按列分
            if sheet_content.dimensions["rows"] > sheet_content.dimensions["cols"]:
                strategy = "by_rows"
            else:
                strategy = "by_cols"

        if strategy == "by_rows":
            return self._split_by_rows(sheet_content)
        elif strategy == "by_cols":
            return self._split_by_cols(sheet_content)
        elif strategy == "none":
            # 强制不分片（可能超过max_tokens）
            return [
                ContentChunk(
                    chunk_id=1,
                    range_description=self._get_range_description(sheet_content.data),
                    row_range=(1, sheet_content.dimensions["rows"]),
                    col_range=(1, sheet_content.dimensions["cols"]),
                    data=sheet_content.data,
                    context_info="完整Sheet内容（未分片）",
                    estimated_tokens=full_tokens
                )
            ]
        else:
            raise ValueError(f"不支持的分片策略: {strategy}")

    def _split_by_rows(self, sheet_content: SheetContent) -> List[ContentChunk]:
        """按行分片"""
        chunks = []
        total_rows = sheet_content.dimensions["rows"]
        total_cols = sheet_content.dimensions["cols"]

        # 估算每行的平均token数
        sample_size = min(10, total_rows)
        sample_data = [cell for cell in sheet_content.data if cell.row <= sample_size]
        sample_compressed = self.compress_content(sample_data, sheet_content)
        avg_tokens_per_row = self.estimate_tokens(sample_compressed) / sample_size if sample_size > 0 else 100

        # 计算每个chunk的行数
        rows_per_chunk = max(1, int(self.max_tokens * 0.8 / avg_tokens_per_row))

        # 分片
        chunk_id = 1
        for start_row in range(1, total_rows + 1, rows_per_chunk):
            end_row = min(start_row + rows_per_chunk - 1, total_rows)

            # 提取这个范围的数据
            chunk_data = [
                cell for cell in sheet_content.data
                if start_row <= cell.row <= end_row
            ]

            # 压缩并估算token
            compressed = self.compress_content(chunk_data, sheet_content)
            tokens = self.estimate_tokens(compressed)

            chunks.append(
                ContentChunk(
                    chunk_id=chunk_id,
                    range_description=f"A{start_row}:{self._col_idx_to_letter(total_cols)}{end_row}",
                    row_range=(start_row, end_row),
                    col_range=(1, total_cols),
                    data=chunk_data,
                    context_info=f"行 {start_row}-{end_row} ({end_row - start_row + 1}行)",
                    estimated_tokens=tokens
                )
            )
            chunk_id += 1

        return chunks

    def _split_by_cols(self, sheet_content: SheetContent) -> List[ContentChunk]:
        """按列分片（较少使用）"""
        chunks = []
        total_rows = sheet_content.dimensions["rows"]
        total_cols = sheet_content.dimensions["cols"]

        # 简单策略：每个chunk包含一半的列
        cols_per_chunk = max(1, total_cols // 2)

        chunk_id = 1
        for start_col in range(1, total_cols + 1, cols_per_chunk):
            end_col = min(start_col + cols_per_chunk - 1, total_cols)

            # 提取这个范围的数据
            chunk_data = [
                cell for cell in sheet_content.data
                if start_col <= cell.col_idx <= end_col
            ]

            # 压缩并估算token
            compressed = self.compress_content(chunk_data, sheet_content)
            tokens = self.estimate_tokens(compressed)

            chunks.append(
                ContentChunk(
                    chunk_id=chunk_id,
                    range_description=f"{self._col_idx_to_letter(start_col)}1:{self._col_idx_to_letter(end_col)}{total_rows}",
                    row_range=(1, total_rows),
                    col_range=(start_col, end_col),
                    data=chunk_data,
                    context_info=f"列 {self._col_idx_to_letter(start_col)}-{self._col_idx_to_letter(end_col)}",
                    estimated_tokens=tokens
                )
            )
            chunk_id += 1

        return chunks

    def compress_content(
        self,
        cell_data: List[CellData],
        sheet_content: SheetContent
    ) -> str:
        """
        压缩单元格数据为紧凑文本

        压缩策略:
        1. 跳过空单元格
        2. 合并连续相同值
        3. 数值区域提供统计摘要
        4. 公式去重

        Args:
            cell_data: 单元格数据列表
            sheet_content: 完整Sheet内容（用于上下文信息）

        Returns:
            压缩后的文本
        """
        lines = []

        # 添加Sheet基本信息
        lines.append(f"Sheet名称: {sheet_content.sheet_name}")
        lines.append(f"维度: {sheet_content.dimensions['rows']}行 x {sheet_content.dimensions['cols']}列")

        if sheet_content.merged_cells:
            lines.append(f"合并单元格: {', '.join(sheet_content.merged_cells[:5])}" +
                        (f" ...等{len(sheet_content.merged_cells)}个" if len(sheet_content.merged_cells) > 5 else ""))
        lines.append("")

        # 按行组织数据
        rows_data = {}
        for cell in cell_data:
            if cell.value is not None and cell.value != "":  # 跳过空单元格
                if cell.row not in rows_data:
                    rows_data[cell.row] = []
                rows_data[cell.row].append(cell)

        # 输出每行的数据
        for row_num in sorted(rows_data.keys()):
            cells = sorted(rows_data[row_num], key=lambda c: c.col_idx)

            # 格式化这一行
            row_parts = []
            for cell in cells:
                cell_str = f"{cell.col}{cell.row}={self._format_value(cell.value)}"

                # 如果有公式，添加公式信息
                if cell.formula:
                    cell_str += f" [公式: {cell.formula}]"

                row_parts.append(cell_str)

            lines.append("  " + ", ".join(row_parts))

        # 如果有数值列，提供统计摘要
        numeric_summaries = self._generate_numeric_summaries(cell_data)
        if numeric_summaries:
            lines.append("\n数值列统计:")
            for summary in numeric_summaries:
                lines.append(f"  {summary}")

        return "\n".join(lines)

    def _format_value(self, value: Any) -> str:
        """格式化单元格值"""
        if isinstance(value, str):
            # 字符串用引号包裹，并截断过长的值
            if len(value) > 50:
                return f"'{value[:47]}...'"
            return f"'{value}'"
        elif isinstance(value, (int, float)):
            return str(value)
        elif value is None:
            return "NULL"
        else:
            return str(value)

    def _generate_numeric_summaries(self, cell_data: List[CellData]) -> List[str]:
        """
        为数值列生成统计摘要

        Args:
            cell_data: 单元格数据

        Returns:
            摘要文本列表
        """
        # 按列分组数值
        numeric_cols = {}
        for cell in cell_data:
            if isinstance(cell.value, (int, float)):
                col = cell.col
                if col not in numeric_cols:
                    numeric_cols[col] = []
                numeric_cols[col].append(cell.value)

        # 生成摘要
        summaries = []
        for col, values in numeric_cols.items():
            if len(values) >= 5:  # 只为有足够数据的列生成摘要
                summary = (
                    f"列{col}: {len(values)}个数值, "
                    f"范围[{min(values):.2f}, {max(values):.2f}], "
                    f"均值={statistics.mean(values):.2f}"
                )
                summaries.append(summary)

        return summaries

    def _get_range_description(self, cell_data: List[CellData]) -> str:
        """获取数据范围描述"""
        if not cell_data:
            return "Empty"

        min_row = min(cell.row for cell in cell_data)
        max_row = max(cell.row for cell in cell_data)
        min_col = min(cell.col_idx for cell in cell_data)
        max_col = max(cell.col_idx for cell in cell_data)

        return f"{self._col_idx_to_letter(min_col)}{min_row}:{self._col_idx_to_letter(max_col)}{max_row}"

    @staticmethod
    def _col_idx_to_letter(col_idx: int) -> str:
        """将列索引转换为列字母"""
        result = ""
        while col_idx > 0:
            col_idx -= 1
            result = chr(col_idx % 26 + ord('A')) + result
            col_idx //= 26
        return result


def demo_usage():
    """使用示例"""
    from .excel_reader import ExcelTextReader
    from pathlib import Path

    excel_path = Path(__file__).parent.parent / "test_space" / "test.xlsx"
    if not excel_path.exists():
        print(f"示例文件不存在: {excel_path}")
        return

    # 读取Sheet内容
    with ExcelTextReader(excel_path) as reader:
        sheets = reader.list_sheets()
        if not sheets:
            print("Excel文件没有Sheet")
            return

        sheet_content = reader.read_sheet_content(sheets[0])

    # 创建上下文管理器
    manager = ContextManager(max_tokens=2000)  # 设置较小的限制用于测试

    # 分片
    chunks = manager.split_sheet_content(sheet_content, strategy="auto")

    print(f"===== 上下文管理演示 =====")
    print(f"Sheet: {sheet_content.sheet_name}")
    print(f"总维度: {sheet_content.dimensions}")
    print(f"分片数量: {len(chunks)}\n")

    # 显示每个分片的信息
    for chunk in chunks:
        print(f"--- Chunk {chunk.chunk_id} ---")
        print(f"范围: {chunk.range_description}")
        print(f"描述: {chunk.context_info}")
        print(f"估算Token数: {chunk.estimated_tokens}")
        print(f"压缩后内容预览:")
        compressed = manager.compress_content(chunk.data, sheet_content)
        print(compressed[:300] + "...\n" if len(compressed) > 300 else compressed + "\n")


if __name__ == "__main__":
    demo_usage()
