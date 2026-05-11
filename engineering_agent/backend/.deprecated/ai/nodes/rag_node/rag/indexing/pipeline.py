"""RAG 索引处理流水线

基于 Pathway + LlamaIndex 组件创建向量存储处理流水线。

主要功能：
1. 从文件系统读取数据（JSON、Image、Markdown 等）
2. 过滤无效数据（metadata.json、不完整的 runtime_memory 等）
3. 转换数据（图片 → VLM caption）
4. 分块和嵌入
5. 存储到 Pathway VectorStore（可选同步到 Chroma）
"""
from __future__ import annotations

import os
import logging
from pathlib import Path
from typing import Optional, Any

from pathway.xpacks.llm.vector_store import VectorStoreServer
from pathway.xpacks.llm.parsers import ParseUnstructured, DoclingParser
from pathway.xpacks.llm import llms
from pathway.udfs import DefaultCache, ExponentialBackoffRetryStrategy

from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.core.node_parser import TokenTextSplitter

from ..datasource.fs import build_default_sources
from ..config import MultimodalConfig, ParserMode, DEFAULT_CONFIG

from .filters import apply_filters, filter_binary_placeholder
from .pathway_udfs import create_udfs, transform_sources
from .chunk_saver import ChunkSaver
from .chroma_vector_store import create_chroma_vector_store

logger = logging.getLogger(__name__)

# 默认服务配置
PATHWAY_HOST = os.environ.get("PATHWAY_HOST", "127.0.0.1")
PATHWAY_PORT = int(os.environ.get("PATHWAY_PORT", "8755"))


