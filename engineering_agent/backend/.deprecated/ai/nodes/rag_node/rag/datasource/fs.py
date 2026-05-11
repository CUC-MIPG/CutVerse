from typing import List, Optional, Dict, Any
from copy import deepcopy
import json
from pathlib import Path
import os

import pathway as pw


class FileTypeConfig:
    """文件类型配置：定义支持的文件类型及其 Pathway 读取格式"""

    SUPPORTED_TYPES = {
        # 通用 JSON（二进制读取，手动解析）
        # 🔑 过滤规则：排除 .meta/, logs/, .planning/ 目录，以及 .cua/ 下的 metadata.json
        "json": {
            "patterns": [
                ".cua/**/runtime_memory.json",    # ✅ .cua 下只保留 runtime_memory.json
                "downloads/**/*.json",            # ✅ downloads 目录
                "outputs/**/*.json",              # ✅ outputs 目录
                "workspace/**/*.json",            # ✅ workspace 目录
            ],
            "format": "binary",
            "enabled": True,
            "description": "通用 JSON 文件（排除 .meta/.planning/logs 和 .cua/metadata.json）",
        },
        "markdown": {
            "patterns": ["**/*.md"],
            "format": "plaintext",
            "enabled": True,
            "description": "Markdown 文件",
        },
        "text": {
            "patterns": ["**/*.txt"],
            "format": "plaintext",
            "enabled": False,
            "description": "纯文本文件",
        },
        "pdf": {
            "patterns": ["**/*.pdf"],
            "format": "binary",
            "enabled": False,
            "description": "PDF 文件（需要专门解析器）",
        },
        "image": {
            # ⭐ 一阶段实验：先只支持 PNG，避免多个 pattern 导致 concat universe 冲突
            # 🔑 过滤规则：排除 .meta/, logs/, .planning/ 目录
            "patterns": [
                ".cua/**/*.png",                  # ✅ .cua 下的截图
                "downloads/**/*.png",             # ✅ downloads 目录
                "outputs/**/*.png",               # ✅ outputs 目录
                "workspace/**/*.png",             # ✅ workspace 目录
            ],
            "format": "binary",
            "enabled": False,
            "description": "图片文件（排除 .meta/.planning/logs 目录）",
        },
        # 其他常见文本类型（默认关闭）
        "mdx": {
            "patterns": ["**/*.mdx"],
            "format": "plaintext",
            "enabled": False,
            "description": "MDX 文件（Markdown + JSX）",
        },
        "log": {
            "patterns": ["**/*.log"],
            "format": "plaintext",
            "enabled": False,
            "description": "日志文件",
        },
        "csv": {
            "patterns": ["**/*.csv", "**/*.tsv"],
            "format": "plaintext",
            "enabled": False,
            "description": "CSV/TSV 表格文件",
        },
        "jsonl": {
            "patterns": ["**/*.jsonl", "**/*.ndjson"],
            "format": "plaintext",
            "enabled": False,
            "description": "JSON Lines 文件",
        },
    }


def _build_file_path_mapping(data_dir: str) -> Dict[str, str]:
    """扫描文件系统，建立相对路径到绝对路径的映射
    
    这样即使文件夹名字改变，也能从文件系统获取完整的物理路径。
    
    Args:
        data_dir: 数据目录路径
    
    Returns:
        从相对路径到绝对路径的映射字典
    """
    path_mapping: Dict[str, str] = {}
    
    try:
        data_path = Path(data_dir)
        if not data_path.exists():
            return path_mapping
        
        # 扫描所有 JSON 文件
        for json_file in data_path.rglob("*.json"):
            if json_file.is_file():
                try:
                    # 获取相对路径（相对于 data_dir）
                    rel_path = str(json_file.relative_to(data_path))
                    # 获取绝对路径
                    abs_path = str(json_file.absolute())
                    # 建立映射（使用多种键格式）
                    path_mapping[rel_path] = abs_path
                    path_mapping[rel_path.replace("\\", "/")] = abs_path
                    # 🔑 修复：不再用纯文件名做 key，避免多个同名文件互相覆盖
                    # 原代码：path_mapping[json_file.name] = abs_path
                    # 问题：如果有多个 runtime_memory.json（不同目录），后面的会覆盖前面的
                    # 解决方案：只使用相对路径做 key，确保每个文件都有唯一的映射
                except Exception:
                    continue
    except Exception as e:
        print(f"⚠️  [fs] 扫描文件系统时出错: {e}")
    
    return path_mapping


