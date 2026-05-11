"""
Test Final_test.xlsx Sampling Feature
Test the real-world use case from TESTING.md
"""

import sys
from pathlib import Path

# Add path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys


def test_final_test_sampling():
    """Test sampling from Final_test.xlsx Sheet2 to create important data table"""
    print("=" * 80)
    print("Test: Final_test.xlsx Sampling - Create Important Data Table")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "Final_test.xlsx"

    # Create processor
    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "test_output",
        max_context_tokens=8000
    )

    # Get API keys
    api_keys = load_api_keys()

    # User instruction - matching the TESTING.md requirement
    user_instruction = """
    Create a new sheet named "important data table" with the following headers (3 header rows):

    Row 1: Station, Flow (2 cols), Velocity (2 cols), Depth (2 cols), Roughness, Slope, Width, Side Slope
    Row 2: , Q_max, Q_design, V_max, V_design, H_max, H_design, n, i, b, m
    Row 3: m, m3/s, m3/s, m/s, m/s, m, m, , , m,

    Sample data from the source table every 4 rows (rows 1, 5, 9, 13, ...).
    Map the columns appropriately to match the headers.
    """

    # Process with create_new_sheet=True
    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet2",
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,  # Don't execute, just generate code
        table_range="1:235",  # Limit to first 235 rows as specified
        create_new_sheet=True,
        new_sheet_name="important data table"
    )

    if result.success:
        print("\n[OK] Code generation successful")
        print(f"Code file: {result.code_file_path}")

        # Read generated code
        code = Path(result.code_file_path).read_text(encoding='utf-8-sig')

        # Verify code contains expected features
        checks = {
            "Creates new sheet": "$newSheet" in code or "new sheet" in code.lower(),
            "Has sampling interval 4": "4" in code and ("interval" in code.lower() or "+=" in code),
            "Respects table range 235": "235" in code or "$tableEndRow" in code,
            "Writes headers": "Cells.Item(1," in code and "Value2" in code,
        }

        print("\nCode verification:")
        all_passed = True
        for check_name, passed in checks.items():
            status = "[OK]" if passed else "[FAIL]"
            print(f"  {status} {check_name}")
            if not passed:
                all_passed = False

        if all_passed:
            print("\n[OK] All checks passed - ready for Final_test.xlsx sampling")
        else:
            print("\n[WARNING] Some checks failed - review generated code")

        # Show code snippet
        print("\n--- Generated Code Snippet (first 120 lines) ---")
        lines = code.splitlines()
        for i, line in enumerate(lines[:120], 1):
            print(f"{i:3d}: {line}")

        return all_passed
    else:
        print(f"\n[FAIL] Code generation failed: {result.error}")
        return False


def main():
    """Main test function"""
    print("\n" + "=" * 80)
    print("Final_test.xlsx Sampling Test")
    print("=" * 80)

    try:
        success = test_final_test_sampling()

        print("\n" + "=" * 80)
        if success:
            print("[OK] Test completed successfully!")
            print("Next step: Execute the generated PowerShell script to create the table")
        else:
            print("[WARNING] Test completed with warnings")
        print("=" * 80)

    except Exception as e:
        print(f"\n[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
