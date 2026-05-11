"""
多渠道远程控制系统

支持的渠道：
- Telegram Bot
- Email (IMAP/SMTP)
- Discord Bot
- Slack Bot
- 通用 Webhook

设计理念：
- 渠道适配器模式：各渠道实现统一接口
- 与现有 remote.py 解耦：复用核心任务执行逻辑
- 异步通知机制：任务进度推送回各渠道
"""

from .base import ChannelAdapter, ChannelType, ChannelMessage, ChannelUser
from .manager import ChannelManager

__all__ = [
    "ChannelAdapter",
    "ChannelType",
    "ChannelMessage",
    "ChannelUser",
    "ChannelManager",
]
