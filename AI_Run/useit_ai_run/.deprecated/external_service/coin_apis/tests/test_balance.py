#!/usr/bin/env python3
"""
金币系统余额查询测试
测试金币余额获取功能
"""

from .test_utils import (
    setup_authenticated_session, get_coin_balance, BASE_URL,
    print_test_header, print_step, TEST_USER_ID
)


def test_get_balance():
    """测试获取金币余额"""
    print_test_header("金币余额查询测试")
    
    print_step("1️⃣", "设置认证会话...")
    session, login_success = setup_authenticated_session()
    if not login_success:
        return False
    
    print_step("2️⃣", "获取当前金币余额...")
    balance, success = get_coin_balance(session, TEST_USER_ID)
    
    if success:
        print(f"✅ 成功获取金币余额: {balance}")
        
        # 验证余额是数值类型且非负
        if isinstance(balance, (int, float)) and balance >= 0:
            print("✅ 余额格式验证通过")
            return True
        else:
            print(f"❌ 余额格式异常: {balance} (类型: {type(balance)})")
            return False
    else:
        print("❌ 获取金币余额失败")
        return False


def test_balance_without_auth():
    """测试未认证情况下获取余额"""
    print_test_header("未认证余额查询测试")
    
    import requests
    
    print_step("1️⃣", "创建未认证会话...")
    session = requests.Session()
    
    print_step("2️⃣", "尝试获取余额...")
    # 若指定测试用户，则尝试以该用户查询；否则查询当前登录用户
    if TEST_USER_ID:
        coins_response = session.get(f"{BASE_URL}/console/api/coins", json={"user_id": TEST_USER_ID})
    else:
        coins_response = session.get(f"{BASE_URL}/console/api/coins")
    
    print(f"状态码: {coins_response.status_code}")
    
    if coins_response.status_code == 401:
        print("✅ 未认证请求被正确拒绝")
        return True
    else:
        print(f"❌ 未认证请求处理异常: 期望状态码 401，实际 {coins_response.status_code}")
        try:
            result = coins_response.json()
            print(f"响应: {result}")
        except:
            print(f"响应内容: {coins_response.text}")
        return False


def test_multiple_balance_queries():
    """测试连续多次查询余额"""
    print_test_header("连续余额查询测试")
    
    print_step("1️⃣", "设置认证会话...")
    session, login_success = setup_authenticated_session()
    if not login_success:
        return False
    
    print_step("2️⃣", "连续查询余额 5 次...")
    balances = []
    
    for i in range(5):
        print(f"  第 {i+1} 次查询...")
        balance, success = get_coin_balance(session, TEST_USER_ID)
        
        if success:
            balances.append(balance)
            print(f"  余额: {balance}")
        else:
            print(f"  ❌ 第 {i+1} 次查询失败")
            return False
    
    # 验证所有余额查询结果一致（在没有其他操作的情况下）
    if len(set(balances)) == 1:
        print("✅ 连续查询结果一致")
        return True
    else:
        print(f"❌ 连续查询结果不一致: {balances}")
        return False


def main():
    """主测试函数"""
    try:
        # 测试正常余额查询
        success1 = test_get_balance()
        if success1:
            print("\n🎉 余额查询测试通过!")
        else:
            print("\n❌ 余额查询测试失败!")
            
        # print()
        # # 测试未认证余额查询
        # success2 = test_balance_without_auth()
        
        # print()
        # # 测试连续余额查询
        # success3 = test_multiple_balance_queries()
        
        # if success1 and success2 and success3:
        #     print("\n🎉 所有余额查询测试通过!")
        # else:
        #     print("\n❌ 部分余额查询测试失败!")
        
    except KeyboardInterrupt:
        print("\n测试已取消")


if __name__ == "__main__":
    main()