# 🔑 注意：metadata 丰富逻辑已统一移到 indexing/metadata_utils.py
# _enrich_metadata_with_path_fallback 函数已删除，因为：
# 1. JSON 和 Image 的 metadata 处理现在统一在 pathway_udfs.py 中进行
# 2. metadata.json 的读取统一在 metadata_utils.py 中进行


def create_typed_source(
    data_dir: str,
    file_type: str,
    config: Dict[str, Any],
) -> List[pw.Table]:  # type: ignore
    """为特定文件类型创建数据源，统一输出列：至少包含 data 与 _metadata。
    
    🔑 修复：返回 List[pw.Table] 而不是单个表，避免 concat 时的 universe 冲突问题。
    每个 pattern 返回独立的表，由上层处理。
    """

    patterns = config.get("patterns") or [config.get("pattern")]
    format_type = config["format"]
    
    print(f"[fs] 创建 {file_type} 类型数据源，data_dir={data_dir}, patterns={patterns}, format={format_type}")
    
    # 🔑 关键：在读取文件之前，先扫描文件系统，建立路径映射
    path_mapping = _build_file_path_mapping(data_dir)

    # 读取每个 pattern，忽略单个失败
    tables: List[pw.Table] = []
    for pattern in patterns:
        try:
            print(f"[fs] 尝试读取 pattern: {pattern}")
            # ⭐ 修复：本地文件系统使用 pattern 而不是 object_pattern
            # object_pattern 是给 S3/GCS 等对象存储用的
            t = pw.io.fs.read(
                path=data_dir,              # ✅ 使用 path= 关键字参数
                mode="streaming",
                format=format_type,
                with_metadata=True,
                pattern=pattern,            # ✅ 使用 pattern，而不是 object_pattern
            )
            tables.append(t)
            print(f"[fs] ✅ 成功读取 pattern: {pattern}")
        except Exception as e:
            # ⭐ 添加详细错误日志
            print(f"⚠️  [fs] 读取 pattern {pattern} 时出错: {e}")
            import traceback
            traceback.print_exc()
            continue

    if not tables:
        raise ValueError(f"文件类型 '{file_type}' 没有找到任何匹配文件！patterns: {patterns}, data_dir: {data_dir}")

    # 🔑 修复：不再 concat，为每个表单独处理，返回列表
    result_tables: List[pw.Table] = []
    
    for table in tables:
        # 分类型处理
        # 1) 通用 JSON（二进制读取后手动解析）
        # 🔑 简化：只做基本解析，metadata 丰富统一在 pathway_udfs.py 中处理
        if file_type == "json" and format_type == "binary":
            def parse_json_binary(data: bytes) -> str:
                """解析 JSON 二进制数据为字符串"""
                try:
                    # 去掉 BOM
                    if data.startswith(b"\xef\xbb\xbf"):
                        data = data[3:]
                    text = data.decode("utf-8", errors="ignore")
                    # 验证是有效 JSON 并格式化
                    obj = json.loads(text)
                    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
                except Exception:
                    # 解析失败，返回原始文本
                    if data.startswith(b"\xef\xbb\xbf"):
                        return data[3:].decode("utf-8", errors="ignore")
                    return data.decode("utf-8", errors="ignore")
            
            # 只做基本转换，保留原始 _metadata
            result_tables.append(table.select(
                data=pw.apply(parse_json_binary, pw.this.data),
                _metadata=pw.this._metadata,
            ))
        # 2) 其他二进制类型（PDF/Image）：保持二进制
        elif format_type == "binary":
            result_tables.append(table.select(
                data=pw.this.data,
                _metadata=pw.this._metadata,
            ))
        # 3) 其他纯文本类型（例如 Markdown/Text）
        elif format_type in ("plaintext", "plaintext_by_file"):
            result_tables.append(table.select(
                data=pw.this.data,
                _metadata=pw.this._metadata,
            ))
        # 兜底
        else:
            result_tables.append(table.select(
                data=pw.this.data,
                _metadata=pw.this._metadata,
            ))
    
    return result_tables


