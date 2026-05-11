# Workflow Agent 状态管理与上下文构建 - 实现方案

## 1. 现有架构分析

### 1.1 现有核心模块

```
useit_ai_run/
├── workflow_management/
│   ├── flow_processor.py      # 流程执行状态机
│   ├── graph_manager.py       # 工作流图定义加载
│   └── node_types.py          # 节点类型常量
├── progress/
│   └── progress_update.py     # 进度更新（action_summary, knowledge_base）
├── session_progress/
│   └── session_progress_utils.py  # 进度持久化
├── node_handler/
│   ├── logic_nodes/           # 逻辑节点处理器
│   └── functional_nodes/      # 功能节点处理器
└── node_handler/.../history/
    ├── history_md_manager.py  # Markdown 历史生成
    └── markdown_builder.py    # Markdown 行构建器
```

### 1.2 现有数据结构

**FlowProcessor 维护的状态：**
```python
class FlowProcessor:
    active_node_id: Optional[str]           # 当前活动节点
    node_states: Dict[str, Dict]            # 节点状态 {node_id: state_dict}
    execution_history: List[Dict]           # 执行历史（扁平列表）
```

**Session Progress 结构：**
```python
{
    "{task_id}": {
        "completed_nodes": {
            "{node_id}": {
                "summary": str,
                "action_history": List[str],
                "node_type": str,
                # 或带迭代的结构
                "iterations": {
                    "0": {"summary": str, "action_history": List},
                    "1": {...}
                },
                "latest_iteration": int,
                "total_completions": int
            }
        },
        "is_task_complete": bool,
        "current_processing_node_id": str,
        "current_iteration_context": {...},
        "current_action_history": {...}
    }
}
```

### 1.3 现有问题

1. **状态分散**：运行时状态分散在 `FlowProcessor.node_states`, `session_progress`, `execution_history` 多处
2. **缺乏树形结构**：Loop 迭代虽然用 `iterations` 字段存储，但没有真正的树形执行轨迹
3. **变量黑板缺失**：没有统一的 `variables` 全局变量存储
4. **skipped 节点未记录**：If-Else 未选中分支没有标记为 skipped
5. **Markdown 生成耦合**：`HistoryMdManager` 直接读取 session_progress，没有清晰的 Model-View 分离

---

## 2. 目标架构设计

### 2.1 新增模块结构

```
useit_ai_run/
├── runtime/                           # 🆕 新增运行时状态管理模块
│   ├── __init__.py
│   ├── models.py                      # 数据模型定义
│   ├── state_manager.py               # RuntimeStateManager 核心类
│   ├── transformers/
│   │   ├── __init__.py
│   │   ├── ai_markdown_transformer.py # View A: AI Markdown 生成
│   │   └── frontend_transformer.py    # View B: Frontend JSON 生成
│   └── protocols.py                   # NodeOutputProtocol 定义
```

### 2.2 核心数据模型

