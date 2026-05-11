"""
测试新的 Handler 架构

验证以下内容：
1. 所有节点类型常量可以正确导入
2. 所有 handler 可以正确导入
3. Handler 接口符合规范
"""

import sys
import os
from typing import AsyncGenerator

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def test_import_node_type_constants():
    """测试节点类型常量导入"""
    from useit_ai_run.workflow_management import (
        # 新的 Computer Use 节点类型
        COMPUTER_USE_GUI_NODE_TYPE,
        COMPUTER_USE_EXCEL_NODE_TYPE,
        COMPUTER_USE_AUTOCAD_NODE_TYPE,
        COMPUTER_USE_WORD_NODE_TYPE,
        COMPUTER_USE_NODE_TYPES,

        # 工具函数
        is_computer_use_node,
        get_node_category,
        get_node_subcategory,
    )

    # 验证节点类型值
    assert COMPUTER_USE_GUI_NODE_TYPE == "computer-use-gui"
    assert COMPUTER_USE_EXCEL_NODE_TYPE == "computer-use-excel"
    assert COMPUTER_USE_AUTOCAD_NODE_TYPE == "computer-use-autocad"
    assert COMPUTER_USE_WORD_NODE_TYPE == "computer-use-word"

    # 验证集合包含所有类型
    assert COMPUTER_USE_GUI_NODE_TYPE in COMPUTER_USE_NODE_TYPES
    assert COMPUTER_USE_EXCEL_NODE_TYPE in COMPUTER_USE_NODE_TYPES
    assert COMPUTER_USE_AUTOCAD_NODE_TYPE in COMPUTER_USE_NODE_TYPES
    assert COMPUTER_USE_WORD_NODE_TYPE in COMPUTER_USE_NODE_TYPES

    # 验证工具函数
    assert is_computer_use_node("computer-use-gui") == True
    assert is_computer_use_node("computer-use-excel") == True
    assert is_computer_use_node("flow-control-loop") == False

    assert get_node_category("computer-use-gui") == "computer-use"
    assert get_node_category("computer-use-excel") == "computer-use"
    assert get_node_subcategory("computer-use-gui") == "gui"
    assert get_node_subcategory("computer-use-excel") == "excel"

    print("[OK] Node type constants import test passed")


def test_import_base_handler():
    """测试基类导入"""
    from useit_ai_run.node_handler.functional_nodes.computer_use.base_handler import BaseComputerUseHandler

    # 验证基类存在
    assert BaseComputerUseHandler is not None

    # 验证基类有正确的方法
    assert hasattr(BaseComputerUseHandler, 'handle_node_streaming')
    assert hasattr(BaseComputerUseHandler, '_get_node_title')
    assert hasattr(BaseComputerUseHandler, '_get_node_instruction')
    assert hasattr(BaseComputerUseHandler, '_is_first_call')
    assert hasattr(BaseComputerUseHandler, '_increment_step_count')

    print("[OK] Base handler import test passed")


def test_import_gui_handler():
    """测试 GUI handler 导入"""
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui.handler import (
        GUIHandler,
        handle_node_streaming
    )

    # 验证类和函数存在
    assert GUIHandler is not None
    assert handle_node_streaming is not None

    # 验证 GUIHandler 继承自基类
    from useit_ai_run.node_handler.functional_nodes.computer_use.base_handler import BaseComputerUseHandler
    assert issubclass(GUIHandler, BaseComputerUseHandler)

    print("[OK] GUI handler import test passed")


def test_import_excel_handler():
    """测试 Excel handler 导入"""
    from useit_ai_run.node_handler.functional_nodes.computer_use.excel.handler import handle_node_streaming

    # 验证函数存在
    assert handle_node_streaming is not None

    # 验证是异步生成器函数
    import inspect
    assert inspect.isasyncgenfunction(handle_node_streaming)

    print("[OK] Excel handler import test passed")


def test_import_autocad_handler():
    """测试 AutoCAD handler 导入"""
    from useit_ai_run.node_handler.functional_nodes.computer_use.autocad.handler import handle_node_streaming

    # 验证函数存在
    assert handle_node_streaming is not None

    # 验证是异步生成器函数
    import inspect
    assert inspect.isasyncgenfunction(handle_node_streaming)

    print("[OK] AutoCAD handler import test passed")


def test_import_word_handler():
    """测试 Word handler 导入"""
    from useit_ai_run.node_handler.functional_nodes.computer_use.word.handler import handle_node_streaming

    # 验证函数存在
    assert handle_node_streaming is not None

    # 验证是异步生成器函数
    import inspect
    assert inspect.isasyncgenfunction(handle_node_streaming)

    print("[OK] Word handler import test passed")


def test_handler_function_signature():
    """测试 handler 函数签名一致性"""
    import inspect
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui.handler import handle_node_streaming as gui_handle
    from useit_ai_run.node_handler.functional_nodes.computer_use.excel.handler import handle_node_streaming as excel_handle
    from useit_ai_run.node_handler.functional_nodes.computer_use.autocad.handler import handle_node_streaming as autocad_handle
    from useit_ai_run.node_handler.functional_nodes.computer_use.word.handler import handle_node_streaming as word_handle

    # 所有 handle_node_streaming 函数都应该接受 **kwargs
    handlers = [gui_handle, excel_handle, autocad_handle, word_handle]

    for handler in handlers:
        sig = inspect.signature(handler)
        # 验证有 **kwargs 参数
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
        assert has_varkw, f"{handler.__name__} should accept **kwargs"

    print("[OK] Handler function signature test passed")


def test_backward_compatibility():
    """测试向后兼容性"""
    from useit_ai_run.workflow_management import COMPUTER_USE_NODE_TYPE

    # 验证旧的常量仍然可用（集合形式）
    assert isinstance(COMPUTER_USE_NODE_TYPE, set)

    # 验证旧的 "computer-use" 仍在集合中
    assert "computer-use" in COMPUTER_USE_NODE_TYPE

    # 验证新的类型也在集合中
    assert "computer-use-gui" in COMPUTER_USE_NODE_TYPE
    assert "computer-use-excel" in COMPUTER_USE_NODE_TYPE

    print("[OK] Backward compatibility test passed")


if __name__ == "__main__":
    """运行所有测试"""
    print("\n" + "="*60)
    print("Testing New Handler Architecture")
    print("="*60 + "\n")

    try:
        test_import_node_type_constants()
        test_import_base_handler()
        test_import_gui_handler()
        test_import_excel_handler()
        test_import_autocad_handler()
        test_import_word_handler()
        test_handler_function_signature()
        test_backward_compatibility()

        print("\n" + "="*60)
        print("[SUCCESS] All tests passed!")
        print("="*60 + "\n")

    except Exception as e:
        print(f"\n[FAILED] Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        exit(1)
