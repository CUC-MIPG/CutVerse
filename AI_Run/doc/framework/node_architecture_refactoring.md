# Node Architecture Refactoring - 统一节点处理器架构

## 当前架构问题

### 1. 双重分发机制导致混乱

```
当前调用流程：
useit_loop_async_langchain.py
  └─ 根据 node_type 分发 (第一层)
     └─ computer-use → computer_use_node_inference_streaming
        └─ 检查 action_type (第二层分发)
           ├─ excel → dispatch_by_action_type
           ├─ autocad → dispatch_by_action_type
           ├─ word → dispatch_by_action_type
           └─ gui → 原有 GUI 流程

action_type_dispatcher.py
  ├─ excel → excel_cua_node_inference_streaming
  ├─ autocad → fallback to _handle_gui ──┐
  ├─ word → fallback to _handle_gui ──────┤
  └─ gui → _handle_gui ───────────────────┘
                                          │
     ┌────────────────────────────────────┘
     └→ 回调 computer_use_node_inference_streaming
        (带 _skip_dispatcher=True 防止递归)
```

**问题**：
- ❌ 两层分发逻辑混乱（node_type + action_type）
- ❌ 循环依赖需要 hack 标志（`_skip_dispatcher`）
- ❌ 职责不清：computer_use 既是 GUI 实现又是分发器
- ❌ 难以理解：为什么 computer-use 节点内部还要再分发？

### 2. Handler 入口不统一

不同类型的节点有不同的函数签名和返回格式：
- `computer_use_node_inference()` - 同步版本
- `computer_use_node_inference_streaming()` - 异步流式版本
- `flow_control_node_inference()` - 流控制节点
- `functional_node_inference()` - 功能节点
- Excel handler 在 dispatcher 内部

**问题**：
- ❌ 没有统一的入口函数命名规范
- ❌ 难以快速找到某个节点类型的主要处理逻辑
- ❌ 新增节点类型时不知道该如何组织代码

---

## 新架构设计（方案 A）

### 核心思想

1. **消除双重分发**：将 `action_type` 提升为独立的 `node_type`
2. **统一 Handler 规范**：每个 node_type 对应一个独立的 handler 模块
3. **标准化主函数**：每个 handler 提供统一的主函数接口
4. **职责清晰**：useit_loop 只负责分发，handler 只负责处理

### 新的节点类型定义

**命名规范**：使用 `{category}-{subcategory}` 格式，清晰表达类别关系

| 旧 node_type | 旧 action_type | 新 node_type | Handler 位置 |
|-------------|---------------|-------------|-------------|
| computer-use | gui | **computer-use-gui** | node_handler/functional_nodes/computer_use/gui/handler.py |
| computer-use | excel | **computer-use-excel** | node_handler/functional_nodes/computer_use/excel/handler.py |
| computer-use | autocad | **computer-use-autocad** | node_handler/functional_nodes/computer_use/autocad/handler.py |
| computer-use | word | **computer-use-word** | node_handler/functional_nodes/computer_use/word/handler.py |
| flow-control | condition | **flow-control-condition** | node_handler/functional_nodes/flow_control/handler.py |
| flow-control | loop | **flow-control-loop** | node_handler/functional_nodes/flow_control/handler.py |
| functional | python | **functional-python** | node_handler/functional_nodes/functional_tool/handler.py |

### 新的调用流程

```
useit_loop_async_langchain.py (统一分发入口 - 纯分发层)
  │
  ├─ computer-use-gui →
  │    node_handler/functional_nodes/computer_use/gui/handler.py
  │    └─ handle_node_streaming()
  │
  ├─ computer-use-excel →
  │    node_handler/functional_nodes/computer_use/excel/handler.py
  │    └─ handle_node_streaming()
  │
  ├─ computer-use-autocad →
  │    node_handler/functional_nodes/computer_use/autocad/handler.py
  │    └─ handle_node_streaming()
  │
  ├─ computer-use-word →
  │    node_handler/functional_nodes/computer_use/word/handler.py
  │    └─ handle_node_streaming()
  │
  ├─ flow-control-* →
  │    node_handler/functional_nodes/flow_control/handler.py
  │
  └─ functional-* →
       node_handler/functional_nodes/functional_tool/handler.py
```

**优点**：
- ✅ 单一分发层级，逻辑清晰
- ✅ 消除循环依赖
- ✅ 各类型处理器平级，职责清晰
- ✅ 主函数和实现在同一目录（符合代码组织规范）
- ✅ 命名上体现类别关系（computer-use-*, flow-control-*）
- ✅ 易于扩展新的操作类型
- ✅ 容易理解：一个节点类型 → 一个 handler 模块 → 一个主函数

---

## 文件结构设计

### 新的目录结构（优化后）

