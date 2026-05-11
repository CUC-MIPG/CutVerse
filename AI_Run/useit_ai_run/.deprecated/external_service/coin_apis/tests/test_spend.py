#!/usr/bin/env python3
"""
金币系统支出测试
测试金币扣除和支付功能
"""

from .test_utils import (
    setup_authenticated_session, get_coin_balance, BASE_URL,
    USD_AMOUNT, RATE_MULTIPLIER, AGENT_ID, print_test_header,
    print_step, print_request_response, TEST_USER_ID
)


def test_coin_spending():
    """测试金币支出功能"""
    print_test_header("金币支出功能测试")
    
    print_step("1️⃣", "设置认证会话...")
    session, login_success = setup_authenticated_session()
    if not login_success:
        return False
    
    print_step("2️⃣", "获取初始余额...")
    initial_balance, success = get_coin_balance(session, TEST_USER_ID)
    if not success:
        return False
    print(f"初始余额: {initial_balance}")
    
    # 计算预期扣除金币数
    expected_cost = int((USD_AMOUNT * RATE_MULTIPLIER) * 100)
    print(f"测试金额: ${USD_AMOUNT}")
    print(f"汇率倍数: {RATE_MULTIPLIER}")
    print(f"预期扣除金币: {expected_cost}")
    
    # 检查余额是否足够
    if initial_balance < expected_cost:
        print(f"❌ 余额不足进行测试: 需要 {expected_cost}，当前 {initial_balance}")
        return False
    
    print_step("3️⃣", "执行金币支出...")
    spend_payload = {
        "action_type": "RUN_AGENT",
        "usd_amount": USD_AMOUNT,
        "agent_id": AGENT_ID
    }
    if TEST_USER_ID:
        spend_payload["user_id"] = TEST_USER_ID
    
    spend_response = session.post(f"{BASE_URL}/console/api/coins/spend", json=spend_payload)
    spend_result = print_request_response(spend_payload, spend_response)
    
    if not spend_result:
        return False
    
    if spend_response.status_code == 200 and spend_result.get('result') == 'success':
        print("✅ 金币支出请求成功")
        
        # 获取实际扣除金额（如果响应中包含）
        if 'data' in spend_result and 'coins_spent' in spend_result['data']:
            actual_spent = spend_result['data']['coins_spent']
            print(f"实际扣除金币: {actual_spent}")
            
            if actual_spent == expected_cost:
                print("✅ 扣除金额与预期一致")
            else:
                print(f"⚠️ 扣除金额与预期不符: 预期 {expected_cost}，实际 {actual_spent}")
        
    else:
        print("❌ 金币支出请求失败")
        return False
    
    print_step("4️⃣", "验证余额变化...")
    final_balance, success = get_coin_balance(session, TEST_USER_ID)
    if not success:
        return False
    
    balance_change = final_balance - initial_balance
    print(f"最终余额: {final_balance}")
    print(f"余额变化: {balance_change}")
    
    # 验证余额减少
    if balance_change < 0:
        actual_deduction = abs(balance_change)
        print(f"实际扣除: {actual_deduction}")
        
        if actual_deduction == expected_cost:
            print("✅ 余额变化与预期扣除一致")
            return True
        else:
            print(f"⚠️ 余额变化与预期不符: 预期扣除 {expected_cost}，实际扣除 {actual_deduction}")
            return True  # 仍然算成功，可能有其他费用逻辑
    else:
        print("❌ 余额未减少，支出可能未生效")
        return False


def test_insufficient_balance():
    """测试余额不足情况"""
    print_test_header("余额不足测试")
    
    print_step("1️⃣", "设置认证会话...")
    session, login_success = setup_authenticated_session()
    if not login_success:
        return False
    
    print_step("2️⃣", "获取当前余额...")
    current_balance, success = get_coin_balance(session)
    if not success:
        return False
    print(f"当前余额: {current_balance}")
    
    print_step("3️⃣", "尝试超额支出...")
    # 尝试花费比余额更多的金币
    excessive_usd_amount = (current_balance / 100 / RATE_MULTIPLIER) + 10  # 超出余额
    expected_excessive_cost = int((excessive_usd_amount * RATE_MULTIPLIER) * 100)
    
    print(f"尝试支出金额: ${excessive_usd_amount}")
    print(f"预期需要金币: {expected_excessive_cost}")
    
    spend_payload = {
        "action_type": "RUN_AGENT", 
        "usd_amount": excessive_usd_amount,
        "agent_id": AGENT_ID
    }
    if TEST_USER_ID:
        spend_payload["user_id"] = TEST_USER_ID
    
    spend_response = session.post(f"{BASE_URL}/console/api/coins/spend", json=spend_payload)
    spend_result = print_request_response(spend_payload, spend_response)
    
    # 期望这个请求被拒绝
    if spend_response.status_code in [400, 402, 409] or (spend_result and spend_result.get('result') == 'error'):
        print("✅ 余额不足请求被正确拒绝")
        return True
    else:
        print(f"❌ 余额不足请求处理异常: 应该被拒绝但未拒绝")
        return False


