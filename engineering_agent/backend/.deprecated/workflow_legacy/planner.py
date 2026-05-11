"""
Compatibility shim.

The workflow planner currently lives in `app.services.workflow.legacy.planner`.
Expose it at `app.services.workflow.planner` for stable imports.
"""

from .legacy.planner import WorkflowPlanner  # noqa: F401

__all__ = ["WorkflowPlanner"]


