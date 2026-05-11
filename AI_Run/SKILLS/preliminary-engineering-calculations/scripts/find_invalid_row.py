"""
find_invalid_row.py - Scan 差値 column, find first invalid row, scroll to position 6, output JSON.

Connects to running Excel via COM, reads header row to build column_map,
batch-reads the entire 差値 column, finds first row where e < -0.5 or e > 2.0.
If found, scrolls so the invalid row is at visible position 6.
Outputs JSON to stdout for the caller to parse.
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


def find_invalid_row():
    pythoncom.CoInitialize()
    try:
        excel = win32com.client.GetActiveObject("Excel.Application")
    except Exception as e:
        print(json.dumps({"status": "error", "message": f"Cannot connect to Excel: {e}"}))
        return

    try:
        sheet = excel.ActiveSheet
        used_range = sheet.UsedRange
        header_row_num = used_range.Row
        total_cols = used_range.Columns.Count
        total_rows = used_range.Rows.Count
        start_col = used_range.Column

        # Read header row to build column_map
        header_range = sheet.Range(
            sheet.Cells(header_row_num, start_col),
            sheet.Cells(header_row_num, start_col + total_cols - 1)
        )
        raw_headers = header_range.Value

        # Normalize: raw_headers can be a tuple of tuples or a single value
        if raw_headers is None:
            print(json.dumps({"status": "error", "message": "No headers found"}))
            return

        if isinstance(raw_headers[0], tuple):
            headers = list(raw_headers[0])
        else:
            headers = list(raw_headers)

        # Build column_map: header_text -> {col_num (1-based), col_letter}
        column_map = {}
        target_keys = ["差値", "差值", "比降", "控制", "桩号", "渠底", "地面", "比降显示"]
        e_col_num = None  # 差値 column number (1-based)

        for idx, h in enumerate(headers):
            if h is None:
                continue
            h_str = str(h).strip()
            col_num = start_col + idx
            for key in target_keys:
                if key in h_str and key not in column_map:
                    column_map[key] = {"col_num": col_num, "col_letter": col_letter(col_num)}
                    if key in ("差値", "差值"):
                        e_col_num = col_num
                    break

        if e_col_num is None:
            print(json.dumps({"status": "error", "message": "差値/差值 column not found in headers", "headers": [str(h) for h in headers if h]}))
            return

        # Batch-read entire 差値 column (from first data row to last row)
        first_data_row = header_row_num + 1
        last_data_row = header_row_num + total_rows - 1

        if first_data_row > last_data_row:
            print(json.dumps({"status": "complete", "message": "No data rows"}))
            return

        e_range = sheet.Range(
            sheet.Cells(first_data_row, e_col_num),
            sheet.Cells(last_data_row, e_col_num)
        )
        raw_values = e_range.Value

        # Normalize values
        if raw_values is None:
            print(json.dumps({"status": "complete", "message": "差値 column is empty"}))
            return

        if not isinstance(raw_values, tuple):
            e_values = [raw_values]
        elif isinstance(raw_values[0], tuple):
            e_values = [row[0] for row in raw_values]
        else:
            e_values = list(raw_values)

        # Find first invalid row
        invalid_row = None
        invalid_e = None
        prev_e = None

        for i, val in enumerate(e_values):
            if val is None:
                continue
            try:
                e = float(val)
            except (ValueError, TypeError):
                continue

            if e < -0.5 or e > 2.0:
                invalid_row = first_data_row + i
                invalid_e = e
                # Get previous row's e value
                if i > 0 and e_values[i - 1] is not None:
                    try:
                        prev_e = float(e_values[i - 1])
                    except (ValueError, TypeError):
                        prev_e = None
                break

        if invalid_row is None:
            print(json.dumps({"status": "complete", "message": "All rows valid", "total_data_rows": len(e_values)}))
            return

        # Get current slope value for the invalid row
        slope_col = column_map.get("比降", {}).get("col_num")
        current_slope = None
        if slope_col:
            try:
                slope_val = sheet.Cells(invalid_row, slope_col).Value
                if slope_val is not None:
                    current_slope = float(slope_val)
            except (ValueError, TypeError):
                pass

        # Scroll so invalid row is at visible position 6
        scroll_target = max(1, invalid_row - 5)
        excel.ActiveWindow.ScrollRow = scroll_target

        # Output result
        result = {
            "status": "found",
            "invalid_row": invalid_row,
            "e_value": round(invalid_e, 4),
            "prev_row_e": round(prev_e, 4) if prev_e is not None else None,
            "current_slope": current_slope,
            "column_map": {k: v for k, v in column_map.items()},
            "header_row": header_row_num,
            "total_data_rows": len(e_values),
            "scrolled_to": scroll_target,
        }
        print(json.dumps(result, ensure_ascii=False))

    except Exception as e:
        print(json.dumps({"status": "error", "message": str(e)}))
    finally:
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    find_invalid_row()