def create_processing_pipeline(
    data_dir: str = "./data",
    multimodal_config: Optional[MultimodalConfig] = None,
    exclude_patterns: Optional[list] = None,
    include_patterns: Optional[list] = None,
    enabled_types: Optional[list] = None,
    use_fast_parser: bool = False,
    use_chroma: bool = False,
    chroma_collection_name: Optional[str] = None,
    chroma_host: Optional[str] = None,
    chroma_port: Optional[int] = None,
    chroma_persist_directory: Optional[str] = None,
) -> VectorStoreServer:
    """创建向量存储处理流水线
    
    Args:
        data_dir: 数据目录路径
        multimodal_config: 多模态配置
        exclude_patterns: 已弃用
        include_patterns: 已弃用
        enabled_types: 启用的文件类型，如 ["json", "image"]
        use_fast_parser: 是否使用快速解析器
        use_chroma: 是否启用 Chroma 存储
        chroma_collection_name: Chroma 集合名称
        chroma_host: Chroma 主机
        chroma_port: Chroma 端口
        chroma_persist_directory: Chroma 持久化目录
    
    Returns:
        VectorStoreServer 实例
    """
    # ========== 1. 获取数据源 ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 1: 获取数据源")
    print(f"  data_dir: {data_dir}")
    print(f"  enabled_types: {enabled_types}")
    
    data_sources = build_default_sources(
        data_dir=data_dir,
        exclude_patterns=exclude_patterns,
        include_patterns=include_patterns,
        enabled_types=enabled_types,
    )
    print(f"  ✅ 数据源数量: {len(data_sources)}")
    for i, src in enumerate(data_sources):
        print(f"     [{i}] columns: {src.column_names()}")
    logger.info(f"数据源数量: {len(data_sources)}")
    
    # ========== 2. 获取配置 ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 2: 获取配置")
    api_key = os.environ.get("OPENAI_API_KEY")
    config = multimodal_config or DEFAULT_CONFIG
    has_image_type = "image" in (enabled_types or [])
    print(f"  api_key: {'***' + api_key[-4:] if api_key else 'None'}")
    print(f"  has_image_type: {has_image_type}")
    print(f"  parser_mode: {config.parser_mode}")
    
    # ========== 3. 应用过滤器 ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 3: 应用过滤器")
    data_sources = apply_filters(data_sources, has_image_type=has_image_type)
    print(f"  ✅ 过滤后数据源数量: {len(data_sources)}")
    
    # ========== 4. 转换数据（图片 → caption，统一 metadata） ==========
    # 🔑 无论是否有图片类型，都需要调用 transform_sources 来统一处理 metadata
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 4: 转换数据 & 统一 metadata")
    vlm_model = config.multimodal_llm_model if config.parser_mode == ParserMode.MULTIMODAL else "gpt-5.1-mini"
    if has_image_type:
        print(f"  VLM 模型: {vlm_model}")
        logger.info(f"使用 VLM 模型: {vlm_model}")
    else:
        print(f"  ℹ️ 无图片类型，跳过 VLM 调用")
    
    udfs = create_udfs(api_key=api_key, vlm_model=vlm_model)
    print(f"  ✅ UDFs 创建完成: {list(udfs.keys())}")
    
    data_sources = transform_sources(data_sources, udfs)
    print(f"  ✅ 数据转换完成（metadata 统一处理）")
    
    # 过滤二进制占位符
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 4.5: 过滤二进制占位符")
    data_sources = [filter_binary_placeholder(src) for src in data_sources]
    print(f"  ✅ 完成")
    
    # ========== 5. 创建 Embedding 模型 ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 5: 创建 Embedding 模型")
    embed_model = _create_embedding_model(api_key)
    print(f"  ✅ Embedding 模型: {type(embed_model).__name__}")
    
    # ========== 6. 创建文本分割器 ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 6: 创建文本分割器")
    splitter = _create_splitter(enabled_types)
    print(f"  ✅ Splitter: {type(splitter).__name__}")
    
    # ========== 7. 创建 ChunkSaver ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 7: 创建 ChunkSaver")
    chunk_saver = _create_chunk_saver(data_dir, use_chroma, chroma_collection_name,
                                    chroma_host, chroma_port, chroma_persist_directory)
    print(f"  ✅ ChunkSaver: {chunk_saver}")
    
    # ========== 8. 包装 Chroma 存储 ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 8: Chroma 存储")
    if use_chroma:
        embed_model = _wrap_with_chroma(embed_model, chunk_saver,
                                        chroma_collection_name, chroma_host,
                                        chroma_port, chroma_persist_directory)
        print(f"  ✅ 已包装 Chroma 存储")
    else:
        print(f"  ⏭️ 跳过（未启用 Chroma）")
    
    # ========== 9. 构建 transformations ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 9: 构建 transformations")
    transformations = [splitter, chunk_saver, embed_model]
    print(f"  ✅ transformations: {[type(t).__name__ for t in transformations]}")
    
    # ========== 10. 选择 Parser ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 10: 选择 Parser")
    parser = _select_parser(config, api_key, enabled_types, use_fast_parser)
    print(f"  ✅ Parser: {type(parser).__name__ if parser else 'None'}")
    
    # ========== 11. 创建 Pipeline ==========
    print(f"\n{'='*60}")
    print(f"[DEBUG] Step 11: 创建 Pipeline")
    pipeline = VectorStoreServer.from_llamaindex_components(
        *data_sources,
        transformations=transformations,
        parser=parser,
    )
    print(f"  ✅ Pipeline 创建完成: {type(pipeline).__name__}")
    print(f"{'='*60}\n")
    
    return pipeline


def _create_embedding_model(api_key: str):
    """创建 Embedding 模型（带可选缓存）"""
    base_embed_model = OpenAIEmbedding(
        embed_batch_size=32,
        api_key=api_key,
    )
    
    # 获取缓存配置（优先使用统一配置）
    try:
        from ..cache_config import get_cache_config
        cache_config = get_cache_config()
        embedding_cache_dir = str(cache_config.embedding_cache_dir.resolve())
        enable_cache = cache_config.enable_embedding_cache
    except ImportError:
        embedding_cache_dir = os.getenv("EMBEDDING_CACHE_DIR", "./.rag_cache/embedding")
        enable_cache = os.getenv("ENABLE_EMBEDDING_CACHE", "true").lower() in ("true", "1", "yes")
        embedding_cache_dir = str(Path(embedding_cache_dir).resolve())
    
    if enable_cache:
        from ..cache import create_cached_embedding
        embed_model = create_cached_embedding(
            base_model=base_embed_model,
            cache_dir=embedding_cache_dir,
            cache_name="openai_embeddings",
            enable_cache=True,
        )
        logger.info(f"Embedding 缓存已启用: {embedding_cache_dir}")
    else:
        embed_model = base_embed_model
    
    return embed_model


