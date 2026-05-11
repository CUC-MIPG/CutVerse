#!/usr/bin/env python3
"""
金币系统 API 接口模块
提供统一的 API 调用接口
所有 API 调用都使用 session_header_from_config() 管理认证
"""

import json
from typing import Dict, Any, Tuple, Optional
from .init_session_header import (
    session_header_from_config, 
    get_unauthenticated_session,
    get_config_values
)


def api_admin_login(email: Optional[str] = None, password: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
    """
    用户登录 API
    
    Args:
        email: 登录邮箱，默认从配置读取
        password: 登录密码，默认从配置读取
        
    Returns:
        tuple: (response_data, status_code)
    """
    config = get_config_values()
    
    # 使用参数或配置中的值
    login_email = email or config['EMAIL']
    login_password = password or config['PASSWORD']
    base_url = config['BASE_URL']
    
    # 获取未认证会话（登录不需要预先认证）
    session = get_unauthenticated_session()
    
    payload = {
        "email": login_email,
        "password": login_password
    }
    
    try:
        response = session.post(f"{base_url}/console/api/login", json=payload)
        
        try:
            response_data = response.json()
        except json.JSONDecodeError:
            response_data = {"error": "Invalid JSON response", "text": response.text}
        
        return response_data, response.status_code
        
    except Exception as e:
        return {"error": f"Request failed: {str(e)}"}, 0


def api_balance(user_id: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
    """
    获取金币余额 API
    
    Returns:
        tuple: (response_data, status_code)
    """
    session, auth_success = session_header_from_config()
    config = get_config_values()
    base_url = config['BASE_URL']
    
    if not auth_success:
        return {"error": "Authentication failed"}, 401
    
    try:
        # 如果指定了 user_id，则将其作为 JSON 体传递，以便查询目标用户余额
        if user_id:
            response = session.get(f"{base_url}/console/api/coins", json={"user_id": user_id})
        else:
            response = session.get(f"{base_url}/console/api/coins")
        
        try:
            response_data = response.json()
        except json.JSONDecodeError:
            response_data = {"error": "Invalid JSON response", "text": response.text}
        
        return response_data, response.status_code
        
    except Exception as e:
        return {"error": f"Request failed: {str(e)}"}, 0


def api_reward(action_type: str = "AGENT_STEP_RUN", 
               agent_creator_id: Optional[str] = None,
               agent_id: Optional[str] = None,
               user_id: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
    """
    获取奖励 API
    
    Args:
        action_type: 动作类型，默认 "AGENT_STEP_RUN"
        agent_creator_id: Agent 创建者 ID，默认从配置读取
        agent_id: Agent ID，默认从配置读取
        
    Returns:
        tuple: (response_data, status_code)
    """
    session, auth_success = session_header_from_config()
    config = get_config_values()
    base_url = config['BASE_URL']
    
    if not auth_success:
        return {"error": "Authentication failed"}, 401
    
    payload = {
        "action_type": action_type,
        "agent_creator_id": agent_creator_id or config['AGENT_CREATOR_ID'],
        "agent_id": agent_id or config['AGENT_ID']
    }
    if user_id:
        payload["user_id"] = user_id
    
    try:
        response = session.post(f"{base_url}/console/api/coins/earn", json=payload)
        
        try:
            response_data = response.json()
        except json.JSONDecodeError:
            response_data = {"error": "Invalid JSON response", "text": response.text}
        
        return response_data, response.status_code
        
    except Exception as e:
        return {"error": f"Request failed: {str(e)}"}, 0


def api_spend(usd_amount: Optional[float] = None, 
              agent_id: Optional[str] = None,
              action_type: str = "RUN_AGENT",
              user_id: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
    """
    金币支出 API
    
    Args:
        usd_amount: 美元金额，默认从配置读取
        agent_id: Agent ID，默认从配置读取
        action_type: 动作类型，默认 "RUN_AGENT"
        
    Returns:
        tuple: (response_data, status_code)
    """
    session, auth_success = session_header_from_config()
    config = get_config_values()
    base_url = config['BASE_URL']
    
    if not auth_success:
        return {"error": "Authentication failed"}, 401
    
    payload = {
        "action_type": action_type,
        "usd_amount": usd_amount,
        "agent_id": agent_id or config['AGENT_ID'],
        "user_id": user_id
    }
    
    try:
        response = session.post(f"{base_url}/console/api/coins/spend", json=payload)
        
        try:
            response_data = response.json()
        except json.JSONDecodeError:
            response_data = {"error": "Invalid JSON response", "text": response.text}
        
        return response_data, response.status_code
        
    except Exception as e:
        return {"error": f"Request failed: {str(e)}"}, 0




# 高级 API 函数，提供更友好的接口
def get_balance(user_id: Optional[str] = None) -> Tuple[int, bool]:
    """
    获取金币余额（简化接口）
    
    Returns:
        tuple: (balance, success)
    """
    response_data, status_code = api_balance(user_id)
    
    if status_code == 200 and response_data.get('result') == 'success':
        if 'data' in response_data and 'current_balance' in response_data['data']:
            return response_data['data']['current_balance'], True
    
    return 0, False


def login_admin_user(email: Optional[str] = None, password: Optional[str] = None) -> Tuple[str, bool]:
    """
    用户登录（简化接口）
    
    Args:
        email: 登录邮箱，默认从配置读取
        password: 登录密码，默认从配置读取
        
    Returns:
        tuple: (access_token, success)
    """
    response_data, status_code = api_admin_login(email, password)
    
    if status_code == 200 and response_data.get('result') == 'success':
        if 'data' in response_data and 'access_token' in response_data['data']:
            return response_data['data']['access_token'], True
    
    return "", False


def earn_coins(action_type: str = "AGENT_STEP_RUN", 
                agent_creator_id: Optional[str] = None,
                agent_id: Optional[str] = None,
                user_id: Optional[str] = None) -> Tuple[int, bool]:
    """
    获得奖励（简化接口）
    
    Args:
        action_type: 动作类型
        agent_creator_id: Agent 创建者 ID
        agent_id: Agent ID
        
    Returns:
        tuple: (coins_earned, success)
    """
    response_data, status_code = api_reward(action_type, agent_creator_id, agent_id, user_id)
    
    if status_code == 200 and response_data.get('result') == 'success':
        if 'data' in response_data and 'coins_earned' in response_data['data']:
            return response_data['data']['coins_earned'], True
    
    return 0, False



def spend_coins(usd_amount: Optional[float] = None, 
                agent_id: Optional[str] = None,
                user_id: Optional[str] = None) -> Tuple[int, bool]:
    """
    花费金币（简化接口）
    
    Args:
        usd_amount: 美元金额
        agent_id: Agent ID
        user_id
    Returns:
        tuple: (coins_spent, success)
    """
    response_data, status_code = api_spend(usd_amount, agent_id, user_id=user_id)
    
    if status_code == 200 and response_data.get('result') == 'success':
        if 'data' in response_data and 'coins_spent' in response_data['data']:
            return response_data['data']['coins_spent'], True
    
    return 0, False