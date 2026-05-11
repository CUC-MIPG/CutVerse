from __future__ import annotations

# pyright: reportMissingImports=false

import os
import logging
from pathlib import Path
from typing import Any, Optional, Dict, Union

from ..indexing import PATHWAY_HOST, PATHWAY_PORT

# 新版本 llama-index (>= 0.10.x) 使用 namespace packages
from llama_index.retrievers.pathway import PathwayRetriever  # type: ignore
from llama_index.core.query_engine import RetrieverQueryEngine  # type: ignore
from llama_index.llms.openai import OpenAI  # type: ignore
from llama_index.core import Settings  # type: ignore
from llama_index.core.prompts import PromptTemplate  # type: ignore

# 配置日志
logger = logging.getLogger(__name__)

def extract_screenshots_from_step(file_path: str) -> list[str]:
    """
    从 step 目录中提取所有截图文件路径。
    
    改进：支持收集多张截图（用于前端"证据画廊"展示）
    
    如果文件路径包含 step 目录（如 1012-02-29-53_step1 或 step02），
    则查找该目录下的所有 image_*.png 文件。
    
    Args:
        file_path: 文件路径（从 metadata 中获取）
    
    Returns:
        截图文件的完整路径列表（可能为空）
    """
    try:
        path = Path(file_path)
        
        # 检查文件是否在 step 目录中
        # step 目录格式：XXXX-XX-XX-XX_stepN 或 stepXX
        parent_dir = path.parent
        parent_name = parent_dir.name
        
        # 判断是否是 step 目录（包含 "_step" 字符串或以 "step" 开头）
        is_step_dir = "_step" in parent_name or (parent_name.startswith("step") and len(parent_name) > 4)
        
        if is_step_dir:
            # 在该目录下查找所有 image_*.png 文件
            image_files = list(parent_dir.glob("image_*.png"))
            if image_files:
                # 返回所有找到的截图文件路径（按文件名排序）
                screenshot_paths = [str(f) for f in sorted(image_files)]
                logger.debug(
                    f"[extract_screenshots_from_step] 找到 {len(screenshot_paths)} 张截图: "
                    f"{[Path(p).name for p in screenshot_paths[:3]]}..."
                    if len(screenshot_paths) > 3 else f"{[Path(p).name for p in screenshot_paths]}"
                )
                return screenshot_paths
        
        return []
    except Exception as e:
        logger.debug(f"[extract_screenshots_from_step] 提取截图失败: {e}")
        return []


# 向后兼容：保留原函数名
def extract_screenshot_from_step(file_path: str) -> Optional[str]:
    """向后兼容：返回第一张截图（如果存在）"""
    screenshots = extract_screenshots_from_step(file_path)
    return screenshots[0] if screenshots else None


def create_pathway_retriever(
    host: str = PATHWAY_HOST, 
    port: int = PATHWAY_PORT,
    similarity_top_k: int = 1,
    metadata_filter: Optional[str] = None,
) -> Any:
    """创建连接到 Pathway 向量服务的 Retriever。
    
    Args:
        host: Pathway 服务器地址
        port: Pathway 服务器端口
        similarity_top_k: 返回的 top-k 检索结果数量（默认 5）
        metadata_filter: 元数据过滤条件（JMESPath 格式），例如 "task_id == 'test'"
    """
    logger.info(f"[create_pathway_retriever] 创建 PathwayRetriever，similarity_top_k={similarity_top_k}, metadata_filter={metadata_filter}")
    retriever = PathwayRetriever(host=host, port=port, similarity_top_k=similarity_top_k)
    
    # 如果提供了 metadata_filter，尝试设置到 retriever 上
    # 注意：PathwayRetriever 可能不支持直接传递 metadata_filter，我们会在检索后过滤
    if metadata_filter:
        # 将 metadata_filter 存储到 retriever 对象上，供后续使用
        retriever._metadata_filter = metadata_filter
        logger.info(f"[create_pathway_retriever] 设置 metadata_filter: {metadata_filter}")
    else:
        retriever._metadata_filter = None
    
    logger.info(f"[create_pathway_retriever] PathwayRetriever 创建完成，similarity_top_k={getattr(retriever, 'similarity_top_k', 'N/A')}")
    return retriever