```python
# runtime/models.py

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Literal
from enum import Enum
import time


class NodeStatus(str, Enum):
    """节点执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class ExecutionNodeType(str, Enum):
    """执行节点类型分类"""
    ACTION = "action"              # 普通动作节点 (computer-use, llm, mcp, etc.)
    LOGIC = "logic"                # 逻辑节点 (if-else, start, end)
    LOOP_CONTAINER = "loop_container"      # 循环容器
    LOOP_ITERATION = "loop_iteration"      # 循环迭代


@dataclass
class ExecutionNode:
    """执行节点（运行时状态对象）"""
    id: str                                    # 运行时唯一 ID (可以是 f"{node_def_id}_{iteration}")
    node_def_id: str                           # 对应 Workflow 定义中的静态 Node ID
    name: str                                  # 节点显示名称
    type: ExecutionNodeType                    # 节点类型分类
    original_node_type: str                    # 原始节点类型 (computer-use, if-else, etc.)
    
    # 状态机
    status: NodeStatus = NodeStatus.PENDING
    
    # 输入输出
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None    # 原始结果 (Full JSON)
    
    # AI 专用字段
    history_summary: Optional[str] = None           # 结果的一句话摘要
    
    # 逻辑流相关
    selected_path: Optional[str] = None             # Logic Node 专用：选了哪个分支
    skipped_paths: List[str] = field(default_factory=list)  # 未选中的分支
    
    # 嵌套结构 (Loop 或 Sub-flow)
    children: List["ExecutionNode"] = field(default_factory=list)
    parent_id: Optional[str] = None                 # 父节点 ID
    
    # 时间戳
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    
    # Token 使用量
    token_usage: Optional[Dict[str, int]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为可序列化的字典"""
        return {
            "id": self.id,
            "nodeDefId": self.node_def_id,
            "name": self.name,
            "type": self.type.value,
            "originalNodeType": self.original_node_type,
            "status": self.status.value,
            "inputData": self.input_data,
            "outputData": self.output_data,
            "historySummary": self.history_summary,
            "selectedPath": self.selected_path,
            "skippedPaths": self.skipped_paths,
            "children": [child.to_dict() for child in self.children],
            "parentId": self.parent_id,
            "startTime": self.start_time,
            "endTime": self.end_time,
            "tokenUsage": self.token_usage,
        }


@dataclass
class WorkflowRuntimeState:
    """工作流运行时状态（单一事实来源）"""
    workflow_id: str
    run_id: str                                     # 本次执行的唯一 ID (task_id)
    status: Literal["running", "paused", "completed", "failed"] = "running"
    
    # 1. 全局变量 (黑板)
    variables: Dict[str, Any] = field(default_factory=dict)
    
    # 2. 执行历史树 (骨架)
    execution_tree: List[ExecutionNode] = field(default_factory=list)
    
    # 3. 当前指针
    current_node_id: Optional[str] = None
    
    # 4. 节点 ID 到 ExecutionNode 的快速索引
    _node_index: Dict[str, ExecutionNode] = field(default_factory=dict, repr=False)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为可序列化的字典（给前端用）"""
        return {
            "workflowId": self.workflow_id,
            "runId": self.run_id,
            "status": self.status,
            "variables": self.variables,
            "executionTree": [node.to_dict() for node in self.execution_tree],
            "currentNodeId": self.current_node_id,
        }
    
    def get_node(self, node_id: str) -> Optional[ExecutionNode]:
        """根据 ID 获取 ExecutionNode"""
        return self._node_index.get(node_id)
    
    def register_node(self, node: ExecutionNode):
        """注册节点到索引"""
        self._node_index[node.id] = node
```

### 2.3 节点输出协议

```python
# runtime/protocols.py

from dataclasses import dataclass
from typing import Dict, List, Optional, Any, Literal


@dataclass
class NodeOutputProtocol:
    """
    标准化的节点输出协议
    
    每个 Worker Node 执行结束后必须返回此结构
    """
    node_id: str
    status: Literal["success", "failed", "pending"]
    
    # 1. 完整数据 (存库，给前端看详情)
    output_data: Optional[Dict[str, Any]] = None
    
    # 2. 状态更新 (给 AI 下一步看) - 更新到 variables 黑板
    update_variables: Optional[Dict[str, Any]] = None
    
    # 3. 历史摘要 (核心！必须精炼)
    history_summary: Optional[str] = None
    
    # 4. 流控制相关
    next_path_selection: Optional[str] = None       # 仅 Logic Node
    break_loop: Optional[bool] = None               # 仅 loop-end
    chosen_branch_id: Optional[str] = None          # 仅 if-else
    
    # 5. Token 使用量
    token_usage: Optional[Dict[str, int]] = None
    
    # 6. 错误信息
    error_message: Optional[str] = None
    
    @classmethod
    def from_handler_result(cls, handler_result: Dict[str, Any]) -> "NodeOutputProtocol":
        """
        从现有 handler_result 格式转换
        
        兼容现有的返回格式，逐步迁移
        """
        return cls(
            node_id=handler_result.get("processed_node_id", ""),
            status="success" if handler_result.get("status") != "error" else "failed",
            output_data={
                "observation": handler_result.get("Observation"),
                "reasoning": handler_result.get("Reasoning"),
                "action": handler_result.get("Action") or handler_result.get("Instruction"),
            },
            update_variables=handler_result.get("current_state", {}),
            history_summary=handler_result.get("node_completion_summary"),
            next_path_selection=handler_result.get("next_node_id"),
            break_loop=handler_result.get("break_loop"),
            chosen_branch_id=handler_result.get("chosen_branch_id"),
            token_usage=handler_result.get("token_usage"),
            error_message=handler_result.get("error_message"),
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "node_id": self.node_id,
            "status": self.status,
            "output_data": self.output_data,
            "update_variables": self.update_variables,
            "history_summary": self.history_summary,
            "next_path_selection": self.next_path_selection,
            "break_loop": self.break_loop,
            "chosen_branch_id": self.chosen_branch_id,
            "token_usage": self.token_usage,
            "error_message": self.error_message,
        }
```

