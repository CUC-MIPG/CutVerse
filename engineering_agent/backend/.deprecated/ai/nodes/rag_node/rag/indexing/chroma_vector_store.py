"""
Chroma 向量存储集成模块

将 Pathway 生成的向量存储到外部 Chroma 数据库，而不是内存中。
"""

from __future__ import annotations

from typing import Optional, Any, Sequence
import os

import chromadb
from chromadb import Settings
from llama_index.core.schema import BaseNode, TransformComponent  # type: ignore


class ChromaVectorStore(TransformComponent):
    """将向量存储到 Chroma 数据库的 TransformComponent
    
    这个组件在向量生成后，将向量和元数据存储到外部的 Chroma 数据库。
    这样可以避免向量存储在内存中，支持大规模数据。
    """
    
    # ✅ 告诉 Pydantic：这些是合法字段
    collection_name: str
    client: Optional[Any] = None  # 在 __init__ 中初始化
    collection: Optional[Any] = None  # 在 __init__ 中初始化
    
    class Config:
        # 允许出现额外的属性（比如 client / collection 这些）
        extra = "allow"
        # 允许任意类型（比如 chromadb.Client 这种）
        arbitrary_types_allowed = True
    
    def __init__(
        self,
        collection_name: str,
        host: str = "localhost",
        port: int = 8000,
        tenant: Optional[str] = None,
        database: Optional[str] = None,
        auth_provider: Optional[str] = None,
        auth_credentials: Optional[str] = None,
        persist_directory: Optional[str] = None,
    ):
        """初始化 Chroma 向量存储
        
        Args:
            collection_name: Chroma 集合名称
            host: Chroma 服务器主机地址（如果使用 HTTP 客户端）
            port: Chroma 服务器端口（如果使用 HTTP 客户端）
            tenant: 租户标识（多租户支持）
            database: 数据库名称
            auth_provider: 认证提供者
            auth_credentials: 认证凭证
            persist_directory: 持久化目录（如果使用本地客户端）
        """
        # ✅ 先调用父类初始化，传入必需字段
        # 注意：client 和 collection 有默认值 None，所以不会报错
        super().__init__(
            collection_name=collection_name,
            client=None,
            collection=None,
        )
        
        # 初始化 Chroma 客户端
        if persist_directory:
            # 使用本地持久化客户端
            settings = Settings(
                chroma_client_auth_provider=auth_provider,
                chroma_client_auth_credentials=auth_credentials,
            )
            client = chromadb.PersistentClient(
                path=persist_directory,
                settings=settings,
            )
        else:
            # 使用 HTTP 客户端连接远程服务器
            settings = Settings(
                chroma_client_auth_provider=auth_provider,
                chroma_client_auth_credentials=auth_credentials,
            )
            client = chromadb.HttpClient(
                host=host,
                port=port,
                ssl=False,
                tenant=tenant or chromadb.DEFAULT_TENANT,
                database=database or chromadb.DEFAULT_DATABASE,
                settings=settings,
            )
        
        # 获取或创建集合
        collection = client.get_or_create_collection(
            name=collection_name,
        )
        
        # 设置 client 和 collection（使用 object.__setattr__ 确保绕过验证）
        object.__setattr__(self, 'client', client)
        object.__setattr__(self, 'collection', collection)
    
    def __call__(self, nodes: Sequence[BaseNode], **kwargs: Any) -> list[BaseNode]:
        """处理节点，将向量存储到 Chroma
        
        Args:
            nodes: 包含嵌入向量的节点列表
            **kwargs: 其他参数
            
        Returns:
            原始节点列表（不修改）
        """
        if not nodes:
            print("⚠️  [ChromaVectorStore] 节点列表为空，跳过")
            return nodes
        
        try:
            # 准备数据
            ids = []
            embeddings = []
            documents = []
            metadatas = []
            
            nodes_with_embedding_count = 0
            nodes_without_embedding_count = 0
            
            for node in nodes:
                # 获取节点 ID
                node_id = node.node_id if hasattr(node, 'node_id') else str(id(node))
                
                # 获取嵌入向量
                if hasattr(node, 'embedding') and node.embedding is not None:
                    ids.append(node_id)
                    embeddings.append(node.embedding)
                    nodes_with_embedding_count += 1
                    
                    # 获取文本内容
                    text = node.get_content() if hasattr(node, 'get_content') else str(node)
                    documents.append(text)
                    
                    # 获取元数据
                    if hasattr(node, 'metadata') and node.metadata:
                        metadata = dict(node.metadata)
                    else:
                        metadata = {}
                    
                    # ⭐⭐ TODO 1 修复：确保 file_path 被包含在 metadata 中
                    # 如果 node.metadata 里没有 file_path，尝试从 node 的其他属性中获取
                    if 'file_path' not in metadata and 'file_path' not in [k for k in metadata.keys()]:
                        # 尝试从 node 对象属性中获取（Pathway 的列可能直接作为属性）
                        if hasattr(node, 'file_path') and node.file_path:
                            metadata['file_path'] = str(node.file_path)
                        # 尝试从 _metadata 中提取（如果存在）
                        elif hasattr(node, '_metadata') and node._metadata:
                            try:
                                if isinstance(node._metadata, dict):
                                    meta_value = node._metadata
                                elif hasattr(node._metadata, '_value'):
                                    meta_value = node._metadata._value
                                else:
                                    meta_value = {}
                                
                                if isinstance(meta_value, dict):
                                    file_path_from_meta = (
                                        meta_value.get('file_path') or 
                                        meta_value.get('_physical_path') or 
                                        meta_value.get('path')
                                    )
                                    if file_path_from_meta:
                                        metadata['file_path'] = str(file_path_from_meta)
                            except Exception:
                                pass
                    
                    # 🔑 清理 metadata：移除所有 None 值的字段（Chroma 不允许 None 值）
                    # ⭐⭐ 关键：确保 file_path 被保留（这是 PNG caption chunk 的关键字段）
                    # Chroma 只支持 str, int, float, bool 类型
                    cleaned_metadata = {}
                    # ⭐ 优先保留 file_path 字段（唯一的路径字段）
                    for key in ['file_path', 'image_file_path']:
                        if key in metadata and metadata[key] is not None:
                            value = metadata[key]
                            if isinstance(value, (str, int, float, bool)):
                                cleaned_metadata[key] = value
                            else:
                                cleaned_metadata[key] = str(value)
                    
                    # 然后处理其他字段
                    for key, value in metadata.items():
                        if key not in cleaned_metadata and value is not None:
                            # 确保值是可接受的类型
                            if isinstance(value, (str, int, float, bool)):
                                cleaned_metadata[key] = value
                            elif isinstance(value, (list, dict)):
                                # 列表和字典需要转换为字符串
                                try:
                                    import json
                                    cleaned_metadata[key] = json.dumps(value, ensure_ascii=False)
                                except:
                                    # 如果 JSON 序列化失败，跳过这个字段
                                    print(f"⚠️  [ChromaVectorStore] 无法序列化 metadata[{key}]，跳过")
                            else:
                                # 其他类型转换为字符串
                                cleaned_metadata[key] = str(value)
                        # None 值直接跳过
                    
                    # 添加节点 ID 到元数据
                    cleaned_metadata['node_id'] = node_id
                    metadatas.append(cleaned_metadata)
                else:
                    # 如果没有嵌入向量，跳过这个节点
                    nodes_without_embedding_count += 1
                    print(f"⚠️  [ChromaVectorStore] 节点 {node_id[:20]}... 没有 embedding，跳过")
                    continue
            
            # 批量存储到 Chroma
            if ids and embeddings:
                try:
                    result = self.collection.upsert(
                        ids=ids,
                        embeddings=embeddings,
                        documents=documents,
                        metadatas=metadatas,
                    )
                except Exception as upsert_error:
                    print(f"❌ [ChromaVectorStore] upsert 失败: {upsert_error}")
                    import traceback
                    traceback.print_exc()
                    raise  # 重新抛出异常，让外层捕获
            else:
                print(f"⚠️  [ChromaVectorStore] 没有可存储的向量 (ids: {len(ids)}, embeddings: {len(embeddings)})")
        
        except Exception as e:
            print(f"⚠️  [ChromaVectorStore] 存储向量时出错: {e}")
            import traceback
            traceback.print_exc()
            # 即使出错也返回原始节点，不中断流程
        
        return nodes


