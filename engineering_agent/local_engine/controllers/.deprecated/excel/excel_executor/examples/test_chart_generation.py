"""
Chart Generation Test
Test the chart generation functionality of Excel Executor
"""

import sys
import os
from pathlib import Path

# Add path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys


def test_chart_generation():
    """Test chart generation from sheet data"""
    print("\n" + "=" * 80)
    print("Excel Executor - Chart Generation Test")
    print("=" * 80)

    # Configuration
    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"
    sheet_name = "Sheet3"

    # Test different chart generation scenarios
    test_scenarios = [
        {
            "name": "Simple Column Chart",
            "instruction": """
            Create a column chart using data from columns A and B (rows 2-10).
            - Chart title: "Sales by Region"
            - X-axis: Region names from column A
            - Y-axis: Sales values from column B
            - Position the chart starting at cell E2
            - Chart size: 500x300 pixels
            """,
        },
        {
            "name": "Line Chart with Multiple Series",
            "instruction": """
            Create a line chart with markers using data from range A1:D10.
            - Chart title: "Monthly Trend Analysis"
            - X-axis title: "Month"
            - Y-axis title: "Value"
            - Include legend at the bottom
            - Position the chart at cell F15
            - Chart size: 600x400 pixels
            """,
        },
        {
            "name": "Pie Chart",
            "instruction": """
            Create a pie chart using data from columns D and E (rows 2-6).
            - Chart title: "Market Share Distribution"
            - Show data labels with percentages
            - Position the chart at cell J2
            - Chart size: 400x400 pixels
            """,
        },
    ]

    # Select which test to run
    print("\nAvailable test scenarios:")
    for i, scenario in enumerate(test_scenarios, 1):
        print(f"  {i}. {scenario['name']}")

    try:
        choice = input("\nSelect a test scenario (1-3) or 'all': ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nTest cancelled.")
        return

    if choice.lower() == 'all':
        scenarios_to_run = test_scenarios
    else:
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(test_scenarios):
                scenarios_to_run = [test_scenarios[idx]]
            else:
                print("Invalid choice.")
                return
        except ValueError:
            print("Invalid choice.")
            return

    # Check if test file exists
    print(f"\n[Step 1/3] Checking test file...")
    if not excel_path.exists():
        print(f"✗ Test file does not exist: {excel_path}")
        print(f"  Please create the test file first")
        return False
    print(f"✓ Test file exists: {excel_path}")

    # Load API keys
    print(f"\n[Step 2/3] Loading API keys...")
    try:
        api_keys = load_api_keys()
        if not api_keys.get('OPENAI_API_KEY'):
            print(f"✗ OPENAI_API_KEY not found")
            return False
        print(f"✓ API keys loaded successfully")
    except Exception as e:
        print(f"✗ Failed to load API keys: {e}")
        return False

    # Process each scenario
    print(f"\n[Step 3/3] Processing scenarios...")

    for i, scenario in enumerate(scenarios_to_run, 1):
        print(f"\n{'=' * 80}")
        print(f"Scenario {i}/{len(scenarios_to_run)}: {scenario['name']}")
        print(f"{'=' * 80}")
        print(f"Instruction: {scenario['instruction'].strip()}")
        print()

        try:
            processor = SheetProcessor(
                workspace_dir=Path(__file__).parent / "test_output"
            )

            result = processor.process_sheet(
                excel_path=str(excel_path),
                sheet_name=sheet_name,
                user_instruction=scenario['instruction'],
                language="PowerShell",
                llm_model="gpt-5.1",
                api_keys=api_keys,
                execute_immediately=True,
                max_rows=None  # Process all rows for chart generation
            )

            # Check results
            if result.success:
                print(f"✓ Code generation successful")
                print(f"  File: {result.code_file_path}")

                if result.execution_result and result.execution_result.get('success'):
                    print(f"✓ Chart creation successful!")
                    print(f"  Please check your Excel file to see the chart")
                else:
                    print(f"✗ Chart creation failed")
                    if result.execution_result:
                        print(f"  Error: {result.execution_result.get('error', 'Unknown error')}")
            else:
                print(f"✗ Code generation failed")
                print(f"  Error: {result.error}")

        except Exception as e:
            print(f"✗ Exception occurred: {e}")
            import traceback
            traceback.print_exc()

        # Pause between scenarios
        if i < len(scenarios_to_run):
            try:
                input("\nPress Enter to continue to next scenario...")
            except (EOFError, KeyboardInterrupt):
                print("\nTest cancelled.")
                break

    print(f"\n{'=' * 80}")
    print("Chart Generation Test Complete")
    print(f"{'=' * 80}")
    print(f"\nPlease check your Excel file: {excel_path}")
    print(f"You should see the generated chart(s) in the worksheet.")


def main():
    """Main test function"""
    print("\n" + "=" * 80)
    print("EXCEL CHART GENERATION TEST")
    print("=" * 80)
    print("\nThis test demonstrates the chart generation capabilities:")
    print("  • Column charts for categorical data")
    print("  • Line charts for trend analysis")
    print("  • Pie charts for distribution visualization")
    print("  • Advanced chart customization (titles, legends, labels)")
    print("\n⚠ This will create charts in your Excel file!")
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
    test_chart_generation()


if __name__ == "__main__":
    main()
