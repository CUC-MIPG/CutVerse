# Runtime 模块测试指南

## 概述

`useit_ai_run/runtime` 模块提供了工作流执行时的状态管理功能，采用 MVVM 模式：
- **Model**: `WorkflowRuntimeState` - 单一事实来源
- **View A**: `AIMarkdownTransformer` - 生成 AI 上下文用的 Markdown
- **View B**: `FrontendTransformer` - 生成前端渲染用的 JSON

## 核心组件

### 1. RuntimeStateManager
负责管理运行时状态，包括：
- 节点生命周期管理（start/complete/skip）
- 循环迭代管理
- 全局变量（blackboard）管理
- 执行树结构维护

### 2. GraphManager
负责加载工作流定义（graph），包括：
- 从 Supabase 数据库加载 workflow 定义
- 从文件系统加载 graph.json（备份实现）
- 提供节点信息和图遍历功能

**重要**: `RuntimeStateManager` 和 `GraphManager` 是分离的：
- `GraphManager` 提供**静态的**工作流定义（节点、边、类型等）
- `RuntimeStateManager` 跟踪**动态的**执行状态（哪些节点已完成、当前变量值等）

## 如何运行测试

### 运行所有 runtime 测试

```bash
# 使用 pytest
pytest tests/test_runtime_state.py -v

# 或者直接运行
python tests/test_runtime_state.py
```

### 运行特定测试类

```bash
# 测试 RuntimeStateManager
pytest tests/test_runtime_state.py::TestRuntimeStateManager -v

# 测试节点输出协议
pytest tests/test_runtime_state.py::TestNodeOutputProtocol -v

# 测试集成场景
pytest tests/test_runtime_state.py::TestIntegration -v
```

## 测试覆盖范围

当前测试文件 `tests/test_runtime_state.py` 包含以下测试：

1. **TestExecutionNode**: 节点创建、序列化、嵌套结构
2. **TestWorkflowRuntimeState**: 状态管理、变量、序列化
3. **TestRuntimeStateManager**: 节点生命周期、循环、持久化
4. **TestNodeOutputProtocol**: 协议转换、辅助函数
5. **TestAIMarkdownTransformer**: Markdown 视图生成
6. **TestFrontendTransformer**: JSON 视图生成
7. **TestIntegration**: 完整工作流集成测试

## 如何结合 GraphManager 使用

### 基本使用模式

```python
from useit_ai_run.runtime import RuntimeStateManager, NodeOutputProtocol
from useit_ai_run.workflow_management.graph_manager import GraphManager
from useit_ai_run.runtime.protocols import create_success_output

# 1. 加载工作流定义（从 Supabase 或文件系统）
graph_manager = GraphManager(workflow_id="wf_001", task_id="task_123")
# 或者从文件系统：
# from useit_ai_run.workflow_management.graph_manager_file_based_backup import GraphManager
# graph_manager = GraphManager(graph_dir_path="/path/to/graph")

# 2. 创建运行时状态管理器
runtime_manager = RuntimeStateManager(
    workflow_id="wf_001",
    run_id="run_abc",
    initial_variables={"user": "John"}
)

# 3. 从 graph 获取节点信息并开始执行
start_node_id = graph_manager._find_start_node_id()
if start_node_id:
    node_def = graph_manager.nodes[start_node_id]
    node_data = node_def.get("data", {})
    
    # 开始节点
    exec_node = runtime_manager.start_node(
        node_def_id=start_node_id,
        name=node_data.get("title", start_node_id),
        original_node_type=node_data.get("type", "unknown"),
    )
    
    # 完成节点
    output = create_success_output(
        node_id=start_node_id,
        history_summary="Workflow started",
        update_variables={"status": "initialized"}
    )
    runtime_manager.complete_node(start_node_id, output)

# 4. 获取下一个要执行的节点（从 graph 的邻接表）
current_node_id = runtime_manager.state.current_node_id
next_edges = graph_manager.adjacency_list.get(current_node_id, [])
if next_edges:
    next_node_id = next_edges[0]["target"]
    next_node_def = graph_manager.nodes[next_node_id]
    # ... 继续执行
```

