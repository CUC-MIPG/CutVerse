"""快速文件解析器 - 直接读取 JSON 和 Markdown 文件内容"""

import json
import re
from typing import Any, Dict, List, Tuple


class FastTextParser:
    """快速文本解析器，直接读取文件内容，不做额外转换
    
    适用于：
    - JSON 文件：提取文本内容
    - Markdown 文件：直接读取
    - 纯文本文件：直接读取
    
    性能：比 ParseUnstructured 快 10-100 倍
    """
    
    def __call__(self, data: bytes, **kwargs: Any) -> List[Tuple[str, Dict[str, Any]]]:  # type: ignore
        """解析文件内容
        
        Args:
            data: 文件的二进制内容或字符串内容
            **kwargs: 额外参数（包含 metadata 等）
        
        Returns:
            List of (text, metadata) tuples
        """
        try:
            # 处理两种情况：bytes 或 str
            if isinstance(data, bytes):
                # 尝试解码为文本
                text = data.decode('utf-8', errors='ignore')
            elif isinstance(data, str):
                # 已经是字符串，直接使用
                text = data
            else:
                # 其他类型，转换为字符串
                text = str(data)
            
            # 统一获取 & 规范化 metadata（兼容多种键名）
            metadata = self._coerce_metadata(**kwargs)
            
            file_path = str(
                metadata.get('path') or
                kwargs.get('path') or
                metadata.get('file_path') or
                ''
            )
            
            # 从文件路径中提取操作标识（operation_id/family_id）
            # 这个标识代表同一操作的"家庭"，用于关联同一操作的不同步骤
            operation_id = self._extract_operation_id_from_path(file_path)
            if operation_id:
                # task_id 和 operation_id 都从路径提取，保持一致
                task_id_from_path = operation_id
                metadata['operation_id'] = operation_id
                # ⚠️ 关键：task_id 必须从路径提取，覆盖任何其他来源的值
                metadata['task_id'] = task_id_from_path
                # 🔑 不再依赖特定目录名，通过 UUID 识别相对路径
                # 尝试从路径中提取 operation_id，然后提取相对路径
                import re
                uuid_pattern = r'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})'
                uuid_match = re.search(uuid_pattern, file_path, re.IGNORECASE)
                if uuid_match:
                    operation_id = uuid_match.group(1)
                    # 提取从 operation_id 开始的相对路径
                    uuid_index = file_path.find(operation_id)
                    if uuid_index != -1:
                        relative_path = file_path[uuid_index:].replace('\\', '/')
                    else:
                        relative_path = None
                else:
                    relative_path = None
                if relative_path:
                    metadata['relative_path'] = relative_path
            
            # 根据文件类型处理
            if file_path.endswith('.json'):
                result_text, extracted_metadata = self._parse_json(text, file_path)
                # 将提取的字段合并到 metadata
                if extracted_metadata:
                    metadata.update(extracted_metadata)
            elif file_path.endswith('.md'):
                result_text = self._parse_markdown(text, file_path)
            else:
                result_text = text
            
            # 如果提取到内容，返回
            if result_text and result_text.strip():
                return [(result_text, metadata)]
            
            return []
            
        except Exception as e:
            print(f"⚠️  解析文件失败: {kwargs.get('metadata', {}).get('path', 'unknown')}, 错误: {e}")
            return []
    
    def _coerce_metadata(self, **kwargs: Any) -> Dict[str, Any]:
        """从多种可能的键名里拿到 metadata，并规范化为 dict
        
        兼容 Pathway VectorStoreServer 可能传递的不同键名：
        - metadata
        - _metadata
        - doc_metadata
        - document_metadata
        - metadatas
        - row_metadata
        """
        candidates = [
            'metadata', '_metadata', 'doc_metadata',
            'document_metadata', 'metadatas', 'row_metadata'
        ]
        meta = {}
        for k in candidates:
            v = kwargs.get(k)
            if v:
                meta = v
                break
        
        # 统一成 dict
        if not isinstance(meta, dict):
            try:
                if hasattr(meta, '__dict__'):
                    meta = dict(vars(meta))
                else:
                    meta = dict(meta)  # 可能是 Mapping
            except Exception:
                meta = {}
        
        # 🔑 统一使用 file_path 作为唯一路径字段
        # 从多个可能的来源获取路径，并统一设置为 file_path
        file_path_value = (
            meta.get('file_path') or 
            meta.get('_physical_path') or 
            meta.get('path') or 
            kwargs.get('path') or 
            ''
        )
        if file_path_value:
            meta['file_path'] = str(file_path_value)
        
        # 移除冗余的路径字段
        meta.pop('_physical_path', None)
        meta.pop('path', None)
        
        return meta
    
    def _parse_json(self, text: str, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """解析 JSON 文件，提取可搜索的文本内容和相关字段到 metadata
        
        Args:
            text: JSON 文本内容
            file_path: 文件路径
        
        Returns:
            Tuple of (text, extracted_metadata)
        """
        extracted_metadata = {}
        
        try:
            data = json.loads(text)
            
            # 提取所有字符串值
            texts = []
            self._extract_strings(data, texts)
            
            # 提取关键字段到 metadata（用于 RAG 检索和关联）
            # 这些字段在检索时用于识别同一操作的 chunks
            if isinstance(data, dict):
                # 提取 workflow_id, task_id, step 等字段
                if 'workflow_id' in data:
                    extracted_metadata['workflow_id'] = str(data['workflow_id'])
                
                if 'task_id' in data:
                    extracted_metadata['task_id'] = str(data['task_id'])
                
                if 'step' in data:
                    # step 可能是数字，转换为字符串以便在 metadata 中使用
                    extracted_metadata['step'] = str(data['step'])
                
                if 'node_id' in data:
                    extracted_metadata['node_id'] = str(data['node_id'])
                
                if 'data_source' in data:
                    extracted_metadata['data_source'] = str(data['data_source'])
                    # 从 data_source 路径中提取父文件夹信息
                    data_source_path = str(data['data_source'])
                    # 尝试提取父文件夹（格式: YYMMDD-HHMMSS_gen-act_tid_{task_id}）
                    parent_folder_pattern = r'(\d{6}-\d{6}_gen-act_tid_([0-9a-f-]{36}))'
                    parent_match = re.search(parent_folder_pattern, data_source_path)
                    if parent_match:
                        extracted_metadata['parent_folder'] = parent_match.group(1)
                
                # 提取其他可能有用的字段
                if 'time' in data:
                    extracted_metadata['time'] = str(data['time'])
                
                if 'processed_node_id' in data:
                    extracted_metadata['processed_node_id'] = str(data['processed_node_id'])
                
                if 'processed_node_type' in data:
                    extracted_metadata['processed_node_type'] = str(data['processed_node_type'])
            
            # 组合文件路径和内容
            result = f"文件: {file_path}\n\n"
            result += "\n".join(texts)
            
            return result, extracted_metadata
            
        except json.JSONDecodeError:
            # 如果不是有效的 JSON，返回原始文本
            result = f"文件: {file_path}\n\n{text}"
            return result, extracted_metadata
    
    def _extract_strings(self, obj: Any, texts: List[str], max_depth: int = 10) -> None:  # type: ignore
        """递归提取 JSON 中的所有字符串值"""
        if max_depth <= 0:
            return
            
        if isinstance(obj, dict):
            for key, value in obj.items():
                # 将 key 也加入（作为上下文）
                if isinstance(value, str) and value.strip():
                    texts.append(f"{key}: {value}")
                elif isinstance(value, (int, float, bool)):
                    texts.append(f"{key}: {value}")
                else:
                    self._extract_strings(value, texts, max_depth - 1)
                    
        elif isinstance(obj, list):
            for item in obj:
                self._extract_strings(item, texts, max_depth - 1)
                
        elif isinstance(obj, str) and obj.strip():
            texts.append(obj)
    
    def _extract_operation_id_from_path(self, file_path: str) -> str | None:
        """从文件路径中提取操作标识（operation_id/family_id）
        
        这个标识代表同一操作的"家庭"，用于关联同一操作的不同步骤。
        
        🔑 灵活的提取逻辑（不依赖于固定的路径结构）：
        1. 优先查找路径中符合 UUID 格式的目录名（如 0fb5673f-93b6-4478-8ee1-3b32af3c42be）
        2. 如果找不到纯 UUID，查找包含 UUID 的目录名（如 251018-174234_gen-act_tid_0fb5673f-93b6-4478-8ee1-3b32af3c42be）
        3. 排除常见目录名（如 step01, step02, useit_ai_run_logs 等）
        
        这样即使文件夹名字改变，也能正确提取 operation_id。
        
        示例路径：
        - api/rag_test/useit_ai_run_logs/0fb5673f-93b6-4478-8ee1-3b32af3c42be/step01/metadata.json
        - api/rag_test/my_logs/0fb5673f-93b6-4478-8ee1-3b32af3c42be/step01/metadata.json
        - api/rag_test/useit_ai_run_logs/251018-174234_gen-act_tid_0fb5673f-93b6-4478-8ee1-3b32af3c42be/1018-17-42-42_step2/useit_loop_result.json
        
        Args:
            file_path: 文件路径（可以是绝对路径或相对路径）
        
        Returns:
            操作标识（UUID），如果找不到则返回 None
        """
        if not file_path:
            return None
        
        # 统一路径分隔符（处理 Windows 和 Linux）
        normalized_path = str(file_path).replace('\\', '/')
        
        # 分割路径
        parts = [p for p in normalized_path.split('/') if p]  # 移除空字符串
        
        if len(parts) < 2:
            return None
        
        # UUID 格式：8-4-4-4-12 个十六进制字符
        uuid_pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        
        # 常见目录名（排除这些）
        excluded_names = {
            'rag_test', 'api', 'chunks_export',
            'metadata', 'runtime_memory', 'useit_loop_result',
        }
        
        # 🔑 使用正则表达式匹配所有 step 目录（不硬编码 step01-step10）
        # 匹配 step1, step01, step60, step100 等所有格式
        step_pattern = re.compile(r'^step\d+$', re.IGNORECASE)
        
        # 从后向前遍历路径部分（优先考虑靠近文件的部分）
        # 这样可以找到最接近文件的操作标识
        for i in range(len(parts) - 1, -1, -1):
            part = parts[i].strip()
            if not part:
                continue
            
            # 跳过文件名（包含扩展名的）
            if '.' in part and i == len(parts) - 1:
                continue
            
            # 跳过排除的目录名
            if part.lower() in excluded_names:
                continue
            
            # 🔑 跳过所有 step 目录（使用正则表达式匹配，支持 step1-step999+）
            if step_pattern.match(part):
                continue
            
            # 方法1：如果直接是 UUID 格式，返回
            if re.match(uuid_pattern, part, re.IGNORECASE):
                return part.lower()  # 统一转换为小写
            
            # 方法2：如果目录名中包含 UUID（例如：251018-174234_gen-act_tid_0fb5673f-93b6-4478-8ee1-3b32af3c42be）
            uuid_in_name = re.search(r'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})', part, re.IGNORECASE)
            if uuid_in_name:
                return uuid_in_name.group(1).lower()  # 统一转换为小写
        
        # 如果都没找到，返回 None
        return None
    
    def _extract_relative_path(self, file_path: str, base_keyword: str) -> str | None:
        """从文件路径中提取相对于指定目录的路径
        
        Args:
            file_path: 文件路径
            base_keyword: 基准目录关键词（如 'useit_ai_run_logs'）
        
        Returns:
            相对路径，如果找不到则返回 None
        """
        if not file_path:
            return None
        
        # 统一路径分隔符
        normalized_path = file_path.replace('\\', '/')
        
        # 查找基准目录的位置（不区分大小写）
        base_index = normalized_path.lower().find(base_keyword.lower())
        
        if base_index == -1:
            return None
        
        # 提取基准目录后面的部分
        relative = normalized_path[base_index + len(base_keyword):]
        relative = relative.lstrip('/')
        
        return relative if relative else None
    
    def _parse_markdown(self, text: str, file_path: str) -> str:
        """解析 Markdown 文件"""
        # Markdown 文件直接返回内容，加上文件路径作为上下文
        return f"文件: {file_path}\n\n{text}"

