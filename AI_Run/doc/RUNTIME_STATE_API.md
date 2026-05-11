# Runtime State 接口说明

本文件描述 runtime 模块对外提供的接口，用于管理 workflow 执行状态，并生成 AI 侧的上下文 Markdown。

## 模块定位

- 运行时单一真实来源：`WorkflowRuntimeState`
- 对外接口：`RuntimeStateManager`
- 视图转换：
  - AI 侧上下文：`AIMarkdownTransformer`
  - 前端展示：`FrontendTransformer`

常见导入：

```python
from useit_ai_run.runtime import (
    RuntimeStateManager,
    AIMarkdownTransformer,
    FrontendTransformer,
    NodeStatus,
    NodeOutputProtocol,
)
```

## RuntimeStateManager（状态管理）

### 初始化

```python
manager = RuntimeStateManager(
    workflow_id="wf_001",
    run_id="run_abc",
    initial_variables={"user": "alice"},
)
```

### 节点生命周期

- `start_node(node_def_id, name, original_node_type, input_data=None, parent_id=None) -> ExecutionNode`
  - 创建执行节点并加入执行树
  - `original_node_type` 使用 workflow 定义中的类型（如 `computer-use`, `if-else`, `loop`）

- `complete_node(node_id, output: NodeOutputProtocol) -> ExecutionNode`
  - 依据 `output.status` 更新节点状态
  - 写入 `history_summary`、`output_data`、`token_usage`
  - 更新全局 `variables`
  - 处理 if-else / loop 相关字段

- `skip_node(node_def_id, name, original_node_type, reason="Branch not selected") -> ExecutionNode`
  - 标记未被选择的分支节点（状态 `SKIPPED`）

- `skip_branch_nodes(branch_node_ids, node_info_map, reason="Branch not selected")`
  - 批量标记分支节点为跳过

### Loop 迭代管理

- `start_loop_iteration(loop_id) -> ExecutionNode`
  - 开始新的循环迭代（生成 `loop_id_iteration_N`）
- `complete_loop_iteration(loop_id, summary=None) -> Optional[ExecutionNode]`
  - 完成当前迭代并写入摘要
- `get_current_iteration(loop_id) -> int`
  - 获取当前迭代号

### 状态查询

- `get_current_node() -> Optional[ExecutionNode]`
- `get_completed_nodes() -> List[ExecutionNode]`
- `get_pending_nodes() -> List[ExecutionNode]`
- `get_loop_context() -> Optional[Dict[str, Any]]`
- `is_in_loop() -> bool`

### 变量管理（全局黑板）

- `get_variables() -> Dict[str, Any]`
- `set_variable(key, value)`
- `update_variables(updates: Dict[str, Any])`

### Workflow 生命周期

- `complete_workflow(final_status="completed")`
- `fail_workflow(error_message: str)`

### 持久化

- `to_dict() -> Dict[str, Any]`
- `from_dict(data) -> RuntimeStateManager`
- `save_to_file(file_path) -> bool`
- `load_from_file(file_path) -> Optional[RuntimeStateManager]`

### 节点动作记录（Agent 步骤）

用于细粒度记录 node 内的多步动作（例如 GUI 操作、工具调用）。

- `record_node_action(node_id, observation=None, reasoning=None, action_type=None, action_params=None, action_target=None, token_usage=None) -> ActionRecord`
  - 追加一条动作记录，状态为 `RUNNING`
- `complete_node_action(node_id, step=None, status="success", result_observation=None, error=None) -> Optional[ActionRecord]`
  - 完成动作记录并更新失败计数
- `get_node_action_history(node_id) -> List[ActionRecord]`
- `get_node_last_action(node_id) -> Optional[ActionRecord]`
- `get_node_step_count(node_id) -> int`
- `set_node_state(node_id, key, value)` / `get_node_state(node_id, key, default=None)`
- `update_node_state(node_id, updates: Dict[str, Any])`
- `increment_node_retry(node_id) -> int`
- `should_retry_node(node_id) -> bool`
- `record_node_failure(node_id, error: str)`
- `reset_node_failures(node_id)`
- `get_node_failure_count(node_id) -> int`

## NodeOutputProtocol（节点输出协议）

节点执行完成后统一返回结构，保证 runtime 可以稳定更新状态。

主要字段：

- `node_id`: 节点 ID
- `status`: `success | failed | pending`
- `output_data`: 详细输出（前端或日志用）
- `update_variables`: 更新到全局黑板的变量
- `history_summary`: 简明摘要（用于 AI Markdown）
- `chosen_branch_id`: if-else 选择的分支
- `break_loop`: loop-end 是否退出循环
- `token_usage`: token 统计
- `error_message`: 失败信息

常用辅助：

- `create_success_output(...)`
- `create_error_output(...)`

## AIMarkdownTransformer（AI 上下文）

生成用于 LLM 的精简上下文。

```python
markdown = AIMarkdownTransformer(
    manager.state,
    graph_nodes=graph_manager.nodes,
    graph_edges=graph_manager.edges,
).transform()
```

特点：

- 跳过 `SKIPPED` 节点
- 循环节点只展开当前迭代，历史迭代压缩
- 支持显示 graph 中未执行节点（pending）

## FrontendTransformer（前端 JSON）

用于前端展示、WebSocket 推送、状态看板等。

```python
frontend = FrontendTransformer(manager.state)
full_state = frontend.get_full_state()
diff = frontend.get_diff()
node_update = frontend.get_node_update("node_1")
```

## 推荐调用顺序（AI 运行时）

1. 解析 workflow graph，确定当前执行节点
2. `start_node(...)` 更新运行状态
3. 执行节点逻辑，得到 AI 输出 / 行为结果
4. 构造 `NodeOutputProtocol`，调用 `complete_node(...)`
5. 生成 AI Markdown / 前端 JSON 用于下一步决策或展示

这套流程既适用于 workflow 级 planning，也适用于 node 级 planning。

