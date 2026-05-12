"""
computer_use — Computer Use node handlers (benchmark-focused build).

In P1 we removed the action_type_dispatcher and every non-gui_v3 controller
(autocad / excel / word / ppt / office_agent / gui_v2). Only the gui_v3
benchmark subtree remains; import it directly:

    from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3 import (
        GUIAgent, PlannerType, DeviceAction, ActionType,
    )
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.benchmark.planner \
        import BenchmarkPlanner
"""

__all__: list[str] = []