def create_chroma_vector_store(
    collection_name: str,
    host: Optional[str] = None,
    port: Optional[int] = None,
    tenant: Optional[str] = None,
    database: Optional[str] = None,
    auth_provider: Optional[str] = None,
    auth_credentials: Optional[str] = None,
    persist_directory: Optional[str] = None,
) -> ChromaVectorStore:
    """创建 Chroma 向量存储实例
    
    从环境变量或配置中读取 Chroma 连接参数。
    
    Args:
        collection_name: 集合名称
        host: Chroma 服务器主机（默认从环境变量 CHROMA_HOST 读取）
        port: Chroma 服务器端口（默认从环境变量 CHROMA_PORT 读取，或 8000）
        tenant: 租户标识（默认从环境变量 CHROMA_TENANT 读取）
        database: 数据库名称（默认从环境变量 CHROMA_DATABASE 读取）
        auth_provider: 认证提供者（默认从环境变量 CHROMA_AUTH_PROVIDER 读取）
        auth_credentials: 认证凭证（默认从环境变量 CHROMA_AUTH_CREDENTIALS 读取）
        persist_directory: 持久化目录（默认从环境变量 CHROMA_PERSIST_DIRECTORY 读取）
    
    Returns:
        ChromaVectorStore 实例
    """
    # 从环境变量读取配置
    host = host or os.environ.get("CHROMA_HOST", "localhost")
    port = port or int(os.environ.get("CHROMA_PORT", "8000"))
    tenant = tenant or os.environ.get("CHROMA_TENANT")
    database = database or os.environ.get("CHROMA_DATABASE")
    auth_provider = auth_provider or os.environ.get("CHROMA_AUTH_PROVIDER")
    auth_credentials = auth_credentials or os.environ.get("CHROMA_AUTH_CREDENTIALS")
    persist_directory = persist_directory or os.environ.get("CHROMA_PERSIST_DIRECTORY")
    
    return ChromaVectorStore(
        collection_name=collection_name,
        host=host,
        port=port,
        tenant=tenant,
        database=database,
        auth_provider=auth_provider,
        auth_credentials=auth_credentials,
        persist_directory=persist_directory,
    )


__all__ = [
    "ChromaVectorStore",
    "create_chroma_vector_store",
]

