"""
测试 V2 Handler 架构

验证以下内容：
1. 所有 V2 组件可以正确导入
2. NodeHandlerRegistry 正确注册所有 handlers
3. BaseNodeHandlerV2 接口符合规范
4. NodeContext 数据结构正确
5. 事件类型定义正确
"""

import sys
import os
import asyncio
import inspect
from typing import AsyncGenerator, Dict, Any

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def test_import_base_v2():
    """测试 BaseNodeHandlerV2 和 NodeContext 导入"""
    print("\n[TEST] Importing BaseNodeHandlerV2 and NodeContext...")
    
    from useit_ai_run.node_handler.base_v2 import (
        BaseNodeHandlerV2,
        NodeContext,
        NodeEvent,
        NodeStartEvent,
        NodeCompleteEvent,
        WorkflowProgressEvent,
        ErrorEvent,
        StreamingEvent,
    )
    
    # 验证 BaseNodeHandlerV2 是抽象类
    from abc import ABC
    assert issubclass(BaseNodeHandlerV2, ABC), "BaseNodeHandlerV2 should be an ABC"
    
    # 验证 BaseNodeHandlerV2 有必要的方法
    assert hasattr(BaseNodeHandlerV2, 'supported_types'), "Missing supported_types method"
    assert hasattr(BaseNodeHandlerV2, 'execute'), "Missing execute method"
    
    # 验证 NodeContext 是 dataclass
    from dataclasses import is_dataclass
    assert is_dataclass(NodeContext), "NodeContext should be a dataclass"
    
    # 验证 NodeContext 有必要的字段（dataclass 字段需要通过 __dataclass_fields__ 检查）
    fields = NodeContext.__dataclass_fields__
    assert 'node_id' in fields, "NodeContext missing node_id"
    assert 'node_type' in fields, "NodeContext missing node_type"
    assert 'node_dict' in fields, "NodeContext missing node_dict"
    assert 'screenshot_path' in fields, "NodeContext missing screenshot_path"
    
    print("[OK] BaseNodeHandlerV2 and NodeContext import test passed")


def test_import_registry():
    """测试 NodeHandlerRegistry 导入（不触发默认注册）"""
    print("\n[TEST] Importing NodeHandlerRegistry...")
    
    from useit_ai_run.node_handler.registry import NodeHandlerRegistry
    
    # 重置单例以避免之前测试的影响
    NodeHandlerRegistry.reset()
    
    # 直接创建实例，不调用 get_instance()（会触发默认注册）
    registry = NodeHandlerRegistry()
    
    # 验证有必要的方法
    assert hasattr(registry, 'register'), "Missing register method"
    assert hasattr(registry, 'get_handler'), "Missing get_handler method"
    assert hasattr(registry, 'get_supported_types'), "Missing get_supported_types method"
    
    print("[OK] NodeHandlerRegistry import test passed")


def test_logic_node_adapters():
    """测试逻辑节点适配器"""
    print("\n[TEST] Testing logic node adapters...")
    
    from useit_ai_run.node_handler.logic_nodes.adapters import (
        StartNodeAdapter,
        EndNodeAdapter,
        IfElseNodeAdapter,
        LoopNodeAdapter,
        LoopStartNodeAdapter,
        LoopEndNodeAdapter,
    )
    from useit_ai_run.node_handler.base_v2 import BaseNodeHandlerV2
    
    adapters = [
        StartNodeAdapter,
        EndNodeAdapter,
        IfElseNodeAdapter,
        LoopNodeAdapter,
        LoopStartNodeAdapter,
        LoopEndNodeAdapter,
    ]
    
    for adapter_cls in adapters:
        # 验证继承自 BaseNodeHandlerV2
        assert issubclass(adapter_cls, BaseNodeHandlerV2), \
            f"{adapter_cls.__name__} should inherit from BaseNodeHandlerV2"
        
        # 验证有 supported_types 方法
        instance = adapter_cls()
        types = instance.supported_types()
        assert isinstance(types, list), f"{adapter_cls.__name__}.supported_types() should return a list"
        assert len(types) > 0, f"{adapter_cls.__name__}.supported_types() should not be empty"
        
        # 验证 execute 是异步生成器
        assert inspect.isasyncgenfunction(instance.execute), \
            f"{adapter_cls.__name__}.execute should be an async generator"
        
        print(f"  [OK] {adapter_cls.__name__} supports: {types}")
    
    print("[OK] Logic node adapters test passed")


