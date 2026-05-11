"""数据过滤模块

负责：
1. 过滤 metadata.json 文件（不作为文档索引）
2. 过滤不完整的 runtime_memory.json 行
3. 过滤图片文件（当未启用 image 类型时）
4. 过滤二进制占位符文本
"""
import json
import logging
from typing import List

import pathway as pw

logger = logging.getLogger(__name__)

# 图片文件后缀
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")

# 二进制占位符标记
BINARY_PLACEHOLDER_MARKER = "二进制图片数据已省略"


def _extract_path_from_metadata(metadata_obj) -> str:
    """从 metadata 对象中提取文件路径
    
    支持多种 metadata 格式：dict、Pathway Json、带 path 属性的对象
    """
    path = ""
    try:
        if isinstance(metadata_obj, dict):
            path = (
                metadata_obj.get("_physical_path")
                or metadata_obj.get("path")
                or metadata_obj.get("file_path")
                or ""
            )
        elif hasattr(metadata_obj, "path"):
            path = getattr(metadata_obj, "path", "") or ""
        else:
            path = str(metadata_obj or "")
    except Exception:
        path = ""
    return path


def filter_metadata_json(source_table: pw.Table) -> pw.Table:
    """过滤 metadata.json 文件，避免其被当作文本索引
    
    metadata.json 仅用于丰富其他文件的 metadata，本身不应该被索引。
    """
    def is_not_metadata(metadata_obj) -> bool:
        path = _extract_path_from_metadata(metadata_obj)
        lower_path = str(path).replace(" ", "").lower()
        return "metadata.json" not in lower_path

    try:
        return source_table.filter(
            pw.apply(is_not_metadata, source_table._metadata)
        )
    except Exception as e:
        logger.warning(f"无法过滤 metadata.json: {e}")
        return source_table


def filter_incomplete_runtime_memory(source_table: pw.Table) -> pw.Table:
    """过滤 runtime_memory.json 中不完整的行
    
    只保留带完整 workflow metadata (workflow_id + step) 的版本，
    丢弃被拆分后丢失 metadata 的 chunk。
    """
    def keep_row(metadata_obj) -> bool:
        path = _extract_path_from_metadata(metadata_obj)
        p = (path or "").lower()

        # 只针对 useit 日志里的 runtime_memory.json 做处理
        if "useit_ai_run_logs" in p and p.endswith("runtime_memory.json"):
            try:
                if isinstance(metadata_obj, dict):
                    md = metadata_obj
                else:
                    meta_str = str(metadata_obj)
                    if meta_str.startswith("{"):
                        md = json.loads(meta_str)
                    else:
                        md = {}
            except Exception:
                md = {}

            # "好节点"的特征：必须同时有 workflow_id 和 step 字段
            has_workflow_meta = isinstance(md, dict) and (
                "workflow_id" in md and "step" in md
            )
            return has_workflow_meta

        # 其他文件完全不动
        return True

    try:
        return source_table.filter(
            pw.apply(keep_row, source_table._metadata)
        )
    except Exception as e:
        logger.warning(f"无法过滤 runtime_memory.json 不完整行: {e}")
        return source_table


def filter_image_files(source_table: pw.Table) -> pw.Table:
    """过滤掉图片文件，只保留文本类文件
    
    当未启用 image 类型时使用，防止图片文件进入索引。
    """
    def is_non_image(metadata_obj) -> bool:
        try:
            if hasattr(metadata_obj, 'path'):
                path = metadata_obj.path
            elif isinstance(metadata_obj, dict):
                path = metadata_obj.get('path', '')
            else:
                path = str(metadata_obj)
            
            p = (path or "").lower()
            return not any(p.endswith(suffix) for suffix in IMAGE_SUFFIXES)
        except Exception:
            # 如果无法判断，默认保留（避免误删）
            return True

    try:
        return source_table.filter(
            pw.apply(is_non_image, source_table._metadata)
        )
    except Exception as e:
        logger.warning(f"无法过滤图片文件: {e}")
        return source_table


def filter_binary_placeholder(source_table: pw.Table) -> pw.Table:
    """过滤 JSON 中的图片二进制占位符文本
    
    避免 "[二进制图片数据已省略]" 这样的占位符进入索引。
    """
    def should_keep_row(data_value, metadata_obj) -> bool:
        if not isinstance(data_value, str):
            return True
        if BINARY_PLACEHOLDER_MARKER not in data_value:
            return True
        
        # 检查是否是图片相关的占位符
        file_path = _extract_path_from_metadata(metadata_obj)
        file_path_lower = (file_path or "").lower()
        
        if any(file_path_lower.endswith(suffix) for suffix in IMAGE_SUFFIXES):
            return False
        
        # 兜底：字符串里包含 png/jpg 等后缀也当作占位符
        lower_data = data_value.lower()
        if any(ext in lower_data for ext in IMAGE_SUFFIXES):
            return False
        
        return True

    try:
        return source_table.filter(
            pw.apply(should_keep_row, source_table.data, source_table._metadata)
        )
    except Exception as e:
        logger.warning(f"无法过滤二进制占位符: {e}")
        return source_table


def apply_filters(
    data_sources: List[pw.Table],
    has_image_type: bool = False,
) -> List[pw.Table]:
    """应用所有过滤器到数据源列表
    
    Args:
        data_sources: Pathway 数据源表列表
        has_image_type: 是否启用了 image 类型
    
    Returns:
        过滤后的数据源列表
    """
    # 1. 过滤 metadata.json
    data_sources = [filter_metadata_json(src) for src in data_sources]
    logger.info("已过滤 metadata.json 文件")
    
    # 2. 过滤不完整的 runtime_memory.json
    data_sources = [filter_incomplete_runtime_memory(src) for src in data_sources]
    logger.info("已过滤 runtime_memory.json 不完整行")
    
    # 3. 如果未启用图片类型，过滤掉图片文件
    if not has_image_type:
        data_sources = [filter_image_files(src) for src in data_sources]
        logger.info("已过滤图片文件（未启用 image 类型）")
    
    return data_sources


__all__ = [
    "filter_metadata_json",
    "filter_incomplete_runtime_memory",
    "filter_image_files",
    "filter_binary_placeholder",
    "apply_filters",
    "IMAGE_SUFFIXES",
    "BINARY_PLACEHOLDER_MARKER",
]

