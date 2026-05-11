"""
Telegram Bot Webhook API

接收 Telegram 消息并触发远程任务。

设置步骤：
1. 创建 Bot: 与 @BotFather 对话，使用 /newbot 创建
2. 获取 Token: @BotFather 会返回 Bot Token
3. 设置 Webhook: 
   curl https://api.telegram.org/bot<TOKEN>/setWebhook?url=<YOUR_URL>/api/v1/channels/telegram/webhook
4. 配置环境变量:
   - TELEGRAM_BOT_TOKEN: Bot Token
   - TELEGRAM_WEBHOOK_SECRET: Webhook 密钥（可选，用于验证请求）
"""

import os
import hashlib
import hmac
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel

from app.services.channels import ChannelType
from app.services.channels.telegram_adapter import TelegramAdapter
from app.services.channels.manager import channel_manager, ChannelManager

router = APIRouter(prefix="/channels/telegram", tags=["Telegram"])


# ==================== 配置 ====================

def get_telegram_config() -> Dict[str, Any]:
    """获取 Telegram 配置"""
    return {
        "bot_token": os.getenv("TELEGRAM_BOT_TOKEN"),
        "webhook_secret": os.getenv("TELEGRAM_WEBHOOK_SECRET"),
        "allowed_users": os.getenv("TELEGRAM_ALLOWED_USERS", "").split(",") if os.getenv("TELEGRAM_ALLOWED_USERS") else [],
    }


def get_telegram_adapter() -> Optional[TelegramAdapter]:
    """获取或创建 Telegram 适配器"""
    adapter = channel_manager.get_adapter(ChannelType.TELEGRAM)
    if adapter:
        return adapter
    
    config = get_telegram_config()
    if not config.get("bot_token"):
        return None
    
    adapter = TelegramAdapter(config)
    channel_manager.register(adapter)
    return adapter


# ==================== 请求/响应模型 ====================

class TelegramUpdate(BaseModel):
    """Telegram Update 对象（简化版）"""
    update_id: int
    message: Optional[Dict[str, Any]] = None
    edited_message: Optional[Dict[str, Any]] = None
    callback_query: Optional[Dict[str, Any]] = None


class WebhookResponse(BaseModel):
    """Webhook 响应"""
    ok: bool
    message: str = ""


# ==================== API 端点 ====================

@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: Optional[str] = Header(None),
):
    """
    Telegram Bot Webhook
    
    接收 Telegram 更新并处理消息。
    """
    # 获取适配器
    adapter = get_telegram_adapter()
    if not adapter:
        raise HTTPException(
            status_code=503,
            detail="Telegram Bot 未配置，请设置 TELEGRAM_BOT_TOKEN 环境变量",
        )
    
    # 验证 Webhook 密钥（如果配置了）
    config = get_telegram_config()
    if config.get("webhook_secret"):
        if x_telegram_bot_api_secret_token != config["webhook_secret"]:
            raise HTTPException(status_code=401, detail="Invalid secret token")
    
    # 解析请求体
    try:
        raw_data = await request.json()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}")
    
    print(f"[Telegram Webhook] 收到更新: update_id={raw_data.get('update_id')}")
    
    try:
        # 处理消息
        response = await channel_manager.handle_message(
            ChannelType.TELEGRAM,
            raw_data,
        )
        
        if response:
            # 解析消息获取 chat_id
            message = await adapter.parse_message(raw_data)
            
            # 发送响应
            await adapter.send_response(
                message.channel_user,
                response,
                message.chat_id,
            )
        
        return {"ok": True}
    
    except Exception as e:
        print(f"[Telegram Webhook] 处理错误: {e}")
        import traceback
        traceback.print_exc()
        
        # Telegram 期望 2xx 响应，否则会重试
        return {"ok": False, "error": str(e)}


@router.get("/webhook/info")
async def get_webhook_info():
    """获取当前 Webhook 信息"""
    adapter = get_telegram_adapter()
    if not adapter:
        raise HTTPException(
            status_code=503,
            detail="Telegram Bot 未配置",
        )
    
    info = await adapter.get_webhook_info()
    return {"ok": True, "result": info}


@router.post("/webhook/setup")
async def setup_webhook(webhook_url: str):
    """
    设置 Telegram Webhook
    
    Args:
        webhook_url: Webhook URL（如 https://your-domain.com/api/v1/channels/telegram/webhook）
    """
    adapter = get_telegram_adapter()
    if not adapter:
        raise HTTPException(
            status_code=503,
            detail="Telegram Bot 未配置",
        )
    
    success = await adapter.setup_webhook(webhook_url)
    
    if success:
        return {"ok": True, "message": f"Webhook 已设置: {webhook_url}"}
    else:
        raise HTTPException(status_code=500, detail="设置 Webhook 失败")


@router.post("/webhook/delete")
async def delete_webhook():
    """删除 Telegram Webhook（切换到轮询模式）"""
    adapter = get_telegram_adapter()
    if not adapter:
        raise HTTPException(
            status_code=503,
            detail="Telegram Bot 未配置",
        )
    
    success = await adapter.delete_webhook()
    
    if success:
        return {"ok": True, "message": "Webhook 已删除"}
    else:
        raise HTTPException(status_code=500, detail="删除 Webhook 失败")


# ==================== 绑定管理 ====================

class BindingCodeRequest(BaseModel):
    """生成绑定码请求"""
    user_id: str
    expires_in_minutes: int = 10


class BindingCodeResponse(BaseModel):
    """绑定码响应"""
    code: str
    expires_in_minutes: int


@router.post("/binding-code", response_model=BindingCodeResponse)
async def generate_binding_code(request: BindingCodeRequest):
    """
    生成 Telegram 绑定码
    
    在电脑端调用此接口生成绑定码，然后用户在 Telegram 发送 /bind <code> 绑定账号。
    """
    code = ChannelManager.generate_binding_code(
        request.user_id,
        request.expires_in_minutes,
    )
    
    return BindingCodeResponse(
        code=code,
        expires_in_minutes=request.expires_in_minutes,
    )


@router.get("/binding-code/{code}/verify")
async def verify_binding_code(code: str):
    """验证绑定码"""
    user_id = ChannelManager.verify_binding_code(code)
    
    if user_id:
        return {"valid": True, "user_id": user_id}
    else:
        return {"valid": False}


# ==================== 测试端点 ====================

@router.post("/test/send")
async def test_send_message(chat_id: str, text: str):
    """
    测试发送消息
    
    用于调试，直接发送消息到指定 chat_id。
    """
    adapter = get_telegram_adapter()
    if not adapter:
        raise HTTPException(
            status_code=503,
            detail="Telegram Bot 未配置",
        )
    
    from app.services.channels.base import ChannelUser, ChannelResponse
    
    user = ChannelUser(
        channel_type=ChannelType.TELEGRAM,
        channel_user_id=chat_id,
    )
    
    response = ChannelResponse(text=text)
    
    message_id = await adapter.send_response(user, response, chat_id)
    
    return {"ok": True, "message_id": message_id}
