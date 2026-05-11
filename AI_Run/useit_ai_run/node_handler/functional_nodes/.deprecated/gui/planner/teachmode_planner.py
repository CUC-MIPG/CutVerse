"""
Legacy TeachModePlanner import path shim.

The implementation was migrated to LangChain (`teachmode_planner_langchain.py`).
Some modules still import `TeachModePlanner` from `teachmode_planner.py`.
"""

from .teachmode_planner_langchain import TeachModePlannerLangChain as TeachModePlanner  # noqa: F401

__all__ = ["TeachModePlanner"]


