"""
多渠道 API 端点

支持的渠道：
- Telegram Bot Webhook
- Email 轮询（通过定时任务）
- 通用 Webhook
"""

from .telegram import router as telegram_router
from .webhook import router as webhook_router

__all__ = ["telegram_router", "webhook_router"]
