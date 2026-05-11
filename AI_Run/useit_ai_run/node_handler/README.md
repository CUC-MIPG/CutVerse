# Node Handler 说明

本目录包含 AI_Run 系统中所有节点类型的 handler 实现。

## 快速开始

### 📖 完整文档

详细的节点添加指南，请查看：**[HOW_TO_ADD_NEW_NODE.md](./HOW_TO_ADD_NEW_NODE.md)**

### ⚡ 快速添加节点（5 步）

1. **定义常量** → `workflow_management/node_types.py`
2. **导出常量** → `workflow_management/__init__.py`
3. **创建 Handler** → `node_handler/functional_nodes/{category}/{subcategory}/handler.py`
4. **配置路由** → `loop/useit_loop_async_langchain.py`
5. **编写测试** → `tests/test_{node_name}_handler.py`

## 目录结构

```
node_handler/
├── README.md                          # 本文件
├── HOW_TO_ADD_NEW_NODE.md            # 完整的添加节点指南
│
├── functional_nodes/                  # 功能节点
│   ├── computer_use/                 # Computer Use 类节点
│   │   ├── base_handler.py          # 基类
│   │   ├── gui/                     # GUI 操作
│   │   │   ├── handler.py           # GUI handler 主入口
│   │   │   ├── planner/             # Planner 组件
│   │   │   └── actor/               # Actor 组件
│   │   ├── excel/                   # Excel 操作
│   │   │   └── handler.py
│   │   ├── word/                    # Word 操作
│   │   │   └── handler.py
│   │   ├── autocad/                 # AutoCAD 操作
│   │   │   └── handler.py
│   │   └── ppt/                     # PowerPoint 操作 (示例)
│   │       └── handler.py
│   │
│   └── ...                          # 其他功能节点
│
└── flow_control_nodes/               # 流控制节点
    └── ...
```

## Node Handler 接口规范

所有 handler 必须实现统一的接口：

```python
async def handle_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """
    节点处理主函数

    Args:
        **kwargs: 所有参数，包括：
            - flow_processor: FlowProcessor 实例
            - active_node_id: 当前节点 ID
            - current_node_dict: 节点字典
            - query: 用户查询
            - task_id: 任务 ID
            - ... 其他参数

    Yields:
        事件字典，类型包括：
        - cua_start: 开始
        - cua_delta: 流式输出
        - cua_update: 操作更新
        - cua_end: 结束
        - node_complete: 节点完成
        - error: 错误
    """
    # 实现逻辑
    pass
```

## 事件类型说明

| 事件类型 | 说明 | 必需 |
|---------|------|-----|
| `cua_start` | 节点开始执行 | ✅ |
| `cua_delta` | 流式输出（思考过程、操作描述） | ✅ |
| `cua_update` | 操作更新（工具调用、状态变化） | ✅ |
| `cua_end` | 节点执行结束 | ✅ |
| `node_complete` | 节点完成（包含结果） | ✅ |
| `error` | 错误事件 | 可选 |

## 节点类型命名规范

遵循 `{category}-{subcategory}` 格式：

| 类别 | 示例 |
|------|------|
| Computer Use | `computer-use-gui`, `computer-use-excel` |
| Flow Control | `flow-control-loop`, `flow-control-condition` |
| Tool | `tool-http-request`, `tool-data-process` |

## 示例：最简 Handler

```python
"""
示例 Handler
"""

from typing import Dict, Any, AsyncGenerator
from useit_ai_run.utils.logger_utils import LoggerUtils

logger = LoggerUtils(component_name="ExampleHandler")


async def handle_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """示例节点 Handler"""

    # 1. 提取参数
    active_node_id = kwargs.get("active_node_id")
    query = kwargs.get("query", "")

    try:
        # 2. 开始
        yield {"type": "cua_start", "content": {"node_id": active_node_id}}

        # 3. 执行逻辑
        yield {"type": "cua_delta", "content": {"role": "actor", "text": "正在执行..."}}

        # 4. 结束
        yield {"type": "cua_end", "content": {"node_id": active_node_id}}

        # 5. 完成
        yield {
            "type": "node_complete",
            "content": {
                "vlm_plan": {
                    "is_node_completed": True,
                    "node_id": active_node_id
                }
            }
        }

    except Exception as e:
        logger.logger.error(f"Error: {str(e)}")
        yield {"type": "error", "content": {"error": str(e)}}
```

## 系统调用流程

```
客户端请求
    ↓
app_async_langchain.py (FastAPI 端点)
    ↓
useit_loop_async_langchain.py (主循环)
    ├─ 获取当前节点
    ├─ 判断节点类型
    └─ 路由到对应 handler
        ↓
node_handler/functional_nodes/{category}/{subcategory}/handler.py
    ├─ 执行节点逻辑
    └─ 发送事件流
        ↓
返回客户端 (SSE)
```

完整的流程图请查看：**[HOW_TO_ADD_NEW_NODE.md](./HOW_TO_ADD_NEW_NODE.md#系统调用流程图)**

## 相关文档

- [完整节点添加指南](./HOW_TO_ADD_NEW_NODE.md) - 详细步骤和示例
- [架构重构文档](../../doc/framework/node_architecture_refactoring.md) - 架构设计说明
- [测试说明](../../tests/test_new_handler_architecture.py) - 测试示例

## 常见问题

### Q: 如何添加一个新的 Computer Use 节点？

A: 参考 [HOW_TO_ADD_NEW_NODE.md](./HOW_TO_ADD_NEW_NODE.md) 中的 "添加 PPT 节点" 示例。

### Q: Handler 必须继承基类吗？

A: 不是必须的。只需要实现 `handle_node_streaming(**kwargs)` 函数即可。但继承基类可以复用公共逻辑。

### Q: 如何支持旧格式的节点？

A: 在 `normalize_computer_use_node_type()` 函数中添加 action_type 映射，并在 loop 中处理旧格式节点。详见完整文档。

### Q: 事件流的顺序重要吗？

A: 是的。建议顺序：`cua_start` → `cua_delta`/`cua_update` → `cua_end` → `node_complete`

---

**需要帮助？** 请查看 [HOW_TO_ADD_NEW_NODE.md](./HOW_TO_ADD_NEW_NODE.md) 或联系团队成员。
