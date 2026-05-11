#!/usr/bin/env python3
"""
金币系统完整测试套件
运行所有分离的测试模块
"""

import sys
import importlib
import traceback
from typing import List, Tuple


def run_test_module(module_name: str) -> Tuple[bool, str]:
    """
    运行指定的测试模块
    
    Args:
        module_name: 测试模块名（不包含.py）
        
    Returns:
        tuple: (success, error_message)
    """
    try:
        print(f"\n{'='*60}")
        print(f"运行测试模块: {module_name}")
        print(f"{'='*60}")
        
        # 动态导入模块
        module = importlib.import_module(module_name)
        
        # 执行模块的main函数
        if hasattr(module, '__main__') and callable(getattr(module, '__main__')):
            module.__main__()
        else:
            # 如果没有__main__，尝试执行main()函数
            if hasattr(module, 'main'):
                module.main()
            else:
                print(f"⚠️ 模块 {module_name} 没有找到可执行的main函数")
                return False, f"No executable main function in {module_name}"
        
        print(f"✅ 模块 {module_name} 执行完成")
        return True, ""
        
    except ImportError as e:
        error_msg = f"❌ 无法导入模块 {module_name}: {str(e)}"
        print(error_msg)
        return False, error_msg
    except Exception as e:
        error_msg = f"❌ 模块 {module_name} 执行失败: {str(e)}"
        print(error_msg)
        print(f"详细错误:\n{traceback.format_exc()}")
        return False, error_msg


def run_specific_tests(test_modules: List[str]) -> bool:
    """运行指定的测试模块列表"""
    total_tests = len(test_modules)
    passed_tests = 0
    failed_tests = []
    
    print(f"🚀 开始运行 {total_tests} 个测试模块...")
    
    for module_name in test_modules:
        success, error = run_test_module(module_name)
        
        if success:
            passed_tests += 1
        else:
            failed_tests.append((module_name, error))
    
    # 打印总结
    print(f"\n{'='*60}")
    print("测试结果总结")
    print(f"{'='*60}")
    print(f"总测试数: {total_tests}")
    print(f"通过: {passed_tests}")
    print(f"失败: {len(failed_tests)}")
    
    if failed_tests:
        print("\n❌ 失败的测试:")
        for module_name, error in failed_tests:
            print(f"  - {module_name}: {error}")
    
    if passed_tests == total_tests:
        print("\n🎉 所有测试都通过了!")
        return True
    else:
        print(f"\n❌ {len(failed_tests)} 个测试失败")
        return False


def main():
    """主函数"""

    print("🚀 自动从 config.yaml 读取配置，开始运行所有测试...")
    print()
    
    def run_all_tests() -> bool:
        """运行所有测试模块"""
        test_modules = [
            'tests.test_login',
            'tests.test_balance', 
            'tests.test_spend',
            # 'tests.test_reward',
            # 'tests.test_daily_login',
        ]
        
        return run_specific_tests(test_modules)

    success = run_all_tests()
    sys.exit(0 if success else 1)
    

    

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n测试已取消")
        sys.exit(1)
