"""
Functional node handlers — only the gui_v3 (benchmark) subtree is kept.

Other functional node handlers (browser_use, tool_use, human_in_the_loop, …)
were removed in P1. Nothing is re-exported here; concrete planners should be
imported from `.computer_use.gui_v3.benchmark.planner`.
"""

__all__: list[str] = []
