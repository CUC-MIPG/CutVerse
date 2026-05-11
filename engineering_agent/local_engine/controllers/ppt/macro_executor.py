"""
PPT Macro Executor - 高级原生对象创建

处理图表、表格、媒体等需要调用 PPT 原生引擎的复杂操作。
大模型只需提供结构化数据（二维数组、文件路径等），由此模块处理所有 COM 细节。

支持的 Macros:
- insert_native_chart : 插入原生图表（柱状、折线、饼图、散点等）
- insert_native_table : 插入原生表格
- insert_media        : 插入图片/媒体文件
"""

import logging
import os
from typing import Any, Dict, List, Optional

from .constants import CHART_TYPES, parse_color

logger = logging.getLogger(__name__)


class MacroExecutor:
    """处理图表、表格、媒体等原生 PPT 对象的创建"""

    # ==================== Chart ====================

    def insert_chart(
        self,
        slide,
        chart_type: str,
        bounds: Dict[str, float],
        data_matrix: List[List],
        title: Optional[str] = None,
        style: Optional[int] = None,
        handle_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        插入原生 PPT 图表。

        PPT 的 AddChart2 会自动处理坐标轴、图例、配色。

        Args:
            slide: COM Slide object
            chart_type: 图表类型名称（见 constants.CHART_TYPES）
            bounds: {"x": float, "y": float, "w": float, "h": float} (points)
            data_matrix: 二维数组，第一行为 header
                e.g. [["季度","营收","利润"], ["Q1",100,20], ["Q2",150,35]]
            title: 图表标题（可选）
            style: 图表样式索引（可选，1-based）
            handle_id: 设置 Shape.Name

        Returns:
            {"success": bool, "handle_id": str|None, "error": str|None}
        """
        xl_type = CHART_TYPES.get(chart_type)
        if xl_type is None:
            return {
                "success": False,
                "handle_id": None,
                "error": f"Unknown chart type: {chart_type}. Available: {list(CHART_TYPES.keys())}",
            }

        x = bounds.get("x", 0)
        y = bounds.get("y", 0)
        w = bounds.get("w", 400)
        h = bounds.get("h", 300)

        if not data_matrix or len(data_matrix) < 2:
            return {
                "success": False,
                "handle_id": None,
                "error": "data_matrix must have at least 2 rows (header + data)",
            }

        try:
            chart_style = style if style else -1
            shape = slide.Shapes.AddChart2(
                chart_style, xl_type, x, y, w, h, True
            )

            chart = shape.Chart
            cd = chart.ChartData
            cd.Activate()

            wb = cd.Workbook
            ws = wb.Worksheets(1)

            # Clear existing data
            ws.Cells.Clear()

            # Write data_matrix into the chart's embedded worksheet
            num_rows = len(data_matrix)
            num_cols = len(data_matrix[0]) if data_matrix else 0

            for r_idx, row in enumerate(data_matrix):
                for c_idx, val in enumerate(row):
                    ws.Cells(r_idx + 1, c_idx + 1).Value = val

            # Set data range so the chart references only the written cells
            if num_cols > 1 and num_rows > 1:
                range_str = f"A1:{_col_letter(num_cols)}{num_rows}"
                try:
                    cd.SetRange(ws.Range(range_str))
                except Exception:
                    try:
                        chart.SetSourceData(ws.Range(range_str))
                    except Exception:
                        pass

            wb.Close(False)

            # Set title
            if title:
                chart.HasTitle = True
                chart.ChartTitle.Text = title

            if handle_id:
                shape.Name = handle_id

            logger.info(
                f"[MacroExecutor] Inserted chart: type={chart_type}, "
                f"data={num_rows}x{num_cols}, handle={handle_id}"
            )

            return {
                "success": True,
                "handle_id": handle_id or shape.Name,
                "error": None,
            }

        except Exception as e:
            logger.error(f"[MacroExecutor] insert_chart failed: {e}", exc_info=True)
            return {"success": False, "handle_id": None, "error": str(e)}

    # ==================== Table ====================

    def insert_table(
        self,
        slide,
        bounds: Dict[str, float],
        data_matrix: List[List],
        style: Optional[str] = None,
        first_row_header: bool = True,
        handle_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        插入原生 PPT 表格并填充数据。

        Args:
            slide: COM Slide object
            bounds: {"x": float, "y": float, "w": float, "h": float} (points)
            data_matrix: 二维数组
                e.g. [["Name","Score","Grade"], ["Alice",95,"A"], ["Bob",87,"B+"]]
            style: 表格样式 GUID（可选）
            first_row_header: 是否将第一行标记为表头
            handle_id: 设置 Shape.Name

        Returns:
            {"success": bool, "handle_id": str|None, "error": str|None}
        """
        if not data_matrix or not data_matrix[0]:
            return {
                "success": False,
                "handle_id": None,
                "error": "data_matrix must not be empty",
            }

        num_rows = len(data_matrix)
        num_cols = max(len(row) for row in data_matrix)
        x = bounds.get("x", 0)
        y = bounds.get("y", 0)
        w = bounds.get("w", 400)
        h = bounds.get("h", 200)

        try:
            shape = slide.Shapes.AddTable(num_rows, num_cols, x, y, w, h)
            table = shape.Table

            # Fill data
            for r_idx, row in enumerate(data_matrix):
                for c_idx, val in enumerate(row):
                    if c_idx < num_cols:
                        cell = table.Cell(r_idx + 1, c_idx + 1)
                        cell.Shape.TextFrame.TextRange.Text = str(val) if val is not None else ""

            # Mark first row as header
            if first_row_header:
                table.FirstRow = True

            if handle_id:
                shape.Name = handle_id

            logger.info(
                f"[MacroExecutor] Inserted table: {num_rows}x{num_cols}, handle={handle_id}"
            )

            return {
                "success": True,
                "handle_id": handle_id or shape.Name,
                "error": None,
            }

        except Exception as e:
            logger.error(f"[MacroExecutor] insert_table failed: {e}", exc_info=True)
            return {"success": False, "handle_id": None, "error": str(e)}

    # ==================== Media (Image/Video) ====================

    def insert_media(
        self,
        slide,
        media_path: str,
        bounds: Dict[str, float],
        handle_id: Optional[str] = None,
        link_to_file: bool = False,
    ) -> Dict[str, Any]:
        """
        插入图片或媒体文件。

        Args:
            slide: COM Slide object
            media_path: 文件绝对路径
            bounds: {"x": float, "y": float, "w": float, "h": float} (points)
            handle_id: 设置 Shape.Name
            link_to_file: 是否链接而非嵌入

        Returns:
            {"success": bool, "handle_id": str|None, "error": str|None}
        """
        if not os.path.exists(media_path):
            return {
                "success": False,
                "handle_id": None,
                "error": f"File not found: {media_path}",
            }

        x = bounds.get("x", 0)
        y = bounds.get("y", 0)
        w = bounds.get("w", 200)
        h = bounds.get("h", 200)

        try:
            ext = os.path.splitext(media_path)[1].lower()

            if ext in (".mp4", ".avi", ".wmv", ".mov", ".m4v"):
                shape = slide.Shapes.AddMediaObject2(
                    media_path, link_to_file, True, x, y, w, h
                )
            else:
                shape = slide.Shapes.AddPicture(
                    media_path,
                    LinkToFile=link_to_file,
                    SaveWithDocument=not link_to_file,
                    Left=x,
                    Top=y,
                    Width=w,
                    Height=h,
                )

            if handle_id:
                shape.Name = handle_id

            logger.info(f"[MacroExecutor] Inserted media: {media_path}, handle={handle_id}")

            return {
                "success": True,
                "handle_id": handle_id or shape.Name,
                "error": None,
            }

        except Exception as e:
            logger.error(f"[MacroExecutor] insert_media failed: {e}", exc_info=True)
            return {"success": False, "handle_id": None, "error": str(e)}


# ==================== Helpers ====================

def _col_letter(col_num: int) -> str:
    """Convert 1-based column number to Excel column letter (1=A, 26=Z, 27=AA)."""
    result = ""
    while col_num > 0:
        col_num -= 1
        result = chr(65 + col_num % 26) + result
        col_num //= 26
    return result