---

## 3. RuntimeStateManager 设计

```python
# runtime/state_manager.py

from typing import Dict, List, Optional, Any
import time
import uuid

from .models import (
    WorkflowRuntimeState,
    ExecutionNode,
    ExecutionNodeType,
    NodeStatus,
)
from .protocols import NodeOutputProtocol


class RuntimeStateManager:
    """
    运行时状态管理器
    
    职责：
    1. 维护 WorkflowRuntimeState 单一事实来源
    2. 处理节点状态转换
    3. 管理执行树结构
    4. 提供状态查询接口
    """
    
    def __init__(self, workflow_id: str, run_id: str):
        self.state = WorkflowRuntimeState(
            workflow_id=workflow_id,
            run_id=run_id,
        )
        self._loop_stack: List[str] = []  # 当前循环栈
    
    # ==================== 节点生命周期管理 ====================
    
    def start_node(
        self,
        node_def_id: str,
        name: str,
        original_node_type: str,
        input_data: Optional[Dict] = None,
    ) -> ExecutionNode:
        """
        开始执行一个节点
        
        创建 ExecutionNode 并加入执行树
        """
        # 确定节点类型分类
        exec_type = self._classify_node_type(original_node_type)
        
        # 生成运行时 ID
        if exec_type == ExecutionNodeType.LOOP_ITERATION:
            # 迭代节点使用 parent_loop_id + iteration_num
            parent_loop = self._loop_stack[-1] if self._loop_stack else None
            iteration_num = self._get_current_iteration(parent_loop)
            runtime_id = f"{node_def_id}_iter_{iteration_num}"
        else:
            runtime_id = node_def_id
        
        # 创建执行节点
        exec_node = ExecutionNode(
            id=runtime_id,
            node_def_id=node_def_id,
            name=name,
            type=exec_type,
            original_node_type=original_node_type,
            status=NodeStatus.RUNNING,
            input_data=input_data,
            start_time=time.time(),
        )
        
        # 加入执行树
        if exec_type == ExecutionNodeType.LOOP_CONTAINER:
            # 循环容器节点加入主树
            self.state.execution_tree.append(exec_node)
            self._loop_stack.append(runtime_id)
        elif self._loop_stack:
            # 在循环内，加入父循环的 children
            parent_loop_id = self._loop_stack[-1]
            parent_node = self.state.get_node(parent_loop_id)
            if parent_node:
                exec_node.parent_id = parent_loop_id
                parent_node.children.append(exec_node)
        else:
            # 不在循环内，加入主树
            self.state.execution_tree.append(exec_node)
        
        # 注册到索引
        self.state.register_node(exec_node)
        self.state.current_node_id = runtime_id
        
        return exec_node
    
    def complete_node(
        self,
        node_id: str,
        output: NodeOutputProtocol,
    ) -> ExecutionNode:
        """
        完成一个节点
        
        更新节点状态和全局变量
        """
        exec_node = self.state.get_node(node_id)
        if not exec_node:
            raise ValueError(f"Node {node_id} not found in execution tree")
        
        # 更新节点状态
        exec_node.status = NodeStatus.SUCCESS if output.status == "success" else NodeStatus.FAILED
        exec_node.output_data = output.output_data
        exec_node.history_summary = output.history_summary
        exec_node.end_time = time.time()
        exec_node.token_usage = output.token_usage
        
        # 处理逻辑节点特殊字段
        if output.chosen_branch_id:
            exec_node.selected_path = output.chosen_branch_id
        
        # 更新全局变量黑板
        if output.update_variables:
            self.state.variables.update(output.update_variables)
        
        # 如果是循环容器结束，弹出循环栈
        if exec_node.type == ExecutionNodeType.LOOP_CONTAINER:
            if self._loop_stack and self._loop_stack[-1] == node_id:
                self._loop_stack.pop()
        
        return exec_node
    
    def skip_node(
        self,
        node_def_id: str,
        name: str,
        original_node_type: str,
        reason: str = "Branch not selected",
    ) -> ExecutionNode:
        """
        标记一个节点为 skipped（If-Else 未选中分支）
        """
        exec_type = self._classify_node_type(original_node_type)
        
        exec_node = ExecutionNode(
            id=node_def_id,
            node_def_id=node_def_id,
            name=name,
            type=exec_type,
            original_node_type=original_node_type,
            status=NodeStatus.SKIPPED,
            history_summary=reason,
            start_time=time.time(),
            end_time=time.time(),
        )
        
        # 加入执行树（skipped 节点也要记录）
        if self._loop_stack:
            parent_loop_id = self._loop_stack[-1]
            parent_node = self.state.get_node(parent_loop_id)
            if parent_node:
                exec_node.parent_id = parent_loop_id
                parent_node.children.append(exec_node)
        else:
            self.state.execution_tree.append(exec_node)
        
        self.state.register_node(exec_node)
        return exec_node
    
    def start_loop_iteration(self, loop_id: str, iteration_num: int) -> ExecutionNode:
        """
        开始一个新的循环迭代
        
        在 loop_container 的 children 中创建一个 loop_iteration 节点
        """
        loop_node = self.state.get_node(loop_id)
        if not loop_node:
            raise ValueError(f"Loop {loop_id} not found")
        
        iteration_node = ExecutionNode(
            id=f"{loop_id}_iteration_{iteration_num}",
            node_def_id=loop_id,
            name=f"Iteration {iteration_num + 1}",
            type=ExecutionNodeType.LOOP_ITERATION,
            original_node_type="loop-iteration",
            status=NodeStatus.RUNNING,
            parent_id=loop_id,
            start_time=time.time(),
        )
        
        loop_node.children.append(iteration_node)
        self.state.register_node(iteration_node)
        
        return iteration_node
    
    # ==================== 状态查询接口 ====================
    
    def get_completed_nodes(self) -> List[ExecutionNode]:
        """获取所有已完成的节点（扁平化）"""
        completed = []
        self._collect_nodes_by_status(self.state.execution_tree, NodeStatus.SUCCESS, completed)
        return completed
    
    def get_current_node(self) -> Optional[ExecutionNode]:
        """获取当前正在执行的节点"""
        if self.state.current_node_id:
            return self.state.get_node(self.state.current_node_id)
        return None
    
    def get_pending_nodes(self) -> List[ExecutionNode]:
        """获取待执行的节点"""
        pending = []
        self._collect_nodes_by_status(self.state.execution_tree, NodeStatus.PENDING, pending)
        return pending
    
    def get_loop_context(self) -> Optional[Dict[str, Any]]:
        """获取当前循环上下文"""
        if not self._loop_stack:
            return None
        
        loop_id = self._loop_stack[-1]
        loop_node = self.state.get_node(loop_id)
        if not loop_node:
            return None
        
        return {
            "loop_id": loop_id,
            "iteration": len([c for c in loop_node.children 
                            if c.type == ExecutionNodeType.LOOP_ITERATION]),
            "in_loop": True,
        }
    
    # ==================== 内部辅助方法 ====================
    
    def _classify_node_type(self, original_type: str) -> ExecutionNodeType:
        """将原始节点类型分类为执行节点类型"""
        if original_type == "loop":
            return ExecutionNodeType.LOOP_CONTAINER
        elif original_type in ("if-else", "start", "end"):
            return ExecutionNodeType.LOGIC
        else:
            return ExecutionNodeType.ACTION
    
    def _get_current_iteration(self, loop_id: Optional[str]) -> int:
        """获取循环的当前迭代次数"""
        if not loop_id:
            return 0
        loop_node = self.state.get_node(loop_id)
        if not loop_node:
            return 0
        return len([c for c in loop_node.children 
                   if c.type == ExecutionNodeType.LOOP_ITERATION])
    
    def _collect_nodes_by_status(
        self,
        nodes: List[ExecutionNode],
        status: NodeStatus,
        result: List[ExecutionNode],
    ):
        """递归收集指定状态的节点"""
        for node in nodes:
            if node.status == status:
                result.append(node)
            if node.children:
                self._collect_nodes_by_status(node.children, status, result)
```

