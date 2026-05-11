#!/usr/bin/env python3
"""
会话头部初始化模块
提供统一的会话头部管理和认证功能
从 config.yaml 自动读取配置参数
"""

import requests
import json
import yaml
from pathlib import Path
from typing import Optional, Tuple, Dict, Any


from config import app_config


# ===== 全局配置加载 =====
try:
    _config = app_config
    
    BASE_URL = _config.get('coins_api_url', 'http://localhost:5002')
    EMAIL = _config.get('coins_api_email', '')
    PASSWORD = _config.get('coins_api_password', '')
    AGENT_CREATOR_ID = _config.get('coins_api_agent_creator_id', '')
    AGENT_ID = ''
    USD_AMOUNT = 0.0
    RATE_MULTIPLIER = _config.get('coins_api_rate_multiplier', 1.5)
    
except Exception as e:
    print(f"❌ 加载配置失败: {str(e)}")
    print("使用默认配置...")
    
    BASE_URL = "http://localhost:5002"
    EMAIL = "daniel.gao@useit.im"
    PASSWORD = "wudimiji1"
    AGENT_CREATOR_ID = "17fc7587-3c48-433b-96c4-fa9d7292cc87"
    AGENT_ID = '01'
    USD_AMOUNT = 0.0
    RATE_MULTIPLIER = 1.5


# 全局会话实例
_authenticated_session: Optional[requests.Session] = None
_access_token: Optional[str] = None


def session_header_from_config() -> Tuple[requests.Session, bool]:
    """
    从配置获取已认证的会话头部
    
    Returns:
        tuple: (session, success) where session is requests.Session and success is bool
    """
    global _authenticated_session, _access_token
    
    # 如果已经有认证会话，直接返回
    if _authenticated_session is not None and _access_token is not None:
        return _authenticated_session, True
    
    # 创建新的会话并进行认证
    session = requests.Session()
    
    # 执行登录
    login_response = session.post(f"{BASE_URL}/console/api/login", json={
        "email": EMAIL,
        "password": PASSWORD
    })
    
    if login_response.status_code != 200:
        print(f"❌ 会话认证失败: HTTP {login_response.status_code}")
        return session, False
    
    try:
        login_data = login_response.json()
    except json.JSONDecodeError:
        print(f"❌ 会话认证失败: 响应格式错误")
        return session, False
    
    if login_data.get('result') != 'success' or 'data' not in login_data:
        print(f"❌ 会话认证失败: {login_data}")
        return session, False
    
    if 'access_token' not in login_data['data']:
        print(f"❌ 会话认证失败: 缺少访问令牌")
        return session, False
    
    _access_token = login_data['data']['access_token']
    
    # 设置认证头部
    session.headers.update({
        'Authorization': f'Bearer {_access_token}',
        'Content-Type': 'application/json'
    })
    
    # 缓存认证会话
    _authenticated_session = session
    
    return session, True


def get_unauthenticated_session() -> requests.Session:
    """
    获取未认证的会话（用于测试未认证场景）
    
    Returns:
        requests.Session: 未认证的会话实例
    """
    session = requests.Session()
    session.headers.update({
        'Content-Type': 'application/json'
    })
    return session


def reset_session():
    """重置会话缓存（用于测试或重新认证）"""
    global _authenticated_session, _access_token
    _authenticated_session = None
    _access_token = None


def get_config_values() -> Dict[str, Any]:
    """
    获取配置值
    
    Returns:
        dict: 包含所有配置值的字典
    """
    return {
        'BASE_URL': BASE_URL,
        'EMAIL': EMAIL,
        'PASSWORD': PASSWORD,
        'AGENT_CREATOR_ID': AGENT_CREATOR_ID,
        'AGENT_ID': AGENT_ID,
        'USD_AMOUNT': USD_AMOUNT,
        'RATE_MULTIPLIER': RATE_MULTIPLIER
    }