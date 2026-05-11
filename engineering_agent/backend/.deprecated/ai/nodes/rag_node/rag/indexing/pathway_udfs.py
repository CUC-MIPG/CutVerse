"""Pathway UDF 模块

负责定义所有用于 Pathway 数据处理的 UDF（User Defined Functions）。

这些 UDF 用于：
1. 提取文件路径
2. 提取 task_id 和 step
3. 丰富 metadata
4. 转换图片为 caption
5. 清理二进制数据
"""
import logging
import string
from typing import Optional

import pathway as pw

from .metadata_utils import (
    extract_path_from_metadata,
    extract_task_id,
    extract_step,
    enrich_metadata,
)
from .image_captioner import generate_image_caption_with_vlm

logger = logging.getLogger(__name__)


def create_udfs(api_key: str, vlm_model: str = "gpt-5.1-mini"):
    """创建所有 Pathway UDF
    
    为什么要用工厂函数？
    - UDF 内部需要访问 api_key 和 vlm_model
    - 这些参数在 pipeline 创建时才能确定
    - 使用闭包可以安全地传递这些参数
    
    Args:
        api_key: OpenAI API Key
        vlm_model: VLM 模型名称
    
    Returns:
        包含所有 UDF 的 dict
    """
    
    @pw.udf
    def extract_file_path(metadata) -> str:
        """从 metadata 中提取文件路径"""
        return extract_path_from_metadata(metadata)
    
    @pw.udf
    def extract_task_id_udf(metadata) -> str:
        """从 metadata 中提取 task_id"""
        file_path = extract_path_from_metadata(metadata)
        return extract_task_id(file_path)
    
    @pw.udf
    def extract_step_udf(metadata) -> int:
        """从 metadata 中提取 step"""
        file_path = extract_path_from_metadata(metadata)
        return extract_step(file_path)
    
    @pw.udf
    def enrich_metadata_udf(metadata, file_path: str) -> dict:
        """丰富 metadata"""
        return enrich_metadata(metadata, file_path)
    
    def _clean_binary_like_text(text: str, file_path: str = "") -> str:
        """清理看起来像二进制的文本
        
        如果文本包含 PNG 头标记或大量不可打印字符，
        返回占位符描述。
        """
        if not text:
            return text
        
        # PNG / 图片头标记
        png_markers = ["PNG\r\n", "IHDR", "IDAT", "IEND"]
        marker_hits = sum(1 for m in png_markers if m in text)
        
        # 统计不可打印字符比例
        non_printable = sum(
            1
            for ch in text
            if ch not in string.printable and not ch.isspace()
        )
        ratio = non_printable / max(len(text), 1)
        
        looks_like_binary = (marker_hits >= 2) or (ratio > 0.2)
        
        if not looks_like_binary:
            return text
        
        extra = f"（来源: {file_path}）" if file_path else ""
        return f"[二进制图片数据已省略]{extra}"
    
    @pw.udf
    def process_data(data, metadata) -> str:
        """智能处理数据：图片转 caption，文本直接返回
        
        - 如果是 bytes 且是图片格式，调用 VLM 生成 caption
        - 否则当普通文本处理，清洗掉疑似二进制的内容
        """
        # 1. 检查是否是图片（PNG / JPEG / GIF）
        is_image = False
        if isinstance(data, (bytes, bytearray)):
            if data.startswith(b"\x89PNG\r\n\x1a\n"):  # PNG
                is_image = True
            elif data.startswith(b"\xff\xd8\xff"):  # JPEG
                is_image = True
            elif data.startswith(b"GIF89a") or data.startswith(b"GIF87a"):  # GIF
                is_image = True
        
        file_path = extract_path_from_metadata(metadata)
        
        # 2. 如果是图片，调用 VLM 生成 caption
        if is_image:
            logger.info(f"[IMAGE] 处理图片: {file_path!r}")
            try:
                caption = generate_image_caption_with_vlm(
                    img_bytes=data if isinstance(data, bytes) else bytes(data),
                    file_path=file_path,
                    api_key=api_key,
                    model=vlm_model,
                )
                logger.info(f"[IMAGE] 生成 caption: {caption[:80]!r}")
                return caption
            except Exception as e:
                logger.warning(f"[IMAGE] VLM 调用失败: {e}")
                return f"[图片解析失败]（来源: {file_path or 'unknown'}）"
        
        # 3. 不是图片，当文本处理
        try:
            if isinstance(data, (bytes, bytearray)):
                decoded = data.decode("utf-8", errors="ignore")
            else:
                decoded = str(data)
        except Exception as e:
            logger.warning(f"[TEXT] 解码失败: {e}")
            decoded = str(data)
        
        # 清洗二进制垃圾
        cleaned = _clean_binary_like_text(decoded, file_path)
        return cleaned
    
    return {
        "extract_file_path": extract_file_path,
        "extract_task_id": extract_task_id_udf,
        "extract_step": extract_step_udf,
        "enrich_metadata": enrich_metadata_udf,
        "process_data": process_data,
    }


def transform_sources(data_sources: list, udfs: dict) -> list:
    """使用 UDF 转换数据源
    
    对每个数据源应用 UDF，生成新的列：
    - data: 处理后的文本（图片转为 caption）
    - file_path: 文件路径
    - task_id: 任务 ID
    - step: 步骤号
    - _metadata: 丰富后的 metadata
    
    Args:
        data_sources: Pathway 数据源列表
        udfs: UDF dict（由 create_udfs 创建）
    
    Returns:
        转换后的数据源列表
    """
    processed_sources = []
    
    for i, source in enumerate(data_sources):
        columns = source.column_names()
        logger.info(f"处理数据源 {i}, 列: {columns}")
        
        if 'data' in columns:
            # 有 data 列，进行转换
            processed_source = source.select(
                data=udfs["process_data"](pw.this.data, pw.this._metadata),
                file_path=udfs["extract_file_path"](pw.this._metadata),
                task_id=udfs["extract_task_id"](pw.this._metadata),
                step=udfs["extract_step"](pw.this._metadata),
                _metadata=udfs["enrich_metadata"](
                    pw.this._metadata,
                    udfs["extract_file_path"](pw.this._metadata)
                ),
            )
            processed_sources.append(processed_source)
        else:
            # 没有 data 列，保留原样
            processed_sources.append(source)
    
    return processed_sources


__all__ = [
    "create_udfs",
    "transform_sources",
]