---

## 4. View Transformers 设计

### 4.1 AI Markdown Transformer

```python
# runtime/transformers/ai_markdown_transformer.py

from typing import List, Optional
from ..models import (
    WorkflowRuntimeState,
    ExecutionNode,
    ExecutionNodeType,
    NodeStatus,
)


class AIMarkdownTransformer:
    """
    View A: 生成 AI 上下文 Markdown
    
    目标：极简、聚焦、去噪
    规则：
    1. 跳过 status == 'skipped' 的节点
    2. Loop 节点：旧迭代只显示摘要，当前迭代完整展开
    3. 只保留最近 N 个已完成节点的历史
    """
    
    MAX_HISTORY_ITEMS = 10
    
    def __init__(self, state: WorkflowRuntimeState):
        self.state = state
    
    def transform(self) -> str:
        """生成完整的 AI 上下文 Markdown"""
        parts = []
        
        # 1. Header
        parts.append("# Context")
        parts.append("")
        
        # 2. Global Variables (黑板)
        parts.append("## Variables")
        if self.state.variables:
            for key, value in self.state.variables.items():
                # 过滤掉过长的值
                display_value = self._truncate_value(value)
                parts.append(f"- {key}: {display_value}")
        else:
            parts.append("- (No variables set)")
        parts.append("")
        
        # 3. Current Plan (TODO 树)
        parts.append("## Current Plan")
        plan_lines = self._build_plan_tree(self.state.execution_tree, indent=0)
        parts.extend(plan_lines)
        parts.append("")
        
        # 4. Recent History (可选，最近完成的节点摘要)
        # parts.append("## Recent History")
        # history_lines = self._build_recent_history()
        # parts.extend(history_lines)
        
        return "\n".join(parts)
    
    def _build_plan_tree(
        self,
        nodes: List[ExecutionNode],
        indent: int = 0,
    ) -> List[str]:
        """
        构建 TODO 树形结构
        
        格式：
        - [x] Completed Node (Summary: ...)
        - [-->] **Current Node**
        - [ ] Pending Node
        """
        lines = []
        indent_str = "  " * indent
        
        for node in nodes:
            # 跳过 skipped 节点
            if node.status == NodeStatus.SKIPPED:
                continue
            
            # 构建状态标记
            if node.status == NodeStatus.SUCCESS:
                status_mark = "[x]"
            elif node.status == NodeStatus.RUNNING:
                status_mark = "[-->]"
            elif node.status == NodeStatus.FAILED:
                status_mark = "[!]"
            else:
                status_mark = "[ ]"
            
            # 构建节点显示
            if node.type == ExecutionNodeType.LOOP_CONTAINER:
                # 循环节点特殊处理
                lines.extend(self._build_loop_lines(node, indent))
            elif node.status == NodeStatus.RUNNING:
                # 当前节点加粗高亮
                lines.append(f"{indent_str}- {status_mark} **{node.name}** (Current)")
            else:
                # 已完成或待执行节点
                summary = f" (Summary: {node.history_summary})" if node.history_summary else ""
                lines.append(f"{indent_str}- {status_mark} {node.name}{summary}")
        
        return lines
    
    def _build_loop_lines(
        self,
        loop_node: ExecutionNode,
        indent: int,
    ) -> List[str]:
        """
        构建循环节点的 Markdown
        
        折叠策略：
        - 已完成的迭代：只显示一行摘要
        - 当前迭代：完整展开内部 TODO
        """
        lines = []
        indent_str = "  " * indent
        
        # 循环头
        if loop_node.status == NodeStatus.SUCCESS:
            lines.append(f"{indent_str}- [x] Loop: {loop_node.name} - Completed")
        elif loop_node.status == NodeStatus.RUNNING:
            lines.append(f"{indent_str}- [-->] **Loop: {loop_node.name}**")
        else:
            lines.append(f"{indent_str}- [ ] Loop: {loop_node.name}")
        
        # 处理迭代子节点
        iterations = [c for c in loop_node.children 
                     if c.type == ExecutionNodeType.LOOP_ITERATION]
        other_children = [c for c in loop_node.children 
                         if c.type != ExecutionNodeType.LOOP_ITERATION]
        
        for i, iteration in enumerate(iterations):
            is_current = (iteration.status == NodeStatus.RUNNING)
            is_last = (i == len(iterations) - 1)
            
            if is_current or (is_last and loop_node.status == NodeStatus.RUNNING):
                # 当前迭代：完整展开
                lines.append(f"{indent_str}  - [-->] **Iteration {i + 1}** (Current)")
                # 展开迭代内的子节点
                for child in iteration.children:
                    child_lines = self._build_plan_tree([child], indent + 2)
                    lines.extend(child_lines)
            else:
                # 已完成迭代：只显示摘要
                summary = iteration.history_summary or "Completed"
                status = "[x]" if iteration.status == NodeStatus.SUCCESS else "[!]"
                lines.append(f"{indent_str}  - {status} Iteration {i + 1}: {summary}")
        
        # 处理非迭代子节点（如果有）
        if other_children:
            child_lines = self._build_plan_tree(other_children, indent + 1)
            lines.extend(child_lines)
        
        return lines
    
    def _build_recent_history(self) -> List[str]:
        """构建最近完成节点的历史摘要"""
        lines = []
        completed_nodes = []
        self._collect_completed_nodes(self.state.execution_tree, completed_nodes)
        
        # 只取最近 N 个
        recent = completed_nodes[-self.MAX_HISTORY_ITEMS:]
        
        for node in recent:
            summary = node.history_summary or "No summary"
            lines.append(f"- {node.name}: {summary}")
        
        return lines
    
    def _collect_completed_nodes(
        self,
        nodes: List[ExecutionNode],
        result: List[ExecutionNode],
    ):
        """递归收集已完成节点"""
        for node in nodes:
            if node.status == NodeStatus.SUCCESS:
                result.append(node)
            if node.children:
                self._collect_completed_nodes(node.children, result)
    
    def _truncate_value(self, value, max_length: int = 100) -> str:
        """截断过长的值"""
        str_value = str(value)
        if len(str_value) > max_length:
            return str_value[:max_length] + "..."
        return str_value
```

