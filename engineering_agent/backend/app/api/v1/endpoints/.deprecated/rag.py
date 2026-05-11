"""
RAG (Retrieval-Augmented Generation) API 端点

基于 Pathway + LlamaIndex 的向量检索与问答服务
"""
import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()


# ==================== 请求/响应模型 ====================

class RAGQueryRequest(BaseModel):
    """RAG 查询请求"""
    question: str = Field(..., description="用户问题")
    host: Optional[str] = Field(None, description="Pathway 服务器地址")
    port: Optional[int] = Field(None, description="Pathway 服务器端口")
    llm_model: str = Field("gpt-5.1-mini", description="LLM 模型名称")
    temperature: float = Field(0.7, description="温度参数")
    max_tokens: int = Field(1000, description="最大输出 token 数")
    top_k: int = Field(1, description="检索的 top-k 结果数量")
    custom_prompt_template: Optional[str] = Field(None, description="自定义 prompt 模板")
    task_id: Optional[str] = Field(None, description="Task ID 过滤条件")
    return_detailed: bool = Field(True, description="是否返回详细信息")
    skip_generation: bool = Field(False, description="是否跳过 LLM 生成，只返回检索结果")


class ChunkInfo(BaseModel):
    """检索到的文档块信息"""
    chunk_id: str
    content: str
    score: Optional[float] = None
    metadata: Dict[str, Any] = {}
    node_type: str = "unknown"
    parent_id: Optional[str] = None
    image_paths: List[str] = []
    screenshots: List[str] = []


class RAGQueryResponse(BaseModel):
    """RAG 查询响应"""
    answer: str
    chunks: List[ChunkInfo] = []
    screenshots: List[str] = []


class RAGIndexingRequest(BaseModel):
    """RAG 索引请求"""
    data_dir: str = Field("./data", description="数据目录路径")
    host: str = Field("127.0.0.1", description="服务器地址")
    port: int = Field(8755, description="服务器端口")
    enabled_types: List[str] = Field(["json"], description="启用的文件类型")
    use_fast_parser: bool = Field(True, description="是否使用快速解析器")
    with_cache: bool = Field(False, description="是否启用缓存")


class RAGStatusResponse(BaseModel):
    """RAG 服务状态响应"""
    status: str
    message: str


# ==================== API 端点 ====================

@router.post("/rag/query", response_model=RAGQueryResponse)
async def rag_query(request: RAGQueryRequest):
    """
    RAG 查询接口
    
    根据用户问题，从向量数据库中检索相关文档，并生成答案。
    如果 skip_generation=True，则只返回检索结果，不调用 LLM 生成答案。
    """
    # 🔑 版本标识 - 用于确认代码是否已更新
    print(f"[RAG Query v2] 收到请求: {request.question[:30]}..., skip_generation={request.skip_generation}")
    logger.info(f"[RAG Query] 收到查询请求: {request.question[:50]}..., skip_generation={request.skip_generation}")
    
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="问题不能为空")
    
    try:
        # 延迟导入，避免循环依赖
        # 从 rag 模块导入（不是 rag.retrieval）
        from app.services.nodes.rag_node.rag import query as rag_query_func, retrieve_only
        from app.services.nodes.rag_node.rag.indexing import PATHWAY_HOST, PATHWAY_PORT
        
        # 确定 host 和 port
        host = request.host if request.host else PATHWAY_HOST
        port = request.port if request.port else PATHWAY_PORT
        
        # 如果 skip_generation=True，只做检索
        if request.skip_generation:
            logger.info(f"[RAG Query] skip_generation=True，只执行检索，不调用 LLM")
            result = retrieve_only(
                question=request.question,
                host=host,
                port=port,
                similarity_top_k=request.top_k,
                task_id=request.task_id,
            )
            return RAGQueryResponse(
                answer="",  # 不生成答案
                chunks=[ChunkInfo(**chunk) for chunk in result.get("chunks", [])],
                screenshots=result.get("screenshots", [])
            )
        
        # 正常模式：检索 + LLM 生成
        query_kwargs = {
            "question": request.question,
            "llm_model": request.llm_model,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "similarity_top_k": request.top_k,
            "return_detailed": request.return_detailed,
            "host": host,
            "port": port,
        }
            
        if request.custom_prompt_template:
            query_kwargs["custom_prompt_template"] = request.custom_prompt_template
            
        if request.task_id:
            query_kwargs["task_id"] = request.task_id
        
        logger.info(f"[RAG Query] 调用 rag_query，参数: top_k={request.top_k}, task_id={request.task_id}")
        
        # 执行查询
        result = rag_query_func(**query_kwargs)
        
        # 处理响应
        if request.return_detailed and isinstance(result, dict):
            return RAGQueryResponse(
                answer=result.get("answer", ""),
                chunks=[ChunkInfo(**chunk) for chunk in result.get("chunks", [])],
                screenshots=result.get("screenshots", [])
            )
        else:
            return RAGQueryResponse(answer=str(result))
            
    except ImportError as e:
        # 🔑 打印完整堆栈到控制台
        import traceback
        print(f"[RAG Query] ❌ 导入错误:")
        traceback.print_exc()
        logger.error(f"[RAG Query] 导入错误: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"RAG 模块未正确安装: {str(e)}"
        )
    except Exception as e:
        # 🔑 打印完整堆栈到控制台
        import traceback
        print(f"[RAG Query] ❌ 查询失败:")
        traceback.print_exc()
        logger.error(f"[RAG Query] 查询失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/rag/status", response_model=RAGStatusResponse)
async def rag_status():
    """
    检查 RAG 服务状态
    
    尝试连接 Pathway 向量服务器，检查是否正常运行。
    """
    try:
        from app.services.nodes.rag_node.rag.indexing import PATHWAY_HOST, PATHWAY_PORT
        import httpx
        
        # 尝试连接 Pathway 服务
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"http://{PATHWAY_HOST}:{PATHWAY_PORT}/",
                    timeout=5.0
                )
                if response.status_code == 200:
                    return RAGStatusResponse(
                        status="running",
                        message=f"Pathway 服务正在运行 ({PATHWAY_HOST}:{PATHWAY_PORT})"
                    )
            except Exception:
                pass
        
        return RAGStatusResponse(
            status="not_running",
            message=f"Pathway 服务未运行，请先启动索引服务 ({PATHWAY_HOST}:{PATHWAY_PORT})"
        )
        
    except Exception as e:
        return RAGStatusResponse(
            status="error",
            message=f"检查状态时出错: {str(e)}"
        )


@router.post("/rag/start-indexing", response_model=RAGStatusResponse)
async def start_indexing(request: RAGIndexingRequest):
    """
    启动 RAG 索引服务（后台运行）
    
    注意：这个端点会在后台启动索引服务，不会阻塞请求。
    建议使用命令行脚本来启动索引服务以便更好地控制。
    """
    try:
        from app.services.nodes.rag_node.rag.indexing import run_indexing_server
        import threading
        
        def run_server():
            run_indexing_server(
                data_dir=request.data_dir,
                host=request.host,
                port=request.port,
                enabled_types=request.enabled_types,
                use_fast_parser=request.use_fast_parser,
                with_cache=request.with_cache,
                threaded=True,
            )
        
        # 在后台线程中启动服务
        thread = threading.Thread(target=run_server, daemon=True)
        thread.start()
        
        return RAGStatusResponse(
            status="starting",
            message=f"索引服务正在启动 ({request.host}:{request.port})，数据目录: {request.data_dir}"
        )
        
    except Exception as e:
        logger.error(f"[RAG Indexing] 启动失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))