```
useit_ai_run/
├── loop/
│   └── useit_loop_async_langchain.py  # 主循环（纯分发层，不包含 handler 实现）
│
├── node_handler/
│   └── functional_nodes/
│       │
│       ├── computer_use/               # Computer Use 大类
│       │   ├── __init__.py
│       │   ├── base_handler.py        # Computer Use Handler 基类
│       │   │
│       │   ├── gui/                   # GUI 子类
│       │   │   ├── __init__.py
│       │   │   ├── handler.py         # ⭐ GUI 主函数（handle_node_streaming）
│       │   │   ├── planner/           # GUI Planner 组件
│       │   │   ├── actor/             # GUI Actor 组件
│       │   │   └── ui_parser/         # GUI Parser 组件
│       │   │
│       │   ├── excel/                 # Excel 子类
│       │   │   ├── __init__.py
│       │   │   ├── handler.py         # ⭐ Excel 主函数（handle_node_streaming）
│       │   │   ├── planner/           # Excel Planner 组件
│       │   │   └── executor/          # Excel Executor 组件
│       │   │
│       │   ├── autocad/               # AutoCAD 子类
│       │   │   ├── __init__.py
│       │   │   ├── handler.py         # ⭐ AutoCAD 主函数（待实现）
│       │   │   └── ... (AutoCAD 组件)
│       │   │
│       │   └── word/                  # Word 子类
│       │       ├── __init__.py
│       │       ├── handler.py         # ⭐ Word 主函数（待实现）
│       │       └── ... (Word 组件)
│       │
│       ├── flow_control/              # 流控制类
│       │   ├── __init__.py
│       │   ├── handler.py             # ⭐ 流控制主函数
│       │   └── ... (流控制组件)
│       │
│       └── functional_tool/           # 功能工具类
│           ├── __init__.py
│           ├── handler.py             # ⭐ 功能工具主函数
│           └── ... (功能工具组件)
│
└── workflow_management/
    └── constants.py                    # 节点类型常量定义
```

**关键设计原则**：
1. **主函数和实现在同一目录** - 符合"就近原则"
2. **按功能模块组织** - computer_use/gui/, computer_use/excel/ 等
3. **loop/ 只负责分发** - 不包含具体 handler 实现
4. **每个子类有独立的 handler.py** - 清晰的入口点

### 模块职责划分

| 模块 | 职责 | 包含内容 |
|-----|------|---------|
| `loop/useit_loop_async_langchain.py` | 主循环分发 | 根据 node_type 分发到对应 handler |
| `node_handler/functional_nodes/computer_use/base_handler.py` | Computer Use 基类 | 定义 Computer Use Handler 接口规范 |
| `node_handler/functional_nodes/computer_use/gui/handler.py` | GUI 主函数 | 处理 computer-use-gui 节点 |
| `node_handler/functional_nodes/computer_use/gui/planner/` | GUI Planner | GUI 操作的计划生成 |
| `node_handler/functional_nodes/computer_use/gui/actor/` | GUI Actor | GUI 操作的动作执行 |
| `node_handler/functional_nodes/computer_use/excel/handler.py` | Excel 主函数 | 处理 computer-use-excel 节点 |
| `node_handler/functional_nodes/computer_use/excel/planner/` | Excel Planner | Excel 操作的计划生成 |
| `node_handler/functional_nodes/computer_use/excel/executor/` | Excel Executor | Excel 操作的执行器 |

---

## 代码规范

### 1. Handler 基类接口

每个 handler 必须继承 `BaseHandler` 并实现标准接口：

```python
# useit_ai_run/loop/node_handlers/base_handler.py

from abc import ABC, abstractmethod
from typing import Dict, Any, AsyncGenerator, Optional

class BaseHandler(ABC):
    """
    节点处理器基类

    所有节点 handler 必须继承此类并实现主函数接口。
    这样可以确保：
    1. 统一的函数签名
    2. 易于理解的入口点
    3. 规范的错误处理
    """

    def __init__(self):
        self.handler_name = self.__class__.__name__

    @abstractmethod
    async def handle_node_streaming(
        self,
        # 核心参数
        flow_processor,
        active_node_id: str,
        current_node_dict: Dict[str, Any],
        current_node_state: Dict[str, Any],

        # 上下文参数
        query: str,
        task_id: str,
        screenshot_path: str,
        action_history: Dict[str, Any],
        log_folder: str,
        history_md: Optional[str] = None,

        # 其他可选参数
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        节点处理主函数（异步流式版本）

        Args:
            flow_processor: 流程处理器
            active_node_id: 当前节点 ID
            current_node_dict: 节点配置字典
            current_node_state: 节点状态字典
            query: 用户查询
            task_id: 任务 ID
            screenshot_path: 截图路径
            action_history: 动作历史
            log_folder: 日志目录
            history_md: 历史 Markdown
            **kwargs: 其他参数

        Yields:
            事件流 (Dict[str, Any])
        """
        pass
```

### 2. GUI Handler 示例

