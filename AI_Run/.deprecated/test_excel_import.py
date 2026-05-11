"""
测试 Excel Handler 导入问题
"""

import sys
import os

# 添加路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 60)
print("测试 1: 检查 request_manager.py 的内容")
print("=" * 60)

try:
    import useit_ai_run.request_manager as rm_module
    print(f"✓ 成功导入 useit_ai_run.request_manager 模块")
    print(f"模块路径: {rm_module.__file__}")
    print(f"\n模块中定义的对象:")
    for name in dir(rm_module):
        if not name.startswith('_'):
            obj = getattr(rm_module, name)
            print(f"  - {name}: {type(obj).__name__}")
except Exception as e:
    print(f"✗ 导入失败: {e}")

print("\n" + "=" * 60)
print("测试 2: 尝试导入 request_manager 实例")
print("=" * 60)

try:
    from useit_ai_run.request_manager import request_manager
    print(f"✓ 成功导入 request_manager 实例: {type(request_manager)}")
except ImportError as e:
    print(f"✗ 导入失败: {e}")
    print("\n建议: request_manager.py 中缺少全局实例，需要添加:")
    print("  # 在文件末尾添加")
    print("  request_manager = RequestManager()")

print("\n" + "=" * 60)
print("测试 3: 尝试手动创建 RequestManager 实例")
print("=" * 60)

try:
    from useit_ai_run.request_manager import RequestManager
    test_instance = RequestManager()
    print(f"✓ 成功创建 RequestManager 实例: {type(test_instance)}")
    print(f"  实例方法: {[m for m in dir(test_instance) if not m.startswith('_')]}")
except Exception as e:
    print(f"✗ 创建失败: {e}")

print("\n" + "=" * 60)
print("测试 4: 尝试导入 Excel handler")
print("=" * 60)

try:
    from useit_ai_run.node_handler.functional_nodes.computer_use.excel.handler import excel_cua_node_inference_streaming
    print(f"✓ 成功导入 Excel CUA handler")
    print(f"  函数: {excel_cua_node_inference_streaming}")
except ImportError as e:
    print(f"✗ 导入失败: {e}")
    print(f"\n错误详情:")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
