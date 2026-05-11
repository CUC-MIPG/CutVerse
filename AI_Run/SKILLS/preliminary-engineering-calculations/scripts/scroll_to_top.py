"""
scroll_to_top.py - Scroll Excel to top-left and detect spreadsheet layout.

Outputs JSON:
  {
    "status": "ok",
    "layout": "A" | "B" | "custom",
    "column_map": { "渠底": {"col_num": 7, "col_letter": "G"}, ... },
    "header_row": 1,
    "headers": ["控制", "桩号m", ...]
  }
"""

import json
import sys
import io

# Force UTF-8 stdout so Chinese chars survive subprocess capture
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

try:
    import win32com.client
    import pythoncom
except ImportError:
    print(json.dumps({"status": "error", "message": "pywin32 not installed"}))
    sys.exit(1)


def col_letter(col_num: int) -> str:
    """Convert 1-based column number to Excel letter (1->A, 2->B, ...)."""
    result = ""
    while col_num > 0:
        col_num, remainder = divmod(col_num - 1, 26)
        result = chr(65 + remainder) + result
    return result


def main():
    pythoncom.CoInitialize()
    try:
        excel = win32com.client.GetActiveObject("Excel.Application")
    except Exception as e:
        print(json.dumps({"status": "error", "message": f"Cannot connect to Excel: {e}"}))
        return

    try:
        # 1. Scroll to top-left
        excel.ActiveWindow.ScrollRow = 1
        excel.ActiveWindow.ScrollColumn = 1

        # 2. Read header row
        sheet = excel.ActiveSheet
        used_range = sheet.UsedRange
        header_row = used_range.Row
        start_col = used_range.Column
        total_cols = used_range.Columns.Count

        header_range = sheet.Range(
            sheet.Cells(header_row, start_col),
            sheet.Cells(header_row, start_col + total_cols - 1)
        )
        raw = header_range.Value
        if raw is None:
            print(json.dumps({"status": "error", "message": "No headers found"}))
            return

        if isinstance(raw[0], tuple):
            headers = list(raw[0])
        else:
            headers = list(raw)

        # 3. Build column_map
        column_map = {}
        target_keys = ["差値", "差值", "比降", "控制", "桩号", "渠底", "地面", "比降显示"]
        for idx, h in enumerate(headers):
            if h is None:
                continue
            h_str = str(h).strip()
            cn = start_col + idx
            for key in target_keys:
                if key in h_str and key not in column_map:
                    column_map[key] = {"col_num": cn, "col_letter": col_letter(cn)}
                    break

        # 4. Detect layout from 渠底 column position
        qudi_letter = column_map.get("渠底", {}).get("col_letter", "")
        if qudi_letter == "D":
            layout = "B"
        elif qudi_letter == "G":
            layout = "A"
        else:
            layout = "custom"

        result = {
            "status": "ok",
            "layout": layout,
            "column_map": column_map,
            "header_row": header_row,
            "headers": [str(h) if h else None for h in headers],
        }
        print(json.dumps(result, ensure_ascii=False))

    except Exception as e:
        print(json.dumps({"status": "error", "message": str(e)}))
    finally:
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    main()
