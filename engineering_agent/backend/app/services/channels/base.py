"""
渠道适配器抽象基类

所有渠道（Telegram、Email、Discord 等）都需要实现这个接口。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, AsyncIterator


class ChannelType(str, Enum):
    """支持的渠道类型"""
    WEB = "web"           # 现有 Web 前端
    TELEGRAM = "telegram"
    EMAIL = "email"
    DISCORD = "discord"
    SLACK = "slack"
    WECHAT = "wechat"
    WEBHOOK = "webhook"   # 通用 Webhook


@dataclass
class ChannelUser:
    """渠道用户信息"""
    channel_type: ChannelType
    channel_user_id: str          # 渠道内的用户 ID（如 Telegram user_id）
    unified_user_id: Optional[str] = None  # 映射到的统一用户 ID
    
    # 用户信息（可选）
    username: Optional[str] = None
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    
    # 渠道特定数据
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ChannelMessage:
    """渠道消息（统一格式）"""
    id: str                       # 消息 ID
    channel_type: ChannelType
    channel_user: ChannelUser
    
    # 消息内容
    text: str                     # 文本内容
    attachments: List[Dict[str, Any]] = field(default_factory=list)  # 附件（图片、文件等）
    
    # 上下文
    reply_to_message_id: Optional[str] = None  # 回复的消息 ID
    chat_id: Optional[str] = None              # 群聊/频道 ID
    
    # 元数据
    timestamp: datetime = field(default_factory=datetime.now)
    raw_data: Dict[str, Any] = field(default_factory=dict)  # 原始消息数据


@dataclass
class ChannelResponse:
    """发送给渠道的响应"""
    text: str
    
    # 可选内容
    images: List[str] = field(default_factory=list)      # Base64 图片
    files: List[Dict[str, Any]] = field(default_factory=list)  # 文件
    
    # 消息选项
    reply_to_message_id: Optional[str] = None
    parse_mode: Optional[str] = None  # "markdown", "html" 等
    
    # 交互组件（按钮、快捷回复等）
    buttons: List[Dict[str, str]] = field(default_factory=list)


class ChannelAdapter(ABC):
    """
    渠道适配器抽象基类
    
    每个渠道需要实现以下方法：
    1. parse_message: 解析渠道原始消息 → ChannelMessage
    2. send_response: 发送响应到渠道
    3. send_progress: 发送进度更新（流式）
    4. handle_callback: 处理回调（如按钮点击）
    5. verify_user: 验证用户身份并映射到统一用户 ID
    """
    
    channel_type: ChannelType
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化适配器
        
        Args:
            config: 渠道配置（API Token、密钥等）
        """
        self.config = config
    
    # ==================== 抽象方法（必须实现）====================
    
    @abstractmethod
    async def parse_message(self, raw_data: Dict[str, Any]) -> ChannelMessage:
        """
        解析渠道原始消息
        
        Args:
            raw_data: 渠道原始消息（如 Telegram Update）
        
        Returns:
            标准化的 ChannelMessage
        """
        pass
    
    @abstractmethod
    async def send_response(
        self,
        user: ChannelUser,
        response: ChannelResponse,
        chat_id: Optional[str] = None,
    ) -> str:
        """
        发送响应到渠道
        
        Args:
            user: 目标用户
            response: 响应内容
            chat_id: 聊天 ID（群聊时必需）
        
        Returns:
            发送的消息 ID
        """
        pass
    
    @abstractmethod
    async def send_progress(
        self,
        user: ChannelUser,
        progress_text: str,
        message_id: Optional[str] = None,
        chat_id: Optional[str] = None,
    ) -> str:
        """
        发送/更新进度消息
        
        Args:
            user: 目标用户
            progress_text: 进度文本
            message_id: 要更新的消息 ID（如果是更新现有消息）
            chat_id: 聊天 ID
        
        Returns:
            消息 ID
        """
        pass
    
    @abstractmethod
    async def verify_user(self, channel_user: ChannelUser) -> Optional[str]:
        """
        验证用户身份，返回统一用户 ID
        
        流程：
        1. 检查 channel_user_mapping 表
        2. 如果未绑定，返回 None（需要用户先绑定）
        3. 如果已绑定，返回 unified_user_id
        
        Args:
            channel_user: 渠道用户
        
        Returns:
            统一用户 ID，或 None（未绑定）
        """
        pass
    
    # ==================== 可选方法（有默认实现）====================
    
    async def handle_callback(
        self,
        callback_data: str,
        user: ChannelUser,
        message_id: str,
    ) -> None:
        """
        处理回调（如按钮点击）
        
        Args:
            callback_data: 回调数据
            user: 用户
            message_id: 关联的消息 ID
        """
        pass
    
    async def send_typing_indicator(
        self,
        user: ChannelUser,
        chat_id: Optional[str] = None,
    ) -> None:
        """发送"正在输入"指示器"""
        pass
    
    async def send_screenshot(
        self,
        user: ChannelUser,
        screenshot_base64: str,
        caption: Optional[str] = None,
        chat_id: Optional[str] = None,
    ) -> str:
        """
        发送截图
        
        Args:
            user: 目标用户
            screenshot_base64: Base64 编码的截图
            caption: 图片说明
            chat_id: 聊天 ID
        
        Returns:
            消息 ID
        """
        # 默认实现：使用 send_response 发送图片
        response = ChannelResponse(
            text=caption or "📸 截图",
            images=[screenshot_base64],
        )
        return await self.send_response(user, response, chat_id)
    
    async def format_task_started(self, task_id: str, message: str) -> str:
        """格式化"任务开始"通知"""
        return f"🚀 任务已开始执行\n\n📝 {message[:100]}..."
    
    async def format_task_progress(self, progress: Dict[str, Any]) -> str:
        """格式化任务进度"""
        event_type = progress.get("type", "unknown")
        
        if event_type == "cua_start":
            return "🔄 开始执行操作..."
        elif event_type == "cua_update":
            action = progress.get("action", {})
            return f"⚡ 执行: {action.get('type', 'action')}"
        elif event_type == "node_start":
            node_name = progress.get("node_name", "节点")
            return f"📍 {node_name}"
        elif event_type == "text":
            return progress.get("delta", "")
        else:
            return ""
    
    async def format_task_completed(self, result: Dict[str, Any]) -> str:
        """格式化"任务完成"通知"""
        if result.get("success"):
            return f"✅ 任务完成！\n\n{result.get('result', '')[:500]}"
        else:
            return f"❌ 任务失败\n\n错误: {result.get('error', '未知错误')}"
    
    # ==================== 工具方法 ====================
    
    def is_command(self, text: str) -> bool:
        """检查是否是命令（如 /start）"""
        return text.startswith("/")
    
    def parse_command(self, text: str) -> tuple[str, str]:
        """
        解析命令
        
        Returns:
            (command, args) - 如 ("/bind", "abc123")
        """
        parts = text.strip().split(maxsplit=1)
        command = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""
        return command, args
