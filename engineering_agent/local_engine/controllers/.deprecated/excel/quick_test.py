"""
Excel Executor - 快速测试脚本
运行此脚本验证安装和配置是否正确
"""

import sys
from pathlib import Path

# 添加模块路径
sys.path.insert(0, str(Path(__file__).parent))

def quick_test():
    """快速测试"""
    print("\n" + "=" * 80)
    print("Excel Executor - 快速测试")
    print("=" * 80)

    passed_tests = 0
    total_tests = 5

    # 测试1: API密钥加载
    print("\n[1/5] 测试API密钥加载...")
    try:
        from excel_executor.core import load_api_keys
        api_keys = load_api_keys()

        if api_keys.get('OPENAI_API_KEY'):
            print("✓ API密钥加载成功")
            passed_tests += 1
        else:
            print("✗ API密钥未找到")
            print("  请配置 config/api_keys.json 或设置环境变量 OPENAI_API_KEY")
    except Exception as e:
        print(f"✗ API密钥加载失败: {e}")

    # 测试2: 模块导入
    print("\n[2/5] 测试模块导入...")
    try:
        from excel_executor.core import CodeExecutor, ExecutionResult
        from excel_executor.text_based import (
            ExcelTextReader,
            ContextManager,
            InstructionParser,
            COMCodeGenerator,
            SheetProcessor
        )
        print("✓ 所有核心模块导入成功")
        passed_tests += 1
    except Exception as e:
        print(f"✗ 模块导入失败: {e}")
        import traceback
        traceback.print_exc()

    # 测试3: 创建处理器
    print("\n[3/5] 测试SheetProcessor创建...")
    try:
        processor = SheetProcessor(workspace_dir=Path("./test_output"))
        print("✓ SheetProcessor创建成功")
        passed_tests += 1
    except Exception as e:
        print(f"✗ SheetProcessor创建失败: {e}")

    # 测试4: 创建上下文管理器
    print("\n[4/5] 测试ContextManager创建...")
    try:
        from excel_executor.text_based import ContextManager
        manager = ContextManager(max_tokens=1000)
        print("✓ ContextManager创建成功")
        passed_tests += 1
    except Exception as e:
        print(f"✗ ContextManager创建失败: {e}")

    # 测试5: Excel文件读取（如果测试文件存在）
    print("\n[5/5] 测试Excel文件读取...")
    test_file = Path(__file__).parent / "test_space" / "test_data.xlsx"

    if test_file.exists():
        try:
            from excel_executor.text_based import ExcelTextReader
            with ExcelTextReader(test_file) as reader:
                sheets = reader.list_sheets()
                print(f"✓ Excel读取成功")
                print(f"  找到 {len(sheets)} 个Sheet: {sheets}")
                passed_tests += 1
        except Exception as e:
            print(f"✗ Excel读取失败: {e}")
    else:
        print(f"⚠ 测试文件不存在: {test_file}")
        print(f"  跳过Excel读取测试")
        print(f"  提示: 创建测试文件后可获得完整测试")

    # 汇总结果
    print("\n" + "=" * 80)
    print(f"测试结果: {passed_tests}/{total_tests} 通过")

    if passed_tests == total_tests:
        print("✓ 所有测试通过！环境配置正确。")
    elif passed_tests >= 4:
        print("✓ 核心测试通过！建议创建测试Excel文件进行完整测试。")
    else:
        print("✗ 部分测试失败，请检查配置。")

    print("=" * 80)

    # 显示下一步
    if passed_tests >= 4:
        print("\n下一步:")
        print("  1. 创建测试Excel文件 (参考 excel_executor/TESTING.md)")
        print("  2. 运行完整测试: python excel_executor/examples/test_basic.py")
        print("  3. 运行交互式示例: python excel_executor/examples/basic_usage.py")
        print("  4. 查看文档: excel_executor/README.md")

    return passed_tests >= 4


if __name__ == "__main__":
    success = quick_test()
    sys.exit(0 if success else 1)
