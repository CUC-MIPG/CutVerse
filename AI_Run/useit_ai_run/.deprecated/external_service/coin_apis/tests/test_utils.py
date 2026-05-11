#!/usr/bin/env python3
"""
金币系统测试工具模块
提供共享的测试配置和工具函数
从 config.yaml 自动读取配置参数
"""

from typing import Any


import requests
import json
import yaml
import os
from pathlib import Path


def load_config(config_path="config/config.yaml"):
    """从 config.yaml 加载配置"""
    # 找到项目根目录下的 config.yaml
    
    if not Path(config_path).exists():
        raise FileNotFoundError(f"配置文件未找到: {config_path}")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    return config


# ===== 自动从配置文件加载参数 =====
try:
    _config = load_config()
    
    BASE_URL = _config.get('coins_api_url', 'http://localhost:8888')
    EMAIL = _config.get('coins_api_email', '')
    PASSWORD = _config.get('coins_api_password', '')
    AGENT_CREATOR_ID = _config.get('coins_api_agent_creator_id', '')
    AGENT_ID = str(_config.get('coins_api_agent_id', ''))
    USD_AMOUNT = _config.get('coins_api_usd_amount', 0.01)
    RATE_MULTIPLIER = _config.get('coins_api_rate_multiplier', 1.5)
    TEST_USER_ID = _config.get('coins_api_test_user_id', '')
    
    print(f"✅ 配置已从 config.yaml 加载:")
    print(f"   - API URL: {BASE_URL}")
    print(f"   - Email: {EMAIL}")
    print(f"   - Agent ID: {AGENT_ID}")
    print(f"   - Test Amount: ${USD_AMOUNT}")
    print(f"   - Rate Multiplier: {RATE_MULTIPLIER}")
    if TEST_USER_ID:
        print(f"   - Test User ID: {TEST_USER_ID}")
    
except Exception as e:
    print(f"❌ 加载配置失败: {str(e)}")
    print("使用默认配置...")
    
    BASE_URL = "http://localhost:5002"
    EMAIL = "daniel.gao@useit.im"
    PASSWORD = "wudimiji1"
    AGENT_CREATOR_ID = "17fc7587-3c48-433b-96c4-fa9d7292cc87"
    AGENT_ID = "26"
    USD_AMOUNT = 0.01
    RATE_MULTIPLIER = 1.5
    TEST_USER_ID = ''
# ===========================================


def setup_authenticated_session():
    """
    创建已认证的会话
    
    Returns:
        tuple: (session, success) where session is requests.Session and success is bool
    """
    session = requests.Session()
    
    print("🔐 正在登录...")
    login_response = session.post(f"{BASE_URL}/console/api/login", json={
        "email": EMAIL,
        "password": PASSWORD
    })
    
    if login_response.status_code != 200:
        print(f"❌ 登录失败: {login_response.status_code}")
        print(f"响应: {login_response.text}")
        return session, False
    
    login_data = login_response.json()
    if login_data.get('result') != 'success' or 'data' not in login_data or 'access_token' not in login_data['data']:
        print(f"❌ 登录失败，没有获取到 token")
        print(f"响应: {login_data}")
        return session, False
    
    access_token = login_data['data']['access_token']
    
    # 设置认证头
    session.headers.update({
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    })
    
    print("✅ 登录成功")
    return session, True


def get_coin_balance(session, user_id: str = ''):
    """
    获取当前金币余额
    
    Args:
        session: 已认证的 requests.Session
        
    Returns:
        tuple: (balance, success) where balance is int and success is bool
    """
    if user_id:
        coins_response = session.get(f"{BASE_URL}/console/api/coins", json={"user_id": user_id})
    else:
        coins_response = session.get(f"{BASE_URL}/console/api/coins")
    if coins_response.status_code == 200:
        coins_data = coins_response.json()
        if coins_data.get('result') == 'success':
            balance = coins_data['data']['current_balance']
            return balance, True
        else:
            print(f"❌ 获取金币失败: {coins_data}")
            return 0, False
    else:
        print(f"❌ 获取金币失败: {coins_response.status_code}")
        return 0, False


def print_test_header(test_name):
    """打印测试标题"""
    print("\n" + "=" * 50)
    print(f"{test_name}")
    print("=" * 50)


def print_step(step_num, description):
    """打印测试步骤"""
    print(f"\n{step_num} {description}")


def print_request_response(payload, response):
    """打印请求和响应信息"""
    print(f"请求: {json.dumps(payload, indent=2)}")
    print(f"状态码: {response.status_code}")
    
    try:
        result = response.json()
        print(f"响应: {json.dumps(result, indent=2)}")
        return result
    except:
        print(f"❌ 响应解析失败: {response.text}")
        return None
