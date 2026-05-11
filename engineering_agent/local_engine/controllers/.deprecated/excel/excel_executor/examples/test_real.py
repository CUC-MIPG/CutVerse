"""
Complete Excel Executor Test
Complete test that opens Excel if needed and executes modifications
"""

import sys
import os
import subprocess
from pathlib import Path

# Add path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys


def is_excel_running():
    """Check if Excel is running"""
    try:
        import win32com.client
        try:
            excel = win32com.client.GetActiveObject("Excel.Application")
            return True
        except:
            return False
    except ImportError:
        # Fallback: check process list
        try:
            result = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq EXCEL.EXE"],
                capture_output=True,
                text=True
            )
            return "EXCEL.EXE" in result.stdout
        except:
            return False


def open_excel_file(excel_path):
    """Open Excel file using system default application"""
    print(f"\n{'=' * 80}")
    print("Opening Excel File")
    print(f"{'=' * 80}")

    excel_path = Path(excel_path).resolve()

    if not excel_path.exists():
        print(f"✗ File does not exist: {excel_path}")
        return False

    try:
        # Use os.startfile on Windows to open the file with default application
        print(f"Opening: {excel_path}")
        os.startfile(excel_path)

        # Wait a moment for Excel to start
        import time
        time.sleep(3)

        print(f"✓ Excel file opened")
        print(f"  Please ensure Excel is visible and ready")
        return True

    except Exception as e:
        print(f"✗ Failed to open Excel: {e}")
        return False


def test_complete_flow():
    """Test complete flow: open Excel (if needed) and execute modification"""
    print("\n" + "=" * 80)
    print("Excel Executor - Complete Test with Execution")
    print("=" * 80)

    # Configuration
    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"
    sheet_name = "Sheet3"
    user_instruction = '''干渠 K0+000~K7+300 采用矩形断面，设计流量 3m3/s，加大流量 3.75m3/s.渠底宽 1.7m，渠深 1.6m，全断面采用钢筋混凝土衬砌，衬砌厚度为 15cm，渠顶超高 0.48m，岸顶宽度为 2m。
干渠K7+300~K13+283 段采用梯形断面,设计流量 3m/s,加大流量 3.75m3/s。渠底宽 1m，渠深 1.5m，内外边坡均为 1:1.5，全断面采用混凝土衬砌，衬砌厚度为 15cm，渠顶超高 0.45~0.65m，岸顶宽度为2m。
请根据上面的文本，帮我填写流量Q设, 以及底宽。
    '''

    # 1. Check if test file exists
    print(f"\n[Step 1/5] Checking test file...")
    if not excel_path.exists():
        print(f"✗ Test file does not exist: {excel_path}")
        print(f"  Please create the test file first")
        return False
    print(f"✓ Test file exists: {excel_path}")

    # 2. Check if Excel is running
    print(f"\n[Step 2/5] Checking Excel status...")
    excel_was_running = is_excel_running()

    if excel_was_running:
        print(f"✓ Excel is already running")
    else:
        print(f"⚠ Excel is not running")
        print(f"  Opening Excel file...")
        if not open_excel_file(excel_path):
            return False

    # 3. Check API keys
    print(f"\n[Step 3/5] Loading API keys...")
    try:
        api_keys = load_api_keys()
        if not api_keys.get('OPENAI_API_KEY'):
            print(f"✗ OPENAI_API_KEY not found")
            return False
        print(f"✓ API keys loaded successfully")
    except Exception as e:
        print(f"✗ Failed to load API keys: {e}")
        return False

    # 4. Process sheet with execution
    print(f"\n[Step 4/5] Processing Excel sheet...")
    print(f"  Excel path: {excel_path}")
    print(f"  Sheet name: {sheet_name}")
    print(f"  Instruction: {user_instruction}")
    print(f"  Model: gpt-5.1")
    print(f"  Execute immediately: YES")
    print()

    try:
        processor = SheetProcessor(
            workspace_dir=Path(__file__).parent / "test_output"
        )

        result = processor.process_sheet(
            excel_path=str(excel_path),
            sheet_name=sheet_name,
            user_instruction=user_instruction,
            language="PowerShell",
            llm_model="gpt-5.1",
            api_keys=api_keys,
            execute_immediately=True,  # ← EXECUTE THE CODE
            max_rows=1000
        )

        # 5. Check results
        print(f"\n[Step 5/5] Checking execution results...")
        print(f"{'=' * 80}")

        if result.success:
            print(f"✓ PROCESSING SUCCESSFUL")
            print(f"\nGenerated Code:")
            print(f"  File: {result.code_file_path}")
            print(f"  Processing time: {result.processing_time:.2f}s")

            if result.execution_result:
                print(f"\nExecution Results:")
                if result.execution_result.get('success'):
                    print(f"  ✓ CODE EXECUTED SUCCESSFULLY")
                    print(f"  Execution time: {result.execution_result.get('execution_time', 0):.2f}s")

                    output = result.execution_result.get('output', '')
                    if output:
                        print(f"\nExecution Output:")
                        print(f"  {output}")

                    print(f"\n{'=' * 80}")
                    print(f"✓ TEST PASSED - Excel has been modified!")
                    print(f"  Please check your Excel file: {excel_path}")
                    print(f"  Expected: Column B cells > 100 should have RED font color")
                    print(f"{'=' * 80}")
                    return True
                else:
                    print(f"  ✗ CODE EXECUTION FAILED")
                    error = result.execution_result.get('error', 'Unknown error')
                    print(f"  Error: {error}")
                    return False
            else:
                print(f"  ⚠ No execution result (this should not happen)")
                return False
        else:
            print(f"✗ PROCESSING FAILED")
            print(f"  Error: {result.error}")
            return False

    except Exception as e:
        print(f"✗ Exception occurred: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main test function"""
    print("\n" + "=" * 80)
    print("EXCEL EXECUTOR - COMPLETE TEST SUITE")
    print("=" * 80)
    print("\nThis test will:")
    print("  1. Check if Excel is running (open it if not)")
    print("  2. Generate PowerShell code from natural language instruction")
    print("  3. Execute the code to modify Excel")
    print("  4. Verify the modification was successful")
    print("\n⚠ WARNING: This will actually modify the Excel file!")
    print("  Make sure you have a backup if needed.")
    print("=" * 80)

    # Ask for confirmation
    try:
        confirm = input("\nDo you want to continue? (yes/no): ").strip().lower()
        if confirm != "yes":
            print("\nTest cancelled by user.")
            return
    except (EOFError, KeyboardInterrupt):
        print("\nTest cancelled.")
        return

    # Run test
    success = test_complete_flow()

    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    if success:
        print("✓ All tests PASSED")
        print("\nNext steps:")
        print("  1. Check your Excel file to verify the changes")
        print("  2. Review the generated code in test_output/")
    else:
        print("✗ Test FAILED")
        print("\nTroubleshooting:")
        print("  1. Check API key configuration")
        print("  2. Ensure Excel file exists and is accessible")
        print("  3. Review error messages above")
    print("=" * 80)


if __name__ == "__main__":
    main()
