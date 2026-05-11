"""图片描述生成模块

负责：
1. 调用 VLM（多模态大模型）生成图片描述
2. 缓存管理（支持 SQLite/Supabase/Redis）
3. 拒绝语句检测和替换
"""
import os
import base64
import hashlib
import logging
from typing import Optional

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)

# 拒绝语句模式（用于检测和替换安全策略触发的回复）
REFUSAL_PATTERNS = [
    "无法识别这张图片中的人物",
    "无法识别图片中的人物",
    "无法识别这张图片中的角色",
    "无法识别图片中的角色",
    "我不能识别这张图片中的人物",
    "我不能识别图片中的人物",
    "I can't identify the person in the image",
    "I cannot identify",
    "抱歉，我无法识别",
    "抱歉，无法识别",
]


def normalize_caption(caption: str, fallback: str) -> str:
    """检测并替换拒绝语句，确保返回有用的描述
    
    Args:
        caption: 原始 caption 文本
        fallback: 如果检测到拒绝语句，使用的兜底描述
    
    Returns:
        清理后的 caption 文本
    """
    if not caption:
        return fallback
    
    caption_lower = caption.lower()
    for pattern in REFUSAL_PATTERNS:
        if pattern.lower() in caption_lower:
            logger.warning(f"[IMAGE] 检测到拒绝语句，使用兜底描述: {caption[:50]!r}")
            return fallback
    
    return caption


def _compute_hash(img_bytes: bytes, model: str) -> str:
    """计算图片内容的 hash（用于缓存 key）"""
    m = hashlib.sha256()
    m.update(img_bytes)
    m.update(model.encode('utf-8'))
    return m.hexdigest()


def _get_caption_cache():
    """获取 caption 缓存实例"""
    try:
        from ..cache import get_caption_cache
        return get_caption_cache()
    except ImportError:
        logger.warning("无法加载缓存模块，缓存功能禁用")
        return None


def generate_image_caption_with_vlm(
    img_bytes: bytes,
    file_path: str | None = None,
    api_key: str | None = None,
    model: str = "gpt-5.1-mini",
) -> str:
    """调用多模态模型（例如 gpt-5.1-mini / gpt-5.1）生成图片描述。
    
    Args:
        img_bytes: 图片的二进制数据
        file_path: 图片文件路径（用于日志和缓存元数据）
        api_key: OpenAI API Key（如果为 None，会从环境变量 OPENAI_API_KEY 读取）
        model: 使用的模型名称，默认 gpt-5.1-mini（支持视觉）
    
    Returns:
        图片描述文本（中文）
    """
    # 1. 计算 Hash
    content_hash = _compute_hash(img_bytes, model)
    
    # 2. 检查缓存
    cache = _get_caption_cache()
    if cache:
        try:
            cached_caption = cache.get(content_hash)
            if cached_caption:
                logger.info(f"[IMAGE] 命中缓存: {file_path or 'unknown'}")
                return cached_caption
        except Exception as e:
            logger.warning(f"[IMAGE] 缓存读取失败: {e}")

    # 3. 调用 VLM 生成 caption
    try:
        if api_key is None:
            api_key = os.environ.get("OPENAI_API_KEY")
        
        llm = ChatOpenAI(
            model=model,
            api_key=api_key,
            max_tokens=500,
            temperature=0.3,
        )
        
        img_base64 = base64.b64encode(img_bytes).decode('utf-8')
        
        prompt_text = (
            "请描述这张图片的内容，如果图片中包含数字信息，请优先给出该重要信息。"
        )
        
        message = HumanMessage(
            content=[
                {"type": "text", "text": prompt_text},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{img_base64}"},
                },
            ]
        )
        
        response = llm.invoke([message])
        raw_caption = response.content.strip() if response.content else ""
        
        if not raw_caption:
            raw_caption = f"来自日志的一张截图（文件: {file_path or 'unknown.png'}）"
        
        # 检测并替换拒绝语句
        fallback_caption = "一张工具界面截图（含按钮和文字）"
        caption = normalize_caption(raw_caption, fallback_caption)
        
        logger.info(f"[IMAGE] VLM 生成: {file_path or 'unknown'}: {caption[:60]}...")
        
        # 4. 写入缓存
        if cache:
            try:
                cache.set(
                    content_hash=content_hash,
                    caption=caption,
                    model=model,
                    file_path=file_path,
                )
            except Exception as e:
                logger.warning(f"[IMAGE] 缓存写入失败: {e}")
        
        return caption
        
    except Exception as e:
        logger.warning(f"[IMAGE] VLM 调用失败: {file_path}, {e}")
        return f"来自日志的一张截图（文件: {file_path or 'unknown.png'}）"


__all__ = [
    "generate_image_caption_with_vlm",
    "normalize_caption",
    "REFUSAL_PATTERNS",
]
