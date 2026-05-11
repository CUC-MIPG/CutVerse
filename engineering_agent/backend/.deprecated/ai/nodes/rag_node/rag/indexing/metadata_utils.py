"""Metadata 工具模块

负责：
1. 从 Pathway metadata 中提取文件路径
2. 从同目录的 metadata.json 读取业务 metadata（task_id, step 等）
3. 丰富 metadata 字段
"""
import os
import re
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def extract_path_from_metadata(metadata) -> str:
    """从 metadata 中提取文件路径
    
    支持多种 metadata 格式：
    - dict: 直接读取 path 字段
    - Pathway Json: 尝试解析 _value 或字符串
    - 带 path 属性的对象
    
    Args:
        metadata: Pathway _metadata 对象或 dict
    
    Returns:
        文件路径字符串，如果提取失败返回空字符串
    """
    file_path = ""
    try:
        if isinstance(metadata, dict):
            file_path = (
                metadata.get("_physical_path")
                or metadata.get("path")
                or metadata.get("file_path")
                or ""
            )
        else:
            meta_str = str(metadata)
            try:
                decoded = json.loads(meta_str)
                if isinstance(decoded, dict):
                    file_path = (
                        decoded.get("_physical_path")
                        or decoded.get("path")
                        or decoded.get("file_path")
                        or ""
                    )
                else:
                    file_path = meta_str
            except Exception:
                file_path = meta_str
    except Exception as e:
        logger.warning(f"解析 metadata 获取路径失败: {e}")
        file_path = ""
    return file_path


def get_metadata_json_paths(file_path: str, base_dirs: Optional[List[str]] = None) -> List[Path]:
    """获取可能的 metadata.json 路径列表
    
    Args:
        file_path: 文件路径（如 app/.cache/xxx/step01/image.png）
        base_dirs: 基础目录列表（如 [".", "./backend"]）
    
    Returns:
        可能的 metadata.json 路径列表
    """
    if not file_path:
        return []
    
    # 默认基础目录
    if base_dirs is None:
        base_dirs = [
            ".",
            "./backend",
            os.environ.get("DATA_DIR", "./data"),
        ]
    
    # 获取同目录下的 metadata.json 路径
    file_dir = os.path.dirname(file_path)
    metadata_json_name = os.path.join(file_dir, "metadata.json")
    
    possible_paths = []
    for base_dir in base_dirs:
        possible_paths.append(Path(base_dir) / metadata_json_name)
    
    # 也尝试直接路径
    possible_paths.insert(0, Path(metadata_json_name))
    
    return possible_paths


