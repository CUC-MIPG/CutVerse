"""
Test Code Generation with Table Range
测试带范围限制的代码生成功能

Verifies that generated code respects table_range constraints
"""

import sys
from pathlib import Path

# Add path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys


def test_code_generation_with_row_range():
    """测试行范围的代码生成"""
    print("=" * 80)
    print("Test 1: Code Generation with Row Range (1:10)")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    # Create processor
    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "test_output",
        max_context_tokens=8000
    )

    # Get API keys
    api_keys = load_api_keys()

    # User instruction
    user_instruction = "将B列所有大于100的值标红"

    # Process with row range
    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet3",
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,  # Don't execute, just generate
        table_range="1:10"  # Only process rows 1-10
    )

    if result.success:
        print("\n[OK] Code generation successful")
        print(f"Code file: {result.code_file_path}")

        # Read generated code
        code = Path(result.code_file_path).read_text(encoding='utf-8-sig')

        # Verify code contains range constraints
        checks = {
            "startRow = 1": "$startRow = 1" in code or "startRow=1" in code,
            "endRow = 10": "$endRow = 10" in code or "endRow=10" in code,
            "loop constrained": "for" in code and "startRow" in code and "endRow" in code,
        }

        print("\nCode verification:")
        all_passed = True
        for check_name, passed in checks.items():
            status = "[OK]" if passed else "[FAIL]"
            print(f"  {status} {check_name}")
            if not passed:
                all_passed = False

        if all_passed:
            print("\n[OK] All checks passed - code respects row range")
        else:
            print("\n[WARNING] Some checks failed - review generated code")
            print("\nGenerated code preview:")
            print(code[:1000])

        return result.success and all_passed
    else:
        print(f"\n[FAIL] Code generation failed: {result.error}")
        return False


def test_code_generation_with_column_range():
    """测试列范围的代码生成"""
    print("\n\n" + "=" * 80)
    print("Test 2: Code Generation with Column Range (A:E)")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "test_output",
        max_context_tokens=8000
    )

    api_keys = load_api_keys()

    user_instruction = "将所有空单元格填充为0"

    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet3",
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,
        table_range="A:E"  # Only process columns A-E
    )

    if result.success:
        print("\n[OK] Code generation successful")
        print(f"Code file: {result.code_file_path}")

        code = Path(result.code_file_path).read_text(encoding='utf-8-sig')

        # Verify code contains column constraints
        checks = {
            "startCol = 1": "$startCol = 1" in code or "startCol=1" in code,
            "endCol = 5": "$endCol = 5" in code or "endCol=5" in code,
            "column loop": ("startCol" in code and "endCol" in code) or 'Range("A:E")' in code,
        }

        print("\nCode verification:")
        all_passed = True
        for check_name, passed in checks.items():
            status = "[OK]" if passed else "[FAIL]"
            print(f"  {status} {check_name}")
            if not passed:
                all_passed = False

        if all_passed:
            print("\n[OK] All checks passed - code respects column range")
        else:
            print("\n[WARNING] Some checks failed - review generated code")

        return result.success and all_passed
    else:
        print(f"\n[FAIL] Code generation failed: {result.error}")
        return False


def test_code_generation_with_cell_range():
    """测试单元格范围的代码生成"""
    print("\n\n" + "=" * 80)
    print("Test 3: Code Generation with Cell Range (A1:E10)")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "test_output",
        max_context_tokens=8000
    )

    api_keys = load_api_keys()

    user_instruction = "将所有数值单元格的背景色设置为黄色"

    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet3",
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,
        table_range="A1:E10"  # Only process A1:E10
    )

    if result.success:
        print("\n[OK] Code generation successful")
        print(f"Code file: {result.code_file_path}")

        code = Path(result.code_file_path).read_text(encoding='utf-8-sig')

        # Verify code contains both row and column constraints
        checks = {
            "row constraint": ("startRow" in code and "endRow" in code) or 'Range("A1:E10")' in code,
            "column constraint": ("startCol" in code and "endCol" in code) or 'Range("A1:E10")' in code,
            "bounded operation": 'Range("A1:E10")' in code or ("startRow" in code and "startCol" in code),
        }

        print("\nCode verification:")
        all_passed = True
        for check_name, passed in checks.items():
            status = "[OK]" if passed else "[FAIL]"
            print(f"  {status} {check_name}")
            if not passed:
                all_passed = False

        if all_passed:
            print("\n[OK] All checks passed - code respects cell range")
        else:
            print("\n[WARNING] Some checks failed - review generated code")

        return result.success and all_passed
    else:
        print(f"\n[FAIL] Code generation failed: {result.error}")
        return False


def test_code_generation_without_range():
    """测试不指定范围的代码生成（对照组）"""
    print("\n\n" + "=" * 80)
    print("Test 4: Code Generation without Range (Control)")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "test_output",
        max_context_tokens=8000
    )

    api_keys = load_api_keys()

    user_instruction = "统计所有非空单元格数量"

    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet3",
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,
        table_range=None  # No range constraint
    )

    if result.success:
        print("\n[OK] Code generation successful")
        print(f"Code file: {result.code_file_path}")
        print("\n[OK] Control test passed - code generated without range constraints")
        return True
    else:
        print(f"\n[FAIL] Code generation failed: {result.error}")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 80)
    print("Table Range Code Generation Tests")
    print("=" * 80)

    results = []

    try:
        # Run all tests
        results.append(("Row Range", test_code_generation_with_row_range()))
        results.append(("Column Range", test_code_generation_with_column_range()))
        results.append(("Cell Range", test_code_generation_with_cell_range()))
        results.append(("No Range", test_code_generation_without_range()))

        # Summary
        print("\n\n" + "=" * 80)
        print("Test Summary")
        print("=" * 80)

        for test_name, passed in results:
            status = "[OK]" if passed else "[FAIL]"
            print(f"{status} {test_name}")

        all_passed = all(r[1] for r in results)

        if all_passed:
            print("\n" + "=" * 80)
            print("[OK] All tests passed!")
            print("=" * 80)
        else:
            print("\n" + "=" * 80)
            print("[WARNING] Some tests failed - review results above")
            print("=" * 80)

    except Exception as e:
        print(f"\n[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
