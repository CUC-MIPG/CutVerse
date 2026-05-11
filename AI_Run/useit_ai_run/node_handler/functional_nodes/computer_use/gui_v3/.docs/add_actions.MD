 ---
 下游依赖（不在本次 scope，但需注意）

 1. Frontend guiHandler — 需处理 name="batch" 的 tool_call
 2. Local Engine controller.py — 需添加 key_down/key_up/mouse_down/mouse_up/hotkey 路由
 （win_executor 已支持这些命令，controller 缺路

 ---

  Modified files (2)

  gui_v3/agent.py:
  - Added PlannerType.BENCHMARK = "benchmark" enum value
  - Added benchmark: bool = False parameter to GUIAgent.__init__()
  - When benchmark=True, overrides planner_type to BENCHMARK
  - Added BENCHMARK to is_unified_mode check
  - Added self._benchmark_planner instance variable
  - Added BENCHMARK branch in _get_unified_planner() with lazy init
  - Updated set_node_id() to cover _benchmark_planner

  gui_v3/handler_v2.py:
  - Reads is_benchmark = ctx.node_dict.get("data", {}).get("benchmark", False)
  - Passes benchmark=is_benchmark to GUIAgent() constructor

  Data flow

  Graph node (data.benchmark=true, data.model="gpt-5.2")
    → handler_v2.py (reads benchmark + model)
    → GUIAgent(benchmark=True) → planner_type=BENCHMARK, is_unified_mode=True
    → _get_unified_planner() → BenchmarkPlanner(profile=openai, coord=SCREEN_PIXEL)
    → loads prompts/openai/system.txt + user.txt
    → rest of pipeline unchanged
---