def create_query_engine(
    retriever: Optional[Any] = None,
    host: str = PATHWAY_HOST,
    port: int = PATHWAY_PORT,
    llm_model: str = "gpt-5.1-mini",
    temperature: float = 0.7,
    max_tokens: int = 1000,
    similarity_top_k: int = 5,
    custom_prompt_template: Optional[str] = None,
    metadata_filter: Optional[str] = None,
) -> Any:
    """基于给定 retriever（或默认 host/port 创建）构建 QueryEngine。
    
    注意：多模态处理（图片、表格）已经在索引阶段完成（DoclingParser），
    查询阶段只需要根据检索到的文本生成答案即可。
    
    Args:
        retriever: 自定义检索器（可选）
        host: Pathway服务器地址
        port: Pathway服务器端口
        llm_model: LLM模型名称（默认 gpt-5.1-mini）
        temperature: 温度参数（0.0-1.0）
        max_tokens: 最大输出token数
        similarity_top_k: 返回的 top-k 检索结果数量（默认 5）
        custom_prompt_template: 自定义 prompt 模板（可选）
            如果提供，将使用此模板替代默认模板
            模板中可以使用 {context_str} 和 {query_str} 变量
            示例: "根据以下上下文信息回答问题。\n上下文:\n{context_str}\n\n问题: {query_str}\n答案: "
        metadata_filter: 元数据过滤条件（JMESPath 格式），例如 "task_id == 'test'"
    
    Returns:
        QueryEngine实例
    """

    
    # 获取 API Key
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("未设置 OPENAI_API_KEY 环境变量")
    
    # 配置 LLM（默认使用 gpt-5.1-mini）
    Settings.llm = OpenAI(
        model=llm_model,
        api_key=api_key,
        temperature=temperature,
        max_tokens=max_tokens
    )
    
    _retriever = retriever or create_pathway_retriever(host=host, port=port, similarity_top_k=similarity_top_k, metadata_filter=metadata_filter)
    
    # 🔑 如果提供了自定义 prompt 模板，使用它
    if custom_prompt_template:
        text_qa_template = PromptTemplate(custom_prompt_template)
        logger.debug(f"[create_query_engine] 使用自定义 prompt 模板: {custom_prompt_template[:100]}...")
        engine = RetrieverQueryEngine.from_args(
            _retriever,
            text_qa_template=text_qa_template,
        )
    else:
        # 🔑 使用针对 UseIt 日志优化的默认 prompt 模板
        useit_optimized_prompt = """你是一个专业的 UseIt AI 运行日志分析助手。请根据以下上下文信息回答问题。

**重要提示**：
1. 上下文信息中可能包含 JSON 格式的数据，请仔细解析其中的 operation_id、step、action、observation、reasoning 等字段
2. **截图路径提取（重要）**：
   - **必须从元数据（metadata）中提取截图路径**，不要仅依赖上下文文本内容
   - 在 metadata 中查找以下字段名来获取截图路径：
     * `image_file_path`：单个截图文件路径
     * `image_paths`：截图路径列表（可能是数组或字符串）
     * `screenshots`：截图路径列表
     * `_physical_path`：如果路径以 `.png`、`.jpg`、`.jpeg` 结尾，也是截图路径
   - 如果 metadata 中有多个截图路径，请全部提取并在回答中提及
   - 截图路径是重要的证据信息，必须在回答中明确提及或返回
3. **避免冗余**：注意 _physical_path、path、file_path 是同一个文件路径的不同表示，不要重复提及
4. 回答要简洁、准确，只使用上下文中的信息，不要编造内容
5. 如果上下文中没有足够信息，请明确说明

上下文信息：
{context_str}

用户问题：{query_str}

请根据上下文信息回答问题。**必须从 metadata 中提取截图路径**，如果找到截图路径，请在回答中明确提及这些截图路径。如果上下文中没有相关信息，请明确说明"根据提供的上下文，无法确定答案"。

答案："""
        
        text_qa_template = PromptTemplate(useit_optimized_prompt)
        logger.debug("[create_query_engine] 使用 UseIt 优化的默认 prompt 模板")
        engine = RetrieverQueryEngine.from_args(
            _retriever,
            text_qa_template=text_qa_template,
        )
    
    return engine


