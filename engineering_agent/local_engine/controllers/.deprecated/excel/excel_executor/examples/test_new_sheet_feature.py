"""
Test New Sheet Creation Feature
测试新sheet创建功能

验证采样数据到新sheet的功能
"""

import sys
from pathlib import Path

# Add path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys


def test_sampling_to_new_sheet():
    """测试采样数据到新sheet"""
    print("=" * 80)
    print("Test: Sampling Data to New Sheet")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    # Create processor
    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "test_output",
        max_context_tokens=8000
    )

    # Get API keys
    api_keys = load_api_keys()

    # User instruction for sampling
    user_instruction = """
    从当前表每隔5行采样，创建新sheet名为"采样表"。
    采样A、C、E三列数据。
    新表表头：桩号、高程、流量
    """

    # Process with create_new_sheet=True
    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet3",
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,  # Don't execute, just generate code
        table_range="1:50",  # Limit to first 50 rows for testing
        create_new_sheet=True,
        new_sheet_name="采样表"
    )

    if result.success:
        print("\n[OK] Code generation successful")
        print(f"Code file: {result.code_file_path}")

        # Read generated code
        code = Path(result.code_file_path).read_text(encoding='utf-8-sig')

        # Verify code contains new sheet operations
        checks = {
            "Creates new sheet": "$newSheetName" in code or "new sheet" in code.lower(),
            "Writes to new sheet": "$newSheet" in code,
            "Has sampling logic": "sampling" in code.lower() or "interval" in code.lower() or "+=" in code,
            "Uses correct variable": "${" in code,  # Check correct variable syntax
        }

        print("\nCode verification:")
        all_passed = True
        for check_name, passed in checks.items():
            status = "[OK]" if passed else "[FAIL]"
            print(f"  {status} {check_name}")
            if not passed:
                all_passed = False

        if all_passed:
            print("\n[OK] All checks passed - code creates new sheet correctly")
        else:
            print("\n[WARNING] Some checks failed - review generated code")

        # Show code snippet
        print("\n--- Generated Code Snippet (first 100 lines) ---")
        lines = code.splitlines()
        for i, line in enumerate(lines[:100], 1):
            print(f"{i:3d}: {line}")

        return all_passed
    else:
        print(f"\n[FAIL] Code generation failed: {result.error}")
        return False


def test_without_new_sheet():
    """测试不创建新sheet（对照组）"""
    print("\n\n" + "=" * 80)
    print("Test: Without New Sheet (Control)")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "test_output",
        max_context_tokens=8000
    )

    api_keys = load_api_keys()

    user_instruction = "将A列大于100的值标红"

    # Process without create_new_sheet
    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet3",
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,
        table_range="1:20",
        create_new_sheet=False  # Default behavior
    )

    if result.success:
        print("\n[OK] Code generation successful")
        print(f"Code file: {result.code_file_path}")

        code = Path(result.code_file_path).read_text(encoding='utf-8-sig')

        # Verify code does NOT contain new sheet operations
        checks = {
            "No new sheet creation": "$newSheetName" not in code,
            "No new sheet variable": "$newSheet" not in code or code.count("$newSheet") == 0,
            "Modifies source sheet": "$sheet.Cells" in code,
        }

        print("\nCode verification:")
        all_passed = True
        for check_name, passed in checks.items():
            status = "[OK]" if passed else "[FAIL]"
            print(f"  {status} {check_name}")
            if not passed:
                all_passed = False

        if all_passed:
            print("\n[OK] Control test passed - no new sheet operations")
        else:
            print("\n[WARNING] Control test failed")

        return all_passed
    else:
        print(f"\n[FAIL] Code generation failed: {result.error}")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 80)
    print("New Sheet Feature Tests")
    print("=" * 80)

    results = []

    try:
        # Run tests
        results.append(("New Sheet Test", test_sampling_to_new_sheet()))
        results.append(("Control Test", test_without_new_sheet()))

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
            print("[WARNING] Some tests failed")
            print("=" * 80)

    except Exception as e:
        print(f"\n[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