```python
# useit_ai_run/loop/node_handlers/gui_handler.py

import uuid
from typing import Dict, Any, AsyncGenerator, Optional

from .base_handler import BaseHandler
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import PlannerFactory
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.actor import TeachmodeActorAsync
from useit_ai_run.utils.logger_utils import LoggerUtils

logger = LoggerUtils(component_name="GUIHandler")


class GUIHandler(BaseHandler):
    """
    GUI 操作节点处理器

    处理通用的 GUI 操作，包括：
    - 点击、输入、滚动等基础操作
    - 使用 Planner 生成操作计划
    - 使用 Actor 执行具体动作
    """

    async def handle_node_streaming(
        self,
        flow_processor,
        active_node_id: str,
        current_node_dict: Dict[str, Any],
        current_node_state: Dict[str, Any],
        query: str,
        task_id: str,
        screenshot_path: str,
        action_history: Dict[str, Any],
        log_folder: str,
        history_md: Optional[str] = None,

        # GUI 特定参数
        gui_parser=None,
        teachmode_actor_async=None,
        planner_model: str = "gpt-4o-mini",
        planner_api_keys: Optional[Dict] = None,
        actor_model: str = "oai-operator",
        uia_data: Optional[Dict] = None,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        处理 GUI 操作节点（流式版本）

        流程：
        1. 生成 real_purpose（如果需要）
        2. Planner 生成操作计划（流式输出）
        3. 如果节点完成，返回完成事件
        4. 否则，Actor 生成具体动作（流式输出）
        5. 返回执行结果
        """
        logger.logger.info(f"[GUIHandler] Processing node: {active_node_id}")

        # 生成 CUA ID
        cua_id = f"cua_{uuid.uuid4().hex[:8]}_{active_node_id}"

        # 获取节点标题
        node_title = self._get_node_title(current_node_dict)

        try:
            # 发送节点开始事件
            if self._is_first_call(flow_processor, active_node_id):
                yield {
                    "type": "node_start",
                    "nodeId": active_node_id,
                    "title": node_title,
                    "nodeType": "gui-operation"
                }

            # 发送 CUA 开始事件
            step_count = self._increment_step_count(flow_processor, active_node_id)
            yield {
                "type": "cua_start",
                "cuaId": cua_id,
                "step": step_count,
                "nodeId": active_node_id
            }

            # Step 1: Planning Phase
            planner = PlannerFactory.create_planner(
                planner_type="teachmode",
                model=planner_model,
                api_keys=planner_api_keys or {}
            )

            vlm_plan = await self._run_planner_streaming(
                planner=planner,
                cua_id=cua_id,
                current_node_dict=current_node_dict,
                screenshot_path=screenshot_path,
                action_history=action_history,
                active_node_id=active_node_id,
                log_folder=log_folder,
                flow_processor=flow_processor,
                current_node_state=current_node_state,
                query=query,
                history_md=history_md,
                actor_model=actor_model
            )

            # 检查是否节点完成
            if vlm_plan.get("is_node_completed", False):
                yield from self._handle_node_completion(
                    cua_id=cua_id,
                    active_node_id=active_node_id,
                    vlm_plan=vlm_plan,
                    flow_processor=flow_processor,
                    action_history=action_history,
                    current_node_dict=current_node_dict
                )
                return

            # Step 2: Actor Phase
            action = await self._run_actor_streaming(
                actor=teachmode_actor_async,
                cua_id=cua_id,
                vlm_plan=vlm_plan,
                screenshot_path=screenshot_path,
                log_folder=log_folder,
                task_id=task_id,
                actor_model=actor_model
            )

            # 发送完成事件
            yield from self._handle_action_generated(
                cua_id=cua_id,
                active_node_id=active_node_id,
                action=action,
                vlm_plan=vlm_plan
            )

        except Exception as e:
            logger.logger.error(f"[GUIHandler] Error: {str(e)}", exc_info=True)
            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "error",
                "error": str(e)
            }

    def _get_node_title(self, node_dict: Dict) -> str:
        """提取节点标题"""
        title = node_dict.get("title") or node_dict.get("data", {}).get("title")
        if not title:
            desc = node_dict.get("description", "")
            title = desc[:30] + "..." if len(desc) > 30 else desc
        return title or "GUI Operation"

    def _is_first_call(self, flow_processor, node_id: str) -> bool:
        """检查是否是节点的第一次调用"""
        if node_id not in flow_processor.node_states:
            flow_processor.node_states[node_id] = {}

        node_state = flow_processor.node_states[node_id]
        is_first = not node_state.get("_node_start_sent", False)

        if is_first:
            flow_processor.node_states[node_id]["_node_start_sent"] = True

        return is_first

    def _increment_step_count(self, flow_processor, node_id: str) -> int:
        """递增并返回步骤计数"""
        node_state = flow_processor.node_states[node_id]
        step_count = node_state.get("_step_count", 0) + 1
        flow_processor.node_states[node_id]["_step_count"] = step_count
        return step_count

    async def _run_planner_streaming(self, planner, cua_id, **kwargs):
        """运行 Planner（流式）"""
        # 实现省略（参考原 computer_use.py 中的逻辑）
        pass

    async def _run_actor_streaming(self, actor, cua_id, **kwargs):
        """运行 Actor（流式）"""
        # 实现省略
        pass

    def _handle_node_completion(self, **kwargs):
        """处理节点完成"""
        # 实现省略
        pass

    def _handle_action_generated(self, **kwargs):
        """处理动作生成完成"""
        # 实现省略
        pass


# 导出主函数（便捷接口）
async def handle_gui_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """
    GUI 节点处理主函数（便捷接口）

    这是 GUI 操作节点的入口函数，方便直接调用。
    """
    handler = GUIHandler()
    async for event in handler.handle_node_streaming(**kwargs):
        yield event
```

### 3. Excel Handler 示例

```python
# useit_ai_run/loop/node_handlers/excel_handler.py

from typing import Dict, Any, AsyncGenerator, Optional
from .base_handler import BaseHandler
from useit_ai_run.utils.logger_utils import LoggerUtils

logger = LoggerUtils(component_name="ExcelHandler")


class ExcelHandler(BaseHandler):
    """
    Excel 操作节点处理器

    处理 Excel 特定操作，包括：
    - 读取/写入单元格
    - 公式计算
    - 数据分析
    - 图表生成
    """

    async def handle_node_streaming(
        self,
        flow_processor,
        active_node_id: str,
        current_node_dict: Dict[str, Any],
        current_node_state: Dict[str, Any],
        query: str,
        task_id: str,
        screenshot_path: str,
        action_history: Dict[str, Any],
        log_folder: str,
        history_md: Optional[str] = None,

        # Excel 特定参数
        planner_model: str = "gpt-4o-mini",
        planner_api_keys: Optional[Dict] = None,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        处理 Excel 操作节点（流式版本）

        流程：
        1. Planning: 分析 Excel 任务，生成操作计划
        2. Execution: 执行 Excel 操作（调用 COM API / openpyxl 等）
        3. Verification: 验证操作结果
        """
        logger.logger.info(f"[ExcelHandler] Processing node: {active_node_id}")

        # 导入 Excel 组件
        from useit_ai_run.node_handler.functional_nodes.computer_use.excel.handler import (
            excel_cua_node_inference_streaming
        )

        # 委托给 Excel CUA handler
        async for event in excel_cua_node_inference_streaming(
            flow_processor=flow_processor,
            active_node_id=active_node_id,
            current_node_dict=current_node_dict,
            current_node_state=current_node_state,
            query=query,
            task_id=task_id,
            screenshot_path=screenshot_path,
            action_history=action_history,
            log_folder=log_folder,
            history_md=history_md,
            planner_model=planner_model,
            planner_api_keys=planner_api_keys,
            **kwargs
        ):
            yield event


# 导出主函数
async def handle_excel_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """Excel 节点处理主函数"""
    handler = ExcelHandler()
    async for event in handler.handle_node_streaming(**kwargs):
        yield event
```