def _create_splitter(enabled_types: Optional[list]):
    """创建文本分割器"""
    types = enabled_types or []
    has_json = "json" in types
    has_markdown = "markdown" in types
    has_pdf = "pdf" in types
    only_json = has_json and not has_markdown and not has_pdf
    
    if only_json:
        return TokenTextSplitter(chunk_size=2000, chunk_overlap=100, separator=" ")
    elif has_markdown and not has_pdf:
        from llama_index.core.node_parser import MarkdownNodeParser
        try:
            return MarkdownNodeParser()
        except Exception:
            return TokenTextSplitter(chunk_size=800, chunk_overlap=80, separator="\n\n")
    else:
        return TokenTextSplitter(chunk_size=500, chunk_overlap=50, separator=" ")


def _create_chunk_saver(data_dir: str, use_chroma: bool, chroma_collection_name: Optional[str],
                        chroma_host: Optional[str], chroma_port: Optional[int],
                        chroma_persist_directory: Optional[str]) -> ChunkSaver:
    """创建 ChunkSaver"""
    data_path = Path(data_dir)
    chunks_export_dir = str(data_path.parent / "chunks_export")
    
    chroma_store = None
    if use_chroma:
        chroma_store = create_chroma_vector_store(
            collection_name=chroma_collection_name or "pathway_vectors",
            host=chroma_host,
            port=chroma_port,
            persist_directory=chroma_persist_directory,
        )
    
    return ChunkSaver(
        output_dir=chunks_export_dir,
        save_on_each_batch=True,
        chroma_store=chroma_store,
    )


def _wrap_with_chroma(embed_model: Any, chunk_saver: ChunkSaver,
                      chroma_collection_name: Optional[str], chroma_host: Optional[str],
                      chroma_port: Optional[int], chroma_persist_directory: Optional[str]) -> Any:
    """包装 Embedding 模型，添加 Chroma 存储功能"""
    chroma_store = create_chroma_vector_store(
        collection_name=chroma_collection_name or "pathway_vectors",
        host=chroma_host,
        port=chroma_port,
        persist_directory=chroma_persist_directory,
    )
    
    # 创建包装类
    embed_model_type = type(embed_model)
    
    class EmbeddingWithChromaStorage(embed_model_type):
        """包装 embedding 模型：生成向量后存储到 Chroma"""
        
        def __new__(cls, embed_model: Any, chroma_store: Any, chunk_saver: Any = None):
            instance = object.__new__(cls)
            object.__setattr__(instance, 'embed_model', embed_model)
            object.__setattr__(instance, 'chroma_store', chroma_store)
            object.__setattr__(instance, 'chunk_saver', chunk_saver)
            for key, value in embed_model.__dict__.items():
                if not key.startswith('_'):
                    try:
                        object.__setattr__(instance, key, value)
                    except Exception:
                        pass
            return instance
        
        def __init__(self, embed_model: Any, chroma_store: Any, chunk_saver: Any = None):
            pass
        
        def __call__(self, nodes, **kwargs):
            embedded_nodes = self.embed_model(nodes, **kwargs)
            try:
                chroma_store = object.__getattribute__(self, 'chroma_store')
                chroma_store(embedded_nodes, **kwargs)
            except Exception as e:
                logger.warning(f"Chroma 存储失败: {e}")
            return embedded_nodes
        
        def __getattribute__(self, name: str):
            if name in ('embed_model', 'chroma_store', 'chunk_saver', '__dict__', '__class__', '__call__'):
                return object.__getattribute__(self, name)
            embed_model = object.__getattribute__(self, 'embed_model')
            return getattr(embed_model, name)
    
    return EmbeddingWithChromaStorage(embed_model, chroma_store, chunk_saver)


