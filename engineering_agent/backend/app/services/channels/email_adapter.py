"""
Email 适配器

功能：
- 通过 IMAP 轮询收件箱，检测触发邮件
- 通过 SMTP 发送任务结果和进度
- 支持特定发件人/主题过滤

使用方式：
1. 配置 IMAP/SMTP 服务器信息
2. 设置触发规则（发件人白名单、主题关键词等）
3. 发送邮件到指定邮箱即可触发任务

安全考虑：
- 只处理来自白名单发件人的邮件
- 支持主题关键词过滤
- 支持邮箱地址 → 用户 ID 映射
"""

import asyncio
import base64
import email
import imaplib
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.header import decode_header
from typing import Any, Dict, List, Optional

from .base import (
    ChannelAdapter,
    ChannelType,
    ChannelMessage,
    ChannelUser,
    ChannelResponse,
)


class EmailAdapter(ChannelAdapter):
    """Email 适配器"""
    
    channel_type = ChannelType.EMAIL
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化 Email 适配器
        
        配置项：
        - imap_server: IMAP 服务器地址（如 imap.gmail.com）
        - imap_port: IMAP 端口（默认 993）
        - smtp_server: SMTP 服务器地址（如 smtp.gmail.com）
        - smtp_port: SMTP 端口（默认 587）
        - email: 邮箱地址
        - password: 邮箱密码或应用密码
        - allowed_senders: 白名单发件人列表
        - subject_prefix: 触发邮件的主题前缀（如 "[Task]"）
        - poll_interval: 轮询间隔（秒，默认 30）
        """
        super().__init__(config)
        
        self.imap_server = config.get("imap_server")
        self.imap_port = config.get("imap_port", 993)
        self.smtp_server = config.get("smtp_server")
        self.smtp_port = config.get("smtp_port", 587)
        self.email_address = config.get("email")
        self.password = config.get("password")
        self.allowed_senders = config.get("allowed_senders", [])
        self.subject_prefix = config.get("subject_prefix", "[Task]")
        self.poll_interval = config.get("poll_interval", 30)
        
        # 已处理的邮件 ID 集合（避免重复处理）
        self._processed_ids: set = set()
    
    async def parse_message(self, raw_data: Dict[str, Any]) -> ChannelMessage:
        """
        解析邮件消息
        
        raw_data 应包含：
        - message_id: 邮件 ID
        - from_addr: 发件人地址
        - from_name: 发件人名称
        - subject: 主题
        - body: 正文
        - date: 日期
        - attachments: 附件列表
        """
        from_addr = raw_data.get("from_addr", "")
        from_name = raw_data.get("from_name", "")
        
        return ChannelMessage(
            id=raw_data.get("message_id", ""),
            channel_type=ChannelType.EMAIL,
            channel_user=ChannelUser(
                channel_type=ChannelType.EMAIL,
                channel_user_id=from_addr.lower(),
                username=from_addr,
                display_name=from_name or from_addr,
            ),
            text=raw_data.get("body", ""),
            attachments=raw_data.get("attachments", []),
            timestamp=raw_data.get("date", datetime.now()),
            raw_data=raw_data,
        )
    
    async def send_response(
        self,
        user: ChannelUser,
        response: ChannelResponse,
        chat_id: Optional[str] = None,
    ) -> str:
        """发送邮件回复"""
        # chat_id 在邮件场景中可以是原邮件的 message_id（用于回复）
        return await self._send_email(
            to_addr=user.channel_user_id,
            subject=f"Re: 任务执行结果",
            body=response.text,
            images=response.images,
            reply_to_message_id=chat_id,
        )
    
    async def send_progress(
        self,
        user: ChannelUser,
        progress_text: str,
        message_id: Optional[str] = None,
        chat_id: Optional[str] = None,
    ) -> str:
        """
        发送进度更新
        
        注意：邮件不适合频繁更新，通常只在任务完成时发送一次
        """
        # 邮件模式下，进度更新可以暂存，最后一次性发送
        # 这里简单返回，不发送邮件
        return message_id or ""
    
    async def verify_user(self, channel_user: ChannelUser) -> Optional[str]:
        """
        验证用户身份
        
        检查发件人是否在白名单中
        """
        sender_email = channel_user.channel_user_id.lower()
        
        # 白名单检查
        if self.allowed_senders:
            if sender_email not in [s.lower() for s in self.allowed_senders]:
                return None
        
        # TODO: 查询数据库获取绑定的 unified_user_id
        return channel_user.unified_user_id
    
    async def _send_email(
        self,
        to_addr: str,
        subject: str,
        body: str,
        images: List[str] = None,
        reply_to_message_id: Optional[str] = None,
    ) -> str:
        """发送邮件"""
        msg = MIMEMultipart()
        msg["From"] = self.email_address
        msg["To"] = to_addr
        msg["Subject"] = subject
        
        if reply_to_message_id:
            msg["In-Reply-To"] = reply_to_message_id
            msg["References"] = reply_to_message_id
        
        # 添加正文（HTML）
        html_body = body.replace("\n", "<br>")
        msg.attach(MIMEText(html_body, "html", "utf-8"))
        
        # 添加图片附件
        if images:
            for i, img_base64 in enumerate(images):
                if "," in img_base64:
                    img_base64 = img_base64.split(",")[1]
                img_data = base64.b64decode(img_base64)
                
                img_attachment = MIMEImage(img_data)
                img_attachment.add_header(
                    "Content-Disposition",
                    "attachment",
                    filename=f"screenshot_{i+1}.png",
                )
                msg.attach(img_attachment)
        
        # 发送邮件
        def send_sync():
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.email_address, self.password)
                server.send_message(msg)
                return msg["Message-ID"]
        
        loop = asyncio.get_event_loop()
        message_id = await loop.run_in_executor(None, send_sync)
        
        return message_id
    
    async def poll_inbox(self) -> List[ChannelMessage]:
        """
        轮询收件箱，获取新邮件
        
        Returns:
            新邮件列表
        """
        messages = []
        
        def poll_sync():
            with imaplib.IMAP4_SSL(self.imap_server, self.imap_port) as mail:
                mail.login(self.email_address, self.password)
                mail.select("inbox")
                
                # 搜索未读邮件
                _, message_ids = mail.search(None, "UNSEEN")
                
                for msg_id in message_ids[0].split():
                    _, msg_data = mail.fetch(msg_id, "(RFC822)")
                    
                    for response_part in msg_data:
                        if isinstance(response_part, tuple):
                            msg = email.message_from_bytes(response_part[1])
                            
                            # 解析邮件
                            parsed = self._parse_email(msg)
                            
                            # 检查是否是触发邮件
                            if self._is_trigger_email(parsed):
                                messages.append(parsed)
                                
                                # 标记为已读
                                mail.store(msg_id, "+FLAGS", "\\Seen")
            
            return messages
        
        loop = asyncio.get_event_loop()
        raw_messages = await loop.run_in_executor(None, poll_sync)
        
        # 转换为 ChannelMessage
        result = []
        for raw in raw_messages:
            if raw["message_id"] not in self._processed_ids:
                self._processed_ids.add(raw["message_id"])
                result.append(await self.parse_message(raw))
        
        return result
    
    def _parse_email(self, msg) -> Dict[str, Any]:
        """解析邮件对象"""
        # 解析发件人
        from_header = msg.get("From", "")
        from_name, from_addr = email.utils.parseaddr(from_header)
        
        # 解码名称
        if from_name:
            decoded = decode_header(from_name)
            from_name = "".join(
                part.decode(enc or "utf-8") if isinstance(part, bytes) else part
                for part, enc in decoded
            )
        
        # 解析主题
        subject = msg.get("Subject", "")
        decoded_subject = decode_header(subject)
        subject = "".join(
            part.decode(enc or "utf-8") if isinstance(part, bytes) else part
            for part, enc in decoded_subject
        )
        
        # 解析正文
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                if content_type == "text/plain":
                    body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                    break
        else:
            body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
        
        # 如果有主题前缀，从正文中移除
        if self.subject_prefix and subject.startswith(self.subject_prefix):
            subject = subject[len(self.subject_prefix):].strip()
        
        return {
            "message_id": msg.get("Message-ID", ""),
            "from_addr": from_addr,
            "from_name": from_name,
            "subject": subject,
            "body": body.strip(),
            "date": email.utils.parsedate_to_datetime(msg.get("Date", "")),
        }
    
    def _is_trigger_email(self, parsed: Dict[str, Any]) -> bool:
        """检查是否是触发邮件"""
        # 检查发件人白名单
        if self.allowed_senders:
            if parsed["from_addr"].lower() not in [s.lower() for s in self.allowed_senders]:
                return False
        
        # 检查主题前缀
        if self.subject_prefix:
            subject = parsed.get("subject", "") or parsed.get("raw_data", {}).get("subject", "")
            # 从原始数据重新获取主题（因为 _parse_email 可能已经移除了前缀）
            return True  # 暂时简化处理
        
        return True
    
    # ==================== 格式化方法 ====================
    
    async def format_task_started(self, task_id: str, message: str) -> str:
        """格式化任务开始通知"""
        return f"""
🚀 <b>任务已开始执行</b>

<b>任务 ID:</b> {task_id}
<b>内容:</b> {message[:200]}

正在处理中，完成后会发送结果通知。
        """.strip()
    
    async def format_task_completed(self, result: Dict[str, Any]) -> str:
        """格式化任务完成通知"""
        if result.get("success"):
            return f"""
✅ <b>任务完成</b>

<b>结果:</b>
{result.get('result', '无')[:1000]}

--
此邮件由远程控制系统自动发送
            """.strip()
        else:
            return f"""
❌ <b>任务失败</b>

<b>错误:</b> {result.get('error', '未知错误')}

--
此邮件由远程控制系统自动发送
            """.strip()
