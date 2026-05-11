# Repository Guidelines

<important>Carefully read ALL information in this file before take any actions.</important>

## Overview
This repository contains the code for the action generation part of the UseIt AI Run agent. It is a Flask server that provides endpoints for generating actions and progress according to a workflow graph. The actions include both GUI actions, tool calling actions (chat with LLM, MCP, web search, etc.) and external service actions. It also provides APIs for tracking usage and progress.

## Project Structure & Module Organization
- `app.py`: Flask server entrypoint (endpoints: `/generate_action`, `/generate_action_from_checkpoint`, progress and usage APIs).
- `useit_ai_run/`: Core agent logic (planning, parsing, loop, history, utils).
- `config/`: Runtime config (`config.yaml`) and API keys (`api_keys.json`).
- `examples/`, `dev_tools/`, `Trace2Graph/`: Utilities, examples, and workflow tools.
- `server_testing/`: Example graphs and integration test scripts.
- `logs/`, `.cache/`: Generated at runtime for runs, progress, and assets.
- Tests/scripts: `test_airun.py`, `test_airun_offline.py` (root) and in `server_testing/`.

## Coding Style & Naming Conventions
- Python 3, 4‑space indentation; follow PEP 8 with type hints where practical.
- Modules: snake_case files; Classes: PascalCase; functions/vars: snake_case.
- Keep functions cohesive; prefer small, testable units.
- Logging: use `LoggerUtils` and write JSON/text logs to the current run folder.

## Commit & Pull Request Guidelines
- Commits: concise, imperative mood (e.g., “add usage tracking”, “fix checkpoint load”).

## Security & Configuration Tips
- Edit `config/config.yaml` to local paths if shared mounts are unavailable (e.g., set `graph_database_dir`, `session_cache_root_dir`).
- Provide keys in `config/api_keys.json` with `OPENAI_API_KEY` and `GOOGLE_API_KEY` (loaded at startup). Avoid committing secrets.
- Logs and caches may be large; avoid checking in `logs/` and `.cache/` 

## Runtime Architecture & Flow
- **Loop Orchestrator:** `useit_ai_run/loop/useit_loop.py` runs one iteration of the agent. It pulls the active node from `FlowProcessor`, dispatches to the correct node handler, advances the graph, and returns a standardized result.
- **Planners:**
  - `TeachModePlanner` for GUI milestones.
  - `FlowLogicPlanner` for flow control nodes (if/else, loop decisions, etc.).
  - `FunctionalToolPlanner` for functional nodes (LLM, MCP, web search, HITL).
- **Workflow Manager:** `FlowProcessor` + `GraphManager` hold the runtime state, current node, node states, and adjacency info.
- **Prompts:** Templated under `useit_ai_run/gui_agent/prompt_templates/templates/*` and rendered via `renderer.py`.

## Supported Node Types
Node dispatch is defined in `useit_ai_run/node_handler/node_handler_factory.py` with these supported `type` values:
- `start`: Initializes the workflow and immediately completes.
- `end`: Terminal node; marks workflow complete.
- `loop`: Container that jumps to its configured `start_node_id` and sets loop context.
- `loop-start`: Marks the start of an iteration; completes immediately.
- `loop-iteration-plan`: Uses LLM to produce a per-iteration subtask plan; writes plan into state (keys like `{loop_id}_iteration_plan`).
- `loop-end`: Uses LLM + screenshot context to decide break/continue; returns `break_loop: bool`.
- `if-else`: Uses LLM to select a branch from outgoing edges; writes `{node_id}_evaluated_branch` into state.
- `llm`: Simple LLM functional node; reads `data.llm_task_query` and returns `Instruction` containing generated text.
- `mcp`: Generates an MCP instruction via LLM, calls external MCP server, then re-summarizes completion.
- `human-in-the-loop`: Asks LLM whether human action is needed; returns `need_human` and a `HumanTask` or `AutoInstruction`.
  - Action shape: when human needed → `{"type": "human_task", "need_human_flag": true, "human_task": "..."}`; otherwise → `{"type": "instruction", "need_human_flag": false, "message": "..."}`. 
- `web-search`: Plans a search query; returns `Instruction` as the `FinalQuery` and optional suggestions.

