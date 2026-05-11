"""
Word API 端点 - Microsoft Word 自动化

通过 COM 连接到已打开的 Word，支持用户和 AI 协作编辑文档。

主要端点:
- GET  /api/v1/word/status     获取 Word 状态
- POST /api/v1/word/open       打开 Word 文档
- POST /api/v1/word/close      关闭 Word 文档
- POST /api/v1/word/snapshot   获取文档快照
- POST /api/v1/word/step       执行代码并返回更新后的快照
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
import logging

from controllers.word.controller import WordController
from .project import format_tree_as_text

logger = logging.getLogger(__name__)
router = APIRouter()

# 全局 Controller 实例
_controller: Optional[WordController] = None


def _get_controller() -> WordController:
    """获取 Word Controller 实例"""
    global _controller
    if _controller is None:
        _controller = WordController()
    return _controller


# ==================== 请求模型 ====================

class SnapshotRequest(BaseModel):
    """获取文档快照请求"""
    include_content: bool = Field(default=True, description="是否包含文档内容")
    include_screenshot: bool = Field(default=True, description="是否包含截图")
    max_paragraphs: Optional[int] = Field(default=None, description="最大段落数（None=全部）")
    current_page_only: bool = Field(default=False, description="是否只返回当前显示页面的内容")
    # Project files 相关参数
    include_project_files: bool = Field(default=False, description="是否包含项目文件列表")
    project_path: Optional[str] = Field(default=None, description="项目根目录路径（include_project_files=true 时必填）")
    project_max_depth: int = Field(default=4, ge=1, le=10, description="项目文件遍历最大深度")
    project_max_files: int = Field(default=500, ge=1, le=2000, description="项目文件最大数量")


class StepRequest(BaseModel):
    """执行代码请求"""
    code: str = Field(..., description="要执行的代码")
    language: str = Field(default="PowerShell", description="语言：PowerShell 或 Python")
    timeout: int = Field(default=120, description="超时时间（秒）")
    return_screenshot: bool = Field(default=True, description="是否返回截图")
    current_page_only: bool = Field(default=True, description="快照是否只返回当前页面内容（包含丰富样式信息）")
    # Project files 相关参数
    include_project_files: bool = Field(default=False, description="是否包含项目文件列表")
    project_path: Optional[str] = Field(default=None, description="项目根目录路径（include_project_files=true 时必填）")
    project_max_depth: int = Field(default=4, ge=1, le=10, description="项目文件遍历最大深度")


class OpenDocumentRequest(BaseModel):
    """打开文档请求"""
    file_path: str = Field(..., description="文档路径")
    read_only: bool = Field(default=False, description="是否以只读方式打开")


class CloseDocumentRequest(BaseModel):
    """关闭文档请求"""
    save: bool = Field(default=False, description="是否保存文档")


# ==================== API 端点 ====================

@router.get("/status")
async def get_status() -> Dict[str, Any]:
    """
    获取 Word 状态
    
    检查 Word 是否运行，以及当前是否有打开的文档。
    
    Returns:
        {
            "success": true,
            "data": {
                "running": true,
                "has_document": true,
                "document_info": {
                    "name": "报告.docx",
                    "path": "C:/Documents/报告.docx",
                    "saved": true,
                    "page_count": 5,
                    "word_count": 1234,
                    ...
                }
            }
        }
    """
    logger.info("[Word API] status")
    
    try:
        controller = _get_controller()
        status = await controller.get_status()
        return {"success": True, "data": status}
    except Exception as e:
        logger.error(f"[Word API] status error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/open")
async def open_document(request: OpenDocumentRequest) -> Dict[str, Any]:
    """
    打开 Word 文档
    
    如果 Word 未运行，会自动启动 Word。
    
    Args:
        request.file_path: 文档路径
        request.read_only: 是否以只读方式打开
    
    Returns:
        {
            "success": true,
            "data": {
                "document_info": {
                    "name": "报告.docx",
                    "path": "C:/Documents/报告.docx",
                    "current_page": 1,
                    "page_count": 5,
                    ...
                }
            }
        }
    """
    logger.info(f"[Word API] open: file_path={request.file_path}, read_only={request.read_only}")
    
    try:
        controller = _get_controller()
        result = await controller.open_document(
            file_path=request.file_path,
            read_only=request.read_only
        )
        
        if result["success"]:
            return {"success": True, "data": {"document_info": result["document_info"]}}
        else:
            raise HTTPException(status_code=400, detail=result["error"])
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[Word API] open error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/close")
async def close_document(request: CloseDocumentRequest = None) -> Dict[str, Any]:
    """
    关闭当前 Word 文档
    
    Args:
        request.save: 是否保存文档（默认不保存）
    
    Returns:
        {
            "success": true,
            "data": {
                "closed_document": "报告.docx"
            }
        }
    """
    if request is None:
        request = CloseDocumentRequest()
    
    logger.info(f"[Word API] close: save={request.save}")
    
    try:
        controller = _get_controller()
        result = await controller.close_document(save=request.save)
        
        if result["success"]:
            return {"success": True, "data": {"closed_document": result["closed_document"]}}
        else:
            raise HTTPException(status_code=400, detail=result["error"])
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[Word API] close error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/snapshot")
async def get_snapshot(request: SnapshotRequest = None) -> Dict[str, Any]:
    """
    获取文档快照
    
    获取当前打开文档的内容和/或截图。
    
    Args:
        request.include_content: 是否包含文档内容（段落、表格等）
        request.include_screenshot: 是否包含文档截图
        request.max_paragraphs: 最大段落数限制
    
    Returns:
        {
            "success": true,
            "data": {
                "document_info": {...},
                "content": {
                    "text": "全文内容...",
                    "paragraphs": [...],
                    "tables": [...]
                },
                "screenshot": "base64..."
            }
        }
    """
    if request is None:
        request = SnapshotRequest()
    
    logger.info(f"[Word API] snapshot: content={request.include_content}, screenshot={request.include_screenshot}, current_page_only={request.current_page_only}, include_project_files={request.include_project_files}")
    
    try:
        controller = _get_controller()
        snapshot = await controller.get_snapshot(
            include_content=request.include_content,
            include_screenshot=request.include_screenshot,
            max_paragraphs=request.max_paragraphs,
            current_page_only=request.current_page_only
        )
        
        # 如果需要项目文件列表（使用紧凑 text 格式）
        if request.include_project_files and request.project_path:
            try:
                project_tree = format_tree_as_text(
                    project_path=request.project_path,
                    max_depth=request.project_max_depth,
                )
                snapshot["project_files"] = project_tree
            except Exception as e:
                logger.warning(f"[Word API] Failed to get project files: {e}")
                snapshot["project_files"] = f"Error: {str(e)}"
        
        return {"success": True, "data": snapshot}
    except ValueError as e:
        # 例如：没有打开的文档
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"[Word API] snapshot error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/step")
async def step(request: StepRequest) -> Dict[str, Any]:
    """
    执行代码并返回更新后的快照
    
    这是 AI Agent 的主要接口：
    1. 执行 PowerShell/Python 代码操作 Word 文档
    2. 返回代码执行结果
    3. 返回更新后的文档快照（包含截图）
    
    示例 PowerShell 代码（操作已打开的 Word）:
    ```powershell
    $word = [Runtime.InteropServices.Marshal]::GetActiveObject("Word.Application")
    $doc = $word.ActiveDocument
    
    # 在文档末尾添加段落
    $doc.Content.InsertAfter("`n这是 AI 添加的新段落。")
    
    # 设置标题样式
    $para = $doc.Paragraphs.Last
    $para.Style = "标题 1"
    ```
    
    Args:
        request.code: 要执行的代码
        request.language: "PowerShell" 或 "Python"
        request.timeout: 超时时间（秒）
        request.return_screenshot: 是否返回截图
    
    Returns:
        {
            "success": true,
            "data": {
                "execution": {
                    "success": true,
                    "output": "代码输出...",
                    "error": null,
                    "return_code": 0
                },
                "snapshot": {
                    "document_info": {...},
                    "content": {...},
                    "screenshot": "base64..."
                }
            }
        }
    """
    logger.info(f"[Word API] step: lang={request.language}, code_len={len(request.code)}, current_page_only={request.current_page_only}, include_project_files={request.include_project_files}")
    
    try:
        controller = _get_controller()
        result = await controller.step(
            code=request.code,
            language=request.language,
            timeout=request.timeout,
            return_screenshot=request.return_screenshot,
            current_page_only=request.current_page_only
        )
        
        # 如果需要项目文件列表（使用紧凑 text 格式）
        if request.include_project_files and request.project_path:
            try:
                project_tree = format_tree_as_text(
                    project_path=request.project_path,
                    max_depth=request.project_max_depth,
                )
                result["snapshot"]["project_files"] = project_tree
                logger.info(f"[Word API] step: 附带项目文件列表，长度={len(project_tree)}")
            except Exception as e:
                logger.warning(f"[Word API] Failed to get project files: {e}")
                result["snapshot"]["project_files"] = f"Error: {str(e)}"
        
        # 判断整体成功与否
        success = result["execution"]["success"]
        
        return {
            "success": success,
            "data": result,
            "error": result["execution"]["error"] if not success else None
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"[Word API] step error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
