# Node Handler V2 架构

本文档描述了 `node_handler` 模块的 V2 架构重构。

## 目录

1. [架构概述](#架构概述)
2. [核心组件](#核心组件)
3. [使用方式](#使用方式)
4. [迁移指南](#迁移指南)
5. [文件结构](#文件结构)

---

## 架构概述

### 问题

旧架构存在以下问题：

1. **两套接口并存** - Logic 节点用同步 `handle()`，Computer Use 用异步 `handle_node_streaming()`
2. **分发逻辑分散** - `useit_loop` 里有大量 if-elif 分发代码
3. **参数传递繁重** - 函数签名有 17+ 个参数
4. **扩展困难** - 新增节点类型需要修改多处代码

### 解决方案

V2 架构引入：

1. **统一接口** - 所有节点使用 `BaseNodeHandlerV2.execute()` 异步生成器接口
2. **统一注册** - `NodeHandlerRegistry` 管理所有 handler
3. **上下文对象** - `NodeContext` 封装所有参数
4. **适配器模式** - 旧 handler 通过适配器接入新架构

```
┌─────────────────────────────────────────────────────────────┐
│                    useit_step()                              │
│  职责：分发 + 流程推进                                        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                  NodeHandlerRegistry                         │
│  职责：根据 node_type 返回 handler                           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│              BaseNodeHandlerV2 (统一接口)                    │
│  async def execute(ctx: NodeContext) -> AsyncGenerator       │
│                                                              │
│  实现类：                                                     │
│  - StartNodeAdapter, EndNodeAdapter, ...  (Logic 节点)       │
│  - GUINodeHandlerV2                       (GUI V2)           │
│  - MCPNodeAdapter                         (MCP)              │
└─────────────────────────────────────────────────────────────┘
```

---

## 核心组件

### 1. NodeContext

统一的节点执行上下文，封装所有参数：

```python
from useit_ai_run.node_handler.base_v2 import NodeContext

ctx = NodeContext(
    flow_processor=fp,
    node_id="node_1",
    node_dict={...},
    node_state={...},
    node_type="computer-use-gui",
    screenshot_path="/path/to/screenshot.png",
    query="用户任务描述",
    # ... 其他参数
)
```

### 2. BaseNodeHandlerV2

统一的 handler 基类：

```python
from useit_ai_run.node_handler.base_v2 import BaseNodeHandlerV2

class MyHandler(BaseNodeHandlerV2):
    @classmethod
    def supported_types(cls) -> List[str]:
        return ["my-node-type"]
    
    async def execute(self, ctx: NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
        # 执行逻辑
        yield {"type": "node_complete", "content": {...}}
```

### 3. NodeHandlerRegistry

handler 注册表（单例）：

```python
from useit_ai_run.node_handler.registry import NodeHandlerRegistry

# 获取 handler
registry = NodeHandlerRegistry.get_instance()
handler = registry.get_handler("computer-use-gui")

# 注册自定义 handler
registry.register(MyCustomHandler())
```

### 4. useit_step

新的单步执行入口：

```python
from useit_ai_run.loop.useit_step import useit_step, build_node_context

# 构建上下文
ctx = build_node_context(
    flow_processor=fp,
    screenshot_path="/path/to/screenshot.png",
    query="任务描述",
)

# 执行单步
async for event in useit_step(ctx):
    print(event)
```

---

## 使用方式

### 方式 1：使用新接口（推荐）

```python
from useit_ai_run.loop.useit_step import useit_step_from_params

async for event in useit_step_from_params(
    flow_processor=fp,
    screenshot_path=screenshot_path,
    query=query,
    task_id=task_id,
    planner_model="gpt-4o-mini",
):
    # 处理事件
    if event["type"] == "node_complete":
        print("节点完成")
    elif event["type"] == "workflow_completed":
        print("工作流完成")
```

### 方式 2：使用旧接口（兼容）

旧的 `useit_loop_async_langchain` 仍然可用：

```python
from useit_ai_run.loop import useit_loop_async_langchain

async for event in useit_loop_async_langchain(...):
    # 处理事件
    pass
```

---

## 迁移指南

### 添加新节点类型

1. **创建 Handler**

```python
# useit_ai_run/node_handler/functional_nodes/my_node/handler_v2.py

from useit_ai_run.node_handler.base_v2 import BaseNodeHandlerV2, NodeContext

class MyNodeHandler(BaseNodeHandlerV2):
    @classmethod
    def supported_types(cls) -> List[str]:
        return ["my-node-type"]
    
    async def execute(self, ctx: NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
        # 实现逻辑
        yield NodeCompleteEvent(...).to_dict()
```

2. **注册 Handler**

在 `registry.py` 的 `_register_defaults()` 中添加：

```python
try:
    from .functional_nodes.my_node.handler_v2 import MyNodeHandler
    self.register(MyNodeHandler())
except ImportError as e:
    logger.warning(f"Failed to register MyNodeHandler: {e}")
```

3. **完成** - 不需要修改 `useit_step` 或其他地方

### 适配旧 Handler

如果有旧的同步/异步 handler，创建适配器：

```python
class MyLegacyAdapter(BaseNodeHandlerV2):
    @classmethod
    def supported_types(cls) -> List[str]:
        return ["my-legacy-type"]
    
    async def execute(self, ctx: NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
        # 创建旧 handler
        legacy_handler = LegacyHandler(...)
        
        # 调用旧方法
        result = legacy_handler.handle(...)  # 或 await handler.handle(...)
        
        # 转换结果
        yield NodeCompleteEvent(
            node_id=ctx.node_id,
            handler_result=result,
            ...
        ).to_dict()
```

---

## 文件结构

```
useit_ai_run/
├── node_handler/
│   ├── __init__.py              # 导出 V1 + V2 接口
│   ├── base_v2.py               # 新增：V2 基类 + NodeContext + 事件类型
│   ├── registry.py              # 新增：Handler 注册表
│   │
│   ├── logic_nodes/
│   │   ├── base.py              # V1 基类（保留）
│   │   ├── adapters.py          # 新增：Logic 节点适配器
│   │   ├── start.py             # V1 实现（保留）
│   │   ├── end.py
│   │   ├── if_else.py
│   │   ├── loop.py
│   │   ├── loop_start.py
│   │   └── loop_end.py
│   │
│   └── functional_nodes/
│       ├── computer_use/
│       │   └── gui_v2/
│       │       ├── handler.py   # V1 实现（保留）
│       │       └── handler_v2.py # 新增：V2 实现
│       ├── mcp_node/
│       │   ├── mcp.py           # V1 实现（保留）
│       │   └── adapter.py       # 新增：适配器
│       └── human_in_the_loop/
│           ├── human_in_the_loop.py  # V1 实现（保留）
│           └── adapter.py       # 新增：适配器
│
├── loop/
│   ├── __init__.py              # 更新：导出新接口
│   ├── useit_loop_async_langchain.py  # V1 入口（保留）
│   └── useit_step.py            # 新增：V2 入口
```

---

## 事件类型

V2 架构定义了统一的事件类型：

| 事件类型 | 说明 | 来源 |
|---------|------|------|
| `node_start` | 节点开始执行 | Handler |
| `cua_start` | CUA 步骤开始 | GUI Handler |
| `cua_delta` | 推理过程增量 | GUI Handler |
| `cua_update` | 动作更新 | GUI Handler |
| `cua_end` | CUA 步骤结束 | GUI Handler |
| `node_complete` | 节点执行完成 | Handler |
| `workflow_progress` | 流程推进 | useit_step |
| `workflow_completed` | 工作流完成 | useit_step |
| `error` | 错误 | 任意 |

---

## 注意事项

1. **V1 和 V2 并存** - 旧代码继续使用 V1 接口，新代码使用 V2 接口
2. **渐进式迁移** - 可以逐步将节点迁移到 V2 架构
3. **向后兼容** - 旧的 `useit_loop_async_langchain` 仍然可用
4. **Registry 延迟初始化** - 避免循环导入问题
