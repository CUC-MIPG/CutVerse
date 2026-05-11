"""
excel_node_backend.planner

后端（AI Planner）参考实现：
- 输入：SheetSnapshot（由前端读取 excel 后生成） + 用户自然语言指令
- 输出：结构化 operation_intent + 可执行脚本 generated_code

不处理 Web 形式，不执行脚本，不读本地 Excel 文件。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from .context import CellSnapshot, SheetSnapshot, SnapshotContext

# 复用现有 excel_executor 的 LLM planning/代码生成能力

from .instruction_parser import InstructionParser
from .com_code_generator import COMCodeGenerator


@dataclass(frozen=True)
class PlanningRequest:
    sheet_snapshot: SheetSnapshot
    user_instruction: str
    language: str = "PowerShell"
    llm_model: str = "gpt-5.2"
    table_range: Optional[str] = None
    max_context_tokens: int = 8000


@dataclass(frozen=True)
class PlanningResult:
    success: bool
    language: str
    operation_intent: Optional[Dict[str, Any]]
    generated_code: Optional[str]
    warnings: List[str]
    token_usage: Dict[str, int]
    error: Optional[str] = None


def plan_excel_sheet(
    request: PlanningRequest,
    *,
    api_keys: Optional[dict] = None,
    progress_callback: Optional[Callable[[dict], None]] = None,
) -> PlanningResult:
    """
    生成 Excel 自动化脚本（planning only）。

    Args:
        request: PlanningRequest
        api_keys: OpenAI 等密钥（透传给 excel_executor 的 run_llm）
        progress_callback: 可选进度回调（结构由你后续统一；这里不强约束）
    """
    warnings: List[str] = []
    token_usage: Dict[str, int] = {}

    try:
        ctx = SnapshotContext(max_tokens=request.max_context_tokens, model=request.llm_model)
        sheet_context = ctx.compress_first_chunk(request.sheet_snapshot)

        if progress_callback:
            progress_callback({"type": "excel_step", "step": "context", "status": "completed"})

        parser = InstructionParser()
        operation_intent = parser.parse_instruction(
            user_instruction=request.user_instruction,
            sheet_context=sheet_context,
            llm_model=request.llm_model,
            api_keys=api_keys,
            streaming_callback=None,
        )
        parser.validate_operation_intent(operation_intent)

        if progress_callback:
            progress_callback({"type": "excel_step", "step": "parse_instruction", "status": "completed"})

        generator = COMCodeGenerator()
        generated_code = generator.generate_com_code(
            operation_intent=operation_intent,
            excel_path=request.sheet_snapshot.excel_path,
            sheet_name=request.sheet_snapshot.sheet_name,
            sheet_dimensions=request.sheet_snapshot.dimensions,
            language=request.language,
            llm_model=request.llm_model,
            api_keys=api_keys,
            table_range=request.table_range,
            streaming_callback=None,
        )

        if progress_callback:
            progress_callback({"type": "excel_step", "step": "codegen", "status": "completed"})

        # 尝试从 operation_intent/codegen 中提取 token_usage（目前底层只 print；这里保守留空）
        # 你后续接线时，如需要 token 统计，建议在 run_llm 返回值上透出并汇总。
        token_usage = token_usage or {}

        # 基础安全提示（执行侧仍应由前端 CodeExecutor 兜底）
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


def sheet_snapshot_from_dict(data: Dict[str, Any]) -> SheetSnapshot:
    """
    辅助函数：将前端传来的 JSON dict 转为 SheetSnapshot。
    方便你后续接线时直接用。
    """
    cells = [
        CellSnapshot(
            row=int(c["row"]),
            col=str(c["col"]),
            col_idx=int(c["col_idx"]),
            value=c.get("value"),
            formula=c.get("formula"),
            data_type=str(c.get("data_type", "n")),
            is_merged=bool(c.get("is_merged", False)),
        )
        for c in (data.get("data") or [])
    ]
    return SheetSnapshot(
        excel_path=str(data.get("excel_path", "")),
        sheet_name=str(data.get("sheet_name", "")),
        dimensions=dict(data.get("dimensions") or {"rows": 0, "cols": 0}),
        data=cells,
        merged_cells=list(data.get("merged_cells") or []),
    )