def create_multi_type_source(
    data_dir: str = "./data",
    enabled_types: Optional[List[str]] = None,
    custom_config: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[pw.Table]:  # type: ignore
    """
    为每种启用的文件类型创建独立的数据源表；结构不同的表保持分离。
    返回值始终为 List[pw.Table]。
    """
    config = deepcopy(FileTypeConfig.SUPPORTED_TYPES)

    if custom_config:
        for ft, custom in custom_config.items():
            if ft in config:
                config[ft].update(custom)

    if enabled_types is not None:
        print(f"[fs] create_multi_type_source: enabled_types={enabled_types}")
        for ft in config:
            was_enabled = config[ft].get("enabled", False)
            config[ft]["enabled"] = ft in enabled_types
            if config[ft]["enabled"]:
                print(f"[fs] 启用类型: {ft}, patterns: {config[ft].get('patterns')}, format: {config[ft].get('format')}")

    tables: List[pw.Table] = []
    for ft, type_cfg in config.items():
        if type_cfg.get("enabled"):
            try:
                print(f"[fs] 尝试创建 {ft} 类型的数据源，patterns: {type_cfg.get('patterns')}, format: {type_cfg.get('format')}")
                # 🔑 修复：create_typed_source 现在返回 List[pw.Table]
                typed_tables = create_typed_source(data_dir, ft, type_cfg)
                tables.extend(typed_tables)
                print(f"[fs] ✅ 已创建类型 {ft} 的 {len(typed_tables)} 个数据源表")
            except Exception as e:
                # ⭐ 添加详细错误日志
                print(f"⚠️  [fs] 创建类型 {ft} 数据源失败: {e}")
                import traceback
                traceback.print_exc()
                # 某一类型读取失败不影响其他类型
                continue

    if not tables:
        enabled_list = [ft for ft, cfg in config.items() if cfg.get("enabled")]
        raise ValueError(f"没有启用任何文件类型或未读取到数据。已启用的类型: {enabled_list}, data_dir: {data_dir}")

    return tables


def create_fs_streaming_source(
    data_dir: str = "./data",
    with_metadata: bool = True,  # 仅为向后兼容保留签名
    exclude_patterns: Optional[List[str]] = None,  # 已弃用
    include_patterns: Optional[List[str]] = None,
) -> pw.Table:  # type: ignore
    """
    传统方式（向后兼容）：按 include_patterns 推断类型，否则默认只启用 JSON。
    返回单个表（若产生多个，仅返回第一个）。
    """
    if include_patterns:
        enabled_types: List[str] = []
        if any("*.json" in p for p in include_patterns):
            enabled_types.append("json")
        if any("*.md" in p for p in include_patterns):
            enabled_types.append("markdown")
        if any("*.pdf" in p for p in include_patterns):
            enabled_types.append("pdf")

        if enabled_types:
            res = create_multi_type_source(data_dir, enabled_types=enabled_types)
            return res[0]

    # 默认仅启用 JSON
    res = create_multi_type_source(data_dir, enabled_types=["json"])
    return res[0]


def build_default_sources(
    data_dir: str = "./data",
    exclude_patterns: Optional[List[str]] = None,  # 已弃用
    include_patterns: Optional[List[str]] = None,  # 向后兼容
    enabled_types: Optional[List[str]] = None,
) -> List[pw.Table]:  # type: ignore
    """
    构建默认的数据源列表。
    优先使用 enabled_types；否则走传统 include_patterns 流程。
    """
    print(f"[fs] build_default_sources called with enabled_types: {enabled_types}")
    if enabled_types is not None:
        print(f"[fs] 使用 enabled_types 模式，类型: {enabled_types}")
        fs_sources = create_multi_type_source(
            data_dir=data_dir,
            enabled_types=enabled_types,
        )
        print(f"[fs] build_default_sources 返回 {len(fs_sources)} 个数据源")
        return fs_sources
    else:
        print(f"[fs] 使用传统 include_patterns 模式")
        fs_source = create_fs_streaming_source(
            data_dir=data_dir,
            with_metadata=True,
            exclude_patterns=exclude_patterns,
            include_patterns=include_patterns,
        )
        return [fs_source]


__all__ = [
    "FileTypeConfig",
    "create_typed_source",
    "create_multi_type_source",
    "create_fs_streaming_source",
    "build_default_sources",
]
