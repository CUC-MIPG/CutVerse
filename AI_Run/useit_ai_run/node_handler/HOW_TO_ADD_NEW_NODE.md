# 如何添加新节点 (How to Add a New Node)

本文档说明如何在 AI_Run 系统中添加新的节点类型。

## 目录

1. [添加新节点的步骤](#添加新节点的步骤)
2. [具体示例：添加 PPT 节点](#具体示例添加-ppt-节点)
3. [系统调用流程图](#系统调用流程图)
4. [注意事项](#注意事项)

---

## 添加新节点的步骤

### 步骤 1: 定义节点类型常量

**文件**: `useit_ai_run/workflow_management/node_types.py`

在此文件中定义新的节点类型常量。根据节点类别，选择合适的位置：

#### 1.1 如果是 Computer Use 类节点

在 `Computer Use 相关节点类型` 部分添加：

```python
# Computer Use 相关节点类型
COMPUTER_USE_GUI_NODE_TYPE = "computer-use-gui"
COMPUTER_USE_EXCEL_NODE_TYPE = "computer-use-excel"
COMPUTER_USE_AUTOCAD_NODE_TYPE = "computer-use-autocad"
COMPUTER_USE_WORD_NODE_TYPE = "computer-use-word"
COMPUTER_USE_PPT_NODE_TYPE = "computer-use-ppt"  # 新增

# Computer Use 节点类型集合
COMPUTER_USE_NODE_TYPES = {
    COMPUTER_USE_GUI_NODE_TYPE,
    COMPUTER_USE_EXCEL_NODE_TYPE,
    COMPUTER_USE_AUTOCAD_NODE_TYPE,
    COMPUTER_USE_WORD_NODE_TYPE,
    COMPUTER_USE_PPT_NODE_TYPE,  # 新增
}
```

#### 1.2 如果是其他类别的节点

在对应的节点类型部分添加（如 Flow Control、Tool 等）：

```python
# 示例：Flow Control 节点
FLOW_CONTROL_NODE_TYPES = {
    "flow-control-loop",
    "flow-control-condition",
    "flow-control-switch",
    "flow-control-parallel",  # 新增
}
```

#### 1.3 更新 `__all__` 导出列表

在文件末尾的 `__all__` 列表中添加新常量：

```python
__all__ = [
    # 新的节点类型常量
    "COMPUTER_USE_GUI_NODE_TYPE",
    "COMPUTER_USE_EXCEL_NODE_TYPE",
    "COMPUTER_USE_AUTOCAD_NODE_TYPE",
    "COMPUTER_USE_WORD_NODE_TYPE",
    "COMPUTER_USE_PPT_NODE_TYPE",  # 新增
    "COMPUTER_USE_NODE_TYPES",

    # ... 其他导出
]
```

#### 1.4 如果需要支持旧格式

如果你的新节点需要支持旧格式（`type: "computer-use"` + `action_type`），在 `normalize_computer_use_node_type()` 函数中添加映射：

```python
def normalize_computer_use_node_type(node_dict: dict) -> str:
    # ... 现有代码

    if node_type in COMPUTER_USE_NODE_TYPE_LEGACY:
        action_type = node_data.get("action_type", "gui")

        action_type_mapping = {
            "gui": COMPUTER_USE_GUI_NODE_TYPE,
            "excel": COMPUTER_USE_EXCEL_NODE_TYPE,
            "autocad": COMPUTER_USE_AUTOCAD_NODE_TYPE,
            "word": COMPUTER_USE_WORD_NODE_TYPE,
            "ppt": COMPUTER_USE_PPT_NODE_TYPE,  # 新增
        }

        return action_type_mapping.get(action_type, COMPUTER_USE_GUI_NODE_TYPE)
```

---

### 步骤 2: 导出节点类型常量

**文件**: `useit_ai_run/workflow_management/__init__.py`

将新定义的常量导出，以便其他模块可以导入：

```python
from .node_types import (
    # 新的 Computer Use 节点类型常量
    COMPUTER_USE_GUI_NODE_TYPE,
    COMPUTER_USE_EXCEL_NODE_TYPE,
    COMPUTER_USE_AUTOCAD_NODE_TYPE,
    COMPUTER_USE_WORD_NODE_TYPE,
    COMPUTER_USE_PPT_NODE_TYPE,  # 新增
    COMPUTER_USE_NODE_TYPES,

    # ... 其他导入
)

__all__ = [
    # ... 其他导出
    "COMPUTER_USE_GUI_NODE_TYPE",
    "COMPUTER_USE_EXCEL_NODE_TYPE",
    "COMPUTER_USE_AUTOCAD_NODE_TYPE",
    "COMPUTER_USE_WORD_NODE_TYPE",
    "COMPUTER_USE_PPT_NODE_TYPE",  # 新增
    "COMPUTER_USE_NODE_TYPES",
]
```

---

### 步骤 3: 创建节点 Handler

**目录结构**: `useit_ai_run/node_handler/functional_nodes/{category}/{subcategory}/`

根据节点类别创建对应的目录和 handler 文件：

#### 3.1 目录结构示例

对于 Computer Use 类节点：

```
useit_ai_run/node_handler/functional_nodes/computer_use/
├── base_handler.py          # 基类（如果已存在则不需要创建）
├── gui/
│   ├── __init__.py
│   └── handler.py
├── excel/
│   ├── __init__.py
│   └── handler.py
├── ppt/                     # 新增
│   ├── __init__.py
│   └── handler.py
```

#### 3.2 创建 Handler 文件

**文件**: `useit_ai_run/node_handler/functional_nodes/computer_use/ppt/handler.py`

```python
"""
PPT Handler - PowerPoint 专用操作节点处理器

处理 PowerPoint 专用操作，包括：
- 创建演示文稿
- 添加幻灯片
- 插入内容
- 格式化等

节点类型：computer-use-ppt
"""

from typing import Dict, Any, AsyncGenerator, Optional
from useit_ai_run.utils.logger_utils import LoggerUtils

logger = LoggerUtils(component_name="PPTHandler")


async def handle_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """
    PPT 节点处理主函数（新架构统一接口）

    Args:
        **kwargs: 传递给 handler 的所有参数，包括：
            - flow_processor: FlowProcessor 实例
            - active_node_id: 当前节点 ID
            - current_node_dict: 当前节点字典
            - current_node_state: 当前节点状态
            - query: 用户查询
            - task_id: 任务 ID
            - screenshot_path: 截图路径
            - action_history: 操作历史
            - log_folder: 日志文件夹
            - history_md: 历史 Markdown（可选）
            - planner_model: Planner 模型名称
            - planner_api_keys: API 密钥
            - uia_data: UIA 数据

    Yields:
        事件流，包括：
        - {"type": "cua_start", "content": {...}}
        - {"type": "cua_delta", "content": {...}}
        - {"type": "cua_update", "content": {...}}
        - {"type": "cua_end", "content": {...}}
        - {"type": "node_complete", "content": {...}}
    """
    logger.logger.info("[PPTHandler] Starting PPT node processing")

    # 提取参数
    flow_processor = kwargs.get("flow_processor")
    active_node_id = kwargs.get("active_node_id")
    current_node_dict = kwargs.get("current_node_dict", {})
    query = kwargs.get("query", "")

    # 获取节点指令
    instruction = current_node_dict.get("data", {}).get("instruction", "")

    try:
        # 发送开始事件
        yield {
            "type": "cua_start",
            "content": {
                "node_id": active_node_id,
                "node_type": "computer-use-ppt",
                "instruction": instruction
            }
        }

        # TODO: 实现 PPT 操作逻辑
        # 1. 解析指令
        # 2. 调用 PPT 操作库
        # 3. 执行操作
        # 4. 返回结果

        # 示例：发送进度更新
        yield {
            "type": "cua_delta",
            "content": {
                "role": "actor",
                "text": "正在打开 PowerPoint..."
            }
        }

        # 示例：发送操作更新
        yield {
            "type": "cua_update",
            "content": {
                "action": {
                    "type": "ppt_operation",
                    "operation": "create_presentation",
                    "status": "success"
                }
            }
        }

        # 发送结束事件
        yield {
            "type": "cua_end",
            "content": {
                "node_id": active_node_id,
                "status": "success"
            }
        }

        # 发送节点完成事件
        yield {
            "type": "node_complete",
            "content": {
                "vlm_plan": {
                    "is_node_completed": True,
                    "node_id": active_node_id,
                    "result": "PPT operation completed successfully"
                }
            }
        }

    except Exception as e:
        logger.logger.error(f"[PPTHandler] Error: {str(e)}")
        yield {
            "type": "error",
            "content": {
                "error": str(e),
                "node_id": active_node_id
            }
        }
```

**说明**：
- 函数签名必须是 `async def handle_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]`
- 使用 `**kwargs` 接收所有参数，提供最大的灵活性
- 必须使用 `yield` 返回事件流
- 事件类型包括：`cua_start`, `cua_delta`, `cua_update`, `cua_end`, `node_complete`, `error`

#### 3.3 创建 `__init__.py`

**文件**: `useit_ai_run/node_handler/functional_nodes/computer_use/ppt/__init__.py`

```python
"""
PPT Handler 模块
"""

from .handler import handle_node_streaming

__all__ = ["handle_node_streaming"]
```

---

### 步骤 4: 在 Loop 中配置路由

**文件**: `useit_ai_run/loop/useit_loop_async_langchain.py`

#### 4.1 导入新的 Handler

在文件顶部添加导入：

```python
# 新架构的 Handlers（统一的入口函数）
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.handler import (
    handle_node_streaming as handle_gui_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.computer_use.excel.handler import (
    handle_node_streaming as handle_excel_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.computer_use.ppt.handler import (
    handle_node_streaming as handle_ppt_node_streaming  # 新增
)
# ... 其他 handler
```

#### 4.2 导入节点类型常量

```python
from useit_ai_run.workflow_management import (
    FlowProcessor,
    FUNCTIONAL_NODE_TYPES,
    FLOW_CONTROL_NODE_TYPES,
    TOOL_NODE_TYPES,
    COMPUTER_USE_NODE_TYPE,
    MCP_NODE_TYPES,
    # 新的节点类型常量
    COMPUTER_USE_GUI_NODE_TYPE,
    COMPUTER_USE_EXCEL_NODE_TYPE,
    COMPUTER_USE_AUTOCAD_NODE_TYPE,
    COMPUTER_USE_WORD_NODE_TYPE,
    COMPUTER_USE_PPT_NODE_TYPE,  # 新增
    COMPUTER_USE_NODE_TYPES,
    # 工具函数
    is_computer_use_node,
)
```

#### 4.3 添加路由分发逻辑

在 `useit_loop_async_langchain()` 函数中，找到节点类型分发部分，添加新节点的处理逻辑：

```python
async def useit_loop_async_langchain(...):
    # ... 现有代码

    # Step 2: Process node based on its type
    # Step 2.1: Computer Use 节点
    if is_computer_use_node(current_node_type):
        app_logger.logger.info(f"[useit_loop] Processing Computer Use node: {active_node_id}, type: {current_node_type}")

        # 构建公共参数
        common_params = {
            "flow_processor": flow_processor,
            "active_node_id": active_node_id,
            "current_node_dict": current_node_dict,
            "current_node_state": current_node_state,
            "query": query,
            "task_id": task_id,
            "screenshot_path": screenshot_path,
            "action_history": action_history,
            "log_folder": log_folder,
            "history_md": history_md,
        }

        # 根据节点类型分发到对应的 handler
        handler_func = None

        if current_node_type == COMPUTER_USE_GUI_NODE_TYPE:
            # ... GUI handler 逻辑

        elif current_node_type == COMPUTER_USE_EXCEL_NODE_TYPE:
            # ... Excel handler 逻辑

        elif current_node_type == COMPUTER_USE_PPT_NODE_TYPE:  # 新增
            app_logger.logger.info(f"[useit_loop] Dispatching to PPT handler")
            handler_func = handle_ppt_node_streaming
            handler_params = {
                **common_params,
                "planner_model": planner_model,
                "planner_api_keys": planner_api_keys or {},
                "uia_data": uia_data,
            }

        # ... 其他节点类型

        else:
            # 旧的 computer-use 节点（向后兼容），根据 action_type 选择 handler
            action_type = current_node_dict.get("data", {}).get("action_type", "gui")
            app_logger.logger.warning(f"[useit_loop] Legacy computer-use node type '{current_node_type}' with action_type '{action_type}'")

            if action_type == "ppt":  # 新增
                app_logger.logger.info(f"[useit_loop] Dispatching to PPT handler (legacy node)")
                handler_func = handle_ppt_node_streaming
                handler_params = {
                    **common_params,
                    "planner_model": planner_model,
                    "planner_api_keys": planner_api_keys or {},
                    "uia_data": uia_data,
                }
            # ... 其他 action_type

        # 调用 handler 并处理事件
        async for event in handler_func(**handler_params):
            # 处理节点完成事件，更新流程状态
            if event.get("type") == "node_complete":
                content = event.get("content", {})
                handler_result = content.get("vlm_plan", {})

                is_node_completed = handler_result.get("is_node_completed", False)

                if is_node_completed:
                    next_node_id, _, _ = flow_processor.process_node_result_and_advance(
                        handler_result=handler_result,
                        ordered_nodes_list=flow_processor.graph_manager.get_ordered_nodes()
                    )
                    is_workflow_completed = next_node_id is None
                else:
                    next_node_id = active_node_id
                    is_workflow_completed = False

                event["content"]["next_node_id"] = next_node_id
                event["content"]["is_workflow_completed"] = is_workflow_completed

                if is_workflow_completed:
                    yield {
                        "type": "workflow_completed",
                        "content": "The workflow finished."
                    }

            yield event
```

---

### 步骤 5: 测试新节点

#### 5.1 创建测试文件

**文件**: `tests/test_ppt_handler.py`

```python
"""
测试 PPT Handler
"""

import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def test_import_ppt_handler():
    """测试 PPT handler 导入"""
    from useit_ai_run.node_handler.functional_nodes.computer_use.ppt.handler import handle_node_streaming

    assert handle_node_streaming is not None

    import inspect
    assert inspect.isasyncgenfunction(handle_node_streaming)

    print("[OK] PPT handler import test passed")


def test_ppt_node_type_constant():
    """测试 PPT 节点类型常量"""
    from useit_ai_run.workflow_management import (
        COMPUTER_USE_PPT_NODE_TYPE,
        COMPUTER_USE_NODE_TYPES,
        is_computer_use_node
    )

    assert COMPUTER_USE_PPT_NODE_TYPE == "computer-use-ppt"
    assert COMPUTER_USE_PPT_NODE_TYPE in COMPUTER_USE_NODE_TYPES
    assert is_computer_use_node("computer-use-ppt") == True

    print("[OK] PPT node type constant test passed")


def test_normalize_ppt_node():
    """测试 PPT 节点标准化"""
    from useit_ai_run.workflow_management import normalize_computer_use_node_type, COMPUTER_USE_PPT_NODE_TYPE

    # 测试旧格式
    node_dict = {
        "data": {
            "type": "computer-use",
            "action_type": "ppt"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == COMPUTER_USE_PPT_NODE_TYPE

    # 测试新格式
    node_dict = {
        "data": {
            "type": "computer-use-ppt"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == COMPUTER_USE_PPT_NODE_TYPE

    print("[OK] PPT node normalization test passed")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("Testing PPT Handler")
    print("="*60 + "\n")

    try:
        test_import_ppt_handler()
        test_ppt_node_type_constant()
        test_normalize_ppt_node()

        print("\n" + "="*60)
        print("[SUCCESS] All PPT handler tests passed!")
        print("="*60 + "\n")

    except Exception as e:
        print(f"\n[FAILED] Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        exit(1)
```

#### 5.2 运行测试

```bash
cd D:\develop\Useit-New\AI_Run
python tests/test_ppt_handler.py
```

---

## 具体示例：添加 PPT 节点

上述步骤中已经包含了完整的 PPT 节点添加示例。

### 快速检查清单

- [ ] 在 `node_types.py` 中定义 `COMPUTER_USE_PPT_NODE_TYPE`
- [ ] 将常量添加到 `COMPUTER_USE_NODE_TYPES` 集合
- [ ] 在 `node_types.py` 的 `__all__` 中导出常量
- [ ] 在 `workflow_management/__init__.py` 中导入并导出常量
- [ ] 在 `normalize_computer_use_node_type()` 中添加映射（如果支持旧格式）
- [ ] 创建 `node_handler/functional_nodes/computer_use/ppt/handler.py`
- [ ] 创建 `node_handler/functional_nodes/computer_use/ppt/__init__.py`
- [ ] 在 `useit_loop_async_langchain.py` 中导入 handler
- [ ] 在 `useit_loop_async_langchain.py` 中导入节点类型常量
- [ ] 在 `useit_loop_async_langchain.py` 中添加路由逻辑（新格式）
- [ ] 在 `useit_loop_async_langchain.py` 中添加路由逻辑（旧格式兼容）
- [ ] 创建测试文件 `tests/test_ppt_handler.py`
- [ ] 运行测试验证

---

## 系统调用流程图

以下是从 `app_async_langchain.py` 开始到调用节点 handler 的完整流程：

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         客户端请求 (Frontend)                              │
│                                                                           │
│  POST /generate-action-stream-langchain                                  │
│  Body: {                                                                 │
│    "task_id": "...",                                                     │
│    "workflow_id": "...",                                                 │
│    "query": "...",                                                       │
│    "screenshot": "base64...",                                            │
│    "uia_data": {...}                                                     │
│  }                                                                       │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      app_async_langchain.py                              │
│                                                                           │
│  @app.post("/generate-action-stream-langchain")                         │
│  async def generate_action_stream_langchain(request: Request):          │
│    1. 解析请求数据                                                         │
│    2. 保存截图                                                            │
│    3. 获取或创建 FlowProcessor                                            │
│    4. 生成 milestone history                                             │
│    5. 调用 useit_loop_async_langchain()                                  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│              useit_ai_run/loop/useit_loop_async_langchain.py            │
│                                                                           │
│  async def useit_loop_async_langchain(...):                             │
│    Step 0: 初始化                                                         │
│    Step 1: 获取当前活动节点                                                │
│      ├─ flow_processor.get_active_node_details()                        │
│      └─ 如果没有活动节点，调用 flow_processor.start_procedure()           │
│                                                                           │
│    Step 2: 根据节点类型分发                                                │
│      ├─ 获取 current_node_type                                           │
│      └─ 判断节点类别                                                       │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    ▼                               ▼
        ┌──────────────────────┐        ┌──────────────────────┐
        │  Computer Use 节点    │        │   其他节点类型         │
        │                      │        │                      │
        │  is_computer_use_node│        │  - Flow Control      │
        │  (current_node_type) │        │  - Tool              │
        │       == True        │        │  - MCP               │
        └──────────────────────┘        │  - Functional        │
                    │                   └──────────────────────┘
                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     节点类型路由 (Node Type Routing)                      │
│                                                                           │
│  判断具体的节点类型：                                                       │
│    ┌─────────────────────────────────────────────────┐                  │
│    │ if current_node_type == COMPUTER_USE_GUI_NODE_TYPE:│                │
│    │     handler_func = handle_gui_node_streaming     │                 │
│    │                                                   │                 │
│    │ elif current_node_type == COMPUTER_USE_EXCEL_NODE_TYPE:│           │
│    │     handler_func = handle_excel_node_streaming   │                 │
│    │                                                   │                 │
│    │ elif current_node_type == COMPUTER_USE_PPT_NODE_TYPE:│             │
│    │     handler_func = handle_ppt_node_streaming     │                 │
│    │                                                   │                 │
│    │ elif current_node_type == COMPUTER_USE_WORD_NODE_TYPE:│            │
│    │     handler_func = handle_word_node_streaming    │                 │
│    │                                                   │                 │
│    │ elif current_node_type == COMPUTER_USE_AUTOCAD_NODE_TYPE:│         │
│    │     handler_func = handle_autocad_node_streaming │                 │
│    │                                                   │                 │
│    │ else:  # 旧格式节点                               │                 │
│    │     action_type = node_dict["data"]["action_type"]│                │
│    │     根据 action_type 选择对应的 handler            │                │
│    └─────────────────────────────────────────────────┘                  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     准备 Handler 参数 (Prepare Parameters)                │
│                                                                           │
│  common_params = {                                                       │
│      "flow_processor": flow_processor,                                   │
│      "active_node_id": active_node_id,                                   │
│      "current_node_dict": current_node_dict,                             │
│      "current_node_state": current_node_state,                           │
│      "query": query,                                                     │
│      "task_id": task_id,                                                 │
│      "screenshot_path": screenshot_path,                                 │
│      "action_history": action_history,                                   │
│      "log_folder": log_folder,                                           │
│      "history_md": history_md,                                           │
│  }                                                                       │
│                                                                           │
│  handler_params = {                                                      │
│      **common_params,                                                    │
│      # 根据具体 handler 添加额外参数                                        │
│      "planner_model": planner_model,                                     │
│      "planner_api_keys": planner_api_keys,                               │
│      "uia_data": uia_data,                                               │
│      # ... 其他参数                                                       │
│  }                                                                       │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      调用 Handler (Call Handler)                         │
│                                                                           │
│  async for event in handler_func(**handler_params):                     │
│      # 处理事件流                                                         │
│      if event["type"] == "node_complete":                                │
│          # 更新工作流状态                                                  │
│          flow_processor.process_node_result_and_advance(...)            │
│      yield event  # 返回给客户端                                          │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    Node Handler 执行 (Handler Execution)                 │
│                                                                           │
│  node_handler/functional_nodes/{category}/{subcategory}/handler.py      │
│                                                                           │
│  async def handle_node_streaming(**kwargs):                             │
│      1. 提取参数                                                          │
│      2. 初始化组件                                                         │
│      3. yield {"type": "cua_start", ...}                                 │
│      4. 执行节点逻辑                                                       │
│         ├─ Planner 阶段 (如果需要)                                        │
│         │   └─ yield {"type": "cua_delta", "role": "planner", ...}      │
│         └─ Actor 阶段                                                     │
│             ├─ yield {"type": "cua_delta", "role": "actor", ...}        │
│             └─ yield {"type": "cua_update", "action": {...}}            │
│      5. yield {"type": "cua_end", ...}                                   │
│      6. yield {"type": "node_complete", ...}                             │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      事件流返回客户端 (Event Stream)                       │
│                                                                           │
│  SSE (Server-Sent Events) 格式:                                          │
│  data: {"type": "cua_start", "content": {...}}                          │
│  data: {"type": "cua_delta", "content": {...}}                          │
│  data: {"type": "cua_update", "content": {...}}                         │
│  data: {"type": "cua_end", "content": {...}}                            │
│  data: {"type": "node_complete", "content": {...}}                      │
└─────────────────────────────────────────────────────────────────────────┘
```

### 流程说明

1. **客户端请求** → FastAPI 端点 `/generate-action-stream-langchain`
2. **app_async_langchain.py** → 处理请求，准备环境，调用主循环
3. **useit_loop_async_langchain.py** → 主循环
   - 获取当前活动节点
   - 根据节点类型分发到对应的 handler
4. **Node Handler** → 执行具体的节点逻辑
   - 发送事件流（cua_start, cua_delta, cua_update, cua_end, node_complete）
5. **返回客户端** → SSE 格式的事件流

### 关键组件

| 组件 | 职责 |
|------|------|
| **FlowProcessor** | 管理工作流状态，获取当前节点，推进到下一个节点 |
| **GraphManager** | 管理节点图结构，从 Supabase 获取工作流定义 |
| **Node Handler** | 执行具体节点的业务逻辑 |
| **Event Stream** | 实时传输节点执行状态和结果 |

---

## 注意事项

### 1. 节点类型命名规范

- **格式**: `{category}-{subcategory}`
- **示例**: `computer-use-ppt`, `flow-control-loop`
- 使用小写字母和连字符，不使用下划线

### 2. Handler 接口规范

所有 handler 必须遵循统一的接口：

```python
async def handle_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Args:
        **kwargs: 接受所有参数

    Yields:
        Dict[str, Any]: 事件字典
    """
    pass
```

### 3. 事件类型

Handler 必须发送以下事件：

- `cua_start`: 节点开始执行
- `cua_delta`: 流式输出（思考过程、操作描述）
- `cua_update`: 操作更新（工具调用、状态变化）
- `cua_end`: 节点执行结束
- `node_complete`: 节点完成（包含结果和下一个节点信息）

### 4. 向后兼容

如果需要支持旧格式的节点（`type: "computer-use"` + `action_type`），确保：

- 在 `normalize_computer_use_node_type()` 中添加映射
- 在 loop 的路由逻辑中处理旧格式节点

### 5. 错误处理

Handler 应该捕获所有异常并发送 `error` 事件：

```python
try:
    # 执行逻辑
    pass
except Exception as e:
    yield {
        "type": "error",
        "content": {
            "error": str(e),
            "node_id": active_node_id
        }
    }
```

### 6. 测试

添加新节点后，务必：

- 创建单元测试验证导入
- 测试节点类型识别
- 测试节点类型标准化（如果支持旧格式）
- 进行集成测试验证完整流程

---

## 相关文件参考

| 文件 | 说明 |
|------|------|
| `useit_ai_run/workflow_management/node_types.py` | 节点类型定义 |
| `useit_ai_run/workflow_management/__init__.py` | 节点类型导出 |
| `useit_ai_run/loop/useit_loop_async_langchain.py` | 主循环和路由 |
| `useit_ai_run/node_handler/functional_nodes/computer_use/gui/handler.py` | GUI Handler 示例 |
| `useit_ai_run/node_handler/functional_nodes/computer_use/base_handler.py` | Handler 基类 |
| `tests/test_new_handler_architecture.py` | 架构测试 |
| `tests/test_normalize_node_type.py` | 节点类型标准化测试 |
| `doc/framework/node_architecture_refactoring.md` | 架构重构文档 |

---

## 总结

添加新节点的核心步骤：

1. **定义** → 在 `node_types.py` 中定义节点类型常量
2. **导出** → 在 `__init__.py` 中导出常量
3. **实现** → 创建 handler 文件实现节点逻辑
4. **路由** → 在 loop 中添加路由分发逻辑
5. **测试** → 创建测试验证功能

遵循这些步骤，你就可以成功地在系统中添加新的节点类型！
