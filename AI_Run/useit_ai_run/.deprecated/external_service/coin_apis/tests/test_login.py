#!/usr/bin/env python3
"""
金币系统登录功能测试
测试用户登录认证流程
"""

import requests
from .test_utils import BASE_URL, EMAIL, PASSWORD, print_test_header, print_step


def test_login():
    """测试用户登录功能"""
    print_test_header("金币系统登录功能测试")
    
    session = requests.Session()
    
    print_step("1️⃣", "测试用户登录...")
    login_response = session.post(f"{BASE_URL}/console/api/login", json={
        "email": EMAIL,
        "password": PASSWORD
    })
    
    print(f"请求 URL: {BASE_URL}/console/api/login")
    print(f"请求参数: {{'email': '{EMAIL}', 'password': '***'}}")
    print(f"状态码: {login_response.status_code}")
    
    if login_response.status_code != 200:
        print(f"❌ 登录失败: 状态码 {login_response.status_code}")
        print(f"响应内容: {login_response.text}")
        return False
    
    try:
        login_data = login_response.json()
        print(f"响应数据: {login_data}")
        
        # 验证响应结构
        if login_data.get('result') != 'success':
            print(f"❌ 登录失败: result != 'success'")
            return False
            
        if 'data' not in login_data:
            print(f"❌ 登录失败: 响应中缺少 'data' 字段")
            return False
            
        if 'access_token' not in login_data['data']:
            print(f"❌ 登录失败: 响应中缺少 'access_token' 字段")
            return False
        
        access_token = login_data['data']['access_token']
        print(f"✅ 登录成功，获取到 access_token: {access_token[:20]}...")
        
        print_step("2️⃣", "测试认证头设置...")
        session.headers.update({
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        })
        print("✅ 认证头设置成功")
        
        return True
            
    except Exception as e:
        print(f"❌ 登录过程中发生异常: {str(e)}")
        print(f"响应内容: {login_response.text}")
        return False


def test_invalid_login():
    """测试无效登录凭据"""
    print_test_header("无效登录测试")
    
    session = requests.Session()
    
    print_step("1️⃣", "测试错误密码...")
    login_response = session.post(f"{BASE_URL}/console/api/login", json={
        "email": EMAIL,
        "password": "wrong_password123"
    })
    
    print(f"状态码: {login_response.status_code}")
    
    if login_response.status_code == 401:
        print("✅ 错误密码被正确拒绝")
    else:
        print(f"❌ 错误密码处理异常: 期望状态码 401，实际 {login_response.status_code}")
        try:
            result = login_response.json()
            print(f"响应: {result}")
        except:
            print(f"响应内容: {login_response.text}")
    
    print_step("2️⃣", "测试不存在的邮箱...")
    login_response = session.post(f"{BASE_URL}/console/api/login", json={
        "email": "nonexistent@example.com",
        "password": "anypassword123"
    })
    
    print(f"状态码: {login_response.status_code}")
    
    if login_response.status_code in [401, 404]:
        print("✅ 不存在的邮箱被正确拒绝")
    else:
        print(f"❌ 不存在邮箱处理异常: 期望状态码 401/404，实际 {login_response.status_code}")
        try:
            result = login_response.json()
            print(f"响应: {result}")
        except:
            print(f"响应内容: {login_response.text}")


def main():
    """主测试函数"""
    try:
        # 测试正常登录
        success = test_login()
        
        if success:
            print("\n🎉 登录功能测试通过!")
        else:
            print("\n❌ 登录功能测试失败!")
        
        # # 测试无效登录
        # print()
        # test_invalid_login()
        
    except KeyboardInterrupt:
        print("\n测试已取消")


if __name__ == "__main__":
    main()
