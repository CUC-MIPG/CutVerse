"""
测试用认证 API - 用于获取 Supabase JWT token

⚠️ 注意：此接口仅用于开发和测试环境，生产环境应移除或添加额外保护
"""

import os
import uuid
import requests
from typing import Optional, List
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Header, Depends, Query
from pydantic import BaseModel, Field, EmailStr

router = APIRouter()


def _strip_env_value(v: str) -> str:
    """处理环境变量值，去除引号"""
    s = str(v).strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        s = s[1:-1].strip()
    return s


def _get_env_any(names: list[str], default: Optional[str] = None) -> str:
    """从多个可能的环境变量名中获取值"""
    for n in names:
        v = os.getenv(n)
        if v is not None and str(v).strip():
            return _strip_env_value(v)
    if default is not None:
        return default
    raise RuntimeError(f"Missing required env var (any of): {', '.join(names)}")


def _get_supabase_url() -> str:
    """获取 Supabase URL"""
    return _get_env_any(["SUPABASE_URL", "SUPABASE_PROJECT_URL", "SUPABASE_PORJECT_URL"])


def _get_supabase_api_key() -> str:
    """获取 Supabase API Key（优先使用 anon key）"""
    return _get_env_any(["SUPABASE_ANON_KEY", "SUPABASE_API_KEY", "SUPABASE_SERVICE_ROLE_KEY"])


class LoginRequest(BaseModel):
    """登录请求"""
    email: EmailStr = Field(..., description="用户邮箱")
    password: str = Field(..., min_length=1, description="用户密码")


class LoginResponse(BaseModel):
    """登录响应"""
    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(default="Bearer", description="Token 类型")
    expires_in: Optional[int] = Field(None, description="Token 过期时间（秒）")
    user_id: Optional[str] = Field(None, description="用户 ID")
    email: Optional[str] = Field(None, description="用户邮箱")


class ActivateCodeRequest(BaseModel):
    """激活码请求"""
    code: str = Field(..., min_length=1, description="15位激活码")


class ActivateCodeResponse(BaseModel):
    """激活码响应"""
    success: bool = Field(..., description="是否激活成功")
    message: str = Field(..., description="响应消息")
    credits_granted: Optional[int] = Field(None, description="授予的积分")


@router.post("/auth/test-login", response_model=LoginResponse)
def test_login(body: LoginRequest):
    """
    测试登录接口 - 获取 Supabase JWT token
    
    ⚠️ 警告：此接口仅用于开发和测试，不应在生产环境中使用
    
    Args:
        body: 登录请求（邮箱和密码）
        
    Returns:
        包含 JWT access token 的响应
    """
    supabase_url = _get_supabase_url().rstrip("/")
    api_key = _get_supabase_api_key()
    
    # 调用 Supabase Auth API 进行登录
    login_url = f"{supabase_url}/auth/v1/token?grant_type=password"
    
    try:
        response = requests.post(
            login_url,
            json={
                "email": body.email,
                "password": body.password,
            },
            headers={
                "apikey": api_key,
                "Content-Type": "application/json",
            },
            timeout=10,
        )
        
        if response.status_code != 200:
            error_detail = response.text
            try:
                error_json = response.json()
                error_message = error_json.get("error_description") or error_json.get("error") or error_detail
            except:
                error_message = error_detail
            
            raise HTTPException(
                status_code=401,
                detail=f"Login failed: {error_message}"
            )
        
        # 解析响应
        data = response.json()
        access_token = data.get("access_token")
        expires_in = data.get("expires_in")
        user_data = data.get("user", {})
        user_id = user_data.get("id")
        email = user_data.get("email") or body.email
        
        if not access_token:
            raise HTTPException(
                status_code=500,
                detail="Login successful but no access token received"
            )
        
        return LoginResponse(
            access_token=access_token,
            token_type="Bearer",
            expires_in=expires_in,
            user_id=user_id,
            email=email,
        )
        
    except HTTPException:
        raise
    except requests.exceptions.Timeout:
        raise HTTPException(status_code=503, detail="Supabase auth service timeout")
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Failed to connect to Supabase: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


def _get_supabase_service_key() -> str:
    """获取 Supabase Service Role Key（用于管理员操作）"""
    return _get_env_any(["SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SERVICE_KEY"])