### 4.2 Frontend JSON Transformer

```python
# runtime/transformers/frontend_transformer.py

from typing import Dict, Any, List, Optional
from ..models import WorkflowRuntimeState, ExecutionNode


class FrontendTransformer:
    """
    View B: 生成前端 JSON 结构
    
    目标：全量、实时、结构化
    策略：
    1. 直接推送完整的 Runtime State JSON
    2. 或者推送 diff / 变更节点
    """
    
    def __init__(self, state: WorkflowRuntimeState):
        self.state = state
        self._last_snapshot: Optional[Dict] = None
    
    def get_full_state(self) -> Dict[str, Any]:
        """获取完整状态（首次加载或断线重连）"""
        return self.state.to_dict()
    
    def get_diff(self) -> Optional[Dict[str, Any]]:
        """
        获取状态差异（增量更新）
        
        返回变更的部分，用于 WebSocket 推送
        """
        current = self.state.to_dict()
        
        if self._last_snapshot is None:
            self._last_snapshot = current
            return None  # 首次无差异
        
        diff = self._compute_diff(self._last_snapshot, current)
        self._last_snapshot = current
        
        return diff if diff else None
    
    def get_node_update(self, node_id: str) -> Optional[Dict[str, Any]]:
        """
        获取单个节点的更新（最小推送）
        
        用于实时更新某个节点状态
        """
        node = self.state.get_node(node_id)
        if not node:
            return None
        
        return {
            "type": "node_update",
            "payload": {
                "nodeId": node_id,
                "node": node.to_dict(),
            }
        }
    
    def get_status_update(self) -> Dict[str, Any]:
        """获取状态变更事件（用于 WebSocket）"""
        return {
            "type": "status_update",
            "payload": {
                "workflowId": self.state.workflow_id,
                "runId": self.state.run_id,
                "status": self.state.status,
                "currentNodeId": self.state.current_node_id,
            }
        }
    
    def _compute_diff(
        self,
        old: Dict[str, Any],
        new: Dict[str, Any],
    ) -> Dict[str, Any]:
        """计算两个状态之间的差异"""
        diff = {}
        
        # 检查顶层字段变化
        for key in ["status", "currentNodeId"]:
            if old.get(key) != new.get(key):
                diff[key] = new.get(key)
        
        # 检查 variables 变化
        if old.get("variables") != new.get("variables"):
            diff["variables"] = new.get("variables")
        
        # 检查 executionTree 变化（简化版：检测节点数量变化）
        old_nodes = self._flatten_tree(old.get("executionTree", []))
        new_nodes = self._flatten_tree(new.get("executionTree", []))
        
        if len(old_nodes) != len(new_nodes):
            diff["executionTree"] = new.get("executionTree")
        else:
            # 检查各节点状态变化
            changed_nodes = []
            for node_id, new_node in new_nodes.items():
                old_node = old_nodes.get(node_id)
                if old_node != new_node:
                    changed_nodes.append(new_node)
            
            if changed_nodes:
                diff["changedNodes"] = changed_nodes
        
        return diff
    
    def _flatten_tree(self, tree: List[Dict]) -> Dict[str, Dict]:
        """将树形结构扁平化为 {id: node} 映射"""
        result = {}
        
        def _traverse(nodes):
            for node in nodes:
                result[node["id"]] = node
                if "children" in node:
                    _traverse(node["children"])
        
        _traverse(tree)
        return result
```

