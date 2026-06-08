"""
gui_v3 — Computer Use Agent (benchmark-focused build).

Only the surface needed by the benchmark loop is re-exported here. The legacy
core/* (Planner / Actor / IntentRefiner / UnifiedPlanner) and handler_v2.py
were removed in P1; `agent.py` keeps PlannerType + GUIAgent for compatibility
but only the BENCHMARK path is active in this repo.
"""

from .models import (
    ActionType,
    CoordinateSystem,
    DeviceAction,
    PlannerOutput,
    UnifiedPlannerOutput,
    AgentStep,
    NodeContext,
    TokenUsage,
    ReasoningDeltaEvent,
    PlanCompleteEvent,
    ActionEvent,
    StepCompleteEvent,
    ErrorEvent,
    UnifiedCompleteEvent,
    set_screen_resolution,
    get_screen_resolution,
    convert_action_coords_to_screen,
)

# agent.py still contains non-BENCHMARK code paths referencing the deleted
# .core.* modules. They are guarded by try/except in agent.py so the import
# below succeeds; BENCHMARK is the only path that actually runs.
from .agent import GUIAgent, PlannerType

# NOTE: utils.llm_client.VLMClient (which wraps langchain) is intentionally
# NOT imported at package level. The benchmark mm_agents call vendor SDKs
# directly. Import VLMClient explicitly if you need it.

__all__ = [
    "GUIAgent",
    "PlannerType",
    "ActionType",
    "CoordinateSystem",
    "DeviceAction",
    "PlannerOutput",
    "UnifiedPlannerOutput",
    "AgentStep",
    "NodeContext",
    "TokenUsage",
    "ReasoningDeltaEvent",
    "PlanCompleteEvent",
    "ActionEvent",
    "StepCompleteEvent",
    "ErrorEvent",
    "UnifiedCompleteEvent",
    "set_screen_resolution",
    "get_screen_resolution",
    "convert_action_coords_to_screen",
]
