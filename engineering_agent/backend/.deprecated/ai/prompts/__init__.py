"""
Prompt 集中管理模块

所有 prompt 统一在此管理，便于维护和版本控制。

目录结构：
- workflow/  工作流相关 prompt
- agent/     Agent 相关 prompt  
- node/      Node 相关 prompt
"""

from app.prompts.workflow import (
    WORKFLOW_PLAN_SYSTEM_PROMPT,
    WORKFLOW_SUGGEST_PROMPT,
    CUA_CHANNEL_COMPARISON_PROMPT,
    RAG_CHANNEL_COMPARISON_PROMPT,
)

from app.prompts.agent import (
    CUA_DEFAULT_SYSTEM_PROMPT,
    GENERAL_AGENT_SYSTEM_PROMPT,
)

from app.prompts.node import (
    QUERY_EXPANSION_SYSTEM_PROMPT,
    REPORT_GENERATION_SYSTEM_PROMPT,
)

__all__ = [
    # Workflow
    "WORKFLOW_PLAN_SYSTEM_PROMPT",
    "WORKFLOW_SUGGEST_PROMPT",
    "CUA_CHANNEL_COMPARISON_PROMPT",
    "RAG_CHANNEL_COMPARISON_PROMPT",
    # Agent
    "CUA_DEFAULT_SYSTEM_PROMPT",
    "GENERAL_AGENT_SYSTEM_PROMPT",
    # Node
    "QUERY_EXPANSION_SYSTEM_PROMPT",
    "REPORT_GENERATION_SYSTEM_PROMPT",
]

