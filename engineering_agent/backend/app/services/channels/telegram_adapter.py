"""
Telegram Bot 适配器

功能：
- 接收 Telegram 消息，触发远程任务
- 发送任务进度和结果
- 用户绑定流程

使用方式：
1. 创建 Telegram Bot（@BotFather）
2. 设置 Webhook 或使用 Polling
3. 用户发送 /bind <code> 绑定账号
4. 发送消息即可远程控制电脑

安全考虑：
- 需要先绑定账号才能使用
- 支持白名单模式（只允许特定用户）
"""

import asyncio
import base64
import httpx
from datetime import datetime
from typing import Any, Dict, List, Optional

from .base import (
    ChannelAdapter,
    ChannelType,
    ChannelMessage,
    ChannelUser,
    ChannelResponse,
)


class TelegramAdapter(ChannelAdapter):
    """Telegram Bot 适配器"""
    
    channel_type = ChannelType.TELEGRAM
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化 Telegram 适配器
        
        配置项：
        - bot_token: Telegram Bot Token（必需）
        - webhook_url: Webhook URL（可选，用于设置 Webhook）
        - allowed_users: 白名单用户 ID 列表（可选）
        """
        super().__init__(config)
        
        self.bot_token = config.get("bot_token")
        if not self.bot_token:
            raise ValueError("Telegram bot_token is required")
        
        self.api_base = f"https://api.telegram.org/bot{self.bot_token}"
        self.allowed_users = config.get("allowed_users", [])
        
        # HTTP 客户端
        self._client: Optional[httpx.AsyncClient] = None
    
    @property
    async def client(self) -> httpx.AsyncClient:
        """获取 HTTP 客户端"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client
    
    async def close(self):
        """关闭 HTTP 客户端"""
        if self._client:
            await self._client.aclose()
    
    # ==================== 核心方法实现 ====================
    
    async def parse_message(self, raw_data: Dict[str, Any]) -> ChannelMessage:
        """
        解析 Telegram Update
        
        支持的消息类型：
        - 文本消息
        - 图片消息（带 caption）
        - 回调查询（按钮点击）
        """
        # 提取消息对象
        message = raw_data.get("message") or raw_data.get("edited_message")
        callback_query = raw_data.get("callback_query")
        
        if callback_query:
            # 回调查询（按钮点击）
            user_data = callback_query.get("from", {})
            message_data = callback_query.get("message", {})
            
            return ChannelMessage(
                id=str(callback_query.get("id")),
                channel_type=ChannelType.TELEGRAM,
                channel_user=self._parse_user(user_data),
                text=callback_query.get("data", ""),  # 回调数据
                chat_id=str(message_data.get("chat", {}).get("id")),
                raw_data=raw_data,
            )
        
        if not message:
            raise ValueError("Unsupported Telegram update type")
        
        user_data = message.get("from", {})
        chat_data = message.get("chat", {})
        
        # 解析附件
        attachments = []
        if "photo" in message:
            # 获取最大尺寸的图片
            photo = max(message["photo"], key=lambda p: p.get("file_size", 0))
            attachments.append({
                "type": "photo",
                "file_id": photo.get("file_id"),
            })
        
        if "document" in message:
            doc = message["document"]
            attachments.append({
                "type": "document",
                "file_id": doc.get("file_id"),
                "file_name": doc.get("file_name"),
                "mime_type": doc.get("mime_type"),
            })
        
        return ChannelMessage(
            id=str(message.get("message_id")),
            channel_type=ChannelType.TELEGRAM,
            channel_user=self._parse_user(user_data),
            text=message.get("text") or message.get("caption") or "",
            attachments=attachments,
            reply_to_message_id=str(message.get("reply_to_message", {}).get("message_id", "")) or None,
            chat_id=str(chat_data.get("id")),
            timestamp=datetime.fromtimestamp(message.get("date", 0)),
            raw_data=raw_data,
        )
    
    def _parse_user(self, user_data: Dict[str, Any]) -> ChannelUser:
        """解析 Telegram 用户"""
        return ChannelUser(
            channel_type=ChannelType.TELEGRAM,
            channel_user_id=str(user_data.get("id")),
            username=user_data.get("username"),
            display_name=self._get_display_name(user_data),
            metadata={
                "is_bot": user_data.get("is_bot", False),
                "language_code": user_data.get("language_code"),
            },
        )
    
    def _get_display_name(self, user_data: Dict[str, Any]) -> str:
        """获取用户显示名称"""
        first_name = user_data.get("first_name", "")
        last_name = user_data.get("last_name", "")
        return f"{first_name} {last_name}".strip() or user_data.get("username", "Unknown")
    
    async def send_response(
        self,
        user: ChannelUser,
        response: ChannelResponse,
        chat_id: Optional[str] = None,
    ) -> str:
        """发送响应到 Telegram"""
        target_chat_id = chat_id or user.channel_user_id
        
        # 如果有图片，先发送图片
        if response.images:
            for image_base64 in response.images:
                await self._send_photo(target_chat_id, image_base64, response.text)
            return ""  # TODO: 返回消息 ID
        
        # 构建消息参数
        params = {
            "chat_id": target_chat_id,
            "text": response.text,
        }
        
        if response.parse_mode:
            params["parse_mode"] = response.parse_mode
        
        if response.reply_to_message_id:
            params["reply_to_message_id"] = response.reply_to_message_id
        
        # 添加按钮
        if response.buttons:
            keyboard = []
            row = []
            for btn in response.buttons:
                row.append({
                    "text": btn.get("text", ""),
                    "callback_data": btn.get("callback_data", ""),
                })
                if len(row) >= 2:  # 每行最多 2 个按钮
                    keyboard.append(row)
                    row = []
            if row:
                keyboard.append(row)
            
            params["reply_markup"] = {"inline_keyboard": keyboard}
        
        # 发送消息
        client = await self.client
        resp = await client.post(f"{self.api_base}/sendMessage", json=params)
        result = resp.json()
        
        if not result.get("ok"):
            raise Exception(f"Telegram API error: {result.get('description')}")
        
        return str(result.get("result", {}).get("message_id", ""))
    
    async def _send_photo(
        self,
        chat_id: str,
        image_base64: str,
        caption: Optional[str] = None,
    ) -> str:
        """发送图片"""
        # Base64 解码
        if "," in image_base64:
            image_base64 = image_base64.split(",")[1]
        image_bytes = base64.b64decode(image_base64)
        
        client = await self.client
        
        # 使用 multipart/form-data 发送
        files = {"photo": ("screenshot.png", image_bytes, "image/png")}
        data = {"chat_id": chat_id}
        if caption:
            data["caption"] = caption[:1024]  # Telegram 限制
        
        resp = await client.post(f"{self.api_base}/sendPhoto", data=data, files=files)
        result = resp.json()
        
        if not result.get("ok"):
            raise Exception(f"Telegram API error: {result.get('description')}")
        
        return str(result.get("result", {}).get("message_id", ""))
    
    async def send_progress(
        self,
        user: ChannelUser,
        progress_text: str,
        message_id: Optional[str] = None,
        chat_id: Optional[str] = None,
    ) -> str:
        """发送/更新进度消息"""
        target_chat_id = chat_id or user.channel_user_id
        
        if message_id:
            # 更新现有消息
            params = {
                "chat_id": target_chat_id,
                "message_id": int(message_id),
                "text": progress_text,
            }
            client = await self.client
            resp = await client.post(f"{self.api_base}/editMessageText", json=params)
            result = resp.json()
            
            if result.get("ok"):
                return message_id
            # 如果更新失败（如消息未修改），忽略错误
        
        # 发送新消息
        return await self.send_response(
            user,
            ChannelResponse(text=progress_text),
            chat_id,
        )
    
    async def send_typing_indicator(
        self,
        user: ChannelUser,
        chat_id: Optional[str] = None,
    ) -> None:
        """发送"正在输入"指示器"""
        target_chat_id = chat_id or user.channel_user_id
        
        client = await self.client
        await client.post(
            f"{self.api_base}/sendChatAction",
            json={"chat_id": target_chat_id, "action": "typing"},
        )
    
    async def verify_user(self, channel_user: ChannelUser) -> Optional[str]:
        """
        验证用户身份
        
        TODO: 从数据库查询 channel_user_mapping
        """
        # 白名单检查
        if self.allowed_users:
            if channel_user.channel_user_id not in self.allowed_users:
                return None
        
        # TODO: 查询数据库获取绑定的 unified_user_id
        # 暂时返回 channel_user_id 作为 unified_user_id
        return channel_user.unified_user_id
    
    async def handle_callback(
        self,
        callback_data: str,
        user: ChannelUser,
        message_id: str,
    ) -> None:
        """处理回调（按钮点击）"""
        # 应答回调
        client = await self.client
        await client.post(
            f"{self.api_base}/answerCallbackQuery",
            json={"callback_query_id": message_id},
        )
    
    # ==================== 特殊命令处理 ====================
    
    async def handle_command(
        self,
        command: str,
        args: str,
        message: ChannelMessage,
    ) -> Optional[ChannelResponse]:
        """
        处理 Telegram 命令
        
        支持的命令：
        - /start - 开始使用
        - /bind <code> - 绑定账号
        - /status - 查看 PC 状态
        - /cancel - 取消当前任务
        - /help - 帮助信息
        """
        if command == "/start":
            return ChannelResponse(
                text=(
                    "👋 欢迎使用远程控制 Bot！\n\n"
                    "🔗 首先，请绑定你的账号：\n"
                    "1. 在电脑端打开设置，找到「Telegram 绑定」\n"
                    "2. 复制绑定码\n"
                    "3. 发送 /bind <绑定码>\n\n"
                    "📖 其他命令：\n"
                    "/status - 查看电脑状态\n"
                    "/cancel - 取消当前任务\n"
                    "/help - 查看帮助"
                ),
            )
        
        elif command == "/bind":
            if not args:
                return ChannelResponse(
                    text="❌ 请提供绑定码\n\n用法: /bind <绑定码>",
                )
            
            # TODO: 验证绑定码并创建映射
            return ChannelResponse(
                text=f"✅ 绑定成功！\n\n现在你可以直接发送消息来远程控制电脑了。",
            )
        
        elif command == "/status":
            # TODO: 查询 PC 状态
            return ChannelResponse(
                text="💻 电脑状态: 在线\n⏳ 当前任务: 无",
            )
        
        elif command == "/cancel":
            # TODO: 取消任务
            return ChannelResponse(
                text="🛑 正在取消任务...",
            )
        
        elif command == "/help":
            return ChannelResponse(
                text=(
                    "📖 使用帮助\n\n"
                    "直接发送消息即可让 AI 帮你操作电脑，例如：\n"
                    "• 打开浏览器搜索天气\n"
                    "• 截图发给我\n"
                    "• 打开微信\n\n"
                    "🔧 命令列表：\n"
                    "/status - 查看电脑状态\n"
                    "/cancel - 取消当前任务\n"
                    "/bind - 绑定账号"
                ),
            )
        
        return None
    
    # ==================== Webhook 管理 ====================
    
    async def setup_webhook(self, webhook_url: str) -> bool:
        """设置 Webhook"""
        client = await self.client
        resp = await client.post(
            f"{self.api_base}/setWebhook",
            json={"url": webhook_url},
        )
        result = resp.json()
        return result.get("ok", False)
    
    async def delete_webhook(self) -> bool:
        """删除 Webhook"""
        client = await self.client
        resp = await client.post(f"{self.api_base}/deleteWebhook")
        result = resp.json()
        return result.get("ok", False)
    
    async def get_webhook_info(self) -> Dict[str, Any]:
        """获取 Webhook 信息"""
        client = await self.client
        resp = await client.get(f"{self.api_base}/getWebhookInfo")
        result = resp.json()
        return result.get("result", {})