def read_metadata_json(file_path: str) -> Optional[Dict[str, Any]]:
    """读取同目录下的 metadata.json
    
    Args:
        file_path: 文件路径（如 app/.cache/xxx/step01/image.png）
    
    Returns:
        metadata.json 的内容，如果读取失败返回 None
    """
    possible_paths = get_metadata_json_paths(file_path)
    
    for p in possible_paths:
        try:
            if p.exists():
                with open(p, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.debug(f"读取 {p} 失败: {e}")
            continue
    
    return None


def extract_task_id(file_path: str) -> str:
    """从文件路径或 metadata.json 中提取 task_id
    
    优先从 metadata.json 读取，如果读取失败则从路径中解析 UUID。
    
    路径格式示例：app/.cache/ac17830c-db93-4a8e-8028-b7adb3c8f449/step09/image.png
    
    Args:
        file_path: 文件路径
    
    Returns:
        task_id 字符串，如果提取失败返回空字符串
    """
    if not file_path:
        return ""
    
    # 优先从 metadata.json 读取
    metadata = read_metadata_json(file_path)
    if metadata and 'task_id' in metadata:
        return metadata['task_id']
    
    # 回退：从路径解析 UUID
    uuid_pattern = r'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})'
    match = re.search(uuid_pattern, file_path, re.IGNORECASE)
    return match.group(1) if match else ""


def extract_step(file_path: str) -> int:
    """从文件路径或 metadata.json 中提取 step
    
    优先从 metadata.json 读取，如果读取失败则从路径中解析。
    
    路径格式示例：app/.cache/xxx/step09/image.png
    
    Args:
        file_path: 文件路径
    
    Returns:
        step 数字，如果提取失败返回 0
    """
    if not file_path:
        return 0
    
    # 优先从 metadata.json 读取
    metadata = read_metadata_json(file_path)
    if metadata and 'step' in metadata:
        try:
            return int(metadata['step'])
        except (ValueError, TypeError):
            pass
    
    # 回退：从路径解析
    step_pattern = r'/step(\d+)/'
    match = re.search(step_pattern, file_path)
    return int(match.group(1)) if match else 0


def _get_image_path_for_file(file_path: str) -> Optional[str]:
    """获取文件对应的图片路径
    
    - 如果是图片文件（.png, .jpg 等），返回自己的路径
    - 如果是 JSON 文件，返回同目录下的 .png 文件路径
    
    Args:
        file_path: 文件路径
    
    Returns:
        图片路径，如果找不到返回 None
    """
    if not file_path:
        return None
    
    # 图片后缀
    image_suffixes = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp')
    file_path_lower = file_path.lower()
    
    # 如果是图片文件，直接返回自己的路径
    if any(file_path_lower.endswith(suffix) for suffix in image_suffixes):
        return file_path
    
    # 如果是 JSON 文件，查找同目录下的 .png 文件
    if file_path_lower.endswith('.json'):
        file_dir = os.path.dirname(file_path)
        
        # 尝试多个基础目录
        base_dirs = [
            ".",
            "./backend",
            os.environ.get("DATA_DIR", "./data"),
        ]
        
        for base_dir in base_dirs:
            full_dir = Path(base_dir) / file_dir
            if full_dir.exists():
                # 查找目录下的 .png 文件
                png_files = list(full_dir.glob("*.png"))
                if png_files:
                    # 返回相对于 app/ 的路径（保持与原路径格式一致）
                    png_file = png_files[0]
                    # 构建与 file_path 相同格式的路径
                    return os.path.join(file_dir, png_file.name).replace("\\", "/")
        
        # 如果找不到实际文件，尝试根据路径模式猜测
        # 路径格式: app/.cache/{task_id}/step{N}/runtime_memory.json
        # 图片格式: app/.cache/{task_id}/step{N}/image_{timestamp}.png
        # 但我们无法确定具体的 timestamp，所以返回 None
        return None
    
    return None


def enrich_metadata(metadata, file_path: str = "") -> Dict[str, Any]:
    """丰富 metadata，添加业务字段（扁平化输出）
    
    从同目录的 metadata.json 读取完整的业务 metadata，
    并合并到现有 metadata 中。
    
    🔑 重要：输出结构是扁平的，没有 _value 嵌套！
    
    Args:
        metadata: 原始 metadata（dict 或 Pathway Json）
        file_path: 文件路径（用于定位 metadata.json）
    
    Returns:
        丰富后的 metadata dict（扁平结构）
    """
    # 解析原始 metadata 为扁平结构
    meta_dict: Dict[str, Any] = {}
    try:
        if isinstance(metadata, dict):
            # 🔑 如果有 _value，将其内容展开到顶层
            if "_value" in metadata and isinstance(metadata["_value"], dict):
                meta_dict = dict(metadata["_value"])  # 先添加 _value 内容
                # 再添加其他顶层字段（不包括 _value）
                for k, v in metadata.items():
                    if k != "_value" and k not in meta_dict:
                        meta_dict[k] = v
            else:
                meta_dict = dict(metadata)
        elif hasattr(metadata, "_value") and isinstance(metadata._value, dict):
            meta_dict = dict(metadata._value)
        else:
            meta_str = str(metadata)
            try:
                if meta_str.startswith("{"):
                    parsed = json.loads(meta_str)
                    # 同样处理 _value 嵌套
                    if isinstance(parsed, dict):
                        if "_value" in parsed and isinstance(parsed["_value"], dict):
                            meta_dict = dict(parsed["_value"])
                            for k, v in parsed.items():
                                if k != "_value" and k not in meta_dict:
                                    meta_dict[k] = v
                        else:
                            meta_dict = parsed
            except Exception:
                meta_dict = {}
    except Exception:
        meta_dict = {}
    
    # 如果没有传入 file_path，尝试从 metadata 中提取
    if not file_path:
        file_path = extract_path_from_metadata(metadata)
    
    # 🔑 只保留 file_path 作为唯一路径字段
    if file_path:
        meta_dict["file_path"] = file_path
        # 移除冗余的路径字段
        meta_dict.pop("_physical_path", None)
        meta_dict.pop("path", None)
    
    # 从 metadata.json 读取业务字段
    extra_metadata = read_metadata_json(file_path)
    if extra_metadata:
        # 合并 metadata（不覆盖已有字段）
        for key, value in extra_metadata.items():
            if key not in meta_dict:
                meta_dict[key] = value
        logger.debug(f"从 metadata.json 读取 metadata: task_id={extra_metadata.get('task_id')}")
    
    # 🔑 设置 image_path 字段
    # - 图片文件：image_path = 自己的路径
    # - JSON 文件：image_path = 同目录下的 .png 文件路径
    if file_path:
        image_path = _get_image_path_for_file(file_path)
        if image_path:
            meta_dict["image_path"] = image_path
            
    return meta_dict


__all__ = [
    "extract_path_from_metadata",
    "read_metadata_json",
    "extract_task_id",
    "extract_step",
    "enrich_metadata",
    "get_metadata_json_paths",
]