### 4. useit_loop 改造

```python
# useit_ai_run/loop/useit_loop_async_langchain.py

# 导入各 handler 主函数
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.handler import (
    handle_node_streaming as handle_gui_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.computer_use.excel.handler import (
    handle_node_streaming as handle_excel_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.computer_use.autocad.handler import (
    handle_node_streaming as handle_autocad_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.computer_use.word.handler import (
    handle_node_streaming as handle_word_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.flow_control.handler import (
    handle_node as handle_flow_control_node
)
from useit_ai_run.node_handler.functional_nodes.functional_tool.handler import (
    handle_node as handle_functional_node
)

# 导入节点类型常量
from useit_ai_run.workflow_management.constants import (
    FlowProcessor,
    # Computer Use 节点类型
    COMPUTER_USE_GUI_NODE_TYPE,
    COMPUTER_USE_EXCEL_NODE_TYPE,
    COMPUTER_USE_AUTOCAD_NODE_TYPE,
    COMPUTER_USE_WORD_NODE_TYPE,
    # 其他节点类型
    FLOW_CONTROL_NODE_TYPES,
    FUNCTIONAL_NODE_TYPES,
    # 工具函数
    is_computer_use_node,
    is_flow_control_node,
    is_functional_node,
)


async def useit_loop_async_langchain(
    flow_processor: FlowProcessor,
    gui_parser,
    teachmode_actor_async,
    query: str,
    task_id: str,
    screenshot: str,
    screenshot_path: str,
    uia_data: Dict,
    action_history: Dict[str, List[str]],
    planner_model: str = "gpt-4o-mini",
    planner_api_keys: Optional[Dict] = None,
    actor_model: str = "oai-operator",
    log_folder: str = "./logs",
    history_md: Optional[str] = None,
    icon_scale_factor: str = "1.0x",
    vm_id: str = "UseIt-Dev-VM",
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    主循环 - 统一分发入口

    根据节点类型分发到对应的 handler 主函数。
    所有 handler 都遵循统一的接口规范。
    """

    try:
        # Step 1: Get active node
        active_node_id, current_node_dict, current_node_state = flow_processor.get_active_node_details()

        if not active_node_id:
            # Start procedure
            active_node_id, current_node_dict = flow_processor.start_procedure()
            if not active_node_id:
                yield {"type": "error", "content": "No valid start node"}
                return
            _, _, current_node_state = flow_processor.get_active_node_details()

        current_node_type = current_node_dict.get('type')

        # Step 2: 根据节点类型分发到对应 handler
        # 统一的参数字典（所有 handler 共享）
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

        # Computer Use 节点 - GUI
        if current_node_type == COMPUTER_USE_GUI_NODE_TYPE:
            logger.info(f"[Loop] Dispatching to GUI Handler, node_id={active_node_id}")

            async for event in handle_gui_node_streaming(
                **common_params,
                gui_parser=gui_parser,
                teachmode_actor_async=teachmode_actor_async,
                planner_model=planner_model,
                planner_api_keys=planner_api_keys,
                actor_model=actor_model,
                uia_data=uia_data,
            ):
                # 处理节点完成事件，更新流程状态
                if event.get("type") == "node_complete":
                    event = self._process_node_completion(event, flow_processor)

                yield event

        # Computer Use 节点 - Excel
        elif current_node_type == COMPUTER_USE_EXCEL_NODE_TYPE:
            logger.info(f"[Loop] Dispatching to Excel Handler, node_id={active_node_id}")

            async for event in handle_excel_node_streaming(
                **common_params,
                planner_model=planner_model,
                planner_api_keys=planner_api_keys,
            ):
                if event.get("type") == "node_complete":
                    event = self._process_node_completion(event, flow_processor)

                yield event

        # Computer Use 节点 - AutoCAD
        elif current_node_type == COMPUTER_USE_AUTOCAD_NODE_TYPE:
            logger.info(f"[Loop] Dispatching to AutoCAD Handler, node_id={active_node_id}")

            async for event in handle_autocad_node_streaming(
                **common_params,
                planner_model=planner_model,
                planner_api_keys=planner_api_keys,
            ):
                if event.get("type") == "node_complete":
                    event = self._process_node_completion(event, flow_processor)

                yield event

        # Computer Use 节点 - Word
        elif current_node_type == COMPUTER_USE_WORD_NODE_TYPE:
            logger.info(f"[Loop] Dispatching to Word Handler, node_id={active_node_id}")

            async for event in handle_word_node_streaming(
                **common_params,
                planner_model=planner_model,
                planner_api_keys=planner_api_keys,
            ):
                if event.get("type") == "node_complete":
                    event = self._process_node_completion(event, flow_processor)

                yield event

        # 流控制节点
        elif current_node_type in FLOW_CONTROL_NODE_TYPES:
            logger.info(f"[Loop] Dispatching to Flow Control Handler, node_id={active_node_id}")

            node_result = handle_flow_control_node(
                **common_params,
                planner_model=planner_model,
                planner_api_keys=planner_api_keys,
            )

            yield {"type": "flow_control_complete", "content": node_result}

            # 处理流程推进
            if node_result.get("status") != "error":
                handler_result = node_result["vlm_plan"]
                next_node_id, _, _ = flow_processor.process_node_result_and_advance(
                    handler_result=handler_result,
                    ordered_nodes_list=flow_processor.graph_manager.get_ordered_nodes()
                )

                yield {
                    "type": "node_complete",
                    "content": {
                        "node_id": active_node_id,
                        "next_node_id": next_node_id,
                        "is_workflow_completed": next_node_id is None
                    }
                }

        # 功能节点
        elif current_node_type in FUNCTIONAL_NODE_TYPES:
            logger.info(f"[Loop] Dispatching to Functional Handler, node_id={active_node_id}")

            node_result = handle_functional_node(
                **common_params,
                planner_model=planner_model,
                planner_api_keys=planner_api_keys,
            )

            yield {"type": "functional_complete", "content": node_result}

            if node_result.get("status") != "error":
                # 类似的流程推进逻辑
                pass

        # 未知节点类型
        else:
            error_msg = f"Unknown node type: {current_node_type}"
            logger.error(error_msg)
            yield {"type": "error", "content": error_msg}

    except Exception as e:
        logger.error(f"Loop error: {str(e)}", exc_info=True)
        yield {"type": "error", "content": str(e)}


    def _process_node_completion(self, event: Dict, flow_processor) -> Dict:
        """处理节点完成事件，更新流程状态"""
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
            next_node_id = event["content"]["node_id"]
            is_workflow_completed = False

        # 更新事件
        event["content"]["next_node_id"] = next_node_id
        event["content"]["is_workflow_completed"] = is_workflow_completed

        return event
```

