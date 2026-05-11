# AI Run 事件系统实施计划

## 核心理解

根据你的架构：

```
前端 ←── Engineering Agent 后端 ←── AI Run 服务
         (executor.py)              (app_async_langchain.py)
         只转发schema事件            生成所有事件
```

**关键点**：
1. ✅ 功能已经实现（除了 `cua_request`）
2. ❌ 问题是事件管理混乱
3. 🎯 目标：统一事件格式，清晰区分前端/内部事件

## 实施步骤

### Step 1: 修改 AI Run 服务 (app_async_langchain.py)

**文件**: `d:\develop\Useit-New\AI_Run\app_async_langchain.py`

#### 修改点 1: 导入事件系统

在文件顶部添加：

```python
# 第27行之后添加
from useit_ai_run.events import StreamEventManager
```

#### 修改点 2: 修改 `event_stream()` 函数

**原代码** (第241-404行):
```python
async def event_stream():
    """生成 SSE 事件流"""
    try:
        # ... 其他代码 ...

        # 直接从 useit_loop_async_langchain 获取事件
        async for event in useit_loop_async_langchain(...):
            events.append(event)

            # 直接发送原始事件
            sse_data = f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            yield sse_data
```

**新代码**:
```python
async def event_stream():
    """生成 SSE 事件流 - 使用标准事件格式"""
    try:
        # ... 其他代码保持不变 ...

        # ===== 新增：创建事件管理器 =====
        stream_manager = StreamEventManager(trace_id=data["task_id"])

        # 获取原始事件流
        raw_event_stream = useit_loop_async_langchain(
            flow_processor=flow_processor,
            gui_parser=agent_components["gui_parser"],
            teachmode_actor_async=teachmode_actor_async,
            planner_model=data.get("planner_model", "gpt-5.2"),
            planner_api_keys=api_keys,
            task_id=data["task_id"],
            query=data["query"],
            screenshot=screenshot_base64,
            screenshot_path=screenshot_path,
            uia_data=data.get("uia_data", {}),
            action_history=action_history,
            log_folder=log_folder,
            history_md=milestone_history_md,
            actor_model=data.get("actor_model", "oai-operator"),
            use_langchain_planners=use_langchain,
        )

        # ===== 新增：转换为标准事件 =====
        standard_event_stream = stream_manager.stream_events(raw_event_stream)

        # 处理标准事件
        async for event in standard_event_stream:
            # 转为dict
            event_dict = event.dict()
            events.append(event_dict)

            # 分类收集（用于统计）
            event_type = event_dict.get("type", "")
            event_role = event_dict.get("role") if hasattr(event, 'role') else event_dict.get("kind")

            if event_type in ["cua_delta", "cua_update"] and event_role == "planner":
                planner_events.append(event_dict)
            elif event_type in ["cua_delta", "cua_update"] and event_role == "actor":
                actor_events.append(event_dict)

            # 发送SSE事件
            sse_data = f"data: {json.dumps(event_dict, ensure_ascii=False)}\n\n"

            # DEBUG: 打印（保留原有逻辑）
            if event_type in ["tool_call", "action", "cua_action", "cua_update", "node_complete", "cua_end"]:
                print(f"[USEIT STREAM] type={event_type}, event={json.dumps(event_dict, ensure_ascii=False)[:500]}")
            elif event_type == "cua_delta":
                reasoning = event_dict.get("reasoning", "")[:50]
                print(f"[USEIT STREAM] type=cua_delta, role={event_role}, reasoning={reasoning}...")

            yield sse_data

            # 检查是否完成（保留原有逻辑）
            if event_type in ["node_complete", "workflow_complete"]:
                # ... 原有的 final_loop_result 构建逻辑 ...
                break

        # ... 后续代码保持不变 ...
```

### Step 2: 修改 Engineering Agent 后端 (ai_run_client.py)

**文件**: `d:\develop\Useit-New\engineering_agent\backend\app\services\workflow\ai_run_client.py`

#### 修改点 1: 添加事件过滤方法

在 `AIRunClient` 类中添加：