### 从 GraphManager 获取节点信息

```python
# 获取所有节点
all_nodes = graph_manager.get_ordered_nodes()

# 获取节点字典
nodes_dict = graph_manager.get_nodes_dict()

# 获取特定节点
node_def = graph_manager.nodes.get("node_1")
if node_def:
    node_data = node_def.get("data", {})
    node_type = node_data.get("type")  # "computer-use", "if-else", etc.
    node_title = node_data.get("title")  # 显示名称
    node_id = node_def.get("id")  # 节点 ID
```

## RuntimeStateManager 能否获取 Graph？

**答案：不能直接获取，但可以结合使用**

`RuntimeStateManager` 的设计原则是**只管理运行时状态**，不包含工作流定义。要获取 graph 信息，需要：

1. **单独创建 GraphManager** 实例
2. **在外部协调两者**：使用 GraphManager 获取节点定义，使用 RuntimeStateManager 跟踪执行状态

这种设计的好处：
- **关注点分离**：状态管理和定义管理分开
- **灵活性**：可以切换不同的 graph 来源（Supabase、文件系统等）
- **可测试性**：可以独立测试状态管理逻辑

## 示例：完整的工作流执行循环

```python
def execute_workflow(workflow_id: str, run_id: str, task_id: str):
    # 1. 加载 graph
    graph_manager = GraphManager(workflow_id=workflow_id, task_id=task_id)
    
    # 2. 创建运行时状态管理器
    runtime_manager = RuntimeStateManager(
        workflow_id=workflow_id,
        run_id=run_id
    )
    
    # 3. 找到起始节点
    current_node_id = graph_manager._find_start_node_id()
    
    # 4. 执行循环
    while current_node_id:
        # 从 graph 获取节点定义
        node_def = graph_manager.nodes[current_node_id]
        node_data = node_def.get("data", {})
        node_type = node_data.get("type")
        node_title = node_data.get("title", current_node_id)
        
        # 开始节点
        exec_node = runtime_manager.start_node(
            node_def_id=current_node_id,
            name=node_title,
            original_node_type=node_type,
        )
        
        # 执行节点逻辑（这里需要调用相应的 node handler）
        # output = execute_node_handler(node_def, runtime_manager.state.variables)
        
        # 完成节点
        output = create_success_output(
            node_id=current_node_id,
            history_summary=f"Completed {node_title}",
        )
        runtime_manager.complete_node(current_node_id, output)
        
        # 获取下一个节点（从 graph 的邻接表）
        next_edges = graph_manager.adjacency_list.get(current_node_id, [])
        if next_edges:
            current_node_id = next_edges[0]["target"]
        else:
            break
    
    # 5. 生成视图
    from useit_ai_run.runtime import AIMarkdownTransformer, FrontendTransformer
    ai_md = AIMarkdownTransformer(runtime_manager.state).transform()
    frontend_json = FrontendTransformer(runtime_manager.state).get_full_state()
    
    return runtime_manager, ai_md, frontend_json
```

## 持久化和恢复

```python
# 保存状态
runtime_manager.save_to_file("/path/to/state.json")

# 恢复状态
restored_manager = RuntimeStateManager.load_from_file("/path/to/state.json")

# 或者使用字典序列化
state_dict = runtime_manager.to_dict()
restored_manager = RuntimeStateManager.from_dict(state_dict)
```

## 常见问题

### Q: RuntimeStateManager 可以直接访问 graph 吗？
A: 不能。需要单独创建 GraphManager 实例。

### Q: 如何知道下一个要执行的节点？
A: 从 GraphManager 的 `adjacency_list` 获取当前节点的出边，然后根据逻辑节点的选择结果决定下一个节点。

### Q: 如何测试需要 graph 的场景？
A: 可以创建 mock 的 GraphManager，或者使用测试用的 graph.json 文件。

### Q: 循环节点如何处理？
A: RuntimeStateManager 提供了 `start_loop_iteration()` 和 `complete_loop_iteration()` 方法，结合 GraphManager 的循环节点定义来管理迭代。
