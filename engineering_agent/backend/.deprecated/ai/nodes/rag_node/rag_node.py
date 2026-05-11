"""
RAG Node - 基于 RAG 的智能查询和报告生成

工作流程：
1. Query Expansion: AI 根据用户问题生成多个具体的查询
2. RAG Retrieval: 调用 RAG API 检索相关文档和图片
3. Report Generation: AI 根据检索结果生成详细报告

日志保存到 ProjectManager 管理的 .logs/rag_node/ 目录
"""

import asyncio
import base64
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional, TYPE_CHECKING

import requests
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

if TYPE_CHECKING:
    from app.services.project import ProjectManager

load_dotenv()

logger = logging.getLogger(__name__)

# Prompt 从集中管理模块导入
from app.prompts.node.rag import (
    QUERY_EXPANSION_SYSTEM_PROMPT,
    REPORT_GENERATION_SYSTEM_PROMPT,
)


# ==================== 配置 ====================

@dataclass
class RAGNodeConfig:
    """RAG Node 配置"""
    # LLM 配置
    temperature: float = 0
    
    # 检索配置
    top_k: int = 1
    max_queries: int = 3  # 最多生成的查询数量
    
    # Pathway 配置（从环境变量读取）
    @property
    def pathway_host(self) -> str:
        return os.getenv("PATHWAY_HOST", "127.0.0.1")
    
    @property
    def pathway_port(self) -> int:
        return int(os.getenv("PATHWAY_PORT", "8755"))


# ==================== RAG Node ====================

