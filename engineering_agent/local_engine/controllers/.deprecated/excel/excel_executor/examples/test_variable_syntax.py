"""
Test Variable Syntax Fix
测试变量语法修复

验证生成的代码使用正确的 ${var} 语法而不是错误的 $var: 语法
"""

import sys
from pathlib import Path

# Add path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys


def test_variable_syntax():
    """测试生成的代码使用正确的变量语法"""
    print("=" * 80)
    print("Test: Variable Syntax in Generated Code")
    print("=" * 80)

    excel_path = Path(__file__).parent.parent.parent / "test_space" / "test_real.xlsx"

    # Create processor
    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "test_output",
        max_context_tokens=8000
    )

    # Get API keys
    api_keys = load_api_keys()

    # User instruction that might trigger error messages
    user_instruction = "处理所有数据，如果遇到错误要记录详细的错误信息"

    # Process
    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet3",
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,  # Don't execute, just generate
        table_range="1:20"
    )

    if result.success:
        print("\n[OK] Code generation successful")
        print(f"Code file: {result.code_file_path}")

        # Read generated code
        code = Path(result.code_file_path).read_text(encoding='utf-8-sig')

        # Check for incorrect syntax patterns
        checks = {
            "No '$r:' pattern": "$r:" not in code,
            "No '$c:' pattern": "$c:" not in code,
            "No '$i:' pattern": "$i:" not in code,
            "Uses '${r}:' if needed": "${r}:" in code or "$r:" not in code,
            "Uses '${c}:' if needed": "${c}:" in code or "$c:" not in code,
        }

        print("\nSyntax verification:")
        all_passed = True
        for check_name, passed in checks.items():
            status = "[OK]" if passed else "[FAIL]"
            print(f"  {status} {check_name}")
            if not passed:
                all_passed = False

        # Additional check: look for any Write-Error or Write-Warning with variables
        import re
        error_patterns = re.findall(r'Write-(Error|Warning)\s+"[^"]*\$\w+:', code)
        if error_patterns:
            print(f"\n[WARNING] Found {len(error_patterns)} potential syntax issues:")
            for i, pattern in enumerate(error_patterns[:3], 1):
                print(f"  {i}. {pattern}")
            all_passed = False

        if all_passed:
            print("\n[OK] All syntax checks passed!")
        else:
            print("\n[FAIL] Some syntax issues detected")
            print("\nGenerated code preview (first 2000 chars):")
            print(code[:2000])

        return all_passed
    else:
        print(f"\n[FAIL] Code generation failed: {result.error}")
        return False


def main():
    """主测试函数"""
    print("\n" + "=" * 80)
    print("Variable Syntax Test")
    print("=" * 80)

    try:
        passed = test_variable_syntax()

        print("\n" + "=" * 80)
        if passed:
            print("[OK] Test passed!")
        else:
            print("[FAIL] Test failed - check output above")
        print("=" * 80)

    except Exception as e:
        print(f"\n[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
