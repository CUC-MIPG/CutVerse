#!/usr/bin/env python3
"""
金币系统奖励功能测试
测试 Agent 运行奖励等各种奖励机制
"""

from .test_utils import (
    setup_authenticated_session, get_coin_balance, BASE_URL,
    AGENT_CREATOR_ID, AGENT_ID, print_test_header, print_step,
    print_request_response, TEST_USER_ID
)


def test_agent_run_reward():
    """测试 Agent 运行奖励"""
    print_test_header("Agent 运行奖励测试")
    
    print_step("1️⃣", "设置认证会话...")
    session, login_success = setup_authenticated_session()
    if not login_success:
        return False
    
    print_step("2️⃣", "获取初始余额...")
    initial_balance, success = get_coin_balance(session, TEST_USER_ID)
    if not success:
        return False
    print(f"初始余额: {initial_balance}")
    
    print_step("3️⃣", "发送 Agent 运行奖励请求...")
    reward_payload = {
        "action_type": "AGENT_STEP_RUN",
        "agent_creator_id": AGENT_CREATOR_ID,
        "agent_id": AGENT_ID
    }
    if TEST_USER_ID:
        reward_payload["user_id"] = TEST_USER_ID
    
    reward_response = session.post(f"{BASE_URL}/console/api/coins/earn", json=reward_payload)
    reward_result = print_request_response(reward_payload, reward_response)
    
    if not reward_result:
        return False
    
    if reward_response.status_code == 200 and reward_result.get('result') == 'success':
        print("✅ Agent 运行奖励请求成功")
        
        # 获取奖励金额（如果响应中包含）
        if 'data' in reward_result and 'coins_earned' in reward_result['data']:
            earned_coins = reward_result['data']['coins_earned']
            print(f"获得金币: {earned_coins}")
        
    else:
        print("❌ Agent 运行奖励请求失败")
        return False
    
    print_step("4️⃣", "验证余额变化...")
    final_balance, success = get_coin_balance(session, TEST_USER_ID)
    if not success:
        return False
    
    balance_change = final_balance - initial_balance
    print(f"最终余额: {final_balance}")
    print(f"余额变化: {balance_change}")
    
    if balance_change > 0:
        print("✅ 余额增加，奖励生效")
        return True
    else:
        print("❌ 余额未增加，奖励可能未生效")
        return False


def test_invalid_agent_reward():
    """测试无效的 Agent 奖励请求"""
    print_test_header("无效 Agent 奖励请求测试")
    
    print_step("1️⃣", "设置认证会话...")
    session, login_success = setup_authenticated_session()
    if not login_success:
        return False
    
    # 测试案例：缺少必需参数
    test_cases = [
        {
            "name": "缺少 agent_creator_id",
            "payload": {
                "action_type": "AGENT_STEP_RUN",
                "agent_id": AGENT_ID
            }
        },
        {
            "name": "缺少 agent_id", 
            "payload": {
                "action_type": "AGENT_STEP_RUN",
                "agent_creator_id": AGENT_CREATOR_ID
            }
        },
        {
            "name": "无效的 action_type",
            "payload": {
                "action_type": "INVALID_ACTION",
                "agent_creator_id": AGENT_CREATOR_ID,
                "agent_id": AGENT_ID
            }
        },
        {
            "name": "无效的 agent_id",
            "payload": {
                "action_type": "AGENT_STEP_RUN",
                "agent_creator_id": AGENT_CREATOR_ID,
                "agent_id": "invalid_agent_id"
            }
        }
    ]
    
    all_passed = True
    
    for i, test_case in enumerate(test_cases, 1):
        print_step(f"{i+1}️⃣", f"测试: {test_case['name']}")
        
        reward_response = session.post(f"{BASE_URL}/console/api/coins/earn", json=test_case['payload'])
        reward_result = print_request_response(test_case['payload'], reward_response)
        
        # 期望这些请求都应该失败
        if reward_response.status_code in [400, 404, 422] or (reward_result and reward_result.get('result') == 'error'):
            print(f"✅ {test_case['name']} - 正确拒绝")
        else:
            print(f"❌ {test_case['name']} - 应该被拒绝但未拒绝")
            all_passed = False
    
    return all_passed


def test_reward_without_auth():
    """测试未认证状态下的奖励请求"""
    print_test_header("未认证奖励请求测试")
    
    import requests
    
    print_step("1️⃣", "创建未认证会话...")
    session = requests.Session()
    
    print_step("2️⃣", "尝试获取奖励...")
    reward_payload = {
        "action_type": "AGENT_STEP_RUN",
        "agent_creator_id": AGENT_CREATOR_ID,
        "agent_id": AGENT_ID
    }
    
    reward_response = session.post(f"{BASE_URL}/console/api/coins/earn", json=reward_payload)
    reward_result = print_request_response(reward_payload, reward_response)
    
    if reward_response.status_code == 401:
        print("✅ 未认证请求被正确拒绝")
        return True
    else:
        print(f"❌ 未认证请求处理异常: 期望状态码 401，实际 {reward_response.status_code}")
        return False


def main():
    """主测试函数"""
    try:
        # 测试 Agent 运行奖励
        success1 = test_agent_run_reward()
        
        print()
        # 测试无效奖励请求
        success2 = test_invalid_agent_reward()
        
        print()
        # 测试未认证奖励请求
        success3 = test_reward_without_auth()
        
        if success1 and success2 and success3:
            print("\n🎉 所有奖励功能测试通过!")
        else:
            print("\n❌ 部分奖励功能测试失败!")
        
    except KeyboardInterrupt:
        print("\n测试已取消")


if __name__ == "__main__":
    main()
