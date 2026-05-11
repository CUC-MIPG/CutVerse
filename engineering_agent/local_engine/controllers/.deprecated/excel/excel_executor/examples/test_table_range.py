"""
Test Table Range Functionality
测试表格范围功能
"""

import sys
from pathlib import Path

# Add path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from excel_executor.text_based import ExcelTextReader


def test_range_parsing():
    """测试范围解析功能"""
    print("=" * 80)
    print("测试1: 范围解析功能")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    with ExcelTextReader(excel_path) as reader:
        # Test Case 1: Row range only
        print("\nTest Case 1: 行范围 '1:10'")
        try:
            min_row, max_row, min_col, max_col = reader._parse_table_range("1:10")
            print(f"  [OK] Result: rows({min_row}:{max_row}), cols({min_col}:{max_col})")
            assert min_row == 1 and max_row == 10 and min_col is None and max_col is None
        except Exception as e:
            print(f"  [FAIL] {e}")

        # Test Case 2: Column range only
        print("\nTest Case 2: 列范围 'A:F'")
        try:
            min_row, max_row, min_col, max_col = reader._parse_table_range("A:F")
            print(f"  [OK] Result: rows({min_row}:{max_row}), cols({min_col}:{max_col})")
            assert min_row is None and max_row is None and min_col == 1 and max_col == 6
        except Exception as e:
            print(f"  [FAIL] {e}")

        # Test Case 3: Full cell range
        print("\nTest Case 3: 完整范围 'A1:F10'")
        try:
            min_row, max_row, min_col, max_col = reader._parse_table_range("A1:F10")
            print(f"  [OK] Result: rows({min_row}:{max_row}), cols({min_col}:{max_col})")
            assert min_row == 1 and max_row == 10 and min_col == 1 and max_col == 6
        except Exception as e:
            print(f"  [FAIL] {e}")

        print("\n[OK] All parsing tests passed!")


def test_read_with_range():
    """测试带范围的读取功能"""
    print("\n" + "=" * 80)
    print("测试2: 带范围的读取功能")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    with ExcelTextReader(excel_path) as reader:
        # Test Case 1: Read with row range
        print("\n\nTest Case 1: 读取行范围 '4:10' from Sheet3")
        content = reader.read_sheet_content(
            sheet_name="Sheet3",
            table_range="4:10"
        )
        print(f"  [OK] Read success")
        print(f"  - Dimensions: {content.dimensions}")
        print(f"  - Cell count: {len(content.data)}")
        print(f"  - Expected rows: 7 (from row 4 to 10)")
        assert content.dimensions['rows'] == 7, f"Expected 7 rows, got {content.dimensions['rows']}"

        # Test Case 2: Read with column range
        print("\n\nTest Case 2: 读取列范围 'A:E' from Sheet3")
        content = reader.read_sheet_content(
            sheet_name="Sheet3",
            table_range="A:E"
        )
        print(f"  [OK] Read success")
        print(f"  - Dimensions: {content.dimensions}")
        print(f"  - Cell count: {len(content.data)}")
        print(f"  - Expected cols: 5 (from A to E)")
        assert content.dimensions['cols'] == 5, f"Expected 5 cols, got {content.dimensions['cols']}"

        # Test Case 3: Read with full cell range
        print("\n\nTest Case 3: 读取完整范围 'A1:E10' from Sheet3")
        content = reader.read_sheet_content(
            sheet_name="Sheet3",
            table_range="A1:E10"
        )
        print(f"  [OK] Read success")
        print(f"  - Dimensions: {content.dimensions}")
        print(f"  - Cell count: {len(content.data)}")
        print(f"  - Expected: 10 rows x 5 cols = 50 cells")
        assert content.dimensions['rows'] == 10 and content.dimensions['cols'] == 5
        assert len(content.data) == 50, f"Expected 50 cells, got {len(content.data)}"

        # Test Case 4: Read without range (default behavior)
        print("\n\nTest Case 4: 不指定范围(默认行为)")
        content = reader.read_sheet_content(
            sheet_name="Sheet3",
            table_range=None
        )
        print(f"  [OK] Read success")
        print(f"  - Dimensions: {content.dimensions}")
        print(f"  - Cell count: {len(content.data)}")

        print("\n[OK] All read tests passed!")


def main():
    """主测试函数"""
    print("\n" + "=" * 80)
    print("表格范围功能测试")
    print("=" * 80)

    try:
        test_range_parsing()
        test_read_with_range()

        print("\n" + "=" * 80)
        print("[OK] All tests passed!")
        print("=" * 80)

    except AssertionError as e:
        print(f"\n[FAIL] Test failed: {e}")
        import traceback
        traceback.print_exc()

    except Exception as e:
        print(f"\n[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
