"""
excel_text_context.py
用于读取 Excel 特定区域的文本内容，生成 LLM 可读的上下文。
"""

import os
import shutil
import tempfile
from pathlib import Path
from typing import List, Tuple, Union, Optional

try:
    import openpyxl
except ImportError:
    openpyxl = None


class ExcelTextContextGenerator:
    """
    生成 Excel 文本上下文的工具类。
    特点：支持读取公式、自动处理文件占用问题（通过临时副本）。
    """

    def __init__(self, excel_file_path: Union[str, Path]):
        self.original_path = Path(excel_file_path)
        if not self.original_path.exists():
            raise FileNotFoundError(f"Excel file not found: {self.original_path}")
        
        if openpyxl is None:
            raise ImportError("Missing dependency 'openpyxl'. Please install it via: pip install openpyxl")

    def generate_context(
        self,
        sheet_name: str,
        columns: List[str],
        row_range: Tuple[int, int],
        include_formulas: bool = True,
        max_tokens: int = 2000
    ) -> dict:
        """
        读取指定范围的数据并生成 Markdown 格式的文本上下文。
        
        Args:
            sheet_name: 工作表名称 (e.g., "Sheet1")
            columns: 需要读取的列字母列表 (e.g., ['A', 'J', 'K'])
            row_range: (起始行, 结束行) (e.g., (1, 20))
            include_formulas: 是否包含公式文本
            max_tokens: 最大允许的估算 Token 数 (超出截断)
            
        Returns:
            dict: {
                "context_text": str,
                "rows_included": int,
                "cells_included": int,
                "estimated_tokens": int,
                "error": str (or None)
            }
        """
        temp_file_path = None
        start_row, end_row = row_range
        
        # 结果容器
        result = {
            "context_text": "",
            "rows_included": 0,
            "cells_included": 0,
            "estimated_tokens": 0,
            "error": None
        }

        try:
            # 1. 创建临时副本以避开文件锁定 (Shadow Copy)
            # Windows下如果 Excel 打开了文件，openpyxl 直接读取会报错
            with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
                temp_file_path = Path(tmp.name)
            
            # 复制原文件到临时路径
            try:
                shutil.copy2(self.original_path, temp_file_path)
            except PermissionError:
                # 如果连复制都被拒绝，说明文件被独占锁定极严
                return {**result, "error": "文件被 Excel 独占锁定，无法读取数据副本。"}

            # 2. 读取 Excel 数据
            # 为了同时获得“计算值”和“公式”，我们需要加载两次 (或依赖 data_only=False 的缓存)
            # 方法：
            # wb_vals: data_only=True -> 获取计算后的数值
            # wb_forms: data_only=False -> 获取公式字符串
            
            wb_vals = openpyxl.load_workbook(temp_file_path, data_only=True, read_only=True)
            
            if include_formulas:
                wb_forms = openpyxl.load_workbook(temp_file_path, data_only=False, read_only=True)
            else:
                wb_forms = None

            # 检查 Sheet 是否存在
            if sheet_name not in wb_vals.sheetnames:
                return {**result, "error": f"Sheet '{sheet_name}' not found."}

            ws_vals = wb_vals[sheet_name]
            ws_forms = wb_forms[sheet_name] if wb_forms else None

            # 3. 构建 Markdown 表格
            header = "| Row | " + " | ".join(columns) + " |"
            separator = "|---|" + "---|" * len(columns)
            lines = [header, separator]
            
            rows_count = 0
            cells_count = 0
            current_chars = len(header) + len(separator)

            # 遍历行
            for row in range(start_row, end_row + 1):
                row_data = [str(row)] # 第一列是行号
                
                for col_letter in columns:
                    cell_ref = f"{col_letter}{row}"
                    
                    # 获取数值
                    val = ws_vals[cell_ref].value
                    
                    # 格式化数值
                    val_str = ""
                    if val is None:
                        val_str = ""
                    elif isinstance(val, (int, float)):
                        val_str = f"{val:.4g}" # 保留有效数字，避免过长
                    else:
                        val_str = str(val).strip()
                    
                    # 获取公式 (如果需要)
                    if include_formulas and ws_forms:
                        raw_val = ws_forms[cell_ref].value
                        # 如果 raw_val 是字符串且以 = 开头，那就是公式
                        if isinstance(raw_val, str) and raw_val.startswith("="):
                            val_str += f" `({raw_val})`"

                    row_data.append(val_str)
                    cells_count += 1

                # 构建行文本
                line_str = "| " + " | ".join(row_data) + " |"
                lines.append(line_str)
                rows_count += 1
                current_chars += len(line_str)

                # 简单的 Token 估算 (1 token ≈ 4 chars)
                if current_chars / 4 > max_tokens:
                    lines.append(f"\n... (截断: 内容超过 {max_tokens} tokens) ...")
                    break

            # 4. 组装最终结果
            full_text = "\n".join(lines)
            
            result["context_text"] = full_text
            result["rows_included"] = rows_count
            result["cells_included"] = cells_count
            result["estimated_tokens"] = int(current_chars / 4)

            # 关闭工作簿
            wb_vals.close()
            if wb_forms:
                wb_forms.close()

        except Exception as e:
            result["error"] = str(e)
        
        finally:
            # 清理临时文件
            if temp_file_path and temp_file_path.exists():
                try:
                    os.unlink(temp_file_path)
                except:
                    pass

        return result

# 简单的测试代码
if __name__ == "__main__":
    import sys
    # 创建一个假的 Excel 文件进行测试
    test_file = Path(__file__).parent / "test_space" / "test.xlsx"
    if not test_file.exists():
        print(f"Test file not found: {test_file}")
        print(f"Creating test file: {test_file}")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A1"] = "Header A"
        ws["J1"] = "Header J"
        ws["A2"] = 10
        ws["J2"] = 0.5
        ws["A3"] = 20
        ws["J3"] = "=A3*2" # 公式
        wb.save(test_file)
        print(f"Created test file: {test_file}")

    generator = ExcelTextContextGenerator(test_file)
    res = generator.generate_context(
        sheet_name="Sheet1",
        columns=[ "J"],
        row_range=(1, 5),
        include_formulas=True
    )
    
    print("--- Generated Context ---")
    print(res["context_text"])
    print("-------------------------")
    print(res)