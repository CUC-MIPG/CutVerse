"""ImageParser 包装器 - 修复 BytesIO 转换问题

当 Pathway 从缓存读取数据时，可能会返回 BytesIO 对象而不是 bytes。
这个包装器确保传递给 ImageParser 的数据始终是 bytes 类型。
"""

from __future__ import annotations

import logging
import pathway as pw
from io import BytesIO
from typing import TYPE_CHECKING

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from pathway.xpacks.llm.parsers import ImageParser as PathwayImageParser
    from pathway.udfs import CacheStrategy, AsyncRetryStrategy


class ImageParserWrapper(pw.UDF):
    """ImageParser 包装器，处理 BytesIO 到 bytes 的转换
    
    这个包装器解决了 Pathway 缓存机制可能返回 BytesIO 对象的问题。
    它会自动检测并转换 BytesIO 为 bytes，然后传递给原始的 ImageParser。
    
    使用方法：
        from app.services.nodes.rag_node.rag.pathway_rag.parsers import ImageParserWrapper
        
        image_parser = ImageParserWrapper(
            llm=multimodal_llm,
            parse_prompt="描述图片内容",
            cache_strategy=None,
        )
    """
    
    def __init__(
        self,
        llm=None,
        parse_prompt: str | None = None,
        detail_parse_schema=None,
        include_schema_in_text: bool = False,
        downsize_horizontal_width: int = 1280,
        max_image_size: int = 15 * 1024 * 1024,
        run_mode: str = "parallel",
        retry_strategy=None,
        cache_strategy=None,
        **kwargs
    ):
        """初始化 ImageParser 包装器
        
        Args:
            所有参数与 pathway.xpacks.llm.parsers.ImageParser 相同
        """
        from pathway.xpacks.llm.parsers import ImageParser
        
        # 外层 UDF 不再使用自己的 cache_strategy，统一靠 LLM 的 DefaultCache
        super().__init__(cache_strategy=None)
        
        # 内部 ImageParser 也禁用 cache_strategy，避免缓存 BytesIO 等对象
        # caption 缓存全部由 LLM 层的 DefaultCache 负责
        self._image_parser = ImageParser(
            llm=llm,
            parse_prompt=parse_prompt,
            detail_parse_schema=detail_parse_schema,
            include_schema_in_text=include_schema_in_text,
            downsize_horizontal_width=downsize_horizontal_width,
            max_image_size=max_image_size,
            run_mode=run_mode,
            retry_strategy=retry_strategy,
            cache_strategy=None,
            **kwargs
        )
        
        # 如果 ImageParser 有 executor，使用它的 executor
        if hasattr(self._image_parser, '_executor') and self._image_parser._executor:
            self._executor = self._image_parser._executor
    
    async def __wrapped__(self, contents):
        """包装的解析方法，处理 BytesIO 转换
        
        Args:
            contents: 图片内容，可能是 bytes 或 BytesIO 对象
            
        Returns:
            解析结果，格式与 ImageParser 相同
        """
        # ===== DEBUG: 原始输入信息 =====
        try:
            logger.info(
                "[ImageParserWrapper] raw contents: type=%s, "
                "has_read=%s, has_seek=%s, repr_preview=%r",
                type(contents).__name__,
                hasattr(contents, "read"),
                hasattr(contents, "seek"),
                repr(contents)[:200],
            )
        except Exception:
            # debug 不能影响主流程
            pass
        
        # 🔑 关键修复：处理 BytesIO 对象
        if isinstance(contents, BytesIO):
            # 如果是 BytesIO，读取其内容
            # 注意：需要重置位置指针，因为可能已经被读取过
            contents.seek(0)
            contents = contents.read()
        elif hasattr(contents, 'read') and callable(getattr(contents, 'read', None)):
            # 处理其他文件类对象
            try:
                # 尝试重置位置指针
                if hasattr(contents, 'seek'):
                    contents.seek(0)
                contents = contents.read()
            except Exception:
                # 如果读取失败，尝试直接使用
                pass
        elif not isinstance(contents, bytes):
            # 如果不是 bytes 也不是文件类对象，尝试转换
            try:
                contents = bytes(contents)
            except (TypeError, ValueError):
                raise TypeError(
                    f"ImageParser 期望 bytes 或 BytesIO，但收到 {type(contents).__name__}"
                )
        
        # 确保 contents 是 bytes
        if not isinstance(contents, bytes):
            raise TypeError(
                f"转换后仍不是 bytes 类型: {type(contents).__name__}"
            )
        
        # ===== DEBUG: 转换后的字节信息 =====
        try:
            header = contents[:16]
            logger.info(
                "[ImageParserWrapper] converted to bytes: len=%d, header_hex=%s",
                len(contents),
                header.hex(),
            )
            # 简单判断是不是常见图片头（PNG / JPEG / GIF），便于快速发现"非图片 bytes"
            is_valid_image = (
                contents.startswith(b"\x89PNG\r\n\x1a\n")  # PNG
                or contents.startswith(b"\xff\xd8\xff")    # JPEG
                or contents.startswith(b"GIF89a") 
                or contents.startswith(b"GIF87a")          # GIF
            )
            if not is_valid_image:
                logger.warning(
                    "[ImageParserWrapper] 跳过非图片文件（可能是 JSON 等其他格式），"
                    "len=%d, header_hex=%s, header_text=%r",
                    len(contents),
                    header.hex(),
                    header.decode('utf-8', errors='ignore')[:50],
                )
                # 返回空字符串，让 Pathway 跳过这个文件
                # 不抛出异常，避免中断整个 pipeline
                return ""
        except Exception:
            # 其他 debug 异常不影响主流程
            pass
        
        # 调用原始的 ImageParser
        return await self._image_parser.__wrapped__(contents)
    
    def __getattr__(self, name):
        """代理其他属性到原始的 ImageParser"""
        return getattr(self._image_parser, name)

