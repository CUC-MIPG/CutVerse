"""
渠道管理器

统一管理所有渠道适配器，负责：
1. 渠道注册和初始化
2. 消息路由（根据渠道类型分发）
3. 用户身份映射（channel_user_id → unified_user_id）
4. 任务提交和结果通知
"""

import asyncio
import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Type

from .base import (
    ChannelAdapter,
    ChannelType,
    ChannelMessage,
    ChannelUser,
    ChannelResponse,
)


# 用户映射存储（生产环境应使用数据库）
channel_user_mappings: Dict[str, Dict[str, str]] = {}
# 格式: { "telegram:123456": "unified-user-id", "email:test@example.com": "unified-user-id" }

# 绑定码存储（临时，用于绑定流程）
binding_codes: Dict[str, Dict[str, Any]] = {}
# 格式: { "ABC123": { "unified_user_id": "xxx", "created_at": datetime, "expires_at": datetime } }


class ChannelManager:
    """
    渠道管理器
    
    使用方式：
    ```python
    manager = ChannelManager()
    
    # 注册渠道
    manager.register(TelegramAdapter({"bot_token": "xxx"}))
    manager.register(EmailAdapter({...}))
    
    # 处理消息
    await manager.handle_message(channel_type, raw_data)
    ```
    """
    
    def __init__(self):
        self.adapters: Dict[ChannelType, ChannelAdapter] = {}
        
        # 任务回调（用于接收任务进度）
        self._task_callbacks: Dict[str, Dict[str, Any]] = {}
    
    def register(self, adapter: ChannelAdapter) -> None:
        """注册渠道适配器"""
        self.adapters[adapter.channel_type] = adapter
        print(f"[ChannelManager] 注册渠道: {adapter.channel_type.value}")
    
    def get_adapter(self, channel_type: ChannelType) -> Optional[ChannelAdapter]:
        """获取渠道适配器"""
        return self.adapters.get(channel_type)
    
    async def handle_message(
        self,
        channel_type: ChannelType,
        raw_data: Dict[str, Any],
    ) -> Optional[ChannelResponse]:
        """
        处理渠道消息
        
        流程：
        1. 解析消息
        2. 验证用户身份
        3. 检查是否是命令
        4. 提交任务
        5. 返回响应
        """
        adapter = self.get_adapter(channel_type)
        if not adapter:
            raise ValueError(f"未注册的渠道类型: {channel_type}")
        
        # 1. 解析消息
        message = await adapter.parse_message(raw_data)
        print(f"[ChannelManager] 收到消息: channel={channel_type.value}, user={message.channel_user.channel_user_id}")
        
        # 2. 检查是否是命令
        if adapter.is_command(message.text):
            command, args = adapter.parse_command(message.text)
            
            # 处理绑定命令
            if command == "/bind":
                return await self._handle_bind(adapter, message, args)
            
            # 其他命令交给适配器处理
            if hasattr(adapter, "handle_command"):
                response = await adapter.handle_command(command, args, message)
                if response:
                    return response
        
        # 3. 验证用户身份
        unified_user_id = await self._get_unified_user_id(message.channel_user)
        
        if not unified_user_id:
            # 用户未绑定
            return ChannelResponse(
                text=(
                    "❌ 你还没有绑定账号\n\n"
                    "请先在电脑端获取绑定码，然后发送:\n"
                    "/bind <绑定码>"
                ),
            )
        
        # 4. 发送"正在输入"指示器
        await adapter.send_typing_indicator(message.channel_user, message.chat_id)
        
        # 5. 提交任务
        task_id = await self._submit_task(
            unified_user_id=unified_user_id,
            message=message.text,
            channel_type=channel_type,
            channel_user=message.channel_user,
            chat_id=message.chat_id,
        )
        
        if not task_id:
            return ChannelResponse(
                text="❌ 任务提交失败，请稍后重试",
            )
        
        # 6. 返回确认消息
        return ChannelResponse(
            text=f"🚀 任务已提交，正在执行...\n\n📝 {message.text[:100]}",
        )
    
    async def _handle_bind(
        self,
        adapter: ChannelAdapter,
        message: ChannelMessage,
        code: str,
    ) -> ChannelResponse:
        """处理绑定命令"""
        if not code:
            return ChannelResponse(
                text="❌ 请提供绑定码\n\n用法: /bind <绑定码>",
            )
        
        code = code.strip().upper()
        
        # 检查绑定码是否有效
        if code not in binding_codes:
            return ChannelResponse(
                text="❌ 绑定码无效或已过期\n\n请在电脑端重新生成绑定码",
            )
        
        binding_info = binding_codes[code]
        
        # 检查是否过期
        if datetime.now() > binding_info["expires_at"]:
            del binding_codes[code]
            return ChannelResponse(
                text="❌ 绑定码已过期\n\n请在电脑端重新生成绑定码",
            )
        
        # 创建映射
        unified_user_id = binding_info["unified_user_id"]
        mapping_key = f"{message.channel_user.channel_type.value}:{message.channel_user.channel_user_id}"
        channel_user_mappings[mapping_key] = unified_user_id
        
        # 删除已使用的绑定码
        del binding_codes[code]
        
        return ChannelResponse(
            text=(
                "✅ 绑定成功！\n\n"
                "现在你可以直接发送消息来远程控制电脑了。\n\n"
                "例如:\n"
                "• 打开浏览器搜索天气\n"
                "• 截个屏\n"
                "• 打开微信"
            ),
        )
    
    async def _get_unified_user_id(self, channel_user: ChannelUser) -> Optional[str]:
        """获取统一用户 ID"""
        # 如果已经有 unified_user_id，直接返回
        if channel_user.unified_user_id:
            return channel_user.unified_user_id
        
        # 从映射表查找
        mapping_key = f"{channel_user.channel_type.value}:{channel_user.channel_user_id}"
        return channel_user_mappings.get(mapping_key)
    
    async def _submit_task(
        self,
        unified_user_id: str,
        message: str,
        channel_type: ChannelType,
        channel_user: ChannelUser,
        chat_id: Optional[str] = None,
    ) -> Optional[str]:
        """
        提交任务到远程任务系统
        
        复用现有的 remote.py 逻辑
        """
        # 导入远程任务模块（避免循环导入）
        from app.api.v1.endpoints.remote import (
            task_queues,
            task_states,
            get_pc_status,
            is_pc_online,
        )
        
        # 检查 PC 是否在线
        if not is_pc_online(unified_user_id):
            adapter = self.get_adapter(channel_type)
            if adapter:
                await adapter.send_response(
                    channel_user,
                    ChannelResponse(text="❌ 电脑离线，请确保电脑上的软件正在运行"),
                    chat_id,
                )
            return None
        
        # 创建任务
        task_id = str(uuid.uuid4())
        task = {
            "task_id": task_id,
            "message": message,
            "user_id": unified_user_id,
            "source": channel_type.value,
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "channel_type": channel_type.value,
            "channel_user_id": channel_user.channel_user_id,
            "chat_id": chat_id,
        }
        
        task_queues[unified_user_id].append(task)
        task_states[task_id] = {"streaming": False, "completed": False}
        
        # 保存回调信息（用于发送结果）
        self._task_callbacks[task_id] = {
            "channel_type": channel_type,
            "channel_user": channel_user,
            "chat_id": chat_id,
        }
        
        print(f"[ChannelManager] 任务已创建: {task_id}")
        
        return task_id
    
    async def notify_task_progress(
        self,
        task_id: str,
        event: Dict[str, Any],
    ) -> None:
        """
        通知任务进度
        
        当 WorkflowExecutor 产生事件时调用
        """
        callback_info = self._task_callbacks.get(task_id)
        if not callback_info:
            return
        
        channel_type = callback_info["channel_type"]
        channel_user = callback_info["channel_user"]
        chat_id = callback_info["chat_id"]
        
        adapter = self.get_adapter(channel_type)
        if not adapter:
            return
        
        # 格式化进度
        progress_text = await adapter.format_task_progress(event)
        if progress_text:
            await adapter.send_progress(
                channel_user,
                progress_text,
                chat_id=chat_id,
            )
    
    async def notify_task_completed(
        self,
        task_id: str,
        result: Dict[str, Any],
    ) -> None:
        """
        通知任务完成
        
        当任务执行完成时调用
        """
        callback_info = self._task_callbacks.get(task_id)
        if not callback_info:
            return
        
        channel_type = callback_info["channel_type"]
        channel_user = callback_info["channel_user"]
        chat_id = callback_info["chat_id"]
        
        adapter = self.get_adapter(channel_type)
        if not adapter:
            return
        
        # 格式化结果
        result_text = await adapter.format_task_completed(result)
        
        # 发送结果
        response = ChannelResponse(
            text=result_text,
            images=([result["screenshot"]] if result.get("screenshot") else []),
        )
        
        await adapter.send_response(channel_user, response, chat_id)
        
        # 清理回调信息
        del self._task_callbacks[task_id]
    
    # ==================== 绑定码管理 ====================
    
    @staticmethod
    def generate_binding_code(unified_user_id: str, expires_in_minutes: int = 10) -> str:
        """
        生成绑定码
        
        在电脑端调用，生成一个临时绑定码供用户在其他渠道使用
        """
        import random
        import string
        from datetime import timedelta
        
        # 生成 6 位大写字母数字混合码
        code = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        binding_codes[code] = {
            "unified_user_id": unified_user_id,
            "created_at": datetime.now(),
            "expires_at": datetime.now() + timedelta(minutes=expires_in_minutes),
        }
        
        return code
    
    @staticmethod
    def verify_binding_code(code: str) -> Optional[str]:
        """验证绑定码，返回 unified_user_id"""
        code = code.strip().upper()
        
        if code not in binding_codes:
            return None
        
        binding_info = binding_codes[code]
        
        if datetime.now() > binding_info["expires_at"]:
            del binding_codes[code]
            return None
        
        return binding_info["unified_user_id"]


# 全局单例
channel_manager = ChannelManager()