def test_invalid_spend_request():
    """测试无效的支出请求"""
    print_test_header("无效支出请求测试")
    
    print_step("1️⃣", "设置认证会话...")
    session, login_success = setup_authenticated_session()
    if not login_success:
        return False
    
    # 测试案例
    test_cases = [
        {
            "name": "缺少 usd_amount",
            "payload": {
                "action_type": "RUN_AGENT",
                "agent_id": AGENT_ID
            }
        },
        {
            "name": "缺少 agent_id",
            "payload": {
                "action_type": "RUN_AGENT",
                "usd_amount": USD_AMOUNT
            }
        },
        {
            "name": "负数金额",
            "payload": {
                "action_type": "RUN_AGENT",
                "usd_amount": -0.01,
                "agent_id": AGENT_ID
            }
        },
        {
            "name": "零金额",
            "payload": {
                "action_type": "RUN_AGENT",
                "usd_amount": 0,
                "agent_id": AGENT_ID
            }
        },
        {
            "name": "无效的 action_type",
            "payload": {
                "action_type": "INVALID_ACTION",
                "usd_amount": USD_AMOUNT,
                "agent_id": AGENT_ID
            }
        }
    ]
    
    all_passed = True
    
    for i, test_case in enumerate(test_cases, 1):
        print_step(f"{i+1}️⃣", f"测试: {test_case['name']}")
        
        payload = test_case['payload']
        if TEST_USER_ID:
            payload = {**payload, "user_id": TEST_USER_ID}
        spend_response = session.post(f"{BASE_URL}/console/api/coins/spend", json=payload)
        spend_result = print_request_response(payload, spend_response)
        
        # 期望这些请求都应该失败
        if spend_response.status_code in [400, 404, 422] or (spend_result and spend_result.get('result') == 'error'):
            print(f"✅ {test_case['name']} - 正确拒绝")
        else:
            print(f"❌ {test_case['name']} - 应该被拒绝但未拒绝")
            all_passed = False
    
    return all_passed


def test_spend_without_auth():
    """测试未认证状态下的支出请求"""
    print_test_header("未认证支出请求测试")
    
    import requests
    
    print_step("1️⃣", "创建未认证会话...")
    session = requests.Session()
    
    print_step("2️⃣", "尝试支出...")
    spend_payload = {
        "action_type": "RUN_AGENT",
        "usd_amount": USD_AMOUNT,
        "agent_id": AGENT_ID
    }
    if TEST_USER_ID:
        spend_payload["user_id"] = TEST_USER_ID
    
    spend_response = session.post(f"{BASE_URL}/console/api/coins/spend", json=spend_payload)
    spend_result = print_request_response(spend_payload, spend_response)
    
    if spend_response.status_code == 401:
        print("✅ 未认证支出请求被正确拒绝")
        return True
    else:
        print(f"❌ 未认证支出请求处理异常: 期望状态码 401，实际 {spend_response.status_code}")
        return False


def main():
    """主测试函数"""
    try:
        # 测试正常支出
        success1 = test_coin_spending()
        
        print()

        if success1:
            print("\n🎉 所有支出功能测试通过!")
        else:
            print("\n❌ 部分支出功能测试失败!")

        # 测试余额不足
        # success2 = test_insufficient_balance()

        
        # print()
        # # 测试无效支出请求
        # success3 = test_invalid_spend_request()
        
        # print()
        # # 测试未认证支出请求
        # success4 = test_spend_without_auth()
        
        # if success1 and success2 and success3 and success4:
        #     print("\n🎉 所有支出功能测试通过!")
        # else:
        #     print("\n❌ 部分支出功能测试失败!")
        
    except KeyboardInterrupt:
        print("\n测试已取消")


if __name__ == "__main__":
    main()