def _verify_supabase_bearer(authorization: Optional[str]) -> dict:
    """
    验证 Supabase JWT token 并返回用户信息
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization Bearer token")
    
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty Bearer token")
    
    supabase_url = _get_supabase_url().rstrip("/")
    api_key = _get_supabase_api_key()
    
    try:
        response = requests.get(
            f"{supabase_url}/auth/v1/user",
            headers={"Authorization": f"Bearer {token}", "apikey": api_key},
            timeout=10,
        )
        
        if response.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid Supabase token")
        
        return response.json()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Failed to verify token: {str(e)}")


def get_authorization_header(authorization: Optional[str] = Header(None, alias="Authorization")):
    """获取 Authorization header"""
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    return authorization


@router.post("/auth/activate", response_model=ActivateCodeResponse)
def activate_code(
    body: ActivateCodeRequest,
    authorization: str = Depends(get_authorization_header),
):
    """
    激活码验证和激活接口
    
    Args:
        body: 激活码请求
        authorization: Bearer token（从请求头获取）
        
    Returns:
        激活结果
    """
    
    user_info = _verify_supabase_bearer(authorization)
    user_id = user_info.get("id")
    
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid user token")
    
    supabase_url = _get_supabase_url().rstrip("/")
    service_key = _get_supabase_service_key()
    
    # 清理激活码格式（去除空格和连字符，统一为大写）
    code = body.code.replace("-", "").replace(" ", "").upper()
    
    # 验证激活码格式（应该是15位）
    if len(code) != 15:
        return ActivateCodeResponse(
            success=False,
            message="激活码格式错误，请输入15位激活码"
        )
    
    # 将激活码格式化为 5-5-5 格式用于查询
    formatted_code = f"{code[:5]}-{code[5:10]}-{code[10:15]}"
    
    try:
        # 1. 查询激活码是否存在且未使用
        check_url = f"{supabase_url}/rest/v1/activation_codes"
        check_response = requests.get(
            check_url,
            params={"code": f"eq.{formatted_code}", "select": "code,is_used,used_by,grant_credits"},
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
                "Content-Type": "application/json",
            },
            timeout=10,
        )
        
        if check_response.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to query activation code")
        
        codes = check_response.json()
        
        if not codes or len(codes) == 0:
            return ActivateCodeResponse(
                success=False,
                message="激活码不存在"
            )
        
        code_data = codes[0]
        
        if code_data.get("is_used"):
            used_by = code_data.get("used_by")
            if used_by == user_id:
                return ActivateCodeResponse(
                    success=False,
                    message="该激活码已被您使用"
                )
            else:
                return ActivateCodeResponse(
                    success=False,
                    message="该激活码已被其他用户使用"
                )
        
        # 2. 获取当前用户积分（用于累加）
        profile_get_url = f"{supabase_url}/rest/v1/profiles"
        profile_get_response = requests.get(
            f"{profile_get_url}?id=eq.{user_id}&select=credits_balance",
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
                "Content-Type": "application/json",
            },
            timeout=10,
        )
        
        if profile_get_response.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to get user profile")
        
        profile_data = profile_get_response.json()
        current_credits = 0
        if profile_data and len(profile_data) > 0:
            current_credits = float(profile_data[0].get("credits_balance", 0) or 0)
        
        credits_granted = int(code_data.get("grant_credits", 0))
        new_credits = current_credits + credits_granted
        
        # 3. 更新激活码状态
        update_url = f"{supabase_url}/rest/v1/activation_codes"
        # 生成 UTC 时间戳，格式化为 ISO 8601（PostgreSQL timestamp with time zone 兼容）
        used_at = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        update_response = requests.patch(
            f"{update_url}?code=eq.{formatted_code}",
            json={
                "is_used": True,
                "used_by": user_id,
                "used_at": used_at,
            },
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            timeout=10,
        )
        
        if update_response.status_code not in [200, 204]:
            raise HTTPException(status_code=500, detail="Failed to update activation code")
        
        # 4. 更新用户状态为 active 并累加积分
        profile_update_url = f"{supabase_url}/rest/v1/profiles"
        profile_update_response = requests.patch(
            f"{profile_update_url}?id=eq.{user_id}",
            json={
                "status": "active",
                "credits_balance": new_credits,  # 累加积分
            },
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            timeout=10,
        )
        
        if profile_update_response.status_code not in [200, 204]:
            # 如果更新失败，回滚激活码状态
            requests.patch(
                f"{update_url}?code=eq.{formatted_code}",
                json={"is_used": False, "used_by": None, "used_at": None},
                headers={
                    "apikey": service_key,
                    "Authorization": f"Bearer {service_key}",
                    "Content-Type": "application/json",
                },
                timeout=10,
            )
            raise HTTPException(status_code=500, detail="Failed to update user profile")
        
        # 5. 记录积分变动到 credit_transactions 表
        try:
            transaction_id = str(uuid.uuid4())
            transaction_url = f"{supabase_url}/rest/v1/credit_transactions"
            transaction_response = requests.post(
                transaction_url,
                json={
                    "id": transaction_id,
                    "user_id": user_id,
                    "amount": credits_granted,  # 正数表示增加
                    "type": "recharge",  # 激活码激活属于充值类型
                    "description": f"Activation code activated: {formatted_code}",
                    "reference_id": None,  # 激活码 code 是 text 类型，不存储在 reference_id
                },
                headers={
                    "apikey": service_key,
                    "Authorization": f"Bearer {service_key}",
                    "Content-Type": "application/json",
                    "Prefer": "return=representation",
                },
                timeout=10,
            )
            
            # 如果插入失败，记录错误但不影响激活流程（因为积分已经更新）
            if transaction_response.status_code not in [200, 201]:
                print(f"[WARN] Failed to insert credit transaction: {transaction_response.text}")
        except Exception as e:
            # 记录积分变动失败不影响激活流程，只记录日志
            print(f"[WARN] Failed to record credit transaction: {str(e)}")
        
        return ActivateCodeResponse(
            success=True,
            message="激活成功！",
            credits_granted=credits_granted
        )

    except HTTPException:
        raise
    except requests.exceptions.Timeout:
        raise HTTPException(status_code=503, detail="Supabase service timeout")
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Failed to connect to Supabase: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


# ==================== Credits 查询接口 ====================


class CreditsBalanceResponse(BaseModel):
    """积分余额响应"""
    user_id: str
    credits_balance: float


class CreditTransaction(BaseModel):
    """单条积分交易"""
    id: str
    amount: float
    type: str
    description: Optional[str] = None
    reference_id: Optional[str] = None
    created_at: str


class CreditsTransactionsResponse(BaseModel):
    """积分交易记录响应"""
    user_id: str
    transactions: List[CreditTransaction]
    total: int


@router.get("/auth/credits/balance", response_model=CreditsBalanceResponse)
def get_credits_balance(
    authorization: str = Depends(get_authorization_header),
):
    """查询当前用户积分余额"""
    user_info = _verify_supabase_bearer(authorization)
    user_id = user_info.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid user token")

    supabase_url = _get_supabase_url().rstrip("/")
    service_key = _get_supabase_service_key()

    resp = requests.get(
        f"{supabase_url}/rest/v1/profiles?id=eq.{user_id}&select=credits_balance",
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
        },
        timeout=10,
    )
    if resp.status_code != 200:
        raise HTTPException(status_code=500, detail="Failed to query credits balance")

    rows = resp.json()
    balance = float(rows[0].get("credits_balance", 0) or 0) if rows else 0.0

    return CreditsBalanceResponse(user_id=user_id, credits_balance=balance)


@router.get("/auth/credits/transactions", response_model=CreditsTransactionsResponse)
def get_credits_transactions(
    authorization: str = Depends(get_authorization_header),
    limit: int = Query(default=50, ge=1, le=200, description="返回条数"),
    offset: int = Query(default=0, ge=0, description="偏移量"),
):
    """查询当前用户积分交易记录（按时间倒序）"""
    user_info = _verify_supabase_bearer(authorization)
    user_id = user_info.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid user token")

    supabase_url = _get_supabase_url().rstrip("/")
    service_key = _get_supabase_service_key()
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
        "Prefer": "count=exact",
    }

    resp = requests.get(
        f"{supabase_url}/rest/v1/credit_transactions"
        f"?user_id=eq.{user_id}"
        f"&select=id,amount,type,description,reference_id,created_at"
        f"&order=created_at.desc"
        f"&limit={limit}&offset={offset}",
        headers=headers,
        timeout=10,
    )
    if resp.status_code != 200:
        raise HTTPException(status_code=500, detail="Failed to query transactions")

    rows = resp.json()
    # Supabase 在 content-range header 中返回总数
    content_range = resp.headers.get("content-range", "")
    total = 0
    if "/" in content_range:
        try:
            total = int(content_range.split("/")[1])
        except (ValueError, IndexError):
            total = len(rows)

    transactions = [CreditTransaction(**row) for row in rows]
    return CreditsTransactionsResponse(
        user_id=user_id,
        transactions=transactions,
        total=total,
    )