---

## 节点类型常量定义

```python
# useit_ai_run/workflow_management/constants.py

# ==================== 新的节点类型定义 ====================

# Computer Use 相关节点类型（使用 computer-use- 前缀）
COMPUTER_USE_GUI_NODE_TYPE = "computer-use-gui"
COMPUTER_USE_EXCEL_NODE_TYPE = "computer-use-excel"
COMPUTER_USE_AUTOCAD_NODE_TYPE = "computer-use-autocad"
COMPUTER_USE_WORD_NODE_TYPE = "computer-use-word"

# 所有 Computer Use 节点类型（用于分组判断）
COMPUTER_USE_NODE_TYPES = [
    COMPUTER_USE_GUI_NODE_TYPE,
    COMPUTER_USE_EXCEL_NODE_TYPE,
    COMPUTER_USE_AUTOCAD_NODE_TYPE,
    COMPUTER_USE_WORD_NODE_TYPE,
]

# 流控制节点类型（使用 flow-control- 前缀）
FLOW_CONTROL_CONDITION_NODE_TYPE = "flow-control-condition"
FLOW_CONTROL_LOOP_NODE_TYPE = "flow-control-loop"
FLOW_CONTROL_SWITCH_NODE_TYPE = "flow-control-switch"

FLOW_CONTROL_NODE_TYPES = [
    FLOW_CONTROL_CONDITION_NODE_TYPE,
    FLOW_CONTROL_LOOP_NODE_TYPE,
    FLOW_CONTROL_SWITCH_NODE_TYPE,
]

# 功能节点类型（使用 functional- 前缀）
FUNCTIONAL_PYTHON_NODE_TYPE = "functional-python"
FUNCTIONAL_BASH_NODE_TYPE = "functional-bash"
FUNCTIONAL_API_NODE_TYPE = "functional-api"

FUNCTIONAL_NODE_TYPES = [
    FUNCTIONAL_PYTHON_NODE_TYPE,
    FUNCTIONAL_BASH_NODE_TYPE,
    FUNCTIONAL_API_NODE_TYPE,
]

# MCP 节点类型
MCP_TOOL_NODE_TYPE = "mcp-tool"

MCP_NODE_TYPES = [
    MCP_TOOL_NODE_TYPE,
]

# 工具节点类型
TOOL_EXECUTION_NODE_TYPE = "tool-execution"

TOOL_NODE_TYPES = [
    TOOL_EXECUTION_NODE_TYPE,
]

# ==================== 工具函数 ====================

def is_computer_use_node(node_type: str) -> bool:
    """判断是否是 Computer Use 类节点"""
    return node_type.startswith("computer-use-")

def is_flow_control_node(node_type: str) -> bool:
    """判断是否是流控制节点"""
    return node_type.startswith("flow-control-")

def is_functional_node(node_type: str) -> bool:
    """判断是否是功能节点"""
    return node_type.startswith("functional-")

def get_node_category(node_type: str) -> str:
    """从 node_type 提取类别（前缀）"""
    if "-" in node_type:
        return node_type.split("-")[0]
    return "unknown"

def get_node_subcategory(node_type: str) -> str:
    """从 node_type 提取子类别（后缀）"""
    if "-" in node_type:
        parts = node_type.split("-", 1)
        return parts[1] if len(parts) > 1 else ""
    return ""

# ==================== 向后兼容 ====================
# 保留旧的常量名，方便渐进式迁移
COMPUTER_USE_NODE_TYPE = [COMPUTER_USE_GUI_NODE_TYPE]  # 默认指向 GUI（列表形式用于兼容判断）
```