```python
class AIRunClient:
    """AI_Run服务HTTP客户端"""

    # 前端可见事件类型（根据 message-schema-v4.md）
    FRONTEND_VISIBLE_EVENTS = {
        "text",
        "client_request",
        "cua_start",
        "cua_delta",
        "cua_update",
        "cua_request",  # 暂未实现，但预留
        "cua_end",
        "error",
    }

    # 内部事件类型（不转发给前端）
    INTERNAL_EVENTS = {
        "config_info",
        "status",
        "metadata",
        "final_result",
        "planner_complete",
        "actor_complete",
        "node_complete",
        "flow_control_complete",
        "functional_complete",
        "mcp_complete",
        "tool_complete",
        "done",  # 流结束标记在 executor 层处理
    }

    def _should_forward_to_frontend(self, event: Dict[str, Any]) -> bool:
        """
        判断事件是否应该转发给前端

        规则：
        1. internal.* 开头的事件 → 不转发
        2. INTERNAL_EVENTS 中的事件 → 不转发
        3. FRONTEND_VISIBLE_EVENTS 中的事件 → 转发
        4. 其他未知事件 → 记录警告并转发（向后兼容）
        """
        event_type = event.get("type", "")

        # internal.* 开头的都是内部事件
        if event_type.startswith("internal."):
            logger.debug(f"[Internal Event] {event_type}")
            return False

        # 已知的内部事件
        if event_type in self.INTERNAL_EVENTS:
            logger.debug(f"[Internal Event] {event_type}")
            return False

        # 前端可见事件
        if event_type in self.FRONTEND_VISIBLE_EVENTS:
            return True

        # 未知事件 - 记录警告
        logger.warning(f"[Unknown Event Type] {event_type} - forwarding to maintain compatibility")
        return True
```

#### 修改点 2: 修改 `stream_computer_use_action()` 方法

**原代码** (第99-118行):
```python
# 处理流式响应
async for line in response.content:
    line = line.decode('utf-8').strip()
    if not line:
        continue

    if line.startswith('data: '):
        json_str = line[6:]
        if not json_str:
            continue

        try:
            event = json.loads(json_str)
            yield event  # 直接yield所有事件
        except json.JSONDecodeError as e:
            logger.warning(f"解析失败: {e}")
```

**新代码**:
```python
# 处理流式响应
async for line in response.content:
    line = line.decode('utf-8').strip()
    if not line:
        continue

    if line.startswith('data: '):
        json_str = line[6:]
        if not json_str:
            continue

        try:
            event = json.loads(json_str)

            # ===== 新增：过滤事件 =====
            if self._should_forward_to_frontend(event):
                # 转发给前端
                yield event
            else:
                # 内部事件仅记录日志（可选）
                pass  # 已在 _should_forward_to_frontend 中记录

        except json.JSONDecodeError as e:
            logger.warning(f"解析失败: {e}")
```

#### 修改点 3: 更新 `CUAEventConverter` 类

**原代码** (第166-203行):
```python
class CUAEventConverter:
    """CUA事件格式转换器"""

    @staticmethod
    def convert_to_engineering_format(ai_run_event: Dict[str, Any]) -> Dict[str, Any]:
        """直接透传"""
        return ai_run_event
```

**新代码**:
```python
class CUAEventConverter:
    """CUA事件格式转换器 - 现在主要用于事件验证"""

    # 前端可见事件类型（与 AIRunClient.FRONTEND_VISIBLE_EVENTS 保持一致）
    FRONTEND_VISIBLE_EVENTS = {
        "text",
        "client_request",
        "cua_start",
        "cua_delta",
        "cua_update",
        "cua_request",
        "cua_end",
        "error",
    }

    @staticmethod
    def convert_to_engineering_format(ai_run_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        透传事件（AI Run 已生成标准格式）

        注意：过滤工作在 AIRunClient 层完成
        """
        return ai_run_event

    @staticmethod
    def is_frontend_visible(event: Dict[str, Any]) -> bool:
        """判断事件是否对前端可见"""
        event_type = event.get("type", "")

        if event_type.startswith("internal."):
            return False

        return event_type in CUAEventConverter.FRONTEND_VISIBLE_EVENTS

    @staticmethod
    def is_planner_event(event: Dict[str, Any]) -> bool:
        """判断是否是planner事件"""
        return (
            event.get("type") == "cua_delta" and
            event.get("kind") == "planner"
        )

    @staticmethod
    def is_actor_event(event: Dict[str, Any]) -> bool:
        """判断是否是actor事件"""
        return event.get("kind") == "actor"
```

### Step 3: 更新事件 Adapter (已创建的文件)

**文件**: `d:\develop\Useit-New\AI_Run\useit_ai_run\events\adapter.py`

需要添加对 AI Run 特定事件的支持：

