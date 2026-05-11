"""
word_node_backend.planner

后端（AI Planner）参考实现：
- 输入：DocumentSnapshot（由前端读取 Word 后生成） + 用户自然语言指令
- 输出：结构化 operation_intent + 可执行脚本 generated_code

不处理 Web 形式，不执行脚本，不读本地 Word 文件。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from .context import DocumentSnapshot, DocumentContext

# 复用 instruction_parser 和 com_code_generator
from .instruction_parser import InstructionParser
from .com_code_generator import WordCOMCodeGenerator


@dataclass(frozen=True)
class PlanningRequest:
    """Word 文档 Planning 请求"""
    document_snapshot: DocumentSnapshot
    user_instruction: str
    language: str = "PowerShell"
    llm_model: str = "gpt-5.1"
    max_context_tokens: int = 8000


@dataclass(frozen=True)
class PlanningResult:
    """Word 文档 Planning 结果"""
    success: bool
    language: str
    operation_intent: Optional[Dict[str, Any]]
    generated_code: Optional[str]
    warnings: List[str]
    token_usage: Dict[str, int]
    error: Optional[str] = None


def plan_word_document(
    request: PlanningRequest,
    *,
    api_keys: Optional[dict] = None,
    progress_callback: Optional[Callable[[dict], None]] = None,
) -> PlanningResult:
    """
    生成 Word 自动化脚本（planning only）。

    Args:
        request: PlanningRequest
        api_keys: OpenAI 等密钥（透传给 run_llm）
        progress_callback: 可选进度回调

    Returns:
        PlanningResult
    """
    warnings: List[str] = []
    token_usage: Dict[str, int] = {}

    try:
        # 1. 压缩文档上下文
        ctx = DocumentContext(max_tokens=request.max_context_tokens)
        document_context = ctx.compress_document(request.document_snapshot)

        if progress_callback:
            progress_callback({"type": "word_step", "step": "context", "status": "completed"})

        # 2. 解析用户指令，提取操作意图
        parser = InstructionParser()
        operation_intent = parser.parse_instruction(
            user_instruction=request.user_instruction,
            document_context=document_context,
            llm_model=request.llm_model,
            api_keys=api_keys,
            streaming_callback=None,
        )
        parser.validate_operation_intent(operation_intent)

        if progress_callback:
            progress_callback({"type": "word_step", "step": "parse_instruction", "status": "completed"})

        # 3. 生成 Word COM 代码
        generator = WordCOMCodeGenerator()
        generated_code = generator.generate_com_code(
            operation_intent=operation_intent,
            file_path=request.document_snapshot.file_path,
            language=request.language,
            llm_model=request.llm_model,
            api_keys=api_keys,
            streaming_callback=None,
        )

        if progress_callback:
            progress_callback({"type": "word_step", "step": "codegen", "status": "completed"})

        # 4. 基础安全检查
        lower = generated_code.lower()
        for kw in ["remove-item", "rm -rf", "shutdown", "restart-computer", "invoke-webrequest", "curl", "wget"]:
            if kw in lower:
                warnings.append(f"generated_code contains suspicious keyword: {kw}")

        return PlanningResult(
            success=True,
            language=request.language,
            operation_intent=operation_intent,
            generated_code=generated_code,
            warnings=warnings,
            token_usage=token_usage,
            error=None,
        )
    except Exception as e:
        return PlanningResult(
            success=False,
            language=request.language,
            operation_intent=None,
            generated_code=None,
            warnings=warnings,
            token_usage=token_usage,
            error=str(e),
        )


def document_snapshot_from_dict(data: Dict[str, Any]) -> DocumentSnapshot:
    """
    辅助函数：将前端传来的 JSON dict 转为 DocumentSnapshot。
    方便后续接线时直接用。
    """
    return DocumentSnapshot.from_dict(data)