---

## Handler 开发规范

### 1. 命名规范

- **Handler 类名**：`{NodeType}Handler`（例如：`GUIHandler`, `ExcelHandler`）
- **Handler 文件名**：`{node_type}_handler.py`（例如：`gui_handler.py`, `excel_handler.py`）
- **主函数名**：`handle_{node_type}_node_streaming`（例如：`handle_gui_node_streaming`）

### 2. 必须实现的接口

每个 handler 必须实现：

```python
async def handle_node_streaming(
    self,
    # 核心参数（必需）
    flow_processor,
    active_node_id: str,
    current_node_dict: Dict[str, Any],
    current_node_state: Dict[str, Any],
    query: str,
    task_id: str,
    screenshot_path: str,
    action_history: Dict[str, Any],
    log_folder: str,
    history_md: Optional[str] = None,

    # 特定参数（可选）
    **kwargs
) -> AsyncGenerator[Dict[str, Any], None]:
    """主函数文档字符串"""
    pass
```

### 3. 事件格式规范

Handler 必须 yield 标准化的事件格式：

```python
# 节点开始
{"type": "node_start", "nodeId": "...", "title": "...", "nodeType": "..."}

# CUA 开始
{"type": "cua_start", "cuaId": "...", "step": 1, "nodeId": "..."}

# CUA 增量输出
{"type": "cua_delta", "cuaId": "...", "reasoning": "...", "kind": "planner|actor"}

# CUA 更新
{"type": "cua_update", "cuaId": "...", "content": {...}, "kind": "..."}

# CUA 结束
{"type": "cua_end", "cuaId": "...", "status": "completed|error", "action": {...}}

# 节点完成
{"type": "node_complete", "nodeId": "...", "content": {...}}

# 错误
{"type": "error", "content": "..."}
```

### 4. 日志规范

- 使用 `LoggerUtils` 创建 logger
- Component name 格式：`{HandlerName}Handler`
- 关键步骤必须记录日志

```python
from useit_ai_run.utils.logger_utils import LoggerUtils

logger = LoggerUtils(component_name="GUIHandler")

# 记录关键步骤
logger.logger.info(f"[GUIHandler] Processing node: {active_node_id}")
logger.logger.error(f"[GUIHandler] Error: {str(e)}", exc_info=True)
```

---

## 迁移步骤

### 阶段 1：创建 Handler 架构（不影响现有功能）

**目标**：建立新的 handler 架构，但不修改现有代码

1. ✅ 创建 `useit_ai_run/loop/node_handlers/` 目录
2. ✅ 实现 `base_handler.py`（Handler 基类）
3. ✅ 实现 `gui_handler.py`（提取 computer_use.py 的 GUI 逻辑）
4. ✅ 实现 `excel_handler.py`（封装现有 Excel handler）
5. ✅ 实现其他 handlers（AutoCAD, Word 等，先用 fallback）
6. ✅ 更新 `constants.py`，添加新的节点类型常量

**验证**：新的 handler 能独立运行，但暂不在主循环中使用

### 阶段 2：useit_loop 切换到新架构（兼容模式）

**目标**：主循环支持新旧两种节点类型

1. ✅ 修改 `useit_loop_async_langchain.py`：
   - 添加新节点类型的分发逻辑
   - 保留旧节点类型的处理（向后兼容）
2. ✅ 使用 feature flag 控制是否启用新架构：
   ```python
   USE_NEW_HANDLER_ARCHITECTURE = os.getenv("USE_NEW_HANDLERS", "false") == "true"

   if USE_NEW_HANDLER_ARCHITECTURE:
       # 使用新 handler
       async for event in handle_gui_node_streaming(...):
           yield event
   else:
       # 使用旧逻辑
       async for event in computer_use_node_inference_streaming(...):
           yield event
   ```

**验证**：
- 关闭 feature flag，系统正常运行（使用旧架构）
- 开启 feature flag，系统正常运行（使用新架构）

### 阶段 3：前端适配（支持新节点类型）

**目标**：前端 workflow 编辑器支持新的节点类型

1. ✅ 更新前端节点类型定义：
   ```typescript
   // 旧类型
   type NodeType = "computer-use" | "flow-control" | ...

   // 新类型
   type NodeType =
     | "gui-operation"
     | "excel-operation"
     | "autocad-operation"
     | "word-operation"
     | "flow-control"
     | ...
   ```

2. ✅ 更新节点配置 UI：
   - 移除 `action_type` 选择器（现在直接选 node_type）
   - 更新节点图标、颜色等

3. ✅ 迁移工具：创建脚本自动迁移现有 workflows
   ```python
   # migrate_workflows.py
   def migrate_node_type(old_node):
       if old_node["type"] == "computer-use":
           action_type = old_node["data"].get("action_type", "gui")
           new_type = f"{action_type}-operation"
           return {**old_node, "type": new_type}
       return old_node
   ```

**验证**：
- 新创建的 workflow 使用新节点类型
- 旧 workflow 可以自动迁移

### 阶段 4：清理旧代码

**目标**：移除旧的分发逻辑和废弃代码

1. ✅ 移除 `computer_use.py` 中的 dispatcher 调用
2. ✅ 移除 `action_type_dispatcher.py`（功能已合并到 handlers）
3. ✅ 移除 feature flag（默认使用新架构）
4. ✅ 清理废弃的常量定义