class RAGNode:
    """
    RAG 智能查询节点
    
    实现三阶段工作流：
    1. Query Expansion: 扩展用户查询
    2. RAG Retrieval: 检索相关文档
    3. Report Generation: 生成分析报告
    
    日志保存到 .logs/rag_node/ 目录
    """
    
    def __init__(self, config: Optional[RAGNodeConfig] = None, project: Optional["ProjectManager"] = None):
        self.config = config or RAGNodeConfig()
        self._project = project
        
        # 默认日志目录（如果没有 ProjectManager）
        self._default_log_dir = Path(os.path.dirname(__file__)) / "logs"
        self._default_log_dir.mkdir(parents=True, exist_ok=True)
        
        # 运行时日志数据
        self._run_log: Dict[str, Any] = {}
    
    def set_project(self, project: "ProjectManager"):
        """设置 ProjectManager（用于工作流中动态传入）"""
        self._project = project
    
    def _get_log_dir(self) -> Path:
        """获取日志目录"""
        if self._project:
            log_dir = Path(self._project.get_rag_node_logs_dir())
            return log_dir
        return self._default_log_dir
    
    def _save_log(self, log_name: str, log_data: Dict[str, Any]):
        """保存日志到文件"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = self._get_log_dir() / f"{log_name}_{timestamp}.json"
        
        try:
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(log_data, f, ensure_ascii=False, indent=2)
            logger.info(f"[RAGNode] 日志已保存: {log_file}")
        except Exception as e:
            logger.error(f"[RAGNode] 保存日志失败: {e}")

    async def run(
        self,
        user_query: str,
        task_id: str,
        model: str = "gpt-5.1",
        expand_query: bool = True,
        include_images: bool = True,
        project: Optional["ProjectManager"] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        执行完整的 RAG 工作流
        
        Args:
            user_query: 用户问题
            task_id: 任务 ID（必选，用于过滤检索结果）
            model: LLM 模型名称
            expand_query: 是否进行查询扩展
            include_images: 报告生成时是否包含图片
            project: 可选的 ProjectManager 实例
        
        Yields:
            流式输出的事件
        """
        # 设置 ProjectManager（如果传入）
        if project:
            self._project = project
        
        # 初始化运行日志
        run_start_time = datetime.now()
        self._run_log = {
            "start_time": run_start_time.isoformat(),
            "user_query": user_query,
            "task_id": task_id,
            "model": model,
            "expand_query": expand_query,
            "include_images": include_images,
            "stages": {},
            "error": None,
        }
        
        try:
            # 阶段1：查询扩展
            yield {"type": "status", "content": "正在分析问题..."}
            
            if expand_query:
                queries = await self.expand_queries(user_query, model)
                yield {"type": "queries", "content": queries}
            else:
                queries = [user_query]
            
            # 阶段2：RAG 检索
            yield {"type": "status", "content": "正在检索相关信息..."}
            retrieval_result = await self.retrieve(queries, task_id)
            
            chunks_count = len(retrieval_result.get("chunks", []))
            screenshots_count = len(retrieval_result.get("screenshots", []))
            yield {
                "type": "retrieval_info",
                "content": {
                    "chunks_count": chunks_count,
                    "screenshots_count": screenshots_count,
                }
            }
            
            # 阶段3：报告生成
            yield {"type": "status", "content": "正在生成报告..."}
            async for event in self.generate_report(user_query, retrieval_result, model, include_images):
                yield event
                
        except ConnectionError as e:
            self._run_log["error"] = f"连接错误: {str(e)}"
            yield {"type": "error", "content": f"连接错误: {str(e)}"}
        except Exception as e:
            import traceback
            error_msg = f"[RAGNode] 执行失败: {e}\n{traceback.format_exc()}"
            logger.error(error_msg)
            self._run_log["error"] = str(e)
            yield {"type": "error", "content": f"执行失败: {str(e)}"}
        finally:
            # 保存完整运行日志
            self._run_log["end_time"] = datetime.now().isoformat()
            self._run_log["duration_seconds"] = (datetime.now() - run_start_time).total_seconds()
            self._save_log("rag_run", self._run_log)
    
    def _get_llm(self, model: str, streaming: bool = True, temperature: Optional[float] = None) -> ChatOpenAI:
        """创建 LLM 实例"""
        return ChatOpenAI(
            model=model,
            temperature=temperature if temperature is not None else self.config.temperature,
            streaming=streaming,
        )
    
    async def expand_queries(self, user_query: str, model: str) -> List[str]:
        """
        第一阶段：查询扩展
        
        使用 AI 将用户的原始问题扩展为多个具体的查询
        """
        logger.info(f"[RAGNode] 开始查询扩展: {user_query[:50]}...")
        
        stage_log = {
            "stage": "query_expansion",
            "input": user_query,
            "model": model,
            "system_prompt": QUERY_EXPANSION_SYSTEM_PROMPT,
            "raw_response": None,
            "parsed_queries": None,
            "error": None,
        }
        
        messages = [
            SystemMessage(content=QUERY_EXPANSION_SYSTEM_PROMPT),
            HumanMessage(content=f"用户问题：{user_query }{QUERY_EXPANSION_SYSTEM_PROMPT}\n\n请生成查询列表：")
        ]
        
        try:
            llm = self._get_llm(model, streaming=False, temperature=0.3)
            response = await llm.ainvoke(messages)
            content = response.content.strip()
            stage_log["raw_response"] = content
            
            # 解析 JSON 数组
            # 尝试提取 JSON 部分（处理可能的额外文本）
            if "[" in content:
                start = content.index("[")
                end = content.rindex("]") + 1
                json_str = content[start:end]
                queries = json.loads(json_str)
            else:
                # 如果没有 JSON 格式，使用原始查询
                queries = [user_query]
            
            # 限制查询数量
            queries = queries[:self.config.max_queries]
            stage_log["parsed_queries"] = queries
            
            logger.info(f"[RAGNode] 查询扩展完成，生成 {len(queries)} 个查询")
            
            # 保存到运行日志
            self._run_log["stages"]["query_expansion"] = stage_log
            return queries
            
        except Exception as e:
            logger.warning(f"[RAGNode] 查询扩展失败，使用原始查询: {e}")
            stage_log["error"] = str(e)
            stage_log["parsed_queries"] = [user_query]
            self._run_log["stages"]["query_expansion"] = stage_log
            return [user_query]
    
    def _retrieve(self, query: str, task_id: str) -> Dict[str, Any]:
        """
        直接调用 Pathway REST API 进行检索
        """
        url = f"http://{self.config.pathway_host}:{self.config.pathway_port}/v1/retrieve"
        
        payload = {
            "query": query,
            "k": self.config.top_k,
            "metadata_filter": f"task_id == `{task_id}`",
        }
        
        try:
            response = requests.post(url, json=payload, timeout=60)
            response.raise_for_status()
            results = response.json()
            
            # 转换为统一格式
            chunks = [
                {
                    "chunk_id": r.get("id", ""),
                    "content": r.get("text", ""),
                    "score": r.get("dist"),
                    "metadata": r.get("metadata", {}),
                    "image_path": r.get("metadata", {}).get("image_path"),
                }
                for r in results
            ]
            screenshots = [c["image_path"] for c in chunks if c.get("image_path")]
            
            return {"chunks": chunks, "screenshots": screenshots}
            
        except requests.exceptions.ConnectionError:
            logger.error(f"[RAGNode] 无法连接到 Pathway: {url}")
            raise ConnectionError(f"无法连接到 Pathway 服务器 {url}")
        except Exception as e:
            logger.error(f"[RAGNode] Pathway 检索失败: {e}")
            raise
    
    async def retrieve(self, queries: List[str], task_id: str) -> Dict[str, Any]:
        """
        第二阶段：RAG 检索（并行）
        
        对所有查询并行调用 Pathway API，合并结果
        """
        logger.info(f"[RAGNode] 开始并行 RAG 检索，查询数量: {len(queries)}, task_id: {task_id}")
        
        stage_log = {
            "stage": "retrieval",
            "queries": queries,
            "task_id": task_id,
            "pathway_url": f"http://{self.config.pathway_host}:{self.config.pathway_port}",
            "top_k": self.config.top_k,
            "query_results": [],
            "merged_chunks_count": 0,
            "screenshots_count": 0,
            "errors": [],
        }
        
        # 并行执行所有查询
        tasks = [asyncio.to_thread(self._retrieve, query, task_id) for query in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 合并结果
        all_chunks = []
        all_screenshots = set()
        seen_chunk_ids = set()
        
        for query, result in zip(queries, results):
            query_log = {"query": query, "success": True, "chunks_count": 0, "error": None}
            
            if isinstance(result, Exception):
                logger.warning(f"[RAGNode] 查询 '{query[:30]}...' 检索失败: {result}")
                query_log["success"] = False
                query_log["error"] = str(result)
                stage_log["errors"].append(str(result))
            else:
                chunks = result.get("chunks", [])
                query_log["chunks_count"] = len(chunks)
                
                for chunk in chunks:
                    chunk_id = chunk.get("chunk_id", "")
                    if chunk_id not in seen_chunk_ids:
                        seen_chunk_ids.add(chunk_id)
                        all_chunks.append(chunk)
                
                all_screenshots.update(result.get("screenshots", []))
            
            stage_log["query_results"].append(query_log)
        
        stage_log["merged_chunks_count"] = len(all_chunks)
        stage_log["screenshots_count"] = len(all_screenshots)
        stage_log["screenshots"] = list(all_screenshots)
        
        # 保存详细的 chunks 信息（截断内容避免日志过大）
        stage_log["chunks_preview"] = [
            {
                "chunk_id": c.get("chunk_id", ""),
                "content_preview": c.get("content", "")[:200] + "..." if len(c.get("content", "")) > 200 else c.get("content", ""),
                "score": c.get("score"),
                "metadata": c.get("metadata", {}),
            }
            for c in all_chunks
        ]
        
        # 保存到运行日志
        self._run_log["stages"]["retrieval"] = stage_log
        
        logger.info(f"[RAGNode] 检索完成，获取 {len(all_chunks)} 个文档块，{len(all_screenshots)} 张截图")
        
        return {
            "chunks": all_chunks,
            "screenshots": list(all_screenshots),
        }
    
    def _extract_markdown_block(self, text: str) -> Optional[str]:
        """
        从输出文本中提取 ```markdown ``` 代码块的内容
        如果代码块没有正确闭合，尝试提取到末尾
        """
        import re
        # 先尝试匹配完整的代码块（有闭合标记）
        pattern = r'```(?:markdown|md)\s*\n(.*?)```'
        match = re.search(pattern, text, re.DOTALL)
        if match:
            return match.group(1).strip()
        
        # 如果没有闭合标记，尝试提取从 ```markdown 开始到末尾的内容
        pattern_unclosed = r'```(?:markdown|md)\s*\n(.*)$'
        match = re.search(pattern_unclosed, text, re.DOTALL)
        if match:
            logger.warning("[RAGNode] markdown 代码块未正确闭合，提取到末尾")
            return match.group(1).strip()
        
        return None
    
    def _load_image_as_base64(self, image_path: str) -> Optional[str]:
        """
        加载图片并转换为 base64，如果可能则进行压缩
        """
        try:
            path = Path(image_path)
            if not path.exists():
                return None
                
            # 尝试使用 PIL 压缩图片
            try:
                from PIL import Image
                import io
                
                with Image.open(path) as img:
                    # 转换 RGB (去除 alpha 通道，JPEG 不支持)
                    if img.mode in ('RGBA', 'P'):
                        img = img.convert('RGB')
                    
                    # 调整大小 (限制最大边长为 1024，平衡清晰度和 Token 消耗)
                    max_size = 1024
                    if max(img.size) > max_size:
                        img.thumbnail((max_size, max_size))
                    
                    # 保存为 JPEG
                    buffer = io.BytesIO()
                    img.save(buffer, format="JPEG", quality=85)
                    image_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
                    return f"data:image/jpeg;base64,{image_data}"
            except ImportError:
                # 如果没有 PIL，回退到原始方法
                if path.suffix.lower() in ['.png', '.jpg', '.jpeg', '.gif', '.webp']:
                    with open(path, 'rb') as f:
                        image_data = base64.b64encode(f.read()).decode('utf-8')
                        mime_type = {
                            '.png': 'image/png',
                            '.jpg': 'image/jpeg',
                            '.jpeg': 'image/jpeg',
                            '.gif': 'image/gif',
                            '.webp': 'image/webp',
                        }.get(path.suffix.lower(), 'image/png')
                        return f"data:{mime_type};base64,{image_data}"
                        
        except Exception as e:
            logger.warning(f"[RAGNode] 无法加载图片 {image_path}: {e}")
        return None
    
    def _build_context_for_report(
        self,
        user_query: str,
        retrieval_result: Dict[str, Any],
        include_images: bool = True,
        max_images: int = 5,
    ) -> tuple[str, List[Dict[str, Any]]]:
        """
        构建用于报告生成的上下文
        
        Returns:
            (text_context, image_contents) - 文本上下文和图片内容列表
        """
        chunks = retrieval_result.get("chunks", [])
        screenshots = retrieval_result.get("screenshots", [])
        intermediate_answers = retrieval_result.get("intermediate_answers", [])
        
        # 构建文本上下文
        context_parts = []
        
        # 添加中间答案摘要
        if intermediate_answers:
            context_parts.append("## 检索结果摘要\n")
            for item in intermediate_answers:
                context_parts.append(f"### 查询: {item['query']}")
                context_parts.append(f"{item['answer']}\n")
        
        # 添加详细文档块
        context_parts.append("\n## 详细文档内容\n")
        for i, chunk in enumerate(chunks, 1):
            content = chunk.get("content", "")
            metadata = chunk.get("metadata", {})
            score = chunk.get("score")
            
            context_parts.append(f"### 文档 {i}")
            if score:
                context_parts.append(f"相关性分数: {score:.4f}")
            
            # 添加重要元数据
            task_id = metadata.get("task_id")
            step = metadata.get("step")
            if task_id:
                context_parts.append(f"Task ID: {task_id}")
            if step is not None:
                context_parts.append(f"Step: {step}")
            
            context_parts.append(f"内容:\n{content}\n")
        
        # 添加截图信息
        if screenshots:
            context_parts.append("\n## 相关截图路径\n")
            for i, screenshot in enumerate(screenshots, 1):
                context_parts.append(f"{i}. {screenshot}")
        
        text_context = "\n".join(context_parts)
        
        # 准备图片内容（用于多模态）
        image_contents = []
        if include_images and screenshots:
            loaded_count = 0
            for screenshot_path in screenshots:
                if loaded_count >= max_images:
                    break
                base64_image = self._load_image_as_base64(screenshot_path)
                if base64_image:
                    image_contents.append({
                        "type": "image_url",
                        "image_url": {"url": base64_image}
                    })
                    loaded_count += 1
        
        return text_context, image_contents
    
    async def generate_report(
        self,
        user_query: str,
        retrieval_result: Dict[str, Any],
        model: str,
        include_images: bool = True,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        第三阶段：报告生成（流式）
        
        根据检索结果生成详细报告
        """
        logger.info(f"[RAGNode] 开始生成报告，model={model}")
        
        stage_log = {
            "stage": "report_generation",
            "model": model,
            "include_images": include_images,
            "system_prompt": REPORT_GENERATION_SYSTEM_PROMPT,
            "user_query": user_query,
            "context_preview": None,
            "image_count": 0,
            "output": "",
            "error": None,
        }
        
        # 构建上下文
        text_context, image_contents = self._build_context_for_report(
            user_query, retrieval_result, include_images
        )
        
        # 保存上下文预览（截断避免日志过大）
        stage_log["context_preview"] = text_context[:2000] + "..." if len(text_context) > 2000 else text_context
        stage_log["context_length"] = len(text_context)
        stage_log["image_count"] = len(image_contents)
        
        # 构建消息
        if image_contents:
            # 有图片时，先放图片，再放文本，并明确要求分析图片
            image_prompt = f"【重要】以下是 {len(image_contents)} 张相关截图，请仔细查看每张图片的内容，包括图中的地形、线路走向、颜色标注、数据表格等信息：\n"
            user_content = [{"type": "text", "text": image_prompt}]
            user_content.extend(image_contents)
            user_content.append({
                "type": "text", 
                "text": f"\n\n用户问题：{user_query}\n\n检索到的文本上下文信息：\n{text_context}\n\n请结合上面的图片内容和文本信息，生成详细报告："
            })
            logger.info(f"[RAGNode] 报告生成包含 {len(image_contents)} 张图片")
        else:
            # 无图片时，只放文本
            user_content = [
                {"type": "text", "text": f"用户问题：{user_query}\n\n检索到的上下文信息：\n{text_context}\n\n请根据以上信息生成详细报告："}
            ]
        
        # 保存 user prompt（截断 base64 图片数据）
        def truncate_base64(content_list):
            """截断 base64 数据用于日志"""
            result = []
            for item in content_list:
                if item.get("type") == "image_url":
                    url = item.get("image_url", {}).get("url", "")
                    if url.startswith("data:"):
                        result.append({"type": "image_url", "image_url": {"url": url[:50] + "...[truncated]"}})
                    else:
                        result.append(item)
                else:
                    result.append(item)
            return result
        stage_log["user_prompt"] = truncate_base64(user_content)
        
        messages = [
            SystemMessage(content=REPORT_GENERATION_SYSTEM_PROMPT),
            HumanMessage(content=user_content)
        ]
        
        try:
            # 流式生成报告
            llm = self._get_llm(model, streaming=True)
            full_output = []
            async for chunk in llm.astream(messages):
                if chunk.content:
                    full_output.append(chunk.content)
                    yield {"type": "token", "content": chunk.content}
            
            raw_output = "".join(full_output)
            stage_log["output"] = raw_output
            stage_log["output_length"] = len(raw_output)
            
            # 提取 markdown 代码块中的内容（如果有）
            extracted_markdown = self._extract_markdown_block(raw_output)
            if extracted_markdown:
                stage_log["extracted_markdown"] = extracted_markdown
                yield {"type": "markdown_report", "content": extracted_markdown}
            
        except Exception as e:
            if image_contents:
                logger.warning(f"[RAGNode] 报告生成失败 (带图片): {e}，尝试移除图片重试...")
                # 移除图片重试
                user_content_text_only = [c for c in user_content if c["type"] == "text"]
                messages_retry = [
                    SystemMessage(content=REPORT_GENERATION_SYSTEM_PROMPT),
                    HumanMessage(content=user_content_text_only)
                ]
                try:
                    full_output = []
                    async for chunk in llm.astream(messages_retry):
                        if chunk.content:
                            full_output.append(chunk.content)
                            yield {"type": "token", "content": chunk.content}
                    
                    stage_log["output"] = "".join(full_output)
                    stage_log["output_length"] = len(stage_log["output"])
                    stage_log["retry_without_images"] = True
                    return # 重试成功，直接返回
                except Exception as retry_e:
                    logger.error(f"[RAGNode] 重试失败: {retry_e}")
                    # 继续抛出原始异常或重试异常
            
            import traceback
            error_msg = f"[RAGNode] 报告生成失败: {e}\n{traceback.format_exc()}"
            logger.error(error_msg)
            stage_log["error"] = str(e)
            raise
        finally:
            # 保存到运行日志
            self._run_log["stages"]["report_generation"] = stage_log
        
        # 返回截图列表
        screenshots = retrieval_result.get("screenshots", [])
        if screenshots:
            yield {"type": "screenshots", "content": screenshots}
        
        # yield {"type": "status", "content": "Done"}
    



# ==================== 测试入口 ====================

if __name__ == "__main__":
    async def main():
        node = RAGNode()
        
        print("=" * 60)
        print("RAG Node 测试")
        print("=" * 60)
        
        task_id = "17a128b1-c600-4fcb-bd33-220142be54c4"
        query = "给出线路的长度情况，根据step编号列写表格"
        print(f"Task ID: {task_id}")
        print(f"用户问题: {query}\n")
        
        async for event in node.run(query, task_id=task_id, model="gpt-5.1-mini"):
            event_type = event.get("type")
            content = event.get("content")
            
            if event_type == "token":
                print(content, end="", flush=True)
            elif event_type == "status":
                print(f"\n[状态] {content}")
            elif event_type == "queries":
                print(f"[扩展查询] {content}")
            elif event_type == "retrieval_info":
                print(f"[检索结果] 文档块: {content['chunks_count']}, 截图: {content['screenshots_count']}")
            elif event_type == "screenshots":
                print(f"\n[相关截图] {len(content)} 张")
                for i, path in enumerate(content, 1):
                    print(f"  {i}. {path}")
            elif event_type == "error":
                print(f"\n[错误] {content}")
        
        print("\n" + "=" * 60)
    
    asyncio.run(main())


