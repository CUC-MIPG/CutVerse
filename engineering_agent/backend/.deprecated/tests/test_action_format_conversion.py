#!/usr/bin/env python3
"""
测试 AI_Run Action 格式转换功能

验证 AI_Run 返回的 action 格式能正确转换为 local_engine 兼容格式
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.services.workflow.executor import AIRunWorkflowExecutor


def test_action_format_conversion():
    """测试 action 格式转换"""
    
    print("🧪 测试 AI_Run Action 格式转换")
    print("=" * 60)
    
    # 创建执行器实例（用于访问转换方法）
    executor = AIRunWorkflowExecutor()
    
    # 测试用例1: 基本的双击动作
    print("\n📋 测试用例1: 双击动作")
    ai_run_action_1 = {
        "action": "DOUBLE_CLICK",
        "value": "",
        "position": [100, 700],
        "planner": {
            "Observation": "当前截图显示的是一个开发/工作流界面",
            "Reasoning": "按照Guidance Trajectory的第1步，需要先启动91卫星助手",
            "Current Step": 1
        }
    }
    
    converted_1 = executor._convert_action_format(ai_run_action_1)
    
    print(f"输入: {ai_run_action_1}")
    print(f"输出: {converted_1}")
    
    # 验证转换结果
    assert converted_1.get("type") == "DOUBLE_CLICK", f"期望 type='DOUBLE_CLICK'，实际得到 {converted_1.get('type')}"
    assert converted_1.get("value") == "", f"期望 value=''，实际得到 {converted_1.get('value')}"
    assert converted_1.get("position") == [100, 700], f"期望 position=[100, 700]，实际得到 {converted_1.get('position')}"
    assert "planner" in converted_1, "期望保留 planner 信息"
    print("✅ 测试用例1通过")
    
    # 测试用例2: 输入文本动作
    print("\n📋 测试用例2: 输入文本动作")
    ai_run_action_2 = {
        "action": "TYPE",
        "value": "hello world",
        "position": [200, 300],
        "text": "hello world"
    }
    
    converted_2 = executor._convert_action_format(ai_run_action_2)
    
    print(f"输入: {ai_run_action_2}")
    print(f"输出: {converted_2}")
    
    # 验证转换结果
    assert converted_2.get("type") == "TYPE", f"期望 type='TYPE'，实际得到 {converted_2.get('type')}"
    assert converted_2.get("value") == "hello world", f"期望 value='hello world'，实际得到 {converted_2.get('value')}"
    assert converted_2.get("text") == "hello world", "期望保留 text 字段"
    print("✅ 测试用例2通过")
    
    # 测试用例3: 嵌套 action 格式
    print("\n📋 测试用例3: 嵌套 action 格式")
    ai_run_action_3 = {
        "action": {
            "action": "KEY",
            "key": "Win+D",
            "value": "",
            "position": []
        },
        "planner": {
            "Current Step": 1
        }
    }
    
    converted_3 = executor._convert_action_format(ai_run_action_3)
    
    print(f"输入: {ai_run_action_3}")
    print(f"输出: {converted_3}")
    
    # 验证转换结果
    assert converted_3.get("type") == "KEY", f"期望 type='KEY'，实际得到 {converted_3.get('type')}"
    assert converted_3.get("key") == "Win+D", f"期望 key='Win+D'，实际得到 {converted_3.get('key')}"
    assert "planner" in converted_3, "期望保留 planner 信息"
    print("✅ 测试用例3通过")
    
    # 测试用例4: 空输入处理
    print("\n📋 测试用例4: 空输入处理")
    converted_4 = executor._convert_action_format({})
    converted_5 = executor._convert_action_format(None)
    
    print(f"空字典输入: {converted_4}")
    print(f"None输入: {converted_5}")
    
    assert converted_4 == {}, "空字典应该返回空字典"
    assert converted_5 == {}, "None应该返回空字典"
    print("✅ 测试用例4通过")
    
    # 测试用例5: 已经是正确格式的动作
    print("\n📋 测试用例5: 已经是正确格式")
    ai_run_action_5 = {
        "type": "CLICK",  # 已经使用正确的 type 字段
        "position": [300, 400],
        "value": ""
    }
    
    converted_5 = executor._convert_action_format(ai_run_action_5)
    
    print(f"输入: {ai_run_action_5}")
    print(f"输出: {converted_5}")
    
    assert converted_5.get("type") == "CLICK", "应该保留正确的 type 字段"
    print("✅ 测试用例5通过")
    
    print("\n🎉 所有测试用例通过！Action 格式转换功能正常工作。")
    return True


if __name__ == "__main__":
    try:
        success = test_action_format_conversion()
        exit(0 if success else 1)
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        exit(1)