**验证**：所有测试通过，旧代码已移除

---

## 扩展新节点类型的标准流程

### 1. 定义节点类型

```python
# constants.py
PDF_OPERATION_NODE_TYPE = "pdf-operation"
COMPUTER_USE_NODE_TYPES.append(PDF_OPERATION_NODE_TYPE)
```

### 2. 创建 Handler

```python
# useit_ai_run/loop/node_handlers/pdf_handler.py

from .base_handler import BaseHandler

class PDFHandler(BaseHandler):
    async def handle_node_streaming(self, **kwargs):
        # 实现 PDF 操作逻辑
        pass

async def handle_pdf_node_streaming(**kwargs):
    handler = PDFHandler()
    async for event in handler.handle_node_streaming(**kwargs):
        yield event
```

### 3. 在 useit_loop 中注册

```python
# useit_loop_async_langchain.py

from useit_ai_run.loop.node_handlers import handle_pdf_node_streaming
from useit_ai_run.workflow_management import PDF_OPERATION_NODE_TYPE

# 在分发逻辑中添加
elif current_node_type == PDF_OPERATION_NODE_TYPE:
    async for event in handle_pdf_node_streaming(**common_params):
        yield event
```

### 4. 前端支持

- 添加节点类型到选择器
- 设计节点图标和 UI

---

## 优势总结

### 1. 架构清晰度 ⬆️

- ✅ 单一分发层级（useit_loop）
- ✅ 一个节点类型 → 一个 handler → 一个主函数
- ✅ 新人能快速定位代码位置

### 2. 可维护性 ⬆️

- ✅ 各 handler 独立，修改不互相影响
- ✅ 消除循环依赖
- ✅ 统一接口规范，减少理解成本

### 3. 可扩展性 ⬆️

- ✅ 新增节点类型只需 3 步（定义常量、创建 handler、注册）
- ✅ Handler 可独立测试
- ✅ 易于重用组件（Planner, Actor 等）

### 4. 代码可读性 ⬆️

- ✅ 每个 handler 有清晰的文档字符串
- ✅ 主函数命名统一（`handle_{type}_node_streaming`）
- ✅ 职责单一，易于理解

### 5. 向后兼容性 ✅

- ✅ 通过 feature flag 渐进式迁移
- ✅ 旧节点类型可以自动转换
- ✅ 不影响现有功能

---

## 后续优化方向

### 1. Handler 插件化

支持动态注册 handler：

```python
# useit_ai_run/loop/node_handlers/registry.py

class HandlerRegistry:
    _handlers = {}

    @classmethod
    def register(cls, node_type: str, handler_func):
        cls._handlers[node_type] = handler_func

    @classmethod
    def get_handler(cls, node_type: str):
        return cls._handlers.get(node_type)

# 使用装饰器注册
@HandlerRegistry.register("custom-operation")
async def handle_custom_node(**kwargs):
    pass
```

### 2. Handler 测试框架

创建标准化的 handler 测试工具：

```python
# tests/handler_test_utils.py

class HandlerTestCase:
    async def test_handler(self, handler_func, test_data):
        events = []
        async for event in handler_func(**test_data):
            events.append(event)

        # 验证事件序列
        assert events[0]["type"] == "node_start"
        assert events[-1]["type"] == "node_complete"
```

### 3. Handler 性能监控

为每个 handler 添加性能统计：

```python
class BaseHandler:
    async def handle_node_streaming(self, **kwargs):
        start_time = time.time()

        async for event in self._handle_impl(**kwargs):
            yield event

        duration = time.time() - start_time
        logger.info(f"[{self.handler_name}] Completed in {duration:.2f}s")
```

---

## 设计决策说明

### 决策 1: 为什么主函数放在 node_handler 而不是 loop 下？

**问题**：原设计中主函数在 `loop/node_handlers/`，实际实现在 `node_handler/functional_nodes/`，这样符合代码规范吗？

**答案**：不符合。已优化为将主函数和实现放在同一目录。

**原设计的问题**：
```
❌ 主函数：loop/node_handlers/gui_handler.py
❌ 实际实现：node_handler/functional_nodes/computer_use/gui/
❌ 问题：主函数和实现分离，修改时需要跨目录
```

**优化后的设计**：
```
✅ 主函数 + 实现：node_handler/functional_nodes/computer_use/gui/handler.py
✅ 优点：主函数和实现在同一目录，符合"就近原则"
✅ loop/ 只负责分发，不包含具体 handler 实现
```

**理由**：
1. **符合代码组织原则**：相关代码应该放在一起
2. **易于维护**：修改某个功能时只需在一个目录操作
3. **职责清晰**：
   - `loop/` = 纯分发层（路由功能）
   - `node_handler/functional_nodes/` = 实际业务逻辑实现
4. **类比 Web 框架**：
   - `loop/` 相当于 Router（路由层）
   - `node_handler/` 相当于 Controller/Service（业务层）

---

### 决策 2: 为什么使用 `computer-use-gui` 而不是 `gui-operation`？

**问题**：对于都属于 Computer Use 的节点（gui, excel, autocad, word），命名上是否应该有 `computer-use-` 前缀？

**答案**：是的！应该使用 `computer-use-{subtype}` 格式。

**原设计的问题**：
```
❌ gui-operation
❌ excel-operation
❌ autocad-operation
❌ 问题：看不出这些节点的关联性，无法按类别分组
```

**优化后的设计**：
```
✅ computer-use-gui
✅ computer-use-excel
✅ computer-use-autocad
✅ computer-use-word
```