def _select_parser(config: MultimodalConfig, api_key: str,
                   enabled_types: Optional[list], use_fast_parser: bool):
    """选择解析器"""
    if use_fast_parser:
        from ..datasource.fs import FileTypeConfig
        has_plaintext_by_file = any(
            FileTypeConfig.SUPPORTED_TYPES.get(t, {}).get("format") == "plaintext_by_file"
            for t in (enabled_types or [])
        )
        if has_plaintext_by_file:
            return None
        from ..parsers.fast_parser import FastTextParser
        return FastTextParser()
    
    if config.parser_mode == ParserMode.MULTIMODAL:
        multimodal_llm = llms.OpenAIChat(
            model=config.multimodal_llm_model,
            api_key=api_key,
            retry_strategy=ExponentialBackoffRetryStrategy(max_retries=config.max_retries),
            cache_strategy=DefaultCache() if config.enable_cache else None,
            temperature=config.llm_temperature,
        )
        return DoclingParser(
            table_parsing_strategy=config.table_parsing_strategy,
            image_parsing_strategy=config.image_parsing_strategy,
            multimodal_llm=multimodal_llm,
        )
    
    return ParseUnstructured()


def run_indexing_server(
    data_dir: str = "./data",
    host: str = PATHWAY_HOST,
    port: int = PATHWAY_PORT,
    with_cache: bool = False,
    cache_dir: str | None = None,
    threaded: bool = True,
    multimodal_config: Optional[MultimodalConfig] = None,
    exclude_patterns: Optional[list] = None,
    include_patterns: Optional[list] = None,
    enabled_types: Optional[list] = None,
    use_fast_parser: bool = False,
    use_chroma: bool = False,
    chroma_collection_name: Optional[str] = None,
    chroma_host: Optional[str] = None,
    chroma_port: Optional[int] = None,
    chroma_persist_directory: Optional[str] = None,
) -> None:
    """启动向量存储服务"""
    import pathway as pw
    
    if cache_dir:
        os.environ["PATHWAY_PERSISTENT_STORAGE"] = cache_dir
        logger.info(f"设置缓存目录: {cache_dir}")
    
    pipeline = create_processing_pipeline(
        data_dir=data_dir,
        multimodal_config=multimodal_config,
        exclude_patterns=exclude_patterns,
        include_patterns=include_patterns,
        enabled_types=enabled_types,
        use_fast_parser=use_fast_parser,
        use_chroma=use_chroma,
        chroma_collection_name=chroma_collection_name,
        chroma_host=chroma_host,
        chroma_port=chroma_port,
        chroma_persist_directory=chroma_persist_directory,
    )
    
    if with_cache and cache_dir:
        storage = pw.engine.DataStorage(storage_type="fs", path=cache_dir)
        cache_backend = pw.persistence.Backend(engine_data_storage=storage, fs_path=cache_dir)
        pipeline.run_server(
            host=host, port=port, with_cache=with_cache,
            cache_backend=cache_backend, threaded=threaded,
        )
    else:
        pipeline.run_server(host=host, port=port, with_cache=with_cache, threaded=threaded)


def clear_pathway_cache(cache_dir: str | None = None) -> None:
    """删除 Pathway 缓存目录
    
    推荐使用 cache_config.clear_pathway_cache() 代替此函数
    """
    import shutil
    
    if cache_dir is None:
        try:
            from ..cache_config import get_cache_config
            cache_dir = str(get_cache_config().pathway_cache_dir)
        except ImportError:
            cache_dir = "./.rag_cache/pathway"
    
    cache_path = Path(cache_dir)
    if cache_path.exists():
        try:
            shutil.rmtree(cache_path)
            logger.info(f"已删除缓存: {cache_dir}")
        except Exception as e:
            logger.error(f"删除缓存失败: {e}")
            raise
    else:
        logger.info(f"缓存目录不存在: {cache_dir}")


__all__ = [
    "create_processing_pipeline",
    "run_indexing_server",
    "clear_pathway_cache",
    "PATHWAY_HOST",
    "PATHWAY_PORT",
]