def test_gui_handler_v2():
    """测试 GUI Handler V2"""
    print("\n[TEST] Testing GUINodeHandlerV2...")
    
    try:
        # 直接导入 handler_v2
        from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v2.handler_v2 import GUINodeHandlerV2
        from useit_ai_run.node_handler.base_v2 import BaseNodeHandlerV2
        
        # 验证继承
        assert issubclass(GUINodeHandlerV2, BaseNodeHandlerV2), \
            "GUINodeHandlerV2 should inherit from BaseNodeHandlerV2"
        
        # 验证实例
        handler = GUINodeHandlerV2()
        
        # 验证 supported_types
        types = handler.supported_types()
        assert 'computer-use-gui' in types, "GUINodeHandlerV2 should support 'computer-use-gui'"
        
        # 验证 execute 是异步生成器
        assert inspect.isasyncgenfunction(handler.execute), \
            "GUINodeHandlerV2.execute should be an async generator"
        
        print(f"  [OK] GUINodeHandlerV2 supports: {types}")
        print("[OK] GUINodeHandlerV2 test passed")
        
    except ImportError as e:
        # 如果有依赖问题，跳过测试
        print(f"  [SKIP] Cannot import GUINodeHandlerV2 due to missing dependency: {e}")
        print("[SKIP] GUINodeHandlerV2 test skipped (missing dependencies)")


def test_node_context_creation():
    """测试 NodeContext 创建"""
    print("\n[TEST] Testing NodeContext creation...")
    
    from useit_ai_run.node_handler.base_v2 import NodeContext
    
    # 创建一个最小的 NodeContext
    ctx = NodeContext(
        flow_processor=None,  # 测试时可以为 None
        node_id="test_node_1",
        node_dict={"id": "test_node_1", "type": "computer-use-gui"},
        node_state={},
        node_type="computer-use-gui",
        screenshot_path="/tmp/test.png",
        query="Test query",
        task_id="test_task_1",
        log_folder="/tmp/logs",
    )
    
    assert ctx.node_id == "test_node_1"
    assert ctx.node_type == "computer-use-gui"
    assert ctx.query == "Test query"
    
    # 测试辅助方法
    assert ctx.get_node_title() == "test_node_1"  # 没有 title，返回 node_id
    
    print(f"  Created NodeContext: node_id={ctx.node_id}, node_type={ctx.node_type}")
    print("[OK] NodeContext creation test passed")