**命名规范**：`{category}-{subcategory}` 格式
- Category: computer-use, flow-control, functional
- Subcategory: gui, excel, condition, loop, python, bash

**优点**：
1. **清晰的类别层级**：一眼就能看出 `computer-use-excel` 属于 Computer Use 类
2. **便于分组**：前端可以根据前缀分组显示（所有 `computer-use-*` 在一组）
3. **易于理解**：命名即文档，见名知意
4. **便于扩展**：添加新的 Computer Use 子类型时，命名规则一致
5. **符合 RESTful 风格**：使用 kebab-case，符合 Web API 命名习惯

**示例 - 前端节点选择器**：
```
节点类型选择
├─ Computer Use
│  ├─ GUI 操作 (computer-use-gui)
│  ├─ Excel 操作 (computer-use-excel)
│  ├─ AutoCAD 操作 (computer-use-autocad)
│  └─ Word 操作 (computer-use-word)
├─ Flow Control
│  ├─ 条件判断 (flow-control-condition)
│  └─ 循环 (flow-control-loop)
└─ Functional Tools
   ├─ Python 脚本 (functional-python)
   └─ Bash 命令 (functional-bash)
```

---

## 问题和答案

### Q1: 旧的 workflows 怎么办？

**A**: 提供迁移脚本和兼容模式：
- 迁移脚本自动转换 `computer-use + action_type` → 新节点类型
- 兼容模式：后端仍接受旧格式，自动转换为新类型

### Q2: 这个改动会影响性能吗？

**A**: 不会，甚至可能更快：
- 消除了 dispatcher 的中间层开销
- 减少了条件判断（不需要检查 action_type）
- Handler 逻辑更简洁，执行更高效

### Q3: Excel/AutoCAD/Word handler 可以复用 GUI 的 Planner 吗？

**A**: 可以！这就是组件化的优势：
```python
# excel_handler.py
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import PlannerFactory

class ExcelHandler(BaseHandler):
    async def handle_node_streaming(self, **kwargs):
        # 复用 GUI 的 Planner
        planner = PlannerFactory.create_planner("teachmode", ...)

        # 使用 Excel 特定的 Executor
        executor = ExcelExecutor()
```

### Q4: 如何保证所有 handler 的接口一致？

**A**: 通过基类强制约束：
- 所有 handler 继承 `BaseHandler`
- `BaseHandler` 定义抽象方法 `handle_node_streaming`
- Python 会在实例化时检查是否实现了所有抽象方法

### Q5: 新架构支持同步模式吗？

**A**: 可以添加同步版本：
```python
class BaseHandler(ABC):
    @abstractmethod
    async def handle_node_streaming(self, **kwargs):
        """异步流式版本"""
        pass

    def handle_node(self, **kwargs):
        """同步版本（可选）"""
        return asyncio.run(self._handle_node_sync(**kwargs))
```

---

## 总结

### 核心改进

这个架构重构方案解决了三个关键问题：

#### 1. 消除双重分发混乱
**之前**：
```
node_type (computer-use) → action_type (gui/excel/autocad/word)
两层分发，逻辑混乱，循环依赖
```

**之后**：
```
node_type (computer-use-gui/computer-use-excel/...)
单层分发，清晰明了，无循环依赖
```

#### 2. 统一代码组织规范
**之前**：
```
❌ 主函数在 loop/node_handlers/
❌ 实际实现在 node_handler/functional_nodes/
❌ 修改时需要跨目录跳转
```

**之后**：
```
✅ 主函数 + 实现都在 node_handler/functional_nodes/{type}/handler.py
✅ 修改时只需在一个目录操作
✅ loop/ 只负责分发（纯路由层）
```

#### 3. 建立清晰的命名规范
**之前**：
```
❌ gui-operation, excel-operation
❌ 看不出类别关系
```

**之后**：
```
✅ computer-use-gui, computer-use-excel
✅ 命名即文档，类别层级清晰
✅ 便于分组和扩展
```

### 架构优势

1. ✅ **单一分发层级**：useit_loop 只负责分发，逻辑清晰
2. ✅ **消除循环依赖**：各 handler 平级、独立，无需 hack 标志
3. ✅ **符合代码规范**：主函数和实现在同一目录（就近原则）
4. ✅ **统一命名规范**：`{category}-{subcategory}` 格式，见名知意
5. ✅ **统一接口规范**：所有 handler 实现 `handle_node_streaming()` 主函数
6. ✅ **易于理解**：一个节点类型 → 一个 handler 模块 → 一个主函数
7. ✅ **易于扩展**：新增节点类型只需 3 步
8. ✅ **支持渐进式迁移**：不影响现有功能，可平滑过渡

### 实施路径

采用 **4 阶段渐进式迁移**，确保不影响现有功能：

1. **阶段 1**：创建新 handler 架构（不影响现有代码）
2. **阶段 2**：useit_loop 支持新旧两种格式（feature flag 控制）
3. **阶段 3**：前端适配新节点类型 + 自动迁移脚本
4. **阶段 4**：清理旧代码，完全切换到新架构

### 长期价值

这是一个**清晰、可维护、可扩展**的架构，为系统的长期发展奠定了坚实基础：

- **新人友好**：架构清晰，容易上手
- **维护成本低**：代码组织合理，修改方便
- **扩展性强**：新增功能遵循统一规范
- **质量保证**：统一的接口和规范，减少错误

这个架构设计经过深思熟虑，充分考虑了代码组织、命名规范、扩展性等多个维度，是一个适合长期发展的技术方案。
