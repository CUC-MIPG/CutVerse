"""
Excel Text Reader
Excel文本内容提取器

使用openpyxl读取Excel文件的文本内容，包括：
- 单元格值
- 公式
- 合并单元格
- 数据类型
- (可选) 格式信息
"""

from pathlib import Path
from typing import Union, List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
import openpyxl
from openpyxl.worksheet.worksheet import Worksheet
from openpyxl.cell.cell import Cell, MergedCell
from openpyxl.utils import get_column_letter, column_index_from_string
import re


@dataclass
class CellData:
    """单元格数据"""
    row: int
    col: str  # 列字母 (A, B, C, ...)
    col_idx: int  # 列索引 (1, 2, 3, ...)
    value: Any  # 单元格值
    formula: Optional[str] = None  # 公式
    data_type: str = "n"  # 数据类型: n=number, s=string, b=boolean, f=formula
    is_merged: bool = False  # 是否在合并单元格中

    def to_dict(self) -> dict:
        """转换为字典"""
        return asdict(self)


@dataclass
class SheetContent:
    """Sheet内容数据"""
    sheet_name: str
    dimensions: Dict[str, int]  # {"rows": 100, "cols": 20}
    data: List[CellData]  # 单元格数据列表
    merged_cells: List[str]  # 合并单元格范围列表 ["A1:B1", ...]
    row_heights: Optional[Dict[int, float]] = None
    col_widths: Optional[Dict[str, float]] = None

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "sheet_name": self.sheet_name,
            "dimensions": self.dimensions,
            "data": [cell.to_dict() for cell in self.data],
            "merged_cells": self.merged_cells,
            "row_heights": self.row_heights,
            "col_widths": self.col_widths
        }