```python
# 在 EventAdapter 类中添加

@staticmethod
def convert(raw_event: Dict[str, Any], trace_id: Optional[str] = None) -> Optional[StandardEvent]:
    """转换原始事件为标准格式"""

    event_type = raw_event.get("type")

    # ... 现有代码 ...

    converter_map = {
        # 前端可见事件
        "text": EventAdapter._convert_text_event,
        "cua_start": EventAdapter._convert_cua_start_event,
        "cua_delta": EventAdapter._convert_cua_delta_event,
        "cua_update": EventAdapter._convert_cua_update_event,
        "cua_end": EventAdapter._convert_cua_end_event,
        "error": EventAdapter._convert_error_event,

        # 内部事件
        "node_complete": EventAdapter._convert_node_complete_event,
        "planner_complete": EventAdapter._convert_planner_complete_event,
        "tool_call": EventAdapter._convert_tool_call_event,
        "flow_control_complete": EventAdapter._convert_flow_control_complete_event,
        "functional_complete": EventAdapter._convert_functional_complete_event,
        "mcp_complete": EventAdapter._convert_mcp_complete_event,
        "tool_complete": EventAdapter._convert_tool_complete_event,

        # ===== 新增：AI Run 特定事件 =====
        "config_info": EventAdapter._convert_config_info_event,
        "status": EventAdapter._convert_status_event,
        "metadata": EventAdapter._convert_metadata_event,
        "final_result": EventAdapter._convert_final_result_event,
        "done": EventAdapter._convert_done_event,
    }

    # ... 现有代码 ...

# 添加新的转换方法
@staticmethod
def _convert_config_info_event(raw: Dict, trace_id: Optional[str]) -> InternalNodeEvent:
    """转换配置信息事件"""
    return InternalNodeEvent(
        type="internal.config_info",
        metadata=raw.get("content", {}),
        trace_id=trace_id
    )

@staticmethod
def _convert_status_event(raw: Dict, trace_id: Optional[str]) -> InternalNodeEvent:
    """转换状态事件"""
    return InternalNodeEvent(
        type="internal.status",
        metadata={"message": raw.get("content", "")},
        trace_id=trace_id
    )

@staticmethod
def _convert_metadata_event(raw: Dict, trace_id: Optional[str]) -> InternalNodeEvent:
    """转换元数据事件"""
    return InternalNodeEvent(
        type="internal.metadata",
        metadata=raw.get("content", {}),
        trace_id=trace_id
    )

@staticmethod
def _convert_final_result_event(raw: Dict, trace_id: Optional[str]) -> InternalNodeEvent:
    """转换最终结果事件"""
    return InternalNodeEvent(
        type="internal.final_result",
        metadata=raw.get("content", {}),
        trace_id=trace_id
    )

@staticmethod
def _convert_done_event(raw: Dict, trace_id: Optional[str]) -> InternalNodeEvent:
    """转换完成事件"""
    return InternalNodeEvent(
        type="internal.done",
        metadata={},
        trace_id=trace_id
    )
```

## 测试计划

### 1. 单元测试

```bash
cd d:\develop\Useit-New\AI_Run
python examples/event_system_example.py
```

### 2. 集成测试

测试完整流程：

```python
# 测试脚本
import asyncio
import aiohttp

async def test_event_flow():
    """测试事件流"""

    # 1. 调用 AI Run 服务
    async with aiohttp.ClientSession() as session:
        payload = {
            "task_id": "test_001",
            "workflow_id": "test_workflow",
            "query": "测试查询",
            "screenshot": "base64_screenshot",
        }

        async with session.post(
            "http://localhost:8001/generate_action_stream_langchain",
            json=payload
        ) as response:
            print("=== AI Run 服务输出 ===")
            async for line in response.content:
                line = line.decode('utf-8').strip()
                if line.startswith('data: '):
                    event = json.loads(line[6:])
                    print(f"[{event['type']}] {event}")

asyncio.run(test_event_flow())
```

### 3. 前端可见事件验证

确保只有以下事件到达前端：

- ✅ `text` - 文本说明
- ✅ `cua_start` - CUA开始
- ✅ `cua_delta` - 思考过程
- ✅ `cua_update` - 动作更新
- ✅ `cua_end` - CUA结束
- ✅ `error` - 错误
- ❌ `config_info` - 不应该到前端
- ❌ `node_complete` - 不应该到前端
- ❌ `internal.*` - 不应该到前端

## 回滚计划

如果出现问题，可以快速回滚：

1. **AI Run 服务**：注释掉 `StreamEventManager` 相关代码，恢复直接yield
2. **Engineering Agent**：移除 `_should_forward_to_frontend` 调用，恢复透传

## 下一步

1. ✅ 已创建事件系统基础设施
2. ⏭️ 修改 `app_async_langchain.py`
3. ⏭️ 修改 `ai_run_client.py`
4. ⏭️ 测试事件流转
5. ⏭️ 逐步迁移各层直接生成标准事件
