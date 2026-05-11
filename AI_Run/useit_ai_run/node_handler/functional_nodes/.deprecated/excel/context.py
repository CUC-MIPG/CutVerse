"""
Backend-only context utilities.

目标：避免后端依赖 openpyxl（Excel 读取属于前端），但仍复用 excel_executor 的 planning 思路：
- token 估算（尽量用 tiktoken；否则退化为字符估算）
- 轻量压缩 SheetSnapshot => string context

注意：这是最小可用实现，用于迁移骨架；更复杂的分片/压缩可后续增强。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional

import statistics

try:
    import tiktoken  # type: ignore

    TIKTOKEN_AVAILABLE = True
except Exception:
    TIKTOKEN_AVAILABLE = False
    tiktoken = None  # type: ignore


@dataclass(frozen=True)
class CellSnapshot:
    row: int
    col: str
    col_idx: int
    value: Any
    formula: Optional[str] = None
    data_type: str = "n"
    is_merged: bool = False


@dataclass(frozen=True)
class SheetSnapshot:
    excel_path: str
    sheet_name: str
    dimensions: Dict[str, int]
    data: List[CellSnapshot]
    merged_cells: List[str]


class SnapshotContext:
    def __init__(self, max_tokens: int = 8000, model: str = "gpt-5.2"):
        self.max_tokens = max_tokens
        self.model = model

        self._encoding = None
        if TIKTOKEN_AVAILABLE:
            try:
                self._encoding = tiktoken.encoding_for_model(model)  # type: ignore[attr-defined]
            except Exception:
                self._encoding = tiktoken.get_encoding("cl100k_base")  # type: ignore[attr-defined]

    def estimate_tokens(self, text: str) -> int:
        if self._encoding is not None:
            return len(self._encoding.encode(text))
        # 退化估算：2 chars ≈ 1 token（保守）
        return max(1, len(text) // 2)

    def compress(self, snapshot: SheetSnapshot) -> str:
        """
        将 SheetSnapshot 压缩为适合 LLM 的文本上下文。

        策略（与原 ContextManager 保持近似）：
        - 输出 sheet 元信息
        - 按行列输出非空单元格
        - 对数值列追加统计摘要
        """
        lines: List[str] = []
        dims = snapshot.dimensions or {"rows": 0, "cols": 0}

        lines.append(f"Sheet名称: {snapshot.sheet_name}")
        lines.append(f"维度: {dims.get('rows', 0)}行 x {dims.get('cols', 0)}列")
        if snapshot.merged_cells:
            preview = ", ".join(snapshot.merged_cells[:5])
            suffix = f" ...等{len(snapshot.merged_cells)}个" if len(snapshot.merged_cells) > 5 else ""
            lines.append(f"合并单元格: {preview}{suffix}")
        lines.append("")

        rows: Dict[int, List[CellSnapshot]] = {}
        for cell in snapshot.data:
            if cell.value is None or cell.value == "":
                continue
            rows.setdefault(cell.row, []).append(cell)

        for r in sorted(rows.keys()):
            cells = sorted(rows[r], key=lambda c: c.col_idx)
            parts: List[str] = []
            for c in cells:
                s = f"{c.col}{c.row}={_format_value(c.value)}"
                if c.formula:
                    s += f" [公式: {c.formula}]"
                parts.append(s)
            lines.append("  " + ", ".join(parts))

        numeric = _numeric_summaries(snapshot.data)
        if numeric:
            lines.append("\n数值列统计:")
            lines.extend([f"  {s}" for s in numeric])

        return "\n".join(lines)

    def compress_first_chunk(self, snapshot: SheetSnapshot) -> str:
        """
        最小迁移实现：如果内容超 token，则按“行”做粗略裁剪，只取前 N 行直到接近 max_tokens。
        """
        full = self.compress(snapshot)
        if self.estimate_tokens(full) <= self.max_tokens:
            return full

        # 逐行累加，直到接近 token 上限
        header_lines: List[str] = []
        body_lines: List[str] = []
        in_body = False
        for line in full.splitlines():
            if not in_body and line.strip() == "":
                in_body = True
                header_lines.append(line)
                continue
            (body_lines if in_body else header_lines).append(line)

        acc: List[str] = []
        # 先放 header
        acc.extend(header_lines)
        for line in body_lines:
            trial = "\n".join(acc + [line])
            if self.estimate_tokens(trial) > int(self.max_tokens * 0.95):
                break
            acc.append(line)

        acc.append("")
        acc.append("[WARNING] 内容过大，已截断为首段上下文（MVP）")
        return "\n".join(acc)


def _format_value(value: Any) -> str:
    if isinstance(value, str):
        if len(value) > 50:
            return f"'{value[:47]}...'"
        return f"'{value}'"
    if isinstance(value, (int, float)):
        return str(value)
    if value is None:
        return "NULL"
    return str(value)


def _numeric_summaries(cells: Iterable[CellSnapshot]) -> List[str]:
    cols: Dict[str, List[float]] = {}
    for c in cells:
        if isinstance(c.value, (int, float)):
            cols.setdefault(c.col, []).append(float(c.value))

    out: List[str] = []
    for col, values in cols.items():
        if len(values) >= 5:
            out.append(
                f"列{col}: {len(values)}个数值, 范围[{min(values):.2f}, {max(values):.2f}], 均值={statistics.mean(values):.2f}"
            )
    return out