def test_event_classes():
    """测试事件类"""
    print("\n[TEST] Testing event classes...")
    
    from useit_ai_run.node_handler.base_v2 import (
        NodeEvent,
        NodeStartEvent,
        NodeCompleteEvent,
        ErrorEvent,
        StreamingEvent,
    )
    
    # 测试 NodeStartEvent
    start_event = NodeStartEvent(
        node_id="node_1",
        node_type="computer-use-gui",
        title="Test Node"
    )
    start_dict = start_event.to_dict()
    assert start_dict["type"] == "node_start"
    assert start_dict["nodeId"] == "node_1"
    print(f"  [OK] NodeStartEvent: {start_dict['type']}")
    
    # 测试 NodeCompleteEvent
    complete_event = NodeCompleteEvent(
        node_id="node_1",
        node_type="computer-use-gui",
        is_node_completed=True,
        handler_result={"action": {"type": "click", "coordinate": [100, 200]}},
        action_summary="Clicked button"
    )
    complete_dict = complete_event.to_dict()
    assert complete_dict["type"] == "node_complete"
    assert complete_dict["content"]["is_node_completed"] == True
    print(f"  [OK] NodeCompleteEvent: {complete_dict['type']}")
    
    # 测试 ErrorEvent
    error_event = ErrorEvent(
        message="Test error",
        node_id="node_1"
    )
    error_dict = error_event.to_dict()
    assert error_dict["type"] == "error"
    assert "Test error" in error_dict["content"]
    print(f"  [OK] ErrorEvent: {error_dict['type']}")
    
    # 测试 StreamingEvent
    streaming_event = StreamingEvent(
        type="cua_delta",
        content="Thinking...",
        source="planner"
    )
    streaming_dict = streaming_event.to_dict()
    assert streaming_dict["type"] == "cua_delta"
    print(f"  [OK] StreamingEvent: {streaming_dict['type']}")
    
    print("[OK] Event classes test passed")


def test_manual_registry_registration():
    """测试手动注册 handler 到 registry"""
    print("\n[TEST] Testing manual registry registration...")
    
    from useit_ai_run.node_handler.registry import NodeHandlerRegistry
    from useit_ai_run.node_handler.logic_nodes.adapters import StartNodeAdapter
    
    # 重置并创建新实例
    NodeHandlerRegistry.reset()
    registry = NodeHandlerRegistry()
    
    # 手动注册
    adapter = StartNodeAdapter()
    registry.register(adapter)
    
    # 验证注册成功
    handler = registry.get_handler("start")
    assert handler is not None, "Handler should be registered"
    assert handler is adapter, "Should return the same instance"
    
    # 验证 get_supported_types
    types = registry.get_supported_types()
    assert "start" in types, "start should be in supported types"
    
    print(f"  [OK] Manually registered handler for 'start'")
    print(f"  [OK] Supported types: {types}")
    print("[OK] Manual registry registration test passed")


def test_handler_helper_methods():
    """测试 BaseNodeHandlerV2 的辅助方法"""
    print("\n[TEST] Testing handler helper methods...")
    
    from useit_ai_run.node_handler.base_v2 import NodeContext, BaseNodeHandlerV2
    from useit_ai_run.node_handler.logic_nodes.adapters import StartNodeAdapter
    
    # 创建 mock flow_processor
    class MockFlowProcessor:
        def __init__(self):
            self.node_states = {"test_node": {"_step_count": 0}}
    
    fp = MockFlowProcessor()
    
    ctx = NodeContext(
        flow_processor=fp,
        node_id="test_node",
        node_dict={"id": "test_node", "type": "start"},
        node_state={"_step_count": 0},
        node_type="start",
        screenshot_path="/tmp/test.png",
    )
    
    handler = StartNodeAdapter()
    
    # 测试 _is_first_call
    assert handler._is_first_call(ctx) == True, "Should be first call"
    
    # 测试 _build_error_event
    error_event = handler._build_error_event(ctx, "Test error message")
    assert error_event["type"] == "error"
    assert "Test error message" in error_event["content"]
    
    print("  [OK] _is_first_call works correctly")
    print("  [OK] _build_error_event works correctly")
    print("[OK] Handler helper methods test passed")


def run_all_tests():
    """运行所有测试"""
    print("\n" + "="*60)
    print("Testing V2 Handler Architecture")
    print("="*60)
    
    tests = [
        test_import_base_v2,
        test_import_registry,
        test_logic_node_adapters,
        test_gui_handler_v2,
        test_node_context_creation,
        test_event_classes,
        test_manual_registry_registration,
        test_handler_helper_methods,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            failed += 1
            print(f"\n[FAILED] {test.__name__}: {str(e)}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "="*60)
    print(f"Results: {passed} passed, {failed} failed")
    print("="*60 + "\n")
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