See implementations under `useit_ai_run/node_handler/logic_nodes/*` and `useit_ai_run/node_handler/functional_nodes/*`.

## Node Handler Contract (return shape)
Handlers return a dict consumed by the loop with these common keys:
- `Observation`/`Reasoning`: Short strings explaining the step.
- `Instruction` or `Action`: Next instruction or flow decision summary.
- `is_node_completed`: Whether this node is done for this iteration.
- `current_state`: Node-scoped runtime state updates.
- `node_completion_summary`: Human-readable summary for history.
- `need_human_flag`: boolean mirror of `need_human` for API clarity.
- `human_task`: concise instruction for the human when `need_human_flag` is true.
- Optional: `token_usage` (per model counts), `break_loop` (loop-end), `chosen_branch_id` (if-else), `next_node_id` (loop container), error fields.

## Execution Loop Details
- **Entry & dispatch:** `useit_loop()` gets the active node from `FlowProcessor`. Based on `type` it calls one of:
  - `computer_use_node_inference()` for GUI nodes.
  - `flow_control_node_inference()` for logic nodes.
  - `functional_node_inference()` for functional nodes.
  - `mcp_node_inference()` for MCP nodes (adds VM/session context).
  - `tool_execution_node_inference()` placeholder for tool nodes.
- **Advancing the graph:** Results feed into `flow_processor.process_node_result_and_advance(...)`. For logic nodes like `loop` and `if-else`, the handler determines `next_node_id` or branch id; for others, nodes typically complete in one step.
- **Standardized return:** The loop returns a `UseItLoopStandardRtn` with action, summaries, `processed_node_id/type`, `next_node_id_to_process`, and `token_usage`.

## Progress & Checkpoints
- **Progress updater:** `useit_ai_run/progress/progress_update.py` updates:
  - Per-node action summaries (including loop iteration-aware lists).
  - Knowledge base entries for `web-search` and similar nodes.
  - Overall session progress flags, current node pointer, and node state snapshots.
  - Milestone history markdown via `HistoryMdManager` (finish-all on `end`).
  - Node-level checkpoints saved under `{session_cache_root_dir}/{workflow_id}/{node_id}.json`.
- **Session progress utils:** `useit_ai_run/session_progress/session_progress_utils.py` provides load/save helpers for:
  - `full_progress.json` per workflow and per-node checkpoint files.
  - Listing checkpoints and summarizing available progress for resume.
- **Loop context:** Progress code detects whether a node runs inside a loop (`parentId` of a `loop`); it stores iteration-specific action history under keys like `{node_id}_iter_{n}` and keeps `latest_iteration` and counts.

## Where to Extend
- **Add a new node type:**
  - Implement a handler subclassing `BaseNodeHandler` in an appropriate package.
  - Add it to `HANDLER_MAP` in `node_handler_factory.py` with your node `type` string.
  - If it’s functional or logic, ensure the loop dispatch recognizes your `type` in `FUNCTIONAL_NODE_TYPES`/`FLOW_CONTROL_NODE_TYPES`.
  - Create prompt templates (if needed) under `gui_agent/prompt_templates/templates/<node>/`.
- **Enhance tool execution:** `useit_ai_run/loop/node_inference/tool_execution.py` is currently a stub; route tool nodes here for centralized execution.
- **Capture costs:** Make sure node handlers include `token_usage` in their return dict; the loop bubbles it up.

## Key Files At A Glance
- `useit_ai_run/node_handler/node_handler_factory.py`: Maps node `type` → handler and runs handlers.
- `useit_ai_run/node_handler/logic_nodes/*`: Start/end/loop/if-else and LLM-driven loop planning/decisions.
- `useit_ai_run/node_handler/functional_nodes/*`: LLM, MCP, web-search, HITL handlers.
- `useit_ai_run/loop/useit_loop.py`: Central iteration loop, dispatch, and advancement.
- `useit_ai_run/progress/progress_update.py`: Progress aggregation, history updates, and checkpointing.
- `useit_ai_run/session_progress/session_progress_utils.py`: Persisting/loading progress and checkpoint listings.

