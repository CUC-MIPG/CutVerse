"""
切块保存工具（测试功能，正式版需删除）

在索引过程中，将所有切块保存到文件中，方便后续查看和分析。

⚠️ 注意：这是测试功能，正式版需要删除此文件及相关引用。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Sequence
from datetime import datetime

from llama_index.core.schema import BaseNode, TransformComponent  # type: ignore

# 延迟导入，避免循环依赖
# 注意：ChromaVectorStore 在 chroma_vector_store.py 中定义
# 这里不需要导入，因为 chroma_store 参数是 Any 类型


class ChunkSaver(TransformComponent):
    """保存所有切块到文件的 Transformation
    
    在切块后，将所有块保存到 JSON 文件中，方便后续查看和分析。
    """
    
    def __init__(
        self,
        output_dir: str = "./chunks_export",
        filename: str | None = None,
        save_on_each_batch: bool = False,
        chroma_store: Any = None,  # 可选的 Chroma 存储，用于存储向量
        enable_export: bool = False,  # 是否启用导出功能（默认 False，关闭导出）
    ):
        """初始化切块保存器
        
        Args:
            output_dir: 输出目录
            filename: 输出文件名（如果不提供，将使用时间戳）
            save_on_each_batch: 是否在每个批次后立即保存（默认 False，在最后保存）
            chroma_store: 可选的 Chroma 存储实例，如果提供，会在保存 chunks 时也存储向量到 Chroma
            enable_export: 是否启用导出功能（默认 False，关闭导出。设置为 True 时才会保存 all_chunks_*.json 文件）
        """
        super().__init__()
        # 使用 object.__setattr__ 来绕过 Pydantic 的限制
        output_dir_path = Path(output_dir)
        object.__setattr__(self, '_output_dir', output_dir_path)
        object.__setattr__(self, '_filename', filename)
        object.__setattr__(self, '_save_on_each_batch', save_on_each_batch)
        object.__setattr__(self, '_chroma_store', chroma_store)
        object.__setattr__(self, '_enable_export', enable_export)
        
        # 存储所有块
        object.__setattr__(self, '_all_chunks', [])
        
        # 存储文本到 node 的映射，用于在 aget_text_embedding 调用时查找对应的 node
        # key: 文本内容（或文本的 hash），value: node 对象
        object.__setattr__(self, '_text_to_node_map', {})
        
        # 只有在启用导出功能时才创建输出目录和设置文件名
        if enable_export:
            # 创建输出目录
            output_dir_path.mkdir(parents=True, exist_ok=True)
            
            # 如果没有指定文件名，使用时间戳
            if not filename:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                object.__setattr__(self, '_filename', f"all_chunks_{timestamp}.json")
            
            output_file_path = output_dir_path / getattr(self, '_filename')
            object.__setattr__(self, '_output_file', output_file_path)
            print(f"   - 输出文件: {output_file_path}")
            print(f"   - 批次保存: {save_on_each_batch}")
        else:
            # 导出功能关闭时，不需要设置输出文件路径
            object.__setattr__(self, '_output_file', None)
            print(f"   - 导出功能: 已关闭（不会生成 all_chunks_*.json 文件，不会创建输出目录）")
        if chroma_store:
            print(f"   - Chroma 存储: 已启用")
    
    def __call__(self, nodes: Sequence[BaseNode], **kwargs: Any) -> Sequence[BaseNode]:
        """处理文档节点，保存切块信息
        
        Args:
            nodes: 文档节点列表
            **kwargs: 额外参数
        
        Returns:
            原样返回节点列表（不修改）
        """
        if not nodes:
            return nodes
        
        all_chunks = getattr(self, '_all_chunks')
        save_on_each_batch = getattr(self, '_save_on_each_batch', False)
        
        # 第一遍：收集所有有物理路径的 chunks，用于后续推断
        # 用于处理那些没有物理路径的 chunks（如 start/end 节点）
        operation_id_map = {}  # 用于存储已知的 operation_id（只从物理路径中提取）
        path_map = {}  # 用于存储已知的路径信息
        
        # 先遍历一遍，只从物理路径中收集 operation_id
        for node in nodes:
            temp_metadata = dict(node.metadata) if hasattr(node, 'metadata') else {}
            
            # ⭐ 关键修复：如果 metadata 中没有路径，尝试从 node 对象的所有属性中查找
            # Pathway 的 file_path 列可能没有被映射到 node.metadata，但可能在 node 的其他属性中
            if not temp_metadata.get('_physical_path') and not temp_metadata.get('path') and not temp_metadata.get('file_path'):
                # 检查 node 对象是否有 file_path 属性（Pathway 的列可能直接作为属性存在）
                if hasattr(node, 'file_path') and node.file_path:
                    temp_metadata['file_path'] = str(node.file_path)
                elif hasattr(node, '__dict__'):
                    # 检查所有包含 'path' 或 'file' 的属性
                    for attr_name in node.__dict__.keys():
                        if ('path' in attr_name.lower() or 'file' in attr_name.lower()) and attr_name != '_metadata':
                            attr_value = getattr(node, attr_name, None)
                            if attr_value and isinstance(attr_value, str) and ('/' in attr_value or '\\' in attr_value):
                                temp_metadata['file_path'] = attr_value
                                break
            
            # 只从物理路径（_physical_path/path/file_path）中提取 operation_id
            # 不再使用 data_source，因为它是 Windows 路径，不准确
            path_info = temp_metadata.get('_physical_path') or temp_metadata.get('path') or temp_metadata.get('file_path')
            if path_info:
                path_map[path_info] = path_info
                # 从路径中提取 operation_id（上两级目录）
                op_id_from_path = self._extract_operation_id_from_path(path_info)
                if op_id_from_path and op_id_from_path not in operation_id_map:
                    operation_id_map[op_id_from_path] = op_id_from_path
        
        # 第二遍：处理每个块
        # 在处理过程中，动态更新 operation_id_map，这样后续的 chunks 可以使用已处理的 chunks 的 operation_id
        for node in nodes:
            try:
                # 获取基础 metadata
                metadata = dict(node.metadata) if hasattr(node, 'metadata') else {}
                
                # 尝试从 text 中解析 JSON 提取 metadata（补充缺失的字段）
                # 这是因为 FastTextParser 提取的 metadata 可能没有被 Pathway 正确传递
                # 即使 metadata 不为空，也可能缺少 task_id 等关键字段
                # 注意：不提取 operation_id，只从物理路径中提取
                node_text = node.get_content()
                
                # 🔑 将文本和 node 的映射存储起来，用于后续在 aget_text_embedding 调用时查找
                text_to_node_map = getattr(self, '_text_to_node_map', {})
                # 使用文本内容作为 key（如果文本太长，使用 hash）
                text_key = node_text if len(node_text) < 1000 else str(hash(node_text))
                text_to_node_map[text_key] = node
                object.__setattr__(self, '_text_to_node_map', text_to_node_map)
                extracted_metadata = self._extract_metadata_from_text(node_text)
                if extracted_metadata:
                    # 合并提取的 metadata，但优先保留已有的 metadata（避免覆盖）
                    # 注意：不提取 operation_id，只从物理路径中提取
                    for key, value in extracted_metadata.items():
                        if key not in metadata or not metadata.get(key):
                            # 跳过 operation_id，只从物理路径中提取
                            if key != 'operation_id':
                                metadata[key] = value
                
                # 从文件的物理路径中提取操作标识（operation_id/family_id）
                # 这个标识代表同一操作的"家庭"，用于关联同一操作的不同步骤
                # ⚠️ 重要：只从文件的物理路径（path/file_path）中提取，提取上两级目录名
                # 示例路径：api/rag_test/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1-3b32af3c42be/step01/metadata.json
                # 应该提取：0fb5673f-93b6-4478-8ee1-3b32af3c42be（文件的上两级目录）
                
                # 🔑 关键：直接从 Pathway 的原始数据中获取文件路径
                # Pathway 在处理文件时，会在 _metadata 中保存文件的完整路径
                file_path_for_extraction = None
                
                # 方法0：优先从 metadata._physical_path 获取（这是最明确的物理路径字段）
                # 如果 metadata 中没有，尝试从 relationships 中获取
                # 🔑 关键：对于PNG转述生成的chunk，优先识别图片文件路径
                if not file_path_for_extraction:
                    physical_path = metadata.get('_physical_path') or ''
                    if not physical_path and hasattr(node, 'relationships') and node.relationships:
                        # 尝试从 relationships 中获取
                        for key, value in node.relationships.items():
                            if str(key) == '_physical_path' or '_physical_path' in str(key):
                                physical_path = str(value)
                                break
                    if physical_path:
                        physical_path_str = str(physical_path).strip()
                        # 验证是否是有效的文件路径（不是 JSON 对象）
                        if (not physical_path_str.startswith('{') and not physical_path_str.startswith('[') and
                            ('/' in physical_path_str or '\\' in physical_path_str) and
                            len(physical_path_str) <= 1000):
                            # 🔑 关键：优先识别图片文件（对于PNG转述生成的chunk很重要）
                            image_extensions = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.svg', '.ico'}
                            path_lower = physical_path_str.lower()
                            is_image_file = any(path_lower.endswith(ext) for ext in image_extensions)
                            # 如果是图片文件，或者包含常见的文件扩展名，都认为是有效路径
                            if is_image_file or any(ext in physical_path_str for ext in ['.json', '.png', '.jpg', '.jpeg']):
                                file_path_for_extraction = physical_path_str
                
                # ⭐⭐ 根源修复：Pathway 的 _metadata 和 file_path 列都没有被 LlamaIndex 映射到 BaseNode
                # 我们需要通过其他方式获取路径。检查 node.relationships 中的 SOURCE 节点是否包含路径信息
                if not file_path_for_extraction:
                    if hasattr(node, 'relationships') and node.relationships:
                        try:
                            # 检查 relationships 中的 SOURCE 节点
                            from llama_index.core.schema import NodeRelationship
                            source_rel = node.relationships.get(NodeRelationship.SOURCE)
                            if source_rel:
                                # source_rel 可能是一个 BaseNode 对象
                                if hasattr(source_rel, 'metadata') and source_rel.metadata:
                                    source_meta = source_rel.metadata
                                    # 从 SOURCE 节点的 metadata 中提取路径
                                    for key in ['_physical_path', 'path', 'file_path', 'image_file_path']:
                                        if key in source_meta and source_meta[key]:
                                            path_val = str(source_meta[key]).strip()
                                            if path_val and ('/' in path_val or '\\' in path_val):
                                                path_lower = path_val.lower()
                                                is_image = any(path_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'])
                                                if is_image:
                                                    file_path_for_extraction = path_val
                                                    # print(f"✅ [ChunkSaver] 从 node.relationships.SOURCE.metadata 提取到图片路径: {path_val}")
                                                    break
                        except Exception as e:
                            # 静默失败，不影响主流程
                            pass
                
                # 方法1：尝试从 node 对象的原始 _metadata 属性中获取（如果存在）
                # 🔑 关键：这是 PNG 转述 chunk 获取图片路径的主要方式
                if not file_path_for_extraction:
                    if hasattr(node, '_metadata') and node._metadata:
                        try:
                            meta_value = None
                            
                            # 情况1：_metadata 本身就是 dict（pipeline 返回的 enriched_metadata）
                            if isinstance(node._metadata, dict):
                                meta_value = node._metadata
                            # 情况2：Pathway 的 _metadata 是 Json 类型，需要提取 _value
                            elif hasattr(node._metadata, '_value'):
                                meta_value = node._metadata._value
                            
                            # 从 meta_value 中提取路径
                            if meta_value and isinstance(meta_value, dict):
                                # ⭐ 优先查找图片文件路径（对于 PNG caption chunk 最重要）
                                # 按优先级顺序查找：_physical_path, path, file_path, image_file_path
                                for key in ['_physical_path', 'path', 'file_path', 'image_file_path', '_source', 'source', 'file', 'filename', 'name']:
                                    if key in meta_value and meta_value[key]:
                                        path_val = str(meta_value[key]).strip()
                                        # 排除 Windows 路径和空值
                                        if path_val and not (len(path_val) > 1 and path_val[1] == ':'):
                                            # 🔑 检查是否是文件路径（包含路径分隔符）
                                            if '/' in path_val or '\\' in path_val:
                                                # 对于图片文件，直接使用；对于其他文件，需要包含扩展名
                                                path_lower = path_val.lower()
                                                is_image = any(path_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'])
                                                is_json = path_lower.endswith('.json')
                                                if is_image or is_json:
                                                    file_path_for_extraction = path_val
                                                    # if is_image:
                                                    #     print(f"✅ [ChunkSaver] 从 node._metadata 提取到图片路径: {path_val} (key={key})")
                                                    # break
                                if file_path_for_extraction:
                                    break
                        except Exception as e:
                            print(f"⚠️  [ChunkSaver] 从 node._metadata 提取路径时出错: {e}")
                            import traceback
                            traceback.print_exc()  # 🔍 添加详细错误信息，方便调试
                
                # 方法2：从 metadata 的 path、file_path 中提取（这是已经处理过的路径）
                if not file_path_for_extraction:
                    path_from_metadata = metadata.get('path') or metadata.get('file_path') or ''
                    if path_from_metadata:
                        path_str = str(path_from_metadata).strip()
                        # 验证是否是有效的文件路径（不是 JSON 对象）
                        if (not path_str.startswith('{') and not path_str.startswith('[') and
                            ('/' in path_str or '\\' in path_str) and
                            len(path_str) <= 1000):
                            file_path_for_extraction = path_str
                        else:
                            print(f"⚠️  [ChunkSaver] metadata.path/file_path 不是有效的文件路径，已忽略: {path_str[:100] if len(path_str) > 100 else path_str}")
                
                # ⭐ 根源修复：直接从 node 对象属性中读取 file_path（Pathway 的列可能直接作为属性）
                if not file_path_for_extraction:
                    # 方法 2.1：检查 node.file_path 属性（Pathway 的普通列）
                    if hasattr(node, 'file_path') and node.file_path:
                        file_path_val = str(node.file_path).strip()
                        if file_path_val and ('/' in file_path_val or '\\' in file_path_val):
                            file_path_for_extraction = file_path_val
                            # print(f"✅ [ChunkSaver] 从 node.file_path 属性直接读取到路径: {file_path_val}")
                    
                    # 方法 2.2：检查 node.ref_doc_id（可能包含路径信息）
                    if not file_path_for_extraction and hasattr(node, 'ref_doc_id') and node.ref_doc_id:
                        ref_doc_id = str(node.ref_doc_id).strip()
                        # 检查是否是文件路径（不是 UUID）
                        if ('/' in ref_doc_id or '\\' in ref_doc_id) and len(ref_doc_id) > 20:
                            path_lower = ref_doc_id.lower()
                            # 优先匹配图片文件
                            if any(path_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']):
                                file_path_for_extraction = ref_doc_id
                                # print(f"✅ [ChunkSaver] 从 node.ref_doc_id 读取到图片路径: {ref_doc_id}")
                            # 也接受 JSON 文件
                            elif path_lower.endswith('.json'):
                                file_path_for_extraction = ref_doc_id
                    
                    # 方法 2.3：遍历 node 的所有属性
                    if not file_path_for_extraction and hasattr(node, '__dict__'):
                        # 检查所有包含 'path' 或 'file' 的属性（排除 _metadata）
                        for attr_name in node.__dict__.keys():
                            if ('path' in attr_name.lower() or 'file' in attr_name.lower()) and attr_name != '_metadata':
                                attr_value = getattr(node, attr_name, None)
                                if attr_value and isinstance(attr_value, str):
                                    attr_str = str(attr_value).strip()
                                    # 检查是否是有效的文件路径
                                    if attr_str and ('/' in attr_str or '\\' in attr_str) and not attr_str.startswith('{'):
                                        path_lower = attr_str.lower()
                                        # 优先匹配图片文件
                                        if any(path_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']):
                                            file_path_for_extraction = attr_str
                                            # print(f"✅ [ChunkSaver] 从 node.{attr_name} 属性读取到图片路径: {attr_str}")
                                            break
                                        # 也接受 JSON 文件
                                        elif path_lower.endswith('.json'):
                                            file_path_for_extraction = attr_str
                                            break
                
                # 方法3：已删除 - 不再从 data_source 获取路径
                # 原因：data_source 是 Windows 路径，不准确，且现在已有 _physical_path 字段
                # 如果需要提取 operation_id，可以从 metadata.data_source 中提取，但不用于查找图片
                
                # 如果还是没有路径，尝试从 node 对象的其他属性中获取本地物理路径
                if not file_path_for_extraction:
                    debug_printed = False
                    
                    # 尝试从 node 对象的 id_ 属性中获取（Pathway 可能在这里保存文件路径）
                    if hasattr(node, 'id_') and node.id_:
                        node_id_str = str(node.id_)
                        # 如果 id_ 包含路径信息（不是 UUID）
                        if '/' in node_id_str or '\\' in node_id_str:
                            # 🔑 检查是否是文件路径（通过文件扩展名或路径分隔符识别）
                            if '.' in node_id_str.split('/')[-1] or '.' in node_id_str.split('\\')[-1] or '/' in node_id_str or '\\' in node_id_str:
                                file_path_for_extraction = node_id_str
                                if not debug_printed:
                                    debug_printed = True
                    
                    # 尝试从 node 对象的 ref_doc_id 属性中获取
                    if not file_path_for_extraction and hasattr(node, 'ref_doc_id'):
                        ref_doc_id = node.ref_doc_id
                        if ref_doc_id and isinstance(ref_doc_id, str):
                            # 检查是否是文件路径（不是 UUID）
                            # 🔑 检查是否是文件路径（通过路径分隔符识别，不再依赖特定目录名）
                            if ('/' in ref_doc_id or '\\' in ref_doc_id) and not re.match(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', ref_doc_id, re.IGNORECASE):
                                file_path_for_extraction = ref_doc_id
                                if not debug_printed:
                                    debug_printed = True
                    
                    # 尝试从 node 对象的所有属性中查找路径
                    if not file_path_for_extraction:
                        # 遍历 node 对象的所有属性，查找可能包含路径的属性
                        # 排除一些明显不是路径的属性
                        excluded_attrs = {'text', 'content', 'get_content', 'get_metadata', 'metadata', 'relationships'}
                        for attr_name in dir(node):
                            if attr_name.startswith('_') or attr_name in excluded_attrs:
                                continue
                            try:
                                attr_value = getattr(node, attr_name, None)
                                if attr_value and isinstance(attr_value, str):
                                    # 首先验证不是 JSON 对象
                                    attr_str = str(attr_value).strip()
                                    if attr_str.startswith('{') or attr_str.startswith('['):
                                        continue  # 跳过 JSON 对象
                                    # 检查长度是否合理（文件路径通常不会超过 1000 字符）
                                    if len(attr_str) > 1000:
                                        continue  # 跳过太长的字符串（可能是 JSON）
                                    # 检查是否包含路径信息（必须是本地路径，不是 Windows 路径）
                                    # 🔑 检查是否是文件路径（通过路径分隔符和文件扩展名识别）
                                    if ('/' in attr_value or '\\' in attr_value) and ('.json' in attr_value or '.png' in attr_value or '.jpg' in attr_value or len(attr_value) > 50):
                                        # 排除 Windows 路径（C:\...）
                                        if not (len(attr_value) > 1 and attr_value[1] == ':'):
                                            # 检查是否是文件路径（包含文件扩展名或特定目录结构）
                                            if '.' in attr_value.split('/')[-1] or '.' in attr_value.split('\\')[-1]:
                                                file_path_for_extraction = attr_value
                                                if not debug_printed:
                                                    debug_printed = True
                                                break
                            except Exception:
                                continue
                    
                    # 如果还是没找到，跳过（不再打印调试信息）
                    if not file_path_for_extraction:
                        pass
                    
                    # 尝试从 relationships 中查找路径信息
                    if not file_path_for_extraction and hasattr(node, 'relationships') and node.relationships:
                        # 某些情况下，relationships 可能包含文档引用
                        # 遍历 relationships 查找可能的路径信息
                        for rel_value in node.relationships.values():
                            # 🔑 检查是否是文件路径（通过路径分隔符识别）
                            if isinstance(rel_value, str) and ('/' in rel_value or '\\' in rel_value):
                                # 排除 Windows 路径
                                if not (len(rel_value) > 1 and rel_value[1] == ':'):
                                    # 尝试从 relationship 字符串中提取路径
                                    if 'path=' in rel_value or 'file' in rel_value.lower():
                                        # 尝试提取可能的路径片段
                                        parts = rel_value.split()
                                        for part in parts:
                                            # 🔑 检查是否是文件路径（通过路径分隔符和文件扩展名识别）
                                            if ('/' in part or '\\' in part) and ('.json' in part or '.png' in part or '.jpg' in part) and not (len(part) > 1 and part[1] == ':'):
                                                file_path_for_extraction = part
                                                break
                                        if file_path_for_extraction:
                                            break
                
                # 🔑 关键：优先从文件路径提取 operation_id 和 task_id
                # ⚠️ 重要：task_id 和 operation_id 应该始终从同一个路径中提取，保持一致
                operation_id = None
                task_id_from_path = None
                if file_path_for_extraction:
                    operation_id = self._extract_operation_id_from_path(file_path_for_extraction)
                    if operation_id:
                        # operation_id 和 task_id 都从路径中提取，保持一致
                        task_id_from_path = operation_id
                        metadata['operation_id'] = operation_id
                        # ⚠️ 关键修复：task_id 应该始终从路径中提取，覆盖任何其他来源的值
                        # 这样可以确保 task_id 和 operation_id 保持一致
                        metadata['task_id'] = task_id_from_path
                        # 更新 operation_id_map，供后续 chunks 使用
                        if operation_id not in operation_id_map:
                            operation_id_map[operation_id] = operation_id
                    else:
                        print(f"⚠️  [ChunkSaver] 无法从路径提取 operation_id (路径: {file_path_for_extraction})")
                    
                    # 🔑 不再依赖特定目录名，直接提取相对路径（从 operation_id 开始）
                    if operation_id:
                        relative_path = self._extract_relative_path_from_uuid(file_path_for_extraction, operation_id)
                    else:
                        relative_path = None
                    if relative_path:
                        metadata['relative_path'] = relative_path
                
                # 🔑 关键检查：如果chunk没有文件路径信息，且无法从text中提取到关键信息，则跳过
                # 这是为了避免添加不完整的chunk（如切块导致的片段，没有metadata字段）
                if not file_path_for_extraction:
                    # 检查是否从text的JSON中提取到了关键信息（如_physical_path、step等）
                    has_key_info_from_text = False
                    try:
                        import json
                        text_data = json.loads(node_text)
                        if isinstance(text_data, dict):
                            # 检查text的JSON中是否有metadata字段，且metadata中有关键信息
                            text_metadata = text_data.get('metadata', {})
                            if isinstance(text_metadata, dict):
                                has_key_info_from_text = any(
                                    key in text_metadata for key in ['_physical_path', 'path', 'file_path', 'step']
                                )
                    except Exception:
                        # text不是JSON，继续处理（可能是普通文本chunk）
                        pass
                    
                    # 检查metadata中是否有关键信息
                    has_key_info_in_metadata = any(
                        key in metadata for key in ['_physical_path', 'path', 'file_path', 'step']
                    )
                    
                    # 如果既没有文件路径，也没有从text或metadata中提取到关键信息
                    # 检查是否需要跳过这个不完整的chunk
                    if not has_key_info_from_text and not has_key_info_in_metadata:
                        should_skip = False
                        skip_reason = ""
                        
                        # 检查1：text是JSON但没有metadata字段（可能是切块导致的片段）
                        try:
                            import json
                            text_data = json.loads(node_text)
                            if isinstance(text_data, dict) and 'metadata' not in text_data:
                                should_skip = True
                                skip_reason = "text是JSON但没有metadata字段"
                        except Exception:
                            # text不是JSON，继续检查其他情况
                            pass
                        
                        # 检查2：text包含"二进制"或"已省略"等占位符（如"[二进制图片数据已省略]"）
                        if not should_skip:
                            placeholder_keywords = ['二进制', '已省略', '[二进制', 'binary', 'Binary', '省略']
                            if any(keyword in node_text for keyword in placeholder_keywords):
                                should_skip = True
                                skip_reason = "text包含二进制占位符"
                        
                        # 如果应该跳过，则跳过
                        if should_skip:
                            # print(f"⚠️  [ChunkSaver] 跳过不完整的chunk（{skip_reason}，没有文件路径信息）: node_id={node.node_id if hasattr(node, 'node_id') else 'unknown'}")
                            continue
                
                # 🔑 修复：禁止跨chunk推断operation_id/task_id
                # 核心原则：task_id和operation_id一律从"自己这条记录的物理路径"计算，绝不从其它chunk猜
                # 如果当前chunk没有路径，宁可不设operation_id/task_id，也不要乱猜
                # 
                # 已删除以下跨chunk推断逻辑（避免不同任务之间互相"污染"）：
                # 1. 不再从path_map里拿别的chunk的路径来推断当前chunk的operation_id/task_id
                # 2. 不再从operation_id_map里拿"同一批次第一个operation_id"来填
                # 3. 不再从self._all_chunks（历史chunk）里找一个operation_id强行套用
                
                # 🔑 在创建 chunk 之前，先从 text 的 JSON 中提取内容
                # 1. 提取 metadata 字段的内容（包括从 metadata.json 合并过来的文件级别信息）
                # 2. 提取顶层字段中节点特定的字段（如 processed_node_id, processed_node_type 等）
                # 注意：文件级别的信息（workflow_id, task_id, node_id, step 等）应该从 metadata.json 中提取
                # 这些信息对所有来自同一个文件的 chunks 都是相同的，这是正确的，因为它们代表文件级别的元数据
                json_metadata_from_text = {}
                node_specific_fields = {}
                try:
                    node_text = node.get_content()
                    if node_text:
                        import json
                        text_data = json.loads(node_text)
                        if isinstance(text_data, dict):
                            # 1. 提取 JSON 对象的 metadata 字段中的内容（文件级别的信息）
                            # 这些信息来自 metadata.json，应该被合并到所有来自同一个文件的 chunks 中
                            json_metadata = text_data.get('metadata', {})
                            if isinstance(json_metadata, dict):
                                json_metadata_from_text = json_metadata
                            
                            # 2. 提取顶层字段中节点特定的字段（这些字段每个节点可能不同）
                            # 这些字段包括：processed_node_id, processed_node_type, status, error_message 等
                            node_specific_keys = ['processed_node_id', 'processed_node_type', 'status', 'error_message']
                            for key in node_specific_keys:
                                if key in text_data:
                                    node_specific_fields[key] = text_data[key]
                except Exception:
                    pass
                
                # 🔑 合并 JSON metadata 到 metadata 中（保留已有的 metadata，只添加新字段）
                # ⚠️ 关键：task_id 和 operation_id 必须从路径提取，不要被 JSON metadata 覆盖
                protected_fields = {'task_id', 'operation_id'}  # 这些字段必须从路径提取
                for key, value in json_metadata_from_text.items():
                    # 如果字段已经在 metadata 中（可能是从路径提取的），且是受保护字段，则跳过
                    if key in protected_fields and key in metadata:
                        continue
                    if key not in metadata:
                        metadata[key] = value
                
                # 🔑 合并节点特定字段到 metadata 中（这些字段会覆盖 metadata 字段中的同名字段，因为它们是节点特定的）
                for key, value in node_specific_fields.items():
                    metadata[key] = value
                
                chunk_info = {
                    "node_id": node.node_id if hasattr(node, 'node_id') else None,
                    "text": node.get_content(),
                    "metadata": metadata,
                }
                
                # 尝试获取更多信息
                relationships_dict = {}
                if hasattr(node, 'relationships'):
                    relationships_dict = {
                        str(k): str(v) for k, v in node.relationships.items()
                    } if node.relationships else {}
                
                # 确保 operation_id 被添加到 metadata 中
                if operation_id:
                    # 优先添加到 metadata
                    if 'operation_id' not in metadata:
                        metadata['operation_id'] = operation_id
                    # 直接修改 node.metadata（如果可能）
                    try:
                        if hasattr(node, 'metadata') and hasattr(node.metadata, '__setitem__'):
                            node.metadata['operation_id'] = operation_id
                    except Exception as e:
                        print(f"⚠️  [ChunkSaver] 无法直接修改 node.metadata 添加 operation_id: {e}")
                
                # 🔑 关键：将文件路径直接添加到 node.metadata 中，这样后续处理就能直接使用
                # 注意：只保留 file_path 作为唯一路径字段
                if file_path_for_extraction:
                    # 直接修改 node.metadata（如果可能）
                    try:
                        if hasattr(node, 'metadata') and hasattr(node.metadata, '__setitem__'):
                            node.metadata['file_path'] = str(file_path_for_extraction)
                            # 移除冗余的路径字段
                            node.metadata.pop('_physical_path', None)
                            node.metadata.pop('path', None)
                    except Exception as e:
                        print(f"⚠️  [ChunkSaver] 无法直接修改 node.metadata: {e}")
                    
                    # 同时更新 metadata 字典（用于后续处理，但会被清理，只保留 operation_id 和 image_paths）
                    metadata['file_path'] = str(file_path_for_extraction)
                    metadata.pop('_physical_path', None)
                    metadata.pop('path', None)
                
                # 🔑 查找图片文件路径
                # 优先使用本地路径，如果没有则转换 Windows 路径
                image_search_path = None
                
                # 🔑 验证 file_path_for_extraction 是否是有效的文件路径（而不是 JSON 对象）
                # 如果 file_path_for_extraction 看起来像 JSON（以 { 或 [ 开头），则忽略它
                if file_path_for_extraction:
                    file_path_str = str(file_path_for_extraction).strip()
                    # 检查是否是 JSON 对象/数组（以 { 或 [ 开头）
                    if file_path_str.startswith('{') or file_path_str.startswith('['):
                        # 这是 JSON 对象，不是文件路径，清空它
                        print(f"⚠️  [ChunkSaver] file_path_for_extraction 是 JSON 对象，不是文件路径，已忽略")
                        file_path_for_extraction = None
                    # 检查是否包含路径分隔符（有效的文件路径应该包含 / 或 \）
                    elif '/' not in file_path_str and '\\' not in file_path_str:
                        # 没有路径分隔符，可能不是有效的文件路径
                        print(f"⚠️  [ChunkSaver] file_path_for_extraction 不包含路径分隔符，已忽略: {file_path_str[:100]}")
                        file_path_for_extraction = None
                    # 检查长度是否合理（文件路径通常不会超过 1000 字符）
                    elif len(file_path_str) > 1000:
                        # 路径太长，可能是 JSON 对象被误认为是路径
                        print(f"⚠️  [ChunkSaver] file_path_for_extraction 太长（{len(file_path_str)} 字符），可能是 JSON 对象，已忽略")
                        file_path_for_extraction = None
                
                # 方法1：优先使用从 node._metadata 获取的本地路径
                if file_path_for_extraction:
                    # 检查是否是 Windows 路径
                    is_windows_path = len(file_path_for_extraction) > 1 and file_path_for_extraction[1] == ':'
                    if not is_windows_path:
                        # 本地路径，直接使用
                        image_search_path = file_path_for_extraction
                    else:
                        # Windows 路径，转换为本地路径
                        converted_path = self._convert_data_source_to_linux_path(file_path_for_extraction)
                        if converted_path:
                            image_search_path = converted_path
                
                # 方法2：如果没有，使用 metadata 中的 path/file_path
                if not image_search_path:
                    path_from_metadata = metadata.get('path') or metadata.get('file_path')
                    if path_from_metadata:
                        path_str = str(path_from_metadata).strip()
                        # 验证是否是有效的文件路径（不是 JSON 对象）
                        if (not path_str.startswith('{') and not path_str.startswith('[') and
                            ('/' in path_str or '\\' in path_str) and
                            len(path_str) <= 1000):
                            image_search_path = path_str
                        else:
                            print(f"⚠️  [ChunkSaver] metadata.path/file_path 不是有效的文件路径，已忽略: {path_str[:100] if len(path_str) > 100 else path_str}")
                
                # 方法3：已删除 - 不再从 data_source 获取路径查找图片
                # 原因：data_source 是 Windows 路径，不准确，且现在已有 _physical_path 字段
                
                # 查找图片文件
                image_paths = []
                image_extensions = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.svg', '.ico'}
                
                # 🔑 关键修复：识别 PNG 转述 chunk，只绑定单张图片，不扫描目录
                # PNG 转述 chunk 的特征：
                # 1. 文件路径本身就是图片文件（.png, .jpg 等）
                # 2. 文本内容较短（通常是 caption，如"这"）
                node_text = node.get_content() if hasattr(node, 'get_content') else ''
                is_png_caption_chunk = False
                
                # ⭐⭐ 第二处可选 debug：如果所有路径尝试完后还是空，且是短文本 chunk
                if not file_path_for_extraction:
                    node_text_stripped = node_text.strip() if node_text else ""
                    if len(node_text_stripped) <= 10:  # 短文本，可能是 PNG caption
                        try:
                            if not hasattr(self.__class__, '_chunk_path_debug_count'):
                                self.__class__._chunk_path_debug_count = 0
                            
                            if self.__class__._chunk_path_debug_count < 20:  # 只打印前 20 次
                                self.__class__._chunk_path_debug_count += 1
                                node_id = getattr(node, "node_id", getattr(node, "id_", "unknown"))
                                metadata_keys = list((metadata or {}).keys()) if metadata else []
                                has_metadata_attr = hasattr(node, '_metadata') and node._metadata is not None
                                
                                # ⭐ 关键：检查 node 对象的所有属性，看是否有 file_path 相关的属性
                                node_attrs = []
                                if hasattr(node, '__dict__'):
                                    node_attrs = [k for k in node.__dict__.keys() if 'path' in k.lower() or 'file' in k.lower()]
                                
                                # ⭐ 检查 node.ref_doc_id 是否包含路径信息
                                ref_doc_id_info = ""
                                if hasattr(node, 'ref_doc_id') and node.ref_doc_id:
                                    ref_doc_id_info = str(node.ref_doc_id)[:200]
                                
                                # 尝试获取 node._metadata 的预览
                                node_metadata_preview = ""
                                if has_metadata_attr:
                                    try:
                                        if isinstance(node._metadata, dict):
                                            node_metadata_preview = str(list(node._metadata.keys()))[:200]
                                        elif hasattr(node._metadata, '_value'):
                                            if isinstance(node._metadata._value, dict):
                                                node_metadata_preview = str(list(node._metadata._value.keys()))[:200]
                                            else:
                                                node_metadata_preview = str(node._metadata._value)[:200]
                                        else:
                                            node_metadata_preview = str(node._metadata)[:200]
                                    except Exception:
                                        node_metadata_preview = "<无法获取>"
                                
                                # ⭐ 打印 node 的所有属性（前 10 个），帮助调试
                                all_node_attrs = []
                                if hasattr(node, '__dict__'):
                                    all_node_attrs = list(node.__dict__.keys())[:10]
                                
                                print(
                                    f"⚠️  [IMAGE-DEBUG] ChunkSaver: 未能为短文本 chunk 找到 file_path，"
                                    f"node_id={node_id}, text={node_text_stripped!r}, "
                                    f"metadata_keys={metadata_keys}, "
                                    f"has_node._metadata={has_metadata_attr}, "
                                    f"node._metadata_preview={node_metadata_preview}, "
                                    f"node_attrs_with_path={node_attrs}, "
                                    f"ref_doc_id={ref_doc_id_info}, "
                                    f"all_node_attrs={all_node_attrs}"
                                )
                        except Exception as debug_err:
                            # debug 日志失败不应该影响主流程
                            pass
                
                if file_path_for_extraction:
                    file_path_str = str(file_path_for_extraction).strip()
                    file_path_obj = Path(file_path_for_extraction)
                    path_lower = file_path_str.lower()
                    is_image_by_extension = any(path_lower.endswith(ext) for ext in image_extensions)
                    
                    # 判断是否为 PNG 转述 chunk：文件路径是图片，且文本较短
                    if is_image_by_extension and node_text and len(node_text.strip()) <= 200:
                        is_png_caption_chunk = True
                
                # ⭐⭐ TODO 3：极简策略 - 如果 metadata 里有 file_path 并且是 .png，直接填到 image_paths
                # 这是用户要求的"先只给 png 的 chunk 留 imagepath"的实现
                image_paths = []
                
                # 优先从 metadata 中直接读取 file_path（这是最可靠的来源）
                file_path_from_metadata = metadata.get("file_path") or metadata.get("_physical_path")
                if file_path_from_metadata and isinstance(file_path_from_metadata, str):
                    file_path_str = str(file_path_from_metadata).strip()
                    path_lower = file_path_str.lower()
                    # 如果是图片文件，直接使用
                    if any(path_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']):
                        image_paths.append(file_path_str)
                        # print(f"✅ [ChunkSaver] 从 metadata.file_path 直接提取到图片路径: {file_path_str}")
                
                # 如果 metadata 里没有，但 file_path_for_extraction 有（从其他方法提取的）
                if not image_paths and file_path_for_extraction:
                    file_path_str = str(file_path_for_extraction).strip()
                    path_lower = file_path_str.lower()
                    # 如果是图片文件，使用它
                    if any(path_lower.endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']):
                        image_paths.append(file_path_str)
                        # print(f"✅ [ChunkSaver] 从 file_path_for_extraction 提取到图片路径: {file_path_str}")
                
                # 🔑 PNG 转述 chunk 处理完成：只绑定单张图片，不扫描目录，不跨 chunk 推断
                metadata['image_paths'] = image_paths
                # ⭐ 注意：上面的逻辑已经统一处理了所有情况（包括 PNG caption 和普通 chunk）
                # 这里不再需要 else 分支，因为 image_paths 已经在上面设置好了
                
                # 🔑 精简 metadata 和 relationships，保留重要字段
                # ⭐⭐ TODO 2 修复：确保 file_path 被保留在 cleaned_metadata 中
                # metadata 保留：operation_id, image_paths, file_path + 文件级字段 + 节点级字段 + 文件路径（用于后续匹配 step）
                # 文件级字段（来自 metadata.json）：workflow_id, task_id, node_id, step, ask_step, data_source, time
                # 节点级字段（来自 text 中的 JSON 顶层）：processed_node_id, processed_node_type, status, error_message
                # 文件路径（用于后续匹配正确的 step）：_physical_path（优先）或 path 或 file_path
                cleaned_metadata = {}
                
                # ⭐⭐ 关键修复：优先保留 file_path（这是 PNG caption chunk 的关键字段）
                file_path_to_keep = (
                    metadata.get('file_path') or 
                    metadata.get('_physical_path') or 
                    metadata.get('path')
                )
                if file_path_to_keep:
                    cleaned_metadata['file_path'] = file_path_to_keep
                
                # 必须保留的字段
                operation_id_from_metadata = metadata.get('operation_id')
                if operation_id_from_metadata:
                    cleaned_metadata['operation_id'] = operation_id_from_metadata
                elif operation_id:
                    cleaned_metadata['operation_id'] = operation_id
                # 🔑 将 image_paths 列表转换为字符串（多个路径用换行符分隔）
                cleaned_metadata['image_paths'] = self._image_paths_to_string(image_paths)
                
                # 🔑 关键：只保留 file_path（统一的路径字段）
                file_path_value = (
                    metadata.get('file_path') or 
                    metadata.get('_physical_path') or 
                    metadata.get('path')
                )
                if file_path_value:
                    cleaned_metadata['file_path'] = file_path_value
                
                # 保留文件级字段（来自 metadata.json）
                important_file_level_keys = {
                    'workflow_id', 'task_id', 'node_id', 'step', 'ask_step', 
                    'data_source', 'time', 'user_id'
                }
                for key in important_file_level_keys:
                    if key in metadata:
                        cleaned_metadata[key] = metadata[key]
                
                # 保留节点级字段（来自 text 中的 JSON 顶层字段）
                important_node_level_keys = {
                    'processed_node_id', 'processed_node_type', 
                    'status', 'error_message'
                }
                for key in important_node_level_keys:
                    if key in metadata:
                        cleaned_metadata[key] = metadata[key]
                
                # 如果 metadata 中没有节点级字段，尝试从 text 中提取
                if not any(k in cleaned_metadata for k in important_node_level_keys):
                    try:
                        node_text = node.get_content()
                        if node_text:
                            text_data = json.loads(node_text)
                            if isinstance(text_data, dict):
                                for key in important_node_level_keys:
                                    if key in text_data and key not in cleaned_metadata:
                                        cleaned_metadata[key] = text_data[key]
                    except Exception:
                        pass
                
                # relationships 只保留：NodeRelationship.SOURCE
                # 删除路径字段（_physical_path、path、file_path）、operation_id 和 image_paths
                cleaned_relationships = {}
                # 保留 NodeRelationship.SOURCE（如果存在）
                for key, value in relationships_dict.items():
                    if 'NodeRelationship.SOURCE' in str(key) or 'SOURCE' in str(key):
                        cleaned_relationships[str(key)] = str(value)
                        break
                
                # 更新 chunk_info
                chunk_info["metadata"] = cleaned_metadata
                chunk_info["relationships"] = cleaned_relationships
                
                # 🔑 关键：更新 node.metadata，确保 image_paths 被传递到 Pathway 和 Chroma
                # 因为 Pathway 检索时从 node.metadata 获取数据，而不是从 chunk_info
                if hasattr(node, 'metadata'):
                    # 更新 node.metadata，保留原有字段，添加 cleaned_metadata 中的关键字段
                    node.metadata.update(cleaned_metadata)
                    # 特别确保 image_paths 被添加
                    if 'image_paths' in cleaned_metadata:
                        node.metadata['image_paths'] = cleaned_metadata['image_paths']
                
                all_chunks.append(chunk_info)
                
                # 🔑 如果提供了 chroma_store，并且节点有 embedding，存储到 Chroma
                chroma_store = getattr(self, '_chroma_store', None)
                if chroma_store and hasattr(node, 'embedding') and node.embedding is not None:
                    try:
                        # 调用 chroma_store 存储这个节点（此时 node.metadata 已包含 image_paths）
                        chroma_store([node], **kwargs)
                    except Exception as chroma_error:
                        print(f"⚠️  [ChunkSaver] 存储到 Chroma 时出错: {chroma_error}")
                        import traceback
                        traceback.print_exc()
            except Exception as e:
                print(f"⚠️  [ChunkSaver] 处理节点时出错: {e}")
                continue
        
        # 🔑 先合并 metadata.json 提供的文件级字段，再补充图片路径
        self._merge_metadata_from_files(all_chunks)
        # 🔑 后处理：为没有图片路径的 chunk 补充图片路径
        # ⚠️ 合规修复：已禁用跨 chunk 推断逻辑
        # 不再从同 operation_id 的其他 chunk 中获取图片路径，不再根据 operation_id 和 step 查找
        # 每个 chunk 的 image_paths 只能来自其自身的文件路径信息
        self._fill_missing_image_paths(all_chunks)  # 现在直接返回，不执行任何推断
        
        # 🔑 最终清理：确保所有 chunk 的 metadata 和 relationships 都是精简格式
        # 即使有些 chunk 在补充图片路径时可能没有正确清理，这里统一处理
        # 🔑 注意：保留从 metadata.json 合并过来的字段（如 workflow_id, task_id, step 等）
        for chunk in all_chunks:
            metadata = chunk.get('metadata', {})
            relationships = chunk.get('relationships', {})
            operation_id = metadata.get('operation_id')
            image_paths_raw = metadata.get('image_paths', "")
            
            # 🔑 修复：在构建cleaned_metadata之前，强制根据本chunk的路径校正一次task_id/operation_id
            # 核心原则：task_id和operation_id永远等于这条记录的物理路径的上两级目录名，不依赖任何其它文件/任务
            path_for_ids = (
                metadata.get('_physical_path') or
                metadata.get('path') or
                metadata.get('file_path')
            )
            
            if path_for_ids:
                real_op_id = self._extract_operation_id_from_path(path_for_ids)
                if real_op_id:
                    existing_op_id = metadata.get('operation_id')
                    existing_task_id = metadata.get('task_id')
                    
                    # 🔑 一致性校验：如果已有operation_id/task_id，但和路径不一致，直接覆盖
                    if existing_op_id and existing_op_id != real_op_id:
                        print(f"⚠️  [ChunkSaver] 路径和operation_id不一致，将按路径纠正: "
                              f"path={path_for_ids}, real_op_id={real_op_id}, "
                              f"existing_operation_id={existing_op_id}")
                        metadata['operation_id'] = real_op_id
                        metadata['task_id'] = real_op_id
                    elif existing_task_id and existing_task_id != real_op_id:
                        print(f"⚠️  [ChunkSaver] 路径和task_id不一致，将按路径纠正: "
                              f"path={path_for_ids}, real_op_id={real_op_id}, "
                              f"existing_task_id={existing_task_id}")
                        metadata['operation_id'] = real_op_id
                        metadata['task_id'] = real_op_id
                    elif not existing_op_id or not existing_task_id:
                        # 如果还没有设置，直接设置
                        metadata['operation_id'] = real_op_id
                        metadata['task_id'] = real_op_id
            
            # 🔑 处理 image_paths：可能是字符串或列表（向后兼容）
            if isinstance(image_paths_raw, list):
                image_paths_str = self._image_paths_to_string(image_paths_raw)
            else:
                image_paths_str = str(image_paths_raw) if image_paths_raw else ""
            
            # 🔑 精简 metadata：保留 operation_id、image_paths、文件级字段和节点级字段
            # 文件级字段：workflow_id, task_id, node_id, step, ask_step, data_source, time
            # 节点级字段：processed_node_id, processed_node_type, status, error_message
            cleaned_metadata = {}
            
            # 必须保留的字段
            operation_id_from_metadata = metadata.get('operation_id')
            if operation_id_from_metadata:
                cleaned_metadata['operation_id'] = operation_id_from_metadata
            elif operation_id:
                cleaned_metadata['operation_id'] = operation_id
            elif image_paths_str:
                # 从 image_paths 中提取 operation_id（取第一行）
                first_image_path = image_paths_str.split('\n')[0].strip() if image_paths_str else ""
                if first_image_path:
                    operation_id_from_image = self._extract_operation_id_from_path(first_image_path)
                    if not operation_id_from_image:
                        operation_id_from_image = self._extract_operation_id_from_path_simple(first_image_path)
                    if operation_id_from_image:
                        cleaned_metadata['operation_id'] = operation_id_from_image
            cleaned_metadata['image_paths'] = image_paths_str
            
            # 保留文件级字段（来自 metadata.json）
            important_file_level_keys = {
                'workflow_id', 'task_id', 'node_id', 'step', 'ask_step', 
                'data_source', 'time', 'user_id'
            }
            for key in important_file_level_keys:
                if key in metadata:
                    cleaned_metadata[key] = metadata[key]
            
            # 保留节点级字段（来自 text 中的 JSON 顶层字段）
            important_node_level_keys = {
                'processed_node_id', 'processed_node_type', 
                'status', 'error_message'
            }
            for key in important_node_level_keys:
                if key in metadata:
                    cleaned_metadata[key] = metadata[key]
            
            # 如果 metadata 中没有节点级字段，尝试从 text 中提取
            if not any(k in cleaned_metadata for k in important_node_level_keys):
                try:
                    text = chunk.get('text', '')
                    if text:
                        text_data = json.loads(text)
                        if isinstance(text_data, dict):
                            for key in important_node_level_keys:
                                if key in text_data and key not in cleaned_metadata:
                                    cleaned_metadata[key] = text_data[key]
                except Exception:
                    pass
            
            # 🔑 关键：只保留 file_path（统一的路径字段）
            file_path_value = (
                metadata.get('file_path') or 
                metadata.get('_physical_path') or 
                metadata.get('path')
            )
            if file_path_value:
                cleaned_metadata['file_path'] = file_path_value
            
            chunk['metadata'] = cleaned_metadata
            
            # ⭐ 可选：最终精简后的 metadata 也同步回 node
            self._sync_chunk_metadata_back_to_node(chunk)
            
            # 精简 relationships：只保留 NodeRelationship.SOURCE
            # 删除路径字段（_physical_path、path、file_path）、operation_id 和 image_paths
            cleaned_relationships = {}
            # 保留 NodeRelationship.SOURCE（如果存在）
            for key, value in relationships.items():
                if 'NodeRelationship.SOURCE' in str(key) or 'SOURCE' in str(key):
                    cleaned_relationships[str(key)] = str(value)
                    break
            chunk['relationships'] = cleaned_relationships
        
        # 如果启用批次保存，立即保存
        if save_on_each_batch and all_chunks:
            self._save_chunks()
        
        # 原样返回节点（不修改）
        return nodes
    
    def _save_chunks(self) -> None:
        """保存所有块到文件"""
        # 检查是否启用导出功能
        enable_export = getattr(self, '_enable_export', False)
        if not enable_export:
            # 导出功能已关闭，直接返回
            return
        
        output_file = getattr(self, '_output_file', None)
        if output_file is None:
            # 输出文件未设置，直接返回
            return
        
        try:
            all_chunks = getattr(self, '_all_chunks')
            
            # 准备保存的数据
            export_data = {
                "export_time": datetime.now().isoformat(),
                "total_chunks": len(all_chunks),
                "chunks": all_chunks,
            }
            
            # 保存到 JSON 文件
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"⚠️  [ChunkSaver] 保存块时出错: {e}")
    
    def _extract_metadata_from_text(self, text: str) -> dict[str, Any]:
        """从 text 中提取 metadata（如果 text 是 JSON 格式）
        
        这个方法用于从 text 字段中解析 JSON，提取关键字段到 metadata。
        因为 FastTextParser 提取的 metadata 可能没有被 Pathway 正确传递，
        所以在这里作为备用方案。
        """
        extracted = {}
        
        try:
            # 尝试解析 JSON
            # text 可能是完整的 JSON 字符串，或者是包含 JSON 的文本
            data = json.loads(text)
            
            if isinstance(data, dict):
                # 提取关键字段
                if 'workflow_id' in data:
                    extracted['workflow_id'] = str(data['workflow_id'])
                
                if 'task_id' in data:
                    extracted['task_id'] = str(data['task_id'])
                
                if 'step' in data:
                    extracted['step'] = str(data['step'])
                
                if 'node_id' in data:
                    extracted['node_id'] = str(data['node_id'])
                
                if 'data_source' in data:
                    extracted['data_source'] = str(data['data_source'])
                    # 从 data_source 路径中提取父文件夹信息
                    data_source_path = str(data['data_source'])
                    parent_folder_pattern = r'(\d{6}-\d{6}_gen-act_tid_([0-9a-f-]{36}))'
                    parent_match = re.search(parent_folder_pattern, data_source_path)
                    if parent_match:
                        extracted['parent_folder'] = parent_match.group(1)
                    # 注意：不再从 data_source 中提取 operation_id，只从物理路径（path/file_path）中提取
                
                if 'time' in data:
                    extracted['time'] = str(data['time'])
                
                if 'processed_node_id' in data:
                    extracted['processed_node_id'] = str(data['processed_node_id'])
                
                if 'processed_node_type' in data:
                    extracted['processed_node_type'] = str(data['processed_node_type'])
                
                # 🔑 关键：如果 JSON 中有 metadata 字段，只提取 file_path
                if 'metadata' in data and isinstance(data['metadata'], dict):
                    metadata_obj = data['metadata']
                    # 统一使用 file_path 作为唯一路径字段
                    file_path_value = (
                        metadata_obj.get('file_path') or 
                        metadata_obj.get('_physical_path') or 
                        metadata_obj.get('path')
                    )
                    if file_path_value:
                        extracted['file_path'] = str(file_path_value)
        
        except (json.JSONDecodeError, ValueError, AttributeError):
            # 如果不是有效的 JSON，尝试查找 JSON 片段
            # 有时候 text 可能是 "文件: path\n\n{json_content}"
            try:
                # 尝试找到 JSON 部分（以 { 开头，以 } 结尾）
                json_match = re.search(r'\{.*\}', text, re.DOTALL)
                if json_match:
                    json_str = json_match.group(0)
                    data = json.loads(json_str)
                    # 递归调用自己（现在 text 是纯 JSON）
                    return self._extract_metadata_from_text(json_str)
            except (json.JSONDecodeError, AttributeError):
                pass
        
        return extracted
    
    def _extract_operation_id_from_path(self, file_path: str) -> str | None:
        """从文件路径中提取操作标识（operation_id/family_id）
        
        这个标识代表同一操作的"家庭"，用于关联同一操作的不同步骤。
        
        🔑 按照"上两级目录"的规则提取：
        - 对于路径：/path/to/useit_ai_run_logs/test/step03/file.json
        - 上两级目录是：test（跳过文件名和 step03）
        - 对于路径：/path/to/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1/step03/file.json
        - 上两级目录是：0fb5673f-93b6-4478-8ee1（跳过文件名和 step03）
        
        逻辑：
        1. 从文件路径中提取上两级目录（倒数第三级）
        2. 直接返回该目录名，不检查格式（支持任意格式，如 UUID、test 等）
        
        示例路径：
        - /path/to/useit_ai_run_logs/test/step03/metadata.json → test
        - /path/to/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1/step03/metadata.json → 0fb5673f-93b6-4478-8ee1
        - /path/to/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1-3b32af3c42be/step01/file.json → 0fb5673f-93b6-4478-8ee1-3b32af3c42be
        
        Args:
            file_path: 文件路径（可以是绝对路径或相对路径）
        
        Returns:
            操作标识（上两级目录名），如果找不到则返回 None
        """
        if not file_path:
            return None
        
        # 统一路径分隔符（处理 Windows 和 Linux）
        normalized_path = str(file_path).replace('\\', '/')
        
        # 分割路径
        parts = [p for p in normalized_path.split('/') if p]  # 移除空字符串
        
        # 需要至少3个部分（文件名、step目录、operation_id）
        if len(parts) < 3:
            return None
        
        # 🔑 按照"上两级目录"的规则：跳过文件名（最后一级）和 step 目录（倒数第二级）
        # 提取倒数第三级目录（上两级目录）
        operation_id = parts[-3].strip()
        
        # 如果为空，返回 None
        return operation_id if operation_id else None
    
    def _merge_metadata_and_runtime_chunks(self, all_chunks: list) -> list:
        """合并同一个 step 的 metadata.json 和 runtime_memory.json
        
        策略：
        1. 按 operation_id 和 step 分组
        2. 对于同一个 step，识别 metadata.json 和 runtime_memory.json
        3. 将 metadata.json 的内容合并到 runtime_memory.json 的chunk中
        4. 删除 metadata.json 的chunk
        
        Args:
            all_chunks: 所有chunk的列表
        
        Returns:
            合并后的chunk列表
        """
        if not all_chunks:
            return all_chunks
        
        # 按 operation_id 和 step 分组
        chunks_by_key = {}  # key: (operation_id, step) -> list of chunks
        metadata_chunks = []  # metadata.json chunks
        runtime_chunks = []  # runtime_memory.json chunks
        
        for chunk in all_chunks:
            metadata = chunk.get('metadata', {})
            operation_id = metadata.get('operation_id')
            
            # 🔑 关键：从文件路径中提取 step（而不是从 text 的 JSON 中）
            # 因为同一个 step 目录下的所有文件应该合并
            step = None
            file_path = None
            
            # 从 metadata 中的路径信息提取 step
            for key in ['_physical_path', 'path', 'file_path']:
                path_val = metadata.get(key, '')
                if isinstance(path_val, str) and path_val:
                    file_path = path_val
                    # 从路径中提取 step（如 step01, step02, step03）
                    import re
                    step_match = re.search(r'step(\d+)', path_val, re.IGNORECASE)
                    if step_match:
                        step = step_match.group(1)  # 提取数字部分
                        break
            
            # 如果从路径中提取不到 step，尝试从 text 的 JSON 中提取（备用）
            if not step:
                step = metadata.get('step')
                if not step:
                    text = chunk.get('text', '')
                    try:
                        import json
                        text_data = json.loads(text)
                        if isinstance(text_data, dict) and 'step' in text_data:
                            step = str(text_data['step'])
                    except:
                        pass
            
            # 从文件路径中识别文件类型
            is_metadata = False
            is_runtime = False
            
            if file_path:
                # 优先从路径判断
                if 'metadata.json' in file_path:
                    is_metadata = True
                elif 'runtime_memory.json' in file_path:
                    is_runtime = True
            else:
                # 备用：从 text 中判断
                text = chunk.get('text', '')
                if 'metadata.json' in text or '/metadata.json' in text or '\\metadata.json' in text:
                    is_metadata = True
                elif 'runtime_memory.json' in text or '/runtime_memory.json' in text or '\\runtime_memory.json' in text:
                    is_runtime = True
                else:
                    # 尝试从 metadata 中的路径信息判断
                    for key in ['_physical_path', 'path', 'file_path']:
                        path_val = metadata.get(key, '')
                        if isinstance(path_val, str):
                            if 'metadata.json' in path_val:
                                is_metadata = True
                                break
                            elif 'runtime_memory.json' in path_val:
                                is_runtime = True
                                break
            
            if operation_id and step:
                key = (operation_id, step)
                if key not in chunks_by_key:
                    chunks_by_key[key] = []
                chunks_by_key[key].append(chunk)
                
                # 确保 step 被保存到 metadata 中
                if 'step' not in metadata:
                    metadata['step'] = step
                    chunk['metadata'] = metadata
                
                if is_metadata:
                    metadata_chunks.append((key, chunk))
                elif is_runtime:
                    runtime_chunks.append((key, chunk))
            else:
                if not operation_id:
                    print(f"⚠️  [ChunkSaver] 缺少 operation_id，跳过合并: {file_path}")
                if not step:
                    print(f"⚠️  [ChunkSaver] 缺少 step，跳过合并: {file_path}")
        
        # 合并策略：
        # 1. 对于同一个 step，先合并所有 runtime_memory.json chunks（可能包含多个节点）
        # 2. 然后将 metadata.json 的内容合并到合并后的 runtime_memory.json chunk 中
        
        merged_chunks = []
        processed_keys = set()
        
        # 第一步：按 key 分组 runtime_memory.json chunks
        runtime_by_key = {}
        for (op_id, step), runtime_chunk in runtime_chunks:
            key = (op_id, step)
            if key not in runtime_by_key:
                runtime_by_key[key] = []
            runtime_by_key[key].append(runtime_chunk)
        
        # 第二步：合并同一个 step 的所有 runtime_memory.json chunks
        # 🔑 关键修复：先过滤掉"瘦身版"节点，只保留完整的节点
        merged_runtime_chunks = {}
        for key, runtime_chunk_list in runtime_by_key.items():
            # 🔑 去重逻辑：优先保留有完整 workflow metadata 的节点
            # 检查每个 chunk 是否有完整的 workflow_id 和 step
            complete_chunks = []
            incomplete_chunks = []
            
            for chunk in runtime_chunk_list:
                chunk_metadata = chunk.get('metadata', {})
                has_workflow_id = 'workflow_id' in chunk_metadata and chunk_metadata.get('workflow_id')
                has_step = 'step' in chunk_metadata and chunk_metadata.get('step')
                
                # 同时有 workflow_id 和 step 的才是完整节点
                if has_workflow_id and has_step:
                    complete_chunks.append(chunk)
                else:
                    incomplete_chunks.append(chunk)
            
            # 🔑 优先使用完整节点，如果没有完整节点才使用不完整的
            if complete_chunks:
                # 如果有多个完整节点，选择 metadata 最丰富的那个
                best_chunk = max(complete_chunks, key=lambda c: len(c.get('metadata', {})))
                merged_runtime_chunks[key] = best_chunk
                # if len(complete_chunks) > 1 or incomplete_chunks:
                #     print(f"✅ [ChunkSaver] 去重：step={key[1]}, 保留完整节点（{len(complete_chunks)}个完整，{len(incomplete_chunks)}个不完整）")
            elif len(runtime_chunk_list) == 1:
                # 只有一个chunk，直接使用
                merged_runtime_chunks[key] = runtime_chunk_list[0]
            else:
                # 多个不完整的chunks，合并它们的内容（向后兼容）
                merged_texts = []
                merged_metadata = {}
                all_images = []
                
                for chunk in runtime_chunk_list:
                    chunk_text = chunk.get('text', '')
                    if chunk_text:
                        merged_texts.append(chunk_text)
                    
                    chunk_metadata = chunk.get('metadata', {})
                    # 合并 image_paths（字符串格式，用换行符分隔）
                    chunk_images_str = chunk_metadata.get('image_paths', "")
                    if chunk_images_str:
                        # 将字符串按换行符分割，添加到列表中
                        chunk_images = [p.strip() for p in str(chunk_images_str).split('\n') if p.strip()]
                        all_images.extend(chunk_images)
                    
                    # 保留第一个chunk的metadata作为基础
                    if not merged_metadata:
                        merged_metadata = chunk_metadata.copy()
                
                # 合并所有文本
                merged_text = "\n\n---\n\n".join(merged_texts)
                
                # 创建合并后的chunk（使用第一个chunk作为基础）
                merged_chunk = runtime_chunk_list[0].copy()
                merged_chunk['text'] = merged_text
                
                # 合并 metadata
                if all_images:
                    merged_metadata['image_paths'] = self._image_paths_to_string(list(set(all_images)))
                merged_chunk['metadata'] = merged_metadata
                
                merged_runtime_chunks[key] = merged_chunk
        
        # 第三步：将 metadata.json 的内容合并到对应的 runtime_memory.json chunk 中
        for (op_id, step), metadata_chunk in metadata_chunks:
            key = (op_id, step)
            if key in processed_keys:
                continue
            
            # 查找对应的合并后的 runtime_memory.json chunk
            runtime_chunk = merged_runtime_chunks.get(key)
            
            if runtime_chunk:
                # 合并：将 metadata.json 的内容添加到 runtime_memory.json 的 text 中
                metadata_text = metadata_chunk.get('text', '')
                runtime_text = runtime_chunk.get('text', '')
                
                # 解析 metadata.json 的内容
                try:
                    import json
                    metadata_data = json.loads(metadata_text)
                    if isinstance(metadata_data, dict):
                        # 将 metadata.json 的字段添加到 runtime_memory.json 的 text 中
                        # 格式：在 runtime_memory.json 的内容前添加 metadata 信息
                        merged_text = f"[Metadata from metadata.json]\n{json.dumps(metadata_data, ensure_ascii=False, indent=2)}\n\n[Runtime Memory]\n{runtime_text}"
                        
                        # 更新 runtime_chunk
                        runtime_chunk['text'] = merged_text
                        
                        # 合并 metadata（保留 runtime_memory 的 metadata，但添加 metadata.json 中的字段）
                        runtime_metadata = runtime_chunk.get('metadata', {})
                        metadata_metadata = metadata_chunk.get('metadata', {})
                        
                        # 🔑 关键修复：合并 metadata.json 中的字段
                        # ⚠️ 重要：task_id 和 operation_id 必须从路径提取，不要被 metadata.json 覆盖
                        important_fields_from_metadata_json = [
                            'workflow_id', 'node_id', 'step', 'ask_step', 
                            'data_source', 'time', 'user_id'
                        ]
                        # task_id 和 operation_id 不在列表中，因为它们必须从路径提取
                        for field in important_fields_from_metadata_json:
                            # 优先使用 metadata.json 中的值（如果存在）
                            if field in metadata_data:
                                runtime_metadata[field] = metadata_data[field]
                            # 如果 metadata.json 中没有，但 metadata_metadata 中有，也使用
                            elif field in metadata_metadata:
                                runtime_metadata[field] = metadata_metadata[field]
                        
                        # ⚠️ 关键：确保 task_id 和 operation_id 从路径提取（如果还没有）
                        # 从 runtime_metadata 中的路径信息提取
                        path_for_task_id = (
                            runtime_metadata.get('_physical_path') or 
                            runtime_metadata.get('path') or 
                            runtime_metadata.get('file_path')
                        )
                        if path_for_task_id:
                            extracted_task_id = self._extract_operation_id_from_path(path_for_task_id)
                            if extracted_task_id:
                                # 强制使用从路径提取的值
                                runtime_metadata['task_id'] = extracted_task_id
                                runtime_metadata['operation_id'] = extracted_task_id
                        
                        # 合并 image_paths（取并集，字符串格式）
                        runtime_images_str = runtime_metadata.get('image_paths', "")
                        metadata_images_str = metadata_metadata.get('image_paths', "")
                        # 将字符串转换为列表
                        runtime_images = [p.strip() for p in str(runtime_images_str).split('\n') if p.strip()] if runtime_images_str else []
                        metadata_images = [p.strip() for p in str(metadata_images_str).split('\n') if p.strip()] if metadata_images_str else []
                        all_images = list(set(runtime_images + metadata_images))
                        if all_images:
                            runtime_metadata['image_paths'] = self._image_paths_to_string(all_images)
                        
                        # 确保 operation_id 存在（但不要覆盖 task_id）
                        if 'operation_id' not in runtime_metadata:
                            runtime_metadata['operation_id'] = op_id
                        
                        # 确保 step 存在
                        if 'step' not in runtime_metadata:
                            runtime_metadata['step'] = step
                        
                        runtime_chunk['metadata'] = runtime_metadata
                        
                        # 添加到结果列表
                        merged_chunks.append(runtime_chunk)
                        processed_keys.add(key)
                except Exception as e:
                    print(f"⚠️  [ChunkSaver] 合并 metadata.json 时出错: {e}")
                    # 如果合并失败，保留两个chunk
                    merged_chunks.append(runtime_chunk)
                    merged_chunks.append(metadata_chunk)
                    processed_keys.add(key)
            else:
                # 没有对应的 runtime_memory.json，保留 metadata.json
                merged_chunks.append(metadata_chunk)
                processed_keys.add(key)
        
        # 第四步：添加没有对应的 metadata.json 的 runtime_memory.json chunks
        for key, runtime_chunk in merged_runtime_chunks.items():
            if key not in processed_keys:
                merged_chunks.append(runtime_chunk)
                processed_keys.add(key)
        
        # 添加其他类型的 chunks（既不是 metadata.json 也不是 runtime_memory.json）
        for chunk in all_chunks:
            # 检查是否已经处理过
            metadata = chunk.get('metadata', {})
            operation_id = metadata.get('operation_id')
            
            # 🔑 从文件路径中提取 step（与前面逻辑一致）
            step = None
            for key in ['_physical_path', 'path', 'file_path']:
                path_val = metadata.get(key, '')
                if isinstance(path_val, str) and path_val:
                    import re
                    step_match = re.search(r'step(\d+)', path_val, re.IGNORECASE)
                    if step_match:
                        step = step_match.group(1)
                        break
            
            # 如果从路径中提取不到 step，尝试从 text 的 JSON 中提取（备用）
            if not step:
                step = metadata.get('step')
                if not step:
                    text = chunk.get('text', '')
                    try:
                        import json
                        text_data = json.loads(text)
                        if isinstance(text_data, dict) and 'step' in text_data:
                            step = str(text_data['step'])
                    except:
                        pass
            
            if operation_id and step:
                key = (operation_id, step)
                if key not in processed_keys:
                    # 检查是否是 metadata.json 或 runtime_memory.json
                    file_path = None
                    for k in ['_physical_path', 'path', 'file_path']:
                        path_val = metadata.get(k, '')
                        if isinstance(path_val, str) and path_val:
                            file_path = path_val
                            break
                    
                    is_metadata = False
                    is_runtime = False
                    if file_path:
                        is_metadata = 'metadata.json' in file_path
                        is_runtime = 'runtime_memory.json' in file_path
                    else:
                        text = chunk.get('text', '')
                        is_metadata = 'metadata.json' in text or any('metadata.json' in str(metadata.get(k, '')) for k in ['_physical_path', 'path', 'file_path'])
                        is_runtime = 'runtime_memory.json' in text or any('runtime_memory.json' in str(metadata.get(k, '')) for k in ['_physical_path', 'path', 'file_path'])
                    
                    if not is_metadata and not is_runtime:
                        # 其他类型的chunk，直接添加
                        merged_chunks.append(chunk)
                        processed_keys.add(key)
            else:
                # 没有 operation_id 或 step，直接添加
                merged_chunks.append(chunk)
        
        return merged_chunks
    
    def _extract_operation_id_from_path_simple(self, file_path: str) -> str | None:
        """从文件路径中简单提取倒数第三个路径部分作为 operation_id
        
        例如：
        - /path/to/useit_ai_run_logs/0fb5673f-93b6/step03/image.png → 0fb5673f-93b6
        - /path/to/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1/step03/image.png → 0fb5673f-93b6-4478-8ee1
        
        Args:
            file_path: 文件路径
        
        Returns:
            倒数第三个路径部分，如果路径太短则返回 None
        """
        if not file_path:
            return None
        
        # 统一路径分隔符
        normalized_path = str(file_path).replace('\\', '/')
        
        # 分割路径
        parts = [p for p in normalized_path.split('/') if p]  # 移除空字符串
        
        # 需要至少3个部分（文件名、step目录、operation_id）
        if len(parts) < 3:
            return None
        
        # 倒数第三个部分（跳过文件名和 step 目录）
        operation_id = parts[-3]
        return operation_id if operation_id else None
    
    def _convert_data_source_to_linux_path(self, data_source: str) -> str | None:
        """将 data_source 中的 Windows 路径转换为 Linux 物理路径
        
        智能转换：Windows 路径中的目录名（如 1018-17-42-42_step2）与 Linux 路径中的目录名（如 step02）可能不同
        通过提取 UUID 和 step 信息来构建正确的 Linux 路径
        
        例如：
        Windows: C:/Users/.../useit_ai_run_logs/useit_ai_run_logs/251018-174234_gen-act_tid_0fb5673f-93b6-4478-8ee1-3b32af3c42be/1018-17-42-42_step2/useit_loop_result.json
        Linux: api/rag_test/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1-3b32af3c42be/step02/useit_loop_result.json
        
        Args:
            data_source: Windows 路径
        
        Returns:
            Linux 路径，如果转换失败则返回 None
        """
        if not data_source:
            return None
        
        try:
            # 统一路径分隔符
            normalized_path = str(data_source).replace('\\', '/')
            
            # 🔑 不再依赖 useit_ai_run_logs，改为通过 UUID 和 step 目录结构识别
            # 方法1：直接尝试使用原始路径（如果已经是 Linux 路径）
            path_obj = Path(normalized_path)
            if path_obj.exists():
                return str(path_obj.absolute())
            
            # 如果相对路径不存在，尝试从当前工作目录查找
            cwd_path = Path.cwd() / normalized_path
            if cwd_path.exists():
                return str(cwd_path.absolute())
            
            # 方法2：智能转换（提取 UUID 和 step 信息，不依赖特定目录名）
            # 解析路径：.../UUID/step_dir/filename 或 .../UUID/step_dir/filename
            parts = normalized_path.split('/')
            if len(parts) < 3:
                return None
            
            # 查找包含 UUID 的目录（operation_id）
            uuid_pattern = r'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})'
            operation_id = None
            step_dir = None
            filename = parts[-1]  # 文件名
            
            # 从路径中提取 UUID
            for part in parts:
                uuid_match = re.search(uuid_pattern, part, re.IGNORECASE)
                if uuid_match:
                    operation_id = uuid_match.group(1)
                    # 找到 UUID 后，下一个目录应该是 step 目录
                    uuid_index = parts.index(part)
                    if uuid_index + 1 < len(parts) - 1:  # 确保不是最后一个（文件名）
                        step_dir = parts[uuid_index + 1]
                    break
            
            # 如果找到了 UUID，尝试构建 Linux 路径
            if operation_id:
                # 从 step 目录名中提取 step 编号（如 1018-17-42-42_step2 -> step02）
                step_number = None
                if step_dir:
                    # 尝试从 step_dir 中提取 step 编号
                    step_match = re.search(r'_step(\d+)', step_dir, re.IGNORECASE)
                    if step_match:
                        step_number = int(step_match.group(1))
                    else:
                        # 尝试直接匹配数字
                        step_match = re.search(r'(\d+)', step_dir)
                        if step_match:
                            step_number = int(step_match.group(1))
                
                # 构建 Linux 路径
                # 🔑 不再依赖特定目录名，通过 UUID 和 step 结构识别
                # 从原始路径中提取基础路径（到 UUID 目录的父目录）
                base_path = self._extract_base_path_to_uuid(normalized_path, operation_id)
                
                if step_number is not None:
                    # 使用 step01, step02 格式
                    linux_step_dir = f'step{step_number:02d}'
                    if base_path:
                        linux_path = f'{base_path}/{operation_id}/{linux_step_dir}/{filename}'
                    else:
                        # 如果无法提取基础路径，直接使用 operation_id/step_dir/filename
                        linux_path = f'{operation_id}/{linux_step_dir}/{filename}'
                else:
                    # 如果没有找到 step 编号，使用原始 step_dir
                    if base_path:
                        linux_path = f'{base_path}/{operation_id}/{step_dir}/{filename}'
                    else:
                        linux_path = f'{operation_id}/{step_dir}/{filename}'
                
                # 检查路径是否存在（尝试多种方式）
                path_obj = Path(linux_path)
                if path_obj.exists():
                    return str(path_obj.absolute())
                
                # 如果不存在，尝试从当前工作目录查找
                cwd_path = Path.cwd() / linux_path
                if cwd_path.exists():
                    return str(cwd_path.absolute())
                
                # 🔑 如果还是不存在，递归查找包含该 UUID 和 step 目录的结构
                # 不再硬编码项目根路径，只使用当前工作目录
                for root_dir in [Path.cwd()]:
                    # 查找包含 operation_id 的目录
                    for uuid_dir in root_dir.rglob(operation_id):
                        if uuid_dir.is_dir():
                            test_path = uuid_dir / (linux_step_dir if step_number is not None else step_dir) / filename
                            if test_path.exists():
                                return str(test_path.absolute())
            
            # 方法3：如果都找不到，返回相对路径（让调用者处理）
            return linux_path
        except Exception as e:
            print(f"⚠️  [ChunkSaver] 转换路径时出错: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _image_paths_to_string(self, image_paths: list[str]) -> str:
        """将 image_paths 列表转换为字符串（多个路径用换行符分隔）
        
        Args:
            image_paths: 图片路径列表
            
        Returns:
            字符串格式的图片路径（多个路径用换行符分隔，空列表返回空字符串）
        """
        if not image_paths:
            return ""
        return "\n".join(image_paths)
    
    def _find_images_in_same_folder(self, file_path: str) -> list[str]:
        """查找同文件夹下的图片文件
        
        从文件路径中提取目录，然后扫描该目录查找所有图片文件。
        
        Args:
            file_path: 文件路径（可以是绝对路径或相对路径）
        
        Returns:
            图片文件路径列表，如果找不到则返回空列表
        """
        if not file_path:
            return []
        
        try:
            # 使用 Path 对象处理路径（现在应该是 Linux 路径）
            file_path_obj = Path(file_path)
            
            # 如果是相对路径，尝试从当前工作目录查找（不再硬编码项目根路径）
            if not file_path_obj.is_absolute():
                # 尝试从当前工作目录查找
                cwd_path = Path.cwd() / file_path_obj
                if cwd_path.exists():
                    file_path_obj = cwd_path
            
            # 获取文件所在目录
            dir_path_obj = file_path_obj.parent
            
            # 如果目录不存在，返回空列表
            if not dir_path_obj.exists() or not dir_path_obj.is_dir():
                print(f"⚠️  [ChunkSaver] 目录不存在: {dir_path_obj} (原始路径: {file_path})")
                return []
            
            # 支持的图片格式
            image_extensions = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.svg', '.ico'}
            
            # 查找所有图片文件
            image_paths = []
            try:
                for file in dir_path_obj.iterdir():
                    if file.is_file() and file.suffix.lower() in image_extensions:
                        # 返回绝对路径（统一格式）
                        image_paths.append(str(file.absolute()))
                
                # 按文件名排序
                image_paths.sort()
            except PermissionError:
                print(f"⚠️  [ChunkSaver] 没有权限访问目录: {dir_path_obj}")
                return []
            
            return image_paths
        except Exception as e:
            # 如果出错，返回空列表（不中断处理）
            print(f"⚠️  [ChunkSaver] 查找图片时出错: {e}")
            return []
    
    def _merge_metadata_from_files(self, all_chunks: list[dict]) -> None:
        """根据 operation_id + step 将磁盘上的 metadata.json 合入 chunk metadata"""
        if not all_chunks:
            return

        metadata_cache: dict[tuple[str, int], dict | None] = {}
        path_hints: dict[tuple[str, int], str] = {}
        groups: dict[tuple[str, int], list[dict]] = {}

        for chunk in all_chunks:
            chunk_metadata = chunk.get('metadata', {}) or {}
            operation_id = chunk_metadata.get('operation_id')
            step_value = chunk_metadata.get('step')
            if not operation_id or step_value is None:
                continue
            step_num = self._normalize_step_value(step_value)
            if step_num is None:
                continue

            key = (str(operation_id), step_num)
            groups.setdefault(key, []).append(chunk)

            if key not in path_hints:
                for field in ('_physical_path', 'path', 'file_path', 'relative_path'):
                    hint = chunk_metadata.get(field)
                    if hint:
                        path_hints[key] = str(hint)
                        break

        for key, chunks in groups.items():
            operation_id, step_num = key
            if key not in metadata_cache:
                metadata_cache[key] = self._load_metadata_json_for_step(
                    operation_id,
                    step_num,
                    path_hints.get(key),
                )
            metadata_json = metadata_cache.get(key)
            if not isinstance(metadata_json, dict):
                continue

            for chunk in chunks:
                chunk_metadata = chunk.get('metadata', {}) or {}
                for meta_key, meta_value in metadata_json.items():
                    # 🔑 修复：不覆盖已有字段，尤其是 operation_id / task_id / image_paths
                    # task_id 和 operation_id 必须从路径提取，不允许被 metadata.json 覆盖
                    if meta_key in ('operation_id', 'task_id', 'image_paths'):
                        continue
                    if meta_key not in chunk_metadata or chunk_metadata.get(meta_key) in (None, ''):
                        chunk_metadata[meta_key] = meta_value
                chunk['metadata'] = chunk_metadata

    def _normalize_step_value(self, step_value) -> int | None:
        """将 step 字段统一转换为整数"""
        if isinstance(step_value, int):
            return step_value
        if isinstance(step_value, str):
            step_value = step_value.strip()
            if not step_value:
                return None
            if step_value.isdigit():
                return int(step_value)
            match = re.search(r'(\d+)', step_value)
            if match:
                return int(match.group(1))
        return None

    def _load_metadata_json_for_step(self, operation_id: str, step_num: int, path_hint: str | None) -> dict | None:
        """尝试多种路径定位 metadata.json"""
        step_dir = f"step{step_num:02d}"
        candidate_paths: list[Path] = []

        if path_hint:
            base_path = self._extract_base_path_to_uuid(path_hint, operation_id)
            if base_path:
                candidate_paths.append(Path(base_path) / operation_id / step_dir / "metadata.json")

            hint_path = Path(path_hint)
            for parent in list(hint_path.parents)[:6]:
                if not parent:
                    break
                if parent.name == step_dir:
                    candidate_paths.append(parent / "metadata.json")
                if parent.name == operation_id:
                    candidate_paths.append(parent / step_dir / "metadata.json")

        candidate_paths.append(Path(operation_id) / step_dir / "metadata.json")
        candidate_paths.append(Path.cwd() / operation_id / step_dir / "metadata.json")

        seen = set()
        for candidate in candidate_paths:
            if not candidate:
                continue
            candidate = Path(candidate)
            key = str(candidate)
            if key in seen:
                continue
            seen.add(key)
            try:
                if candidate.exists():
                    with candidate.open('r', encoding='utf-8') as f:
                        metadata = json.load(f)
                    if isinstance(metadata, dict):
                        return metadata
            except Exception as e:
                print(f"⚠️  [ChunkSaver] 读取 metadata.json 失败: {candidate}: {e}")
        return None

    def _fill_missing_image_paths(self, all_chunks: list[dict]) -> None:
        """为没有图片路径的 chunk 补充图片路径
        
        ⚠️ 合规修复：已禁用跨 chunk 推断逻辑
        - 不再从同 operation_id 的其他 chunk 中获取图片路径
        - 不再根据 operation_id 和 step 来查找图片路径
        - 每个 chunk 的 image_paths 只能来自其自身的文件路径信息
        
        策略（已禁用）：
        1. 从同 operation_id 的其他 chunk 中获取图片路径 ❌ 已禁用
        2. 或者根据 operation_id 和 step 来查找图片路径 ❌ 已禁用
        
        Args:
            all_chunks: 所有 chunk 的列表
        """
        # 🔑 合规修复：完全禁用跨 chunk 推断逻辑
        # 每个 chunk 的 image_paths 只能来自其自身的文件路径信息
        # 不允许通过推理/推断来补充 image_paths
        return
    
    def _sync_chunk_metadata_back_to_node(self, chunk: dict) -> None:
        """把 chunk['metadata'] 回写到对应的 node.metadata

        依赖 __call__ 里构建的 self._text_to_node_map：
        key = 文本（<1000）或文本 hash，value = node 对象
        
        Args:
            chunk: chunk 字典，包含 text 和 metadata
        """
        try:
            text = chunk.get("text", "")
            if not text:
                return

            # 和 __call__ 里保持一致的 key 逻辑
            text_key = text if len(text) < 1000 else str(hash(text))

            text_to_node_map = getattr(self, "_text_to_node_map", {}) or {}
            node = text_to_node_map.get(text_key)
            if not node or not hasattr(node, "metadata"):
                return

            chunk_metadata = chunk.get("metadata", {}) or {}
            if not isinstance(chunk_metadata, dict):
                return

            # 尽量不丢原有字段，只是覆盖 / 补充
            try:
                # 尝试直接更新（dict-like 对象）
                if hasattr(node.metadata, 'update'):
                    node.metadata.update(chunk_metadata)
                elif isinstance(node.metadata, dict):
                    node.metadata.update(chunk_metadata)
                else:
                    # 如果是 Pydantic/自定义对象，退回逐项写入
                    for k, v in chunk_metadata.items():
                        try:
                            if hasattr(node.metadata, '__setitem__'):
                                node.metadata[k] = v
                            elif hasattr(node.metadata, '__dict__'):
                                setattr(node.metadata, k, v)
                        except Exception:
                            continue
            except Exception as e:
                # 如果直接更新失败，尝试逐项写入
                for k, v in chunk_metadata.items():
                    try:
                        if hasattr(node.metadata, '__setitem__'):
                            node.metadata[k] = v
                        elif hasattr(node.metadata, '__dict__'):
                            setattr(node.metadata, k, v)
                    except Exception:
                        continue
        except Exception:
            # 回写失败不影响主流程
            pass
    
    def _extract_base_path_to_uuid(self, file_path: str, operation_id: str) -> str | None:
        """从文件路径中提取基础路径（到 operation_id 目录的父目录为止）
        
        🔑 不再依赖特定目录名（如 useit_ai_run_logs），通过 UUID 识别
        
        例如：
        - /path/to/api/rag_test/useit_ai_run_logs/0fb5673f/step03/file.json
          -> api/rag_test/useit_ai_run_logs
        - /home/ubuntu/workspace/difei/useit/useit-backend/api/rag_test/useit_ai_run_logs/0fb5673f/step03/file.json
          -> api/rag_test/useit_ai_run_logs
        - some_dir/0fb5673f/step03/file.json
          -> some_dir
        """
        if not file_path or not isinstance(file_path, str) or not operation_id:
            return None
        
        # 统一路径分隔符
        normalized_path = file_path.replace('\\', '/')
        
        # 查找 operation_id 的位置
        if operation_id not in normalized_path:
            return None
        
        uuid_index = normalized_path.find(operation_id)
        if uuid_index == -1:
            return None
        
        # 提取从开头到 operation_id 目录的父目录的路径
        # 如果 operation_id 在路径开头，返回 None（没有基础路径）
        if uuid_index == 0:
            return None
        
        # 提取 operation_id 之前的部分（不包括 operation_id 本身）
        base_part = normalized_path[:uuid_index].rstrip('/')
        
        # 如果 base_part 是绝对路径，尝试转换为相对路径
        if base_part.startswith('/'):
            # 提取相对路径部分（从最后一个目录开始，或者保留完整路径）
            parts = base_part.split('/')
            # 尝试找到合理的相对路径起点（跳过系统路径部分）
            # 如果路径中包含常见的项目目录，从那里开始
            for i in range(len(parts) - 1, -1, -1):
                # 🔑 尝试找到合理的相对路径起点（不硬编码目录名）
                if parts[i] in ['api', 'rag_test', 'workspace'] or 'log' in parts[i].lower() or 'data' in parts[i].lower():
                    return '/'.join(parts[i:])
            # 如果找不到，返回最后几个目录
            if len(parts) > 2:
                return '/'.join(parts[-2:])
            return base_part
        
        return base_part if base_part else None
    
    def _extract_relative_path_from_uuid(self, file_path: str, operation_id: str) -> str | None:
        """从文件路径中提取相对于 operation_id 目录的路径
        
        🔑 不再依赖特定目录名（如 useit_ai_run_logs），通过 UUID 识别
        
        Args:
            file_path: 文件路径
            operation_id: 操作 ID（UUID）
        
        Returns:
            相对路径（从 operation_id 开始），如果找不到则返回 None
        """
        if not file_path or not operation_id:
            return None
        
        # 统一路径分隔符
        normalized_path = str(file_path).replace('\\', '/')
        
        # 查找 operation_id 的位置
        uuid_index = normalized_path.find(operation_id)
        
        if uuid_index == -1:
            return None
        
        # 提取 operation_id 后面的部分
        relative = normalized_path[uuid_index:]
        relative = relative.lstrip('/')
        
        return relative if relative else None
    
    def _extract_relative_path(self, file_path: str, base_keyword: str) -> str | None:
        """从文件路径中提取相对于指定目录的路径（保留用于向后兼容）
        
        Args:
            file_path: 文件路径
            base_keyword: 基准目录关键词
        
        Returns:
            相对路径，如果找不到则返回 None
        """
        if not file_path:
            return None
        
        # 统一路径分隔符
        normalized_path = str(file_path).replace('\\', '/')
        
        # 查找基准目录的位置（不区分大小写）
        base_index = normalized_path.lower().find(base_keyword.lower())
        
        if base_index == -1:
            return None
        
        # 提取基准目录后面的部分
        relative = normalized_path[base_index + len(base_keyword):]
        relative = relative.lstrip('/')
        
        return relative if relative else None
    
    def _extract_uuid_from_text(self, text: str) -> str | None:
        """从 text 中搜索 UUID 格式的 operation_id
        
        这个方法用于从 text 中搜索 UUID 格式的字符串，即使它们不在标准的路径位置。
        优先搜索在路径中的 UUID（通过路径结构识别，不依赖特定目录名）。
        
        Args:
            text: 要搜索的文本
        
        Returns:
            UUID 字符串，如果找不到则返回 None
        """
        if not text:
            return None
        
        # UUID 格式：8-4-4-4-12 个十六进制字符
        uuid_pattern = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
        
        # 首先尝试从路径中提取（优先搜索在路径分隔符附近的 UUID）
        # 搜索模式：路径分隔符 + UUID（通过路径结构识别）
        path_uuid_patterns = [
            r'[\\/]\.UseIt[\\/]([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})',
            # 🔑 不再依赖特定目录名，直接匹配路径分隔符后的 UUID
            r'[\\/]([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})',
            r'[\\/]([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})[\\/]',  # 路径中的 UUID
        ]
        
        for pattern in path_uuid_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                uuid = match.group(1) if match.groups() else match.group(0)
                # 清理 UUID（移除路径分隔符）
                uuid = uuid.strip('\\/')
                if re.match(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', uuid, re.IGNORECASE):
                    return uuid
        
        # 如果没有在路径中找到，搜索所有 UUID
        # 但优先选择那些看起来像 operation_id 的（比如在路径上下文中）
        all_uuids = re.findall(uuid_pattern, text, re.IGNORECASE)
        if all_uuids:
            # 如果有多个 UUID，优先选择在路径上下文中的
            for uuid in all_uuids:
                # 检查 UUID 是否在路径上下文中（前后有路径分隔符或路径相关字符）
                uuid_context_pattern = rf'[\\/:\s]({re.escape(uuid)})[\\/:\s]'
                if re.search(uuid_context_pattern, text, re.IGNORECASE):
                    return uuid
            # 如果没有找到在路径上下文中的，返回第一个
            return all_uuids[0]
        
        return None
    
    def finalize(self) -> None:
        """完成处理，保存所有块"""
        all_chunks = getattr(self, '_all_chunks', [])
        save_on_each_batch = getattr(self, '_save_on_each_batch', False)
        
        if not save_on_each_batch and all_chunks:
            self._save_chunks()


__all__ = ["ChunkSaver"]