---

## 5. 整合方案

### 5.1 与现有 FlowProcessor 的整合

```python
# 方案：在 FlowProcessor 中集成 RuntimeStateManager

class FlowProcessor:
    def __init__(self, graph_manager, workflow_id, task_id=None):
        # ... 现有初始化 ...
        
        # 🆕 集成 RuntimeStateManager
        from useit_ai_run.runtime.state_manager import RuntimeStateManager
        self.runtime_state = RuntimeStateManager(
            workflow_id=workflow_id,
            run_id=task_id or str(uuid.uuid4()),
        )
    
    def process_node_result_and_advance(self, handler_result: dict, ...):
        # ... 现有逻辑 ...
        
        # 🆕 更新运行时状态
        from useit_ai_run.runtime.protocols import NodeOutputProtocol
        output = NodeOutputProtocol.from_handler_result(handler_result)
        
        current_node_id = self.active_node_id
        if output.status == "success":
            self.runtime_state.complete_node(current_node_id, output)
        
        # ... 继续现有逻辑 ...
```

### 5.2 与现有 HistoryMdManager 的整合

```python
# 方案：HistoryMdManager 改为调用 AIMarkdownTransformer

class HistoryMdManager:
    def _generate_markdown_content(self, task_id, flow_processor, ...):
        # 🆕 优先使用新的 Transformer
        if hasattr(flow_processor, 'runtime_state'):
            from useit_ai_run.runtime.transformers import AIMarkdownTransformer
            transformer = AIMarkdownTransformer(flow_processor.runtime_state.state)
            return transformer.transform()
        
        # 回退到现有逻辑（向后兼容）
        # ... 现有代码 ...
```