def _infer_task_id_from_path(path: str) -> str | None:
    """从文件路径推断 task_id（用于服务端过滤）
    
    按照约定规则：
    - task_id 是文件路径的上两级目录名
    - 例如：/path/to/useit_ai_run_logs/test/step06/file.json -> test
    - 例如：/path/to/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1-3b32af3c42be/step01/file.png -> 0fb5673f-93b6-4478-8ee1-3b32af3c42be
    
    Args:
        path: 文件路径（可以是 _physical_path, path, file_path, image_file_path 等）
    
    Returns:
        task_id，如果无法推断则返回 None
    """
    if not path:
        return None
    
    # 统一路径分隔符
    normalized_path = str(path).replace("\\", "/")
    parts = [p for p in normalized_path.split("/") if p]  # 移除空字符串
    
    # 需要至少3个部分（文件名、step目录、task_id目录）
    if len(parts) < 3:
        return None
    
    # 🔑 按照"上两级目录"的规则：跳过文件名（最后一级）和 step 目录（倒数第二级）
    # 提取倒数第三级目录（上两级目录）
    task_id = parts[-3].strip()
    
    return task_id if task_id else None


def _process_retrieved_nodes(
    nodes: list,
    task_id: Optional[str] = None,
    similarity_top_k: int = 5,
) -> Dict[str, Any]:
    """
    处理检索到的节点，提取 chunks 和 screenshots
    
    这是一个内部辅助函数，供 retrieve_only() 和 query() 共用
    
    Args:
        nodes: 检索到的节点列表
        task_id: Task ID 过滤条件
        similarity_top_k: 返回的 top-k 结果数量
    
    Returns:
        包含 chunks 和 screenshots 的字典
    """
    chunks = []
    screenshot_paths = []
    
    # 如果提供了 task_id，先过滤，然后只取前 top_k 个
    filtered_nodes = []
    if task_id:
        logger.info(f"[_process_retrieved_nodes] 🔍 开始 task_id 过滤，期望 task_id={task_id!r}，原始节点数={len(nodes)}")
        matched_count = 0
        filtered_count = 0
        
        for node in nodes:
            metadata = node.metadata if hasattr(node, 'metadata') else {}
            node_task_id = metadata.get('task_id', '')
            
            # 如果 metadata 中没有 task_id，尝试从路径推断
            if not node_task_id:
                path_for_inference = (
                    metadata.get('_physical_path')
                    or metadata.get('path')
                    or metadata.get('file_path')
                    or metadata.get('image_file_path')
                )
                if path_for_inference:
                    inferred_task_id = _infer_task_id_from_path(path_for_inference)
                    if inferred_task_id:
                        node_task_id = inferred_task_id
            
            if node_task_id == task_id:
                filtered_nodes.append(node)
                matched_count += 1
            else:
                filtered_count += 1
        
        # 只取前 top_k 个符合 task_id 的结果
        filtered_nodes = filtered_nodes[:similarity_top_k]
        logger.info(f"[_process_retrieved_nodes] ✅ task_id 过滤完成: 匹配={matched_count}, 过滤={filtered_count}, 最终返回={len(filtered_nodes)}")
    else:
        filtered_nodes = nodes
    
    for i, node in enumerate(filtered_nodes, 1):
        metadata = node.metadata if hasattr(node, 'metadata') else {}
        
        # 过滤：如果是 runtime_memory.json 但没有 workflow 元数据，直接跳过
        kept_path_for_check = None
        for field in ['_physical_path', 'path', 'file_path']:
            if field in metadata and metadata[field]:
                kept_path_for_check = str(metadata[field])
                break
        
        if kept_path_for_check and 'runtime_memory.json' in kept_path_for_check.lower():
            has_workflow_id = 'workflow_id' in metadata and metadata.get('workflow_id')
            has_step = 'step' in metadata and metadata.get('step')
            if not (has_workflow_id and has_step):
                continue
        
        # 提取 image_paths
        chunk_screenshots = []
        if "image_paths" in metadata:
            image_paths_value = metadata.get("image_paths")
            if image_paths_value:
                if isinstance(image_paths_value, str):
                    chunk_screenshots = [p.strip() for p in image_paths_value.split('\n') if p.strip()]
                elif isinstance(image_paths_value, list):
                    chunk_screenshots = image_paths_value
        
        # 清理冗余的路径字段
        cleaned_metadata = dict(metadata)
        # 🔑 统一使用 file_path 作为唯一路径字段
        path_fields = ['file_path', '_physical_path', 'path']
        kept_path = None
        
        for field in path_fields:
            if field in cleaned_metadata and cleaned_metadata[field]:
                kept_path = cleaned_metadata[field]
                break
        
        # 移除所有路径字段
        for field in path_fields:
            cleaned_metadata.pop(field, None)
        
        # 只保留 file_path
        if kept_path:
            cleaned_metadata['file_path'] = kept_path
            if chunk_screenshots and len(chunk_screenshots) > 0:
                cleaned_metadata['image_file_path'] = chunk_screenshots[0]
            else:
                kept_path_lower = str(kept_path).lower()
                if kept_path_lower.endswith('.json'):
                    json_screenshots = extract_screenshots_from_step(kept_path)
                    if json_screenshots and len(json_screenshots) > 0:
                        cleaned_metadata['image_file_path'] = json_screenshots[0]
                else:
                    if any(kept_path_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']):
                        cleaned_metadata['image_file_path'] = kept_path
        
        # 清理 _value 中的冗余路径信息
        if '_value' in cleaned_metadata and isinstance(cleaned_metadata['_value'], dict):
            _value = cleaned_metadata['_value']
            if 'path' in _value and kept_path:
                _value_cleaned = {k: v for k, v in _value.items() if k != 'path'}
                cleaned_metadata['_value'] = _value_cleaned
        
        # 更新 image_paths
        if chunk_screenshots:
            cleaned_metadata['image_paths'] = '\n'.join(chunk_screenshots)
        elif "image_paths" in metadata:
            cleaned_metadata['image_paths'] = metadata.get("image_paths", "")
        else:
            cleaned_metadata['image_paths'] = ""
        
        # 从 relationships 中读取（备用）
        if not chunk_screenshots and hasattr(node, 'relationships') and node.relationships:
            relationships = node.relationships
            if isinstance(relationships, dict):
                rel_image_paths = relationships.get("image_paths")
                if rel_image_paths:
                    if isinstance(rel_image_paths, str):
                        try:
                            import json
                            chunk_screenshots = json.loads(rel_image_paths)
                        except:
                            pass
                    elif isinstance(rel_image_paths, list):
                        chunk_screenshots = rel_image_paths
        
        # 使用文件路径查找（后备方案）
        if not chunk_screenshots and kept_path:
            chunk_screenshots = extract_screenshots_from_step(kept_path)
        
        # 构建 chunk 信息
        chunk_info = {
            "chunk_id": node.node_id if hasattr(node, 'node_id') else "",
            "content": node.text if hasattr(node, 'text') else node.get_content(),
            "score": node.score if hasattr(node, 'score') else None,
            "metadata": cleaned_metadata,
            "node_type": cleaned_metadata.get("node_type", "unknown"),
            "parent_id": cleaned_metadata.get("parent_id"),
        }
        
        if chunk_screenshots:
            chunk_info["image_paths"] = chunk_screenshots
            chunk_info["screenshots"] = chunk_screenshots
            for screenshot_path in chunk_screenshots:
                if screenshot_path and screenshot_path not in screenshot_paths:
                    screenshot_paths.append(screenshot_path)
        else:
            chunk_info["image_paths"] = []
            chunk_info["screenshots"] = []
        
        chunks.append(chunk_info)
    
    if screenshot_paths:
        logger.debug(
            f"[_process_retrieved_nodes] 找到截图 count={len(screenshot_paths)} "
            f"files={[Path(p).name for p in screenshot_paths[:3]]}..."
            if len(screenshot_paths) > 3 else f"files={[Path(p).name for p in screenshot_paths]}"
        )
    
    return {
        "chunks": chunks,
        "screenshots": screenshot_paths,
    }


def retrieve_only(
    question: str,
    host: str = PATHWAY_HOST,
    port: int = PATHWAY_PORT,
    similarity_top_k: int = 5,
    task_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    只做检索，不调用 LLM 生成答案
    
    这个函数只使用 PathwayRetriever 进行向量检索，返回相关文档块和分数，
    不会调用 LLM 生成回答，适合需要自行处理生成逻辑的场景。
    
    Args:
        question: 用户问题（用于向量检索）
        host: Pathway 服务器地址
        port: Pathway 服务器端口
        similarity_top_k: 返回的 top-k 结果数量（默认 5）
        task_id: Task ID 过滤条件，如果提供，只返回该 task_id 的数据
    
    Returns:
        包含以下内容的字典：
        {
            "chunks": [     # 检索到的文档块列表
                {
                    "chunk_id": str,     # chunk 的唯一 ID
                    "content": str,       # chunk 的文本内容
                    "score": float,       # 相似度分数
                    "metadata": dict,     # 元数据
                    "node_type": str,     # 节点类型
                    "parent_id": str,     # 父节点 ID（如果有）
                    "image_paths": list,  # 相关截图路径
                    "screenshots": list,  # 同上（向后兼容）
                }
            ],
            "screenshots": list  # 所有相关截图的路径列表
        }
    """
    logger.info(f"[retrieve_only] 开始检索，question={question[:50]}..., top_k={similarity_top_k}, task_id={task_id}")
    
    # 如果提供了 task_id，扩大检索范围
    actual_top_k = similarity_top_k
    if task_id:
        actual_top_k = similarity_top_k * 5
        logger.info(f"[retrieve_only] 应用 task_id 过滤，扩大检索范围: {similarity_top_k} -> {actual_top_k}")
    
    # 创建 retriever 并执行检索
    retriever = create_pathway_retriever(
        host=host,
        port=port,
        similarity_top_k=actual_top_k,
    )
    
    # 只检索，不调用 LLM
    nodes = retriever.retrieve(question)
    logger.info(f"[retrieve_only] 检索完成，获取 {len(nodes)} 个节点")
    
    # 处理节点，提取 chunks 和 screenshots
    result = _process_retrieved_nodes(
        nodes=nodes,
        task_id=task_id,
        similarity_top_k=similarity_top_k,
    )
    
    logger.info(f"[retrieve_only] 处理完成，返回 {len(result['chunks'])} 个 chunks，{len(result['screenshots'])} 张截图")
    return result


def query(
    question: str,
    host: str = PATHWAY_HOST,
    port: int = PATHWAY_PORT,
    llm_model: str = "gpt-5.1-mini",
    temperature: float = 0.7,
    max_tokens: int = 1000,
    similarity_top_k: int = 5,
    return_detailed: bool = False,
    custom_prompt_template: Optional[str] = None,  # 自定义 prompt 模板
    task_id: Optional[str] = None,  # Task ID 过滤条件
    skip_llm: bool = False,  # 是否跳过 LLM 生成
) -> Union[str, Dict[str, Any]]:
    """便捷函数：直接完成检索与查询，返回字符串答案或详细结果。
    
    Args:
        question: 用户问题
        host: Pathway服务器地址
        port: Pathway服务器端口
        llm_model: LLM模型名称（默认 gpt-5.1-mini）
        temperature: 温度参数（0.0-1.0）
        max_tokens: 最大输出token数
        similarity_top_k: 返回的 top-k 检索结果数量（默认 5）
        return_detailed: 是否返回详细信息（包括chunks、chunk_ids、元数据）
        task_id: Task ID 过滤条件，如果提供，只检索该 task_id 的数据
    
    Returns:
        如果 return_detailed=False，返回答案字符串
        如果 return_detailed=True，返回包含以下内容的字典：
        {
            "answer": str,  # 生成的答案
            "chunks": [     # 检索到的文档块列表（已合并）
                {
                    "chunk_id": str,     # chunk的唯一ID
                    "content": str,       # chunk的文本内容（或合并后的内容）
                    "score": float,       # 相似度分数
                    "metadata": dict,     # 元数据（文件路径、页码等）
                    "node_type": str,     # "parent" 或 "child"
                    "parent_id": str,     # 如果是子节点，指向父节点ID
                    "child_chunks": list, # 如果是父节点，包含子节点列表
                    "merged_content": str # 合并后的完整内容（仅父节点）
                }
            ]
        }
    """

    # 🔑 关键修复：如果提供了 task_id，需要扩大检索范围以确保有足够的符合条件的结果
    # 因为 Pathway 的 metadata_filter 可能不会在向量检索阶段生效，我们需要检索更多结果然后过滤
    actual_top_k = similarity_top_k
    if task_id:
        # 扩大检索范围：检索 top_k * 5 个结果，然后过滤出符合 task_id 的，再取前 top_k 个
        actual_top_k = similarity_top_k * 5
        logger.info(f"[query] 应用 task_id 过滤，扩大检索范围: {similarity_top_k} -> {actual_top_k}")
    
    # 构建 metadata_filter（如果提供了 task_id）
    metadata_filter = None
    if task_id:
        # 使用 JMESPath 语法：task_id == 'value'
        # 注意：需要转义单引号
        escaped_task_id = task_id.replace("'", "\\'")
        metadata_filter = f"task_id == '{escaped_task_id}'"
        logger.info(f"[query] 应用 task_id 过滤: {metadata_filter}")
    
    # 🔑 调试日志：确认 task_id 参数是否正确传入
    logger.info(f"[query] 开始查询，similarity_top_k={actual_top_k}, question={question[:50]}..., task_id={task_id}")
    if task_id:
        logger.info(f"[query] ✅ task_id 参数已传入: {task_id!r}，将进行过滤")
    else:
        logger.warning(f"[query] ⚠️  task_id 参数为 None，不会进行过滤")
    engine = create_query_engine(
        host=host,
        port=port,
        llm_model=llm_model,
        temperature=temperature,
        max_tokens=max_tokens,
        similarity_top_k=actual_top_k,  # 使用扩大后的 top_k
        custom_prompt_template=custom_prompt_template,
        metadata_filter=metadata_filter,
    )
    response = engine.query(question)
    logger.info(f"[query] 查询完成，source_nodes 数量: {len(response.source_nodes) if hasattr(response, 'source_nodes') else 'N/A'}")
    
    if not return_detailed:
        return str(response)
    
    # 提取详细信息
    answer = str(response)
    chunks = []
    screenshot_paths = []  # 收集所有相关的截图路径
    
    # 🔑 调试：确认使用的是新版本代码
    # logger.info("[query] >>> NEW VERSION with image_paths support is running <<<")
    
    # 从响应中获取源节点信息
    if hasattr(response, 'source_nodes'):
        # logger.info(f"[query] response.source_nodes 数量: {len(response.source_nodes)}")
        
        # 🔑 关键修复：如果提供了 task_id，先过滤，然后只取前 top_k 个
        # 这样确保 task_id 过滤的优先级高于 top_k
        filtered_nodes = []
        if task_id:
            logger.info(f"[query] 🔍 开始 task_id 过滤，期望 task_id={task_id!r}，原始节点数={len(response.source_nodes)}")
            matched_count = 0
            filtered_count = 0
            
            for node in response.source_nodes:
                metadata = node.metadata if hasattr(node, 'metadata') else {}
                node_task_id = metadata.get('task_id', '')
                
                # 🔑 修复：如果 metadata 中没有 task_id，尝试从路径推断（用于过滤）
                if not node_task_id:
                    # 尝试从路径字段中推断 task_id
                    path_for_inference = (
                        metadata.get('_physical_path')
                        or metadata.get('path')
                        or metadata.get('file_path')
                        or metadata.get('image_file_path')
                    )
                    if path_for_inference:
                        inferred_task_id = _infer_task_id_from_path(path_for_inference)
                        if inferred_task_id:
                            node_task_id = inferred_task_id
                            # logger.info(f"[query] 从路径推断 task_id: {inferred_task_id} (路径: {path_for_inference[:80]}...)")
                
                if node_task_id == task_id:
                    filtered_nodes.append(node)
                    matched_count += 1
                    # logger.debug(f"[query] ✅ 匹配节点: task_id={node_task_id}")
                else:
                    filtered_count += 1
                    # logger.debug(f"[query] ❌ 过滤掉不匹配的节点: task_id={node_task_id!r}, 期望={task_id!r}")
            
            # 只取前 top_k 个符合 task_id 的结果
            filtered_nodes = filtered_nodes[:similarity_top_k]
            # logger.info(f"[query] ✅ task_id 过滤完成: 匹配={matched_count}, 过滤={filtered_count}, 最终返回={len(filtered_nodes)}/{len(response.source_nodes)} (限制为 top_k={similarity_top_k})")
        else:
            filtered_nodes = response.source_nodes
            # logger.info(f"[query] ⚠️  未提供 task_id，返回所有节点: {len(filtered_nodes)}")
        
        for i, node in enumerate(filtered_nodes, 1):
            # logger.debug(f"[query] 处理第 {i} 个 source_node")
            metadata = node.metadata if hasattr(node, 'metadata') else {}
            
            # 🔑 过滤：如果是 runtime_memory.json 但没有 workflow 元数据，直接跳过
            # 这样可以过滤掉那些"瘦身版"节点，避免重复和错误的 image_file_path
            kept_path_for_check = None
            for field in ['_physical_path', 'path', 'file_path']:
                if field in metadata and metadata[field]:
                    kept_path_for_check = str(metadata[field])
                    break
            
            if kept_path_for_check and 'runtime_memory.json' in kept_path_for_check.lower():
                # 检查是否有完整的 workflow 元数据
                has_workflow_id = 'workflow_id' in metadata and metadata.get('workflow_id')
                has_step = 'step' in metadata and metadata.get('step')
                
                if not (has_workflow_id and has_step):
                    # 没有完整的 workflow 元数据，跳过这个节点
                    # logger.warning(f"[query] ⚠️  跳过 runtime_memory.json 节点（缺少 workflow 元数据）: {kept_path_for_check}, keys: {list(metadata.keys())}")
                    continue
            
            # 🔑 调试：打印原始 metadata 的 keys 和 image_paths 是否存在
            # logger.debug(f"[query] node.metadata keys: {list(metadata.keys())}")
            # logger.debug(f"[query] node.metadata has image_paths: {'image_paths' in metadata}")
            # if "image_paths" in metadata:
            #     logger.debug(f"[query] node.metadata['image_paths'] = {metadata.get('image_paths')}")
            
            # 🔑 在清理 metadata 之前，先提取 image_paths（重要！）
            # 因为 Pathway 可能在返回时过滤了某些字段，需要从原始 metadata 中提取
            chunk_screenshots = []
            if "image_paths" in metadata:
                image_paths_value = metadata.get("image_paths")
                if image_paths_value:
                    # 优先处理字符串格式（换行符分隔）
                    if isinstance(image_paths_value, str):
                        # 按换行符分割
                        chunk_screenshots = [p.strip() for p in image_paths_value.split('\n') if p.strip()]
                    # 向后兼容：如果是列表格式（旧数据）
                    elif isinstance(image_paths_value, list):
                        chunk_screenshots = image_paths_value
            # else:
            #     # 调试：检查 metadata 中是否有其他相关字段
            #     logger.warning(f"[query] ⚠️  metadata 中没有 image_paths 字段，metadata keys: {list(metadata.keys())}")
            
            # 🔑 清理冗余的路径字段，只保留 file_path
            # ⚠️ 重要：保留所有重要字段（task_id, operation_id, step, workflow_id 等），不要删除
            cleaned_metadata = dict(metadata)
            path_fields = ['file_path', '_physical_path', 'path']
            kept_path = None
            
            # 找到第一个存在的路径字段
            for field in path_fields:
                if field in cleaned_metadata and cleaned_metadata[field]:
                    kept_path = cleaned_metadata[field]
                    break
            
            # 删除所有路径字段，然后只保留 file_path
            # ⚠️ 注意：只删除路径字段，保留其他所有字段（包括 task_id, operation_id 等）
            for field in path_fields:
                cleaned_metadata.pop(field, None)
            
            # 只保留 file_path
            if kept_path:
                cleaned_metadata['file_path'] = kept_path
                # 🔑 修复：image_file_path 只应该指向截图文件，不应该指向 JSON 文件
                # 先尝试从 image_paths 中获取（如果已经找到）
                if chunk_screenshots and len(chunk_screenshots) > 0:
                    # 如果已经找到了截图，使用第一张截图作为 image_file_path
                    cleaned_metadata['image_file_path'] = chunk_screenshots[0]
                else:
                    # 如果还没有找到截图，检查是否是 JSON 文件，如果是则查找同目录下的截图
                    kept_path_lower = str(kept_path).lower()
                    if kept_path_lower.endswith('.json'):
                        # 对于 JSON 文件，查找同目录下的截图
                        json_screenshots = extract_screenshots_from_step(kept_path)
                        if json_screenshots and len(json_screenshots) > 0:
                            cleaned_metadata['image_file_path'] = json_screenshots[0]
                        # 🔑 关键修复：如果找不到截图，不设置 image_file_path（而不是使用 JSON 文件路径）
                        # 这样 query_useit_logs.py 就不会把 JSON 文件路径误当作截图路径
                    else:
                        # 对于非 JSON 文件（如图片文件），检查是否是图片文件
                        if any(kept_path_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']):
                            # 是图片文件，直接使用原路径
                            cleaned_metadata['image_file_path'] = kept_path
                        # 其他类型的文件（如 .txt, .md 等）不设置 image_file_path
            
            # 🔑 清理 _value 中的冗余路径信息（如果 _value 是字典且包含 path）
            if '_value' in cleaned_metadata and isinstance(cleaned_metadata['_value'], dict):
                _value = cleaned_metadata['_value']
                # 如果 _value 中有 path，且我们已经有了 _physical_path，则删除 _value 中的 path
                if 'path' in _value and kept_path:
                    # 保留 _value 中的其他有用信息（created_at, modified_at, owner, size, seen_at）
                    # 但删除 path，因为已经在顶层有 _physical_path 了
                    _value_cleaned = {k: v for k, v in _value.items() if k != 'path'}
                    cleaned_metadata['_value'] = _value_cleaned
            
            # 🔑 如果还没有找到 image_paths，尝试从清理后的 metadata 中读取（向后兼容）
            if not chunk_screenshots and "image_paths" in cleaned_metadata:
                image_paths_value = cleaned_metadata.get("image_paths")
                if image_paths_value:
                    # 优先处理字符串格式（换行符分隔）
                    if isinstance(image_paths_value, str):
                        # 按换行符分割
                        chunk_screenshots = [p.strip() for p in image_paths_value.split('\n') if p.strip()]
                    # 向后兼容：如果是列表格式（旧数据）
                    elif isinstance(image_paths_value, list):
                        chunk_screenshots = image_paths_value
            
            # 🔑 将 image_paths 添加到 cleaned_metadata 中（确保返回的 metadata 中包含 image_paths）
            # 如果从原始 metadata 中提取到了 image_paths，将其添加到 cleaned_metadata
            if chunk_screenshots:
                # 将列表转换回字符串格式（与索引时保持一致）
                cleaned_metadata['image_paths'] = '\n'.join(chunk_screenshots)
            elif "image_paths" in metadata:
                # 如果原始 metadata 中有但提取失败，直接保留原始值
                cleaned_metadata['image_paths'] = metadata.get("image_paths", "")
            else:
                # 即使没有找到，也添加空字符串，保持结构一致
                cleaned_metadata['image_paths'] = ""
                # logger.debug(f"[query] ⚠️  没有找到 image_paths，设置为空字符串")
            
            # 方法2：从 relationships 中读取（备用）
            if not chunk_screenshots and hasattr(node, 'relationships') and node.relationships:
                relationships = node.relationships
                if isinstance(relationships, dict):
                    rel_image_paths = relationships.get("image_paths")
                    if rel_image_paths:
                        if isinstance(rel_image_paths, str):
                            try:
                                import json
                                chunk_screenshots = json.loads(rel_image_paths)
                            except:
                                pass
                        elif isinstance(rel_image_paths, list):
                            chunk_screenshots = rel_image_paths
            
            # 方法3：如果 metadata 中没有，使用文件路径查找（后备方案）
            if not chunk_screenshots and kept_path:
                chunk_screenshots = extract_screenshots_from_step(kept_path)
            
            # 构建基础 chunk 信息（使用清理后的 metadata）
            chunk_info = {
                "chunk_id": node.node_id if hasattr(node, 'node_id') else "",
                "content": node.text if hasattr(node, 'text') else node.get_content(),
                "score": node.score if hasattr(node, 'score') else None,
                "metadata": cleaned_metadata,  # 使用清理后的 metadata
                "node_type": cleaned_metadata.get("node_type", "unknown"),  # parent/child/unknown
                "parent_id": cleaned_metadata.get("parent_id"),  # 如果是子节点，指向父节点
            }
            
            # 添加 image_paths 到 chunk 信息（即使为空也添加，方便前端处理）
            if chunk_screenshots:
                chunk_info["image_paths"] = chunk_screenshots  # 使用 image_paths 字段名（与 metadata 中的一致）
                chunk_info["screenshots"] = chunk_screenshots  # 同时保留 screenshots 字段（向后兼容）
                # 同时添加到总的截图路径列表（去重）
                for screenshot_path in chunk_screenshots:
                    if screenshot_path and screenshot_path not in screenshot_paths:
                        screenshot_paths.append(screenshot_path)
            else:
                # 即使没有截图，也添加空列表，保持结构一致
                chunk_info["image_paths"] = []
                chunk_info["screenshots"] = []
                # logger.debug(f"[query] ⚠️  chunk_info 中添加了空的 image_paths 列表")
            
            chunks.append(chunk_info)
    
    
    result = {
        "answer": answer,
        "chunks": chunks,
        "screenshots": screenshot_paths  # 所有相关截图的路径列表（用于前端展示证据）
    }
    
    # 改进：截图辅助检索 - 确保返回截图路径
    # 改进：日志级别与结构化输出
    if screenshot_paths:
        logger.debug(
            f"[query] 找到截图 count={len(screenshot_paths)} "
            f"files={[Path(p).name for p in screenshot_paths[:3]]}..."
            if len(screenshot_paths) > 3 else f"files={[Path(p).name for p in screenshot_paths]}"
        )
    
    return result


__all__ = [
    "create_pathway_retriever",
    "create_query_engine",
    "query",
    "retrieve_only",  # 只检索，不调用 LLM
    "extract_screenshots_from_step",
    "extract_screenshot_from_step",  # 向后兼容
]