class ExcelTextReader:
    """Excel文本内容提取器"""

    def __init__(self, excel_path: Union[str, Path]):
        """
        初始化读取器

        Args:
            excel_path: Excel文件路径
        """
        self.excel_path = Path(excel_path)
        if not self.excel_path.exists():
            raise FileNotFoundError(f"Excel文件不存在: {excel_path}")

        # 加载工作簿 (data_only=False 可以读取公式)
        # 注意: 不使用read_only=True，因为需要访问merged_cells等属性
        self.workbook = openpyxl.load_workbook(
            self.excel_path,
            data_only=False  # 读取公式
        )

    def list_sheets(self) -> List[str]:
        """
        获取所有Sheet名称

        Returns:
            Sheet名称列表
        """
        return self.workbook.sheetnames

    def _parse_table_range(self, table_range: str) -> Tuple[Optional[int], Optional[int], Optional[int], Optional[int]]:
        """
        解析表格范围字符串

        Args:
            table_range: 范围字符串，如"1:360", "A:F", "A1:F360"

        Returns:
            (min_row, max_row, min_col, max_col) - None表示不限制
        """
        table_range = table_range.strip()

        # Case 1: 行范围 "1:360"
        if re.match(r'^\d+:\d+$', table_range):
            parts = table_range.split(':')
            return int(parts[0]), int(parts[1]), None, None

        # Case 2: 列范围 "A:F"
        if re.match(r'^[A-Z]+:[A-Z]+$', table_range, re.IGNORECASE):
            parts = table_range.upper().split(':')
            return None, None, column_index_from_string(parts[0]), column_index_from_string(parts[1])

        # Case 3: 完整单元格范围 "A1:F360"
        match = re.match(r'^([A-Z]+)(\d+):([A-Z]+)(\d+)$', table_range, re.IGNORECASE)
        if match:
            start_col, start_row, end_col, end_row = match.groups()
            return (
                int(start_row),
                int(end_row),
                column_index_from_string(start_col.upper()),
                column_index_from_string(end_col.upper())
            )

        # 无法解析
        raise ValueError(f"Invalid table_range format: '{table_range}'. Expected formats: '1:360', 'A:F', or 'A1:F360'")

    def read_sheet_content(
        self,
        sheet_name: str,
        include_formulas: bool = True,
        include_formats: bool = False,
        max_rows: Optional[int] = None,
        max_cols: Optional[int] = None,
        table_range: Optional[str] = None
    ) -> SheetContent:
        """
        读取单个Sheet的内容

        Args:
            sheet_name: Sheet名称
            include_formulas: 是否包含公式
            include_formats: 是否包含格式信息（行高、列宽）
            max_rows: 最大读取行数（None=全部）
            max_cols: 最大读取列数（None=全部）
            table_range: 表格范围（如"1:360", "A:F", "A1:F360"），优先级高于max_rows/max_cols

        Returns:
            SheetContent对象
        """
        if sheet_name not in self.workbook.sheetnames:
            raise ValueError(f"Sheet '{sheet_name}' 不存在。可用的Sheet: {self.workbook.sheetnames}")

        sheet: Worksheet = self.workbook[sheet_name]

        # 获取实际使用的范围
        if sheet.max_row is None or sheet.max_column is None:
            # 空Sheet
            return SheetContent(
                sheet_name=sheet_name,
                dimensions={"rows": 0, "cols": 0},
                data=[],
                merged_cells=[]
            )

        # 确定读取范围
        # 如果指定了table_range,优先使用它
        if table_range:
            range_min_row, range_max_row, range_min_col, range_max_col = self._parse_table_range(table_range)
            actual_min_row = range_min_row if range_min_row else 1
            actual_max_row = range_max_row if range_max_row else sheet.max_row
            actual_min_col = range_min_col if range_min_col else 1
            actual_max_col = range_max_col if range_max_col else sheet.max_column
        else:
            # 否则使用max_rows/max_cols
            actual_min_row = 1
            actual_max_row = min(sheet.max_row, max_rows) if max_rows else sheet.max_row
            actual_min_col = 1
            actual_max_col = min(sheet.max_column, max_cols) if max_cols else sheet.max_column

        # 读取单元格数据
        cell_data_list: List[CellData] = []
        merged_cell_ranges = [str(mc) for mc in sheet.merged_cells.ranges]

        for row in sheet.iter_rows(
            min_row=actual_min_row,
            max_row=actual_max_row,
            min_col=actual_min_col,
            max_col=actual_max_col
        ):
            for cell in row:
                cell_data = self._extract_cell_data(
                    cell,
                    include_formulas=include_formulas,
                    merged_ranges=merged_cell_ranges
                )
                cell_data_list.append(cell_data)

        # 读取格式信息（可选）
        row_heights = None
        col_widths = None
        if include_formats:
            row_heights = self._extract_row_heights(sheet, actual_max_row)
            col_widths = self._extract_col_widths(sheet, actual_max_col)

        return SheetContent(
            sheet_name=sheet_name,
            dimensions={"rows": actual_max_row - actual_min_row + 1, "cols": actual_max_col - actual_min_col + 1},
            data=cell_data_list,
            merged_cells=merged_cell_ranges,
            row_heights=row_heights,
            col_widths=col_widths
        )

    def _extract_cell_data(
        self,
        cell: Cell,
        include_formulas: bool,
        merged_ranges: List[str]
    ) -> CellData:
        """
        提取单个单元格的数据

        Args:
            cell: openpyxl的Cell对象
            include_formulas: 是否包含公式
            merged_ranges: 合并单元格范围列表

        Returns:
            CellData对象
        """
        # 处理合并单元格 - MergedCell没有column_letter属性
        if isinstance(cell, MergedCell):
            # 合并单元格的值为None，跳过
            return CellData(
                row=cell.row,
                col=get_column_letter(cell.column),
                col_idx=cell.column,
                value=None,
                formula=None,
                data_type='n',
                is_merged=True
            )

        # 获取公式（如果有）
        formula = None
        if include_formulas and cell.data_type == 'f':
            formula = cell.value  # 公式文本

        # 获取单元格值
        value = cell.value

        # 检查是否在合并单元格中
        is_merged = any(cell.coordinate in merged_range for merged_range in merged_ranges)

        return CellData(
            row=cell.row,
            col=cell.column_letter,
            col_idx=cell.column,
            value=value,
            formula=formula,
            data_type=cell.data_type,
            is_merged=is_merged
        )

    def _extract_row_heights(self, sheet: Worksheet, max_row: int) -> Dict[int, float]:
        """提取行高信息"""
        row_heights = {}
        for row_num in range(1, max_row + 1):
            height = sheet.row_dimensions[row_num].height
            if height is not None:
                row_heights[row_num] = height
        return row_heights

    def _extract_col_widths(self, sheet: Worksheet, max_col: int) -> Dict[str, float]:
        """提取列宽信息"""
        col_widths = {}
        for col_idx in range(1, max_col + 1):
            col_letter = openpyxl.utils.get_column_letter(col_idx)
            width = sheet.column_dimensions[col_letter].width
            if width is not None:
                col_widths[col_letter] = width
        return col_widths

    def get_sheet_summary(self, sheet_name: str) -> dict:
        """
        获取Sheet的摘要信息（不读取全部数据）

        Args:
            sheet_name: Sheet名称

        Returns:
            摘要信息字典
        """
        if sheet_name not in self.workbook.sheetnames:
            raise ValueError(f"Sheet '{sheet_name}' 不存在")

        sheet = self.workbook[sheet_name]

        return {
            "sheet_name": sheet_name,
            "max_row": sheet.max_row,
            "max_col": sheet.max_column,
            "merged_cells_count": len(list(sheet.merged_cells.ranges)),
            "has_formulas": self._has_formulas(sheet)
        }

    def _has_formulas(self, sheet: Worksheet) -> bool:
        """检查Sheet是否包含公式"""
        # 快速扫描前100个单元格
        for row in sheet.iter_rows(min_row=1, max_row=min(10, sheet.max_row or 1)):
            for cell in row:
                if cell.data_type == 'f':
                    return True
        return False

    def close(self):
        """关闭工作簿"""
        self.workbook.close()

    def __enter__(self):
        """上下文管理器支持"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器支持"""
        self.close()


def demo_usage():
    """使用示例"""
    # 示例文件路径（需要替换为实际路径）
    excel_path = Path(__file__).parent.parent / "test_space" / "test.xlsx"

    if not excel_path.exists():
        print(f"示例文件不存在: {excel_path}")
        return

    # 使用上下文管理器
    with ExcelTextReader(excel_path) as reader:
        # 1. 列出所有Sheet
        sheets = reader.list_sheets()
        print(f"所有Sheet: {sheets}")
        print()

        # 2. 获取Sheet摘要
        for sheet_name in sheets:
            summary = reader.get_sheet_summary(sheet_name)
            print(f"Sheet摘要: {summary}")
        print()

        # 3. 读取第一个Sheet的内容
        if sheets:
            first_sheet = sheets[0]
            content = reader.read_sheet_content(
                sheet_name=first_sheet,
                include_formulas=True,
                include_formats=False,
                max_rows=10  # 只读取前10行作为示例
            )

            print(f"\n===== Sheet: {content.sheet_name} =====")
            print(f"维度: {content.dimensions}")
            print(f"合并单元格: {content.merged_cells}")
            print(f"\n前10个单元格数据:")
            for i, cell in enumerate(content.data[:10]):
                print(f"  {cell.col}{cell.row}: {cell.value} (类型: {cell.data_type})")
                if cell.formula:
                    print(f"    公式: {cell.formula}")


if __name__ == "__main__":
    demo_usage()