### 5.3 渐进式迁移策略

```
阶段 1（立即可做）：
├── 创建 runtime/ 模块框架
├── 实现 models.py 数据模型
├── 实现 protocols.py 节点输出协议
└── 添加 from_handler_result() 兼容转换

阶段 2（下一步）：
├── 实现 RuntimeStateManager
├── 在 FlowProcessor 中可选启用
├── 双写模式：同时维护新旧两套状态
└── 添加日志对比验证

阶段 3（验证后）：
├── 实现 AIMarkdownTransformer
├── 实现 FrontendTransformer  
├── 替换 HistoryMdManager 的生成逻辑
└── 添加 WebSocket 推送接口

阶段 4（完全迁移）：
├── 移除旧的 session_progress 相关代码
├── 统一使用 RuntimeStateManager
└── 更新所有节点处理器返回 NodeOutputProtocol
```

---

## 6. 文件变更清单

### 6.1 新增文件

| 文件路径 | 描述 |
|---------|------|
| `useit_ai_run/runtime/__init__.py` | 模块入口 |
| `useit_ai_run/runtime/models.py` | 数据模型 (WorkflowRuntimeState, ExecutionNode) |
| `useit_ai_run/runtime/protocols.py` | 节点输出协议 (NodeOutputProtocol) |
| `useit_ai_run/runtime/state_manager.py` | 运行时状态管理器 |
| `useit_ai_run/runtime/transformers/__init__.py` | 转换器模块入口 |
| `useit_ai_run/runtime/transformers/ai_markdown_transformer.py` | AI Markdown 生成 |
| `useit_ai_run/runtime/transformers/frontend_transformer.py` | 前端 JSON 生成 |

### 6.2 需要修改的文件

