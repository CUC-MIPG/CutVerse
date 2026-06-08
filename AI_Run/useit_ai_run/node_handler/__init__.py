"""
useit_ai_run.node_handler — most node handlers were removed in P1.

Only the gui_v3 (benchmark) handler tree is kept; nothing is re-exported at
package level to avoid pulling in deleted V1/V2 handler modules.

Importing concrete handlers must go through their explicit module paths, e.g.
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.benchmark.planner \
        import BenchmarkPlanner
"""

__all__: list[str] = []
