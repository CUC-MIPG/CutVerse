"""
工作流相关 Prompt
"""

from app.prompts.workflow.planner import (
    WORKFLOW_PLAN_SYSTEM_PROMPT,
    WORKFLOW_SUGGEST_PROMPT,
)

from app.prompts.workflow.templates import (
    CUA_CHANNEL_COMPARISON_PROMPT,
    RAG_CHANNEL_COMPARISON_PROMPT,
)

__all__ = [
    "WORKFLOW_PLAN_SYSTEM_PROMPT",
    "WORKFLOW_SUGGEST_PROMPT",
    "CUA_CHANNEL_COMPARISON_PROMPT",
    "RAG_CHANNEL_COMPARISON_PROMPT",
]