| 文件路径 | 修改内容 |
|---------|---------|
| `useit_ai_run/workflow_management/flow_processor.py` | 集成 RuntimeStateManager |
| `useit_ai_run/progress/progress_update.py` | 调用 RuntimeStateManager 更新状态 |
| `useit_ai_run/node_handler/.../history/history_md_manager.py` | 使用新的 Transformer |
| `useit_ai_run/node_handler/logic_nodes/if_else.py` | 添加 skipped 节点记录 |
| `useit_ai_run/node_handler/logic_nodes/loop.py` | 优化迭代树结构 |

---

## 7. 测试计划

### 7.1 单元测试

```python
# tests/test_runtime_state.py

def test_execution_node_creation():
    """测试 ExecutionNode 创建和序列化"""
    pass

def test_state_manager_start_node():
    """测试节点开始"""
    pass

def test_state_manager_complete_node():
    """测试节点完成"""
    pass

def test_state_manager_loop_iteration():
    """测试循环迭代处理"""
    pass

def test_ai_markdown_transformer():
    """测试 Markdown 生成"""
    pass

def test_skip_skipped_nodes():
    """测试跳过 skipped 节点"""
    pass
```

### 7.2 集成测试

```python
# tests/test_runtime_integration.py

def test_full_workflow_with_loop():
    """测试包含循环的完整工作流"""
    pass

def test_full_workflow_with_if_else():
    """测试包含条件分支的工作流"""
    pass

def test_markdown_vs_old_implementation():
    """对比新旧 Markdown 生成结果"""
    pass
```

---

## 8. 输出示例

### 8.1 AI Markdown 输出示例

```markdown
# Context

## Variables
- user_level: VIP
- order_count: 5

## Current Plan
- [x] Start - Completed
- [x] Check User Level (Summary: User is VIP, proceeding to VIP path)
- [-->] **Loop: Process Orders**
  - [x] Iteration 1: Processed Order #A001 successfully
  - [x] Iteration 2: Processed Order #A002 successfully  
  - [-->] **Iteration 3** (Current)
    - [x] Fetch Order Details (Summary: Retrieved order #A003)
    - [-->] **Send Email Notification**
    - [ ] Update Database
- [ ] Generate Report
- [ ] End
```

### 8.2 Frontend JSON 输出示例

```json
{
  "workflowId": "wf_001",
  "runId": "run_abc123",
  "status": "running",
  "variables": {
    "user_level": "VIP",
    "order_count": 5
  },
  "executionTree": [
    {
      "id": "start_1",
      "nodeDefId": "start_1",
      "name": "Start",
      "type": "logic",
      "status": "success",
      "children": []
    },
    {
      "id": "loop_orders",
      "nodeDefId": "loop_orders", 
      "name": "Process Orders",
      "type": "loop_container",
      "status": "running",
      "children": [
        {
          "id": "loop_orders_iteration_0",
          "name": "Iteration 1",
          "type": "loop_iteration",
          "status": "success",
          "historySummary": "Processed Order #A001 successfully"
        },
        {
          "id": "loop_orders_iteration_1", 
          "name": "Iteration 2",
          "type": "loop_iteration",
          "status": "success",
          "historySummary": "Processed Order #A002 successfully"
        },
        {
          "id": "loop_orders_iteration_2",
          "name": "Iteration 3",
          "type": "loop_iteration", 
          "status": "running",
          "children": [
            {
              "id": "fetch_order",
              "name": "Fetch Order Details",
              "status": "success"
            },
            {
              "id": "send_email",
              "name": "Send Email Notification",
              "status": "running"
            }
          ]
        }
      ]
    }
  ],
  "currentNodeId": "send_email"
}
```

---

## 9. 总结

### 核心改进点

1. **单一事实来源**：`WorkflowRuntimeState` 统一管理所有运行时状态
2. **树形执行轨迹**：`ExecutionNode` 支持嵌套 children，完整记录 Loop 迭代
3. **全局变量黑板**：`variables` 字典支持跨节点数据传递
4. **skipped 节点标记**：If-Else 未选中分支明确标记为 SKIPPED
5. **标准化节点协议**：`NodeOutputProtocol` 规范化所有节点返回
6. **双视图转换器**：分别为 AI 和前端生成优化的数据格式
7. **渐进式迁移**：兼容现有 `handler_result` 格式，逐步过渡

### 预期收益

- AI Context 更加精简聚焦
- 前端可展示完整执行轨迹（包括 skipped 分支）
- Loop 迭代历史完整保留
- 状态持久化和恢复更可靠
- 代码结构更清晰，职责分离
