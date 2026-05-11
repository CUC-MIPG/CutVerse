"""
Excel Data Validator
Validates J column data and checks convergence conditions
"""

import sys
from pathlib import Path
from typing import List, Tuple, Optional, Union

sys.path.insert(0, str(Path(__file__).parent))

# Try to import pywin32
try:
    import win32com.client
    import pythoncom
    PYWIN32_AVAILABLE = True
except ImportError:
    PYWIN32_AVAILABLE = False
    print("Warning: pywin32 not available")


class ExcelDataValidator:
    """
    Validator for Excel J column data
    Checks if all values satisfy: -0.5 < x < 2.0
    """

    def __init__(self, lower_bound: float = -0.5, upper_bound: float = 2.0):
        """
        Initialize validator with bounds

        Args:
            lower_bound: Lower bound for J column values (default: -0.5)
            upper_bound: Upper bound for J column values (default: 2.0)
        """
        self.lower_bound = lower_bound
        self.upper_bound = upper_bound

    def _get_sheet(self, workbook, sheet_index=1):
        """Helper to get sheet safely"""
        try:
            return workbook.Worksheets("Sheet1")
        except:
            return workbook.Worksheets(sheet_index)

    def is_row_valid(self, value: Union[int, float]) -> bool:
        """Check if a single value is valid"""
        if not isinstance(value, (int, float)):
            return True # Ignore non-numeric cells (headers, empty)
        return self.lower_bound < value < self.upper_bound

    def find_first_invalid_row_in_range(
        self,
        workbook: object,
        start_row: int,
        end_row: int,
        column: str = "J"
    ) -> Optional[int]:
        """
        [NEW] Check a specific range (e.g., current visible page) for the FIRST invalid row.
        
        Args:
            workbook: Excel object
            start_row: Range start (inclusive)
            end_row: Range end (inclusive)
            column: Column to check (default "J")
            
        Returns:
            Row number of the first invalid value, or None if all are valid.
        """
        if not PYWIN32_AVAILABLE:
            raise RuntimeError("pywin32 is required")

        sheet = self._get_sheet(workbook)
        
        # Read the range in one go for performance (2D tuple)
        # Range string example: "J10:J50"
        range_str = f"{column}{start_row}:{column}{end_row}"
        try:
            values = sheet.Range(range_str).Value
        except Exception as e:
            print(f"Error reading range {range_str}: {e}")
            return None

        # Handle case where range is a single cell
        if not isinstance(values, tuple): 
            values = ((values,),)

        for idx, row_data in enumerate(values):
            current_row = start_row + idx
            
            # Skip header usually (Row 1)
            if current_row == 1:
                continue
                
            val = row_data[0]
            
            # Logic: If it is a number and OUT of bounds
            if val is not None and isinstance(val, (int, float)):
                if val <= self.lower_bound or val >= self.upper_bound:
                    return current_row
                    
        return None

    def read_column_j_values(
        self,
        workbook: object,
        column: str = "J",
        start_row: int = 2,
        sheet_index: int = 1
    ) -> List[Tuple[int, float]]:
        """Read all values from column J (for global convergence check)"""
        if not PYWIN32_AVAILABLE:
            raise RuntimeError("pywin32 is required")

        sheet = self._get_sheet(workbook, sheet_index)

        # Find the last used row in Column C (Distance) to determine data extent
        # We assume data is continuous in C
        try:
            # Method 1: UsedRange (might be inaccurate if formatting exists)
            # last_row = sheet.UsedRange.Rows.Count
            
            # Method 2: End(xlUp) from bottom (more reliable for data)
            # -4162 is the constant for xlUp
            last_row = sheet.Cells(sheet.Rows.Count, "C").End(-4162).Row
        except:
            # Fallback to slower iterative method if above fails
            values = []
            row = start_row
            while True:
                c_val = sheet.Range(f"C{row}").Value
                if c_val is None or c_val == "":
                    break
                j_val = sheet.Range(f"{column}{row}").Value
                if j_val is not None and isinstance(j_val, (int, float)):
                    values.append((row, float(j_val)))
                row += 1
            return values

        # Bulk read for performance
        if last_row < start_row:
            return []
            
        range_str = f"{column}{start_row}:{column}{last_row}"
        raw_values = sheet.Range(range_str).Value
        
        values = []
        # raw_values is a tuple of tuples ((v1,), (v2,), ...)
        if raw_values:
            for i, row_data in enumerate(raw_values):
                val = row_data[0]
                if val is not None and isinstance(val, (int, float)):
                    values.append((start_row + i, float(val)))
                    
        return values

    def validate_values(self, values: List[Tuple[int, float]]) -> dict:
        """Validate list of values against bounds"""
        if not values:
            return {
                "converged": True,
                "total_rows": 0,
                "valid_rows": 0,
                "invalid_rows": 0,
                "out_of_bounds": [],
                "min_value": None,
                "max_value": None
            }

        out_of_bounds = []
        all_values = []

        for row, value in values:
            all_values.append(value)
            if value <= self.lower_bound:
                out_of_bounds.append((row, value, f"J <= {self.lower_bound} (悬空)"))
            elif value >= self.upper_bound:
                out_of_bounds.append((row, value, f"J >= {self.upper_bound} (挖太深)"))

        return {
            "converged": len(out_of_bounds) == 0,
            "total_rows": len(values),
            "valid_rows": len(values) - len(out_of_bounds),
            "invalid_rows": len(out_of_bounds),
            "out_of_bounds": out_of_bounds,
            "min_value": min(all_values) if all_values else None,
            "max_value": max(all_values) if all_values else None
        }

    def check_convergence(
        self,
        workbook: object,
        column: str = "J",
        start_row: int = 2,
        sheet_index: int = 1
    ) -> dict:
        """Full check of the entire file"""
        print(f"\nValidating {column} column data (Full Check)...")

        values = self.read_column_j_values(
            workbook=workbook,
            column=column,
            start_row=start_row,
            sheet_index=sheet_index
        )

        result = self.validate_values(values)

        # Brief Logging
        if result['converged']:
            print("  ✓ CONVERGED: All values within bounds!")
        else:
            print(f"  ✗ NOT CONVERGED: {result['invalid_rows']} rows invalid.")

        return result

    def check_convergence_from_file(self, excel_file_path: str, **kwargs) -> dict:
        """Utility to open file and check"""
        if not PYWIN32_AVAILABLE:
            raise RuntimeError("pywin32 is required")

        pythoncom.CoInitialize()
        abs_path = str(Path(excel_file_path).resolve())
        excel = None
        workbook = None
        attached = False

        try:
            try:
                excel = win32com.client.GetActiveObject("Excel.Application")
                attached = True
            except:
                excel = win32com.client.Dispatch("Excel.Application")
                excel.Visible = True
                attached = False

            # Find or open
            for wb in excel.Workbooks:
                if wb.FullName.lower() == abs_path.lower():
                    workbook = wb
                    break
            
            if not workbook:
                workbook = excel.Workbooks.Open(abs_path)

            result = self.check_convergence(workbook=workbook, **kwargs)
            
            result["excel_app"] = excel
            result["workbook"] = workbook
            
            return result

        except Exception as e:
            if not attached and excel:
                excel.Quit()
            raise e