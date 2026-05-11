"""
测试 Action 字段验证修复

验证当 MilestoneCompleted=True 时，Action 可以为 None
"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.teachmode_planner_langchain import TeachModePlannerLangChain
from useit_ai_run.utils import LoggerUtils


def test_action_none_with_milestone_completed():
    """测试：当 MilestoneCompleted=True 时，Action 可以为 None"""
    print("\n" + "=" * 60)
    print("测试场景 1: MilestoneCompleted=True, Action=None")
    print("=" * 60)
    
    planner = TeachModePlannerLangChain(model="gpt-4o-mini")
    
    test_dict = {
        'Observation': 'The WeChat desktop main window is already open.',
        'Reasoning': 'WeChat has been successfully brought to the foreground.',
        'Current Step': 3,
        'Action': None,  # 关键：Action 为 None
        'Expectation': 'WeChat remains open and ready for use.',
        'MilestoneCompleted': True,  # 关键：任务已完成
        'Current Step Reason': 'WeChat has been successfully brought to the foreground.',
        'Current Step Icon': None,
        'milestone_goal': '启动微信客户端并成功打开主界面'
    }
    
    try:
        result = planner._parse_planner_output(test_dict)
        print("✅ 测试通过：验证逻辑正确接受了 Action=None (当 MilestoneCompleted=True)")
        print(f"   返回结果: {result}")
        return True
    except ValueError as e:
        print(f"❌ 测试失败：{e}")
        return False


def test_action_none_without_milestone_completed():
    """测试：当 MilestoneCompleted=False 时，Action 不能为 None"""
    print("\n" + "=" * 60)
    print("测试场景 2: MilestoneCompleted=False, Action=None")
    print("=" * 60)
    
    planner = TeachModePlannerLangChain(model="gpt-4o-mini")
    
    test_dict = {
        'Observation': 'WeChat is not visible.',
        'Reasoning': 'Need to click the taskbar icon.',
        'Current Step': 1,
        'Action': None,  # 关键：Action 为 None
        'Expectation': 'WeChat window will appear.',
        'MilestoneCompleted': False,  # 关键：任务未完成
        'Current Step Reason': 'Need to open WeChat.',
        'Current Step Icon': None,
        'milestone_goal': '启动微信客户端'
    }
    
    try:
        result = planner._parse_planner_output(test_dict)
        print(f"❌ 测试失败：应该拒绝 Action=None (当 MilestoneCompleted=False)")
        print(f"   返回结果: {result}")
        return False
    except ValueError as e:
        print(f"✅ 测试通过：正确拒绝了 Action=None (当 MilestoneCompleted=False)")
        print(f"   错误信息: {e}")
        return True


def test_action_valid_without_milestone_completed():
    """测试：当 MilestoneCompleted=False 时，Action 有值应该通过"""
    print("\n" + "=" * 60)
    print("测试场景 3: MilestoneCompleted=False, Action='Click(100, 200)'")
    print("=" * 60)
    
    planner = TeachModePlannerLangChain(model="gpt-4o-mini")
    
    test_dict = {
        'Observation': 'WeChat is not visible.',
        'Reasoning': 'Need to click the taskbar icon.',
        'Current Step': 1,
        'Action': 'Click(100, 200)',  # 关键：Action 有值
        'Expectation': 'WeChat window will appear.',
        'MilestoneCompleted': False,  # 任务未完成
        'Current Step Reason': 'Need to open WeChat.',
        'Current Step Icon': None,
        'milestone_goal': '启动微信客户端'
    }
    
    try:
        result = planner._parse_planner_output(test_dict)
        print("✅ 测试通过：验证逻辑正确接受了有效的 Action 值")
        print(f"   返回结果的 Action: {result.get('Action')}")
        return True
    except ValueError as e:
        print(f"❌ 测试失败：不应该拒绝有效的 Action 值")
        print(f"   错误信息: {e}")
        return False


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("开始测试 Action 字段验证修复")
    print("=" * 80)
    
    results = []
    results.append(test_action_none_with_milestone_completed())
    results.append(test_action_none_without_milestone_completed())
    results.append(test_action_valid_without_milestone_completed())
    
    print("\n" + "=" * 80)
    print("测试总结")
    print("=" * 80)
    passed = sum(results)
    total = len(results)
    print(f"通过: {passed}/{total}")
    
    if passed == total:
        print("✅ 所有测试通过！修复成功。")
        sys.exit(0)
    else:
        print("❌ 部分测试失败，需要进一步检查。")
        sys.exit(1)