## Core Subpackages
- `useit_ai_run/gui_agent/`: Actor + planners + UI parsing + workflow management + history.
- `useit_ai_run/loop/`: Orchestration loop and thin node inference wrappers.
- `useit_ai_run/node_handler/`: All node handlers and factory mapping.
- `useit_ai_run/progress/`: In-loop progress aggregation and checkpoint saves.
- `useit_ai_run/session_progress/`: Load/save/list progress files for resume.
- `useit_ai_run/external_service/`: MCP, filesystem, and example external API integrations.
- `useit_ai_run/user_usage/`: Token usage and cost calculation utilities.
- `useit_ai_run/utils/`: Logging, prompt rendering, images, API keys, visualization.

## GUI Agent
- `planner/`: LLM planners.
  - `base_llm_planner.py`: Common LLM call + logging API (`call_llm`).
  - `flowlogic_planner.py`: For logic decisions (if/else, loop planning/end).
  - `tool_planner.py`: For functional nodes (LLM, MCP, search, HITL).
  - `teachmode_planner.py`: For GUI milestone planning.
- `actor/`: `TeachmodeActor` executes GUI plans; agent variants under `actor/agents` (OpenAI operator, Claude computer use, UI OCR/TARS).
- `ui_parser/`: Screen parsing helpers (text/icon detection, icon matching client, general utils).
- `workflow_management/`: `GraphManager` (loads graph, adjacency, traversal) and `FlowProcessor` (active node, state machine, branching/looping, `process_node_result_and_advance`). Node groups live in `node_types.py`.
- `history/`: Markdown history composition via `HistoryMdManager` and `markdown_line_builder`.
- `prompt_templates/`: Jinja2 prompts rendered by `prompt_templates/renderer.py`.

## Workflow Management
- `GraphManager`: Loads `graph.json`, builds `nodes`, `edges`, `adjacency_list`; provides ordered nodes, node lookup, and milestone step helpers.
- `FlowProcessor`: Tracks `active_node_id`, `node_states`, `execution_history`; advances using handler outputs (including `next_node_id`, branch IDs, loop signals).
- `node_types.py`: Canonical sets used by the loop dispatcher: `FLOW_CONTROL_NODE_TYPES`, `COMPUTER_USE_NODE_TYPE`, `FUNCTIONAL_NODE_TYPES`, `MCP_NODE_TYPES`, `TOOL_NODE_TYPES`.

## External Services
- `mcp_apis/calling_external_mcp_server.py`: `execute_mcp_full_sequence` used by MCP node handler. Configure `config/config.yaml` (`mcp_server_url`).
- `file_system_apis/`: Simple tools (list/sync) used from MCP flows.
- `coin_apis/`: Example integration with tests; useful as a reference for adding services.

## User Usage & Costs
- `user_usage/usage_tracker.py`: Records per-user/task usage; calculates cost via `model_pricing.py`.
- Typical use: pass node `token_usage` up from handlers → `useit_loop` result → the server updates usage via `UsageTracker.record_usage_with_cost`.
- Helpers: `get_cost_estimate`, `get_user_summary` for quick summaries.

## Utilities
- `utils/logger_utils.py`: Structured logging (JSON, text, performance, request, error, debug image) with timestamp helpers.
- `gui_agent/llm/run_llm.py` and `gui_agent/llm/llm_utils.py`: LLM client and helpers used by planners.
- `utils/api_utils.py`: Load API keys (`config/api_keys.json`).
- `utils/image_utils.py`: Base64 image saving; `utils/visualize_utils.py`: action overlays.

## Tips & Gotchas
- **Templates:** Some handlers require prompt templates. If missing, logic nodes like `loop-iteration-plan` fall back to inline prompts; others (e.g., `loop-end`) expect templates present.
- **Tool nodes:** `loop/node_inference/tool_execution.py` is a stub. Add centralized tool execution here if introducing real tool nodes.
- **MCP config:** `MCPNodeHandler` calls external MCP via `mcp_server_url`. Ensure this is set in `config/config.yaml` and reachable from the server.
- **Dispatch groups:** When adding a new node type, update both the handler factory and, if needed, its group in `workflow_management/node_types.py` so the loop routes it correctly.


<important>**Carefully read ALL information in this file before take any actions.**</important>
