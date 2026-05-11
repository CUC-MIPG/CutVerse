# AI Run 事件系统设计方案 v2

## 真实架构理解

```
┌─────────────┐       SSE        ┌──────────────────────┐       SSE        ┌─────────────────┐
│   前端      │ ←──────────────── │ Engineering Agent    │ ←──────────────── │   AI Run 服务   │
│             │   (标准事件)      │   后端               │   (所有事件)      │  (FastAPI)      │
└─────────────┘                   │  - executor.py       │                   │  - app_async_   │
                                  │  - ai_run_client.py  │                   │    langchain.py │
                                  └──────────────────────┘                   └─────────────────┘
                                           │                                          │
                                           │ 过滤事件                                 │ 生成事件
                                           │ (只转发schema定义的)                     │ (所有事件)
                                           ↓                                          ↓
                                    前端可见事件                              内部事件 + 前端可见事件
```

## 核心问题

1. **AI Run 服务** (`app_async_langchain.py` 第274-390行)
   - `useit_loop_async_langchain` 直接yield各种事件
   - 事件散落在各层（loop, planner, actor）
   - **问题**：事件定义混乱，没有统一管理

2. **Engineering Agent 后端** (`ai_run_client.py` + `executor.py`)
   - `CUAEventConverter` 只是透传，没有真正过滤
   - **问题**：应该只转发schema定义的事件，但目前是全部转发

## 解决方案

### 阶段1：在 AI Run 服务内部统一事件格式

**目标**：让 `app_async_langchain.py` 输出标准格式的事件

#### 1.1 在 `app_async_langchain.py` 中集成事件系统

```python
# app_async_langchain.py

from useit_ai_run.events import StreamEventManager, EventFilter

@app.post("/generate_action_stream_langchain")
async def generate_action_stream_langchain(request: Request):
    """流式生成action - 使用标准事件格式"""

    async def event_stream():
        """生成 SSE 事件流"""
        try:
            # ===== 修改点1: 创建事件管理器 =====
            stream_manager = StreamEventManager(
                trace_id=data["task_id"]
            )

            # ===== 修改点2: 获取原始事件流 =====
            raw_event_stream = useit_loop_async_langchain(
                flow_processor=flow_processor,
                gui_parser=agent_components["gui_parser"],
                teachmode_actor_async=teachmode_actor_async,
                # ... 其他参数
            )

            # ===== 修改点3: 转换为标准格式 =====
            standard_event_stream = stream_manager.stream_events(raw_event_stream)

            # ===== 修改点4: 不过滤，发送所有事件 =====
            # 注意：这里不使用 EventFilter.filter_for_frontend
            # 因为过滤工作交给 Engineering Agent 后端

            async for event in standard_event_stream:
                # 转为dict并发送
                event_dict = event.dict()
                sse_data = f"data: {json.dumps(event_dict, ensure_ascii=False)}\n\n"
                yield sse_data

            yield "data: {\"type\": \"done\"}\n\n"

        except Exception as e:
            # 错误处理
            error_event = ErrorEvent(content=str(e))
            yield f"data: {json.dumps(error_event.dict())}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )
```

#### 1.2 关键改动点

**原代码** (app_async_langchain.py 第274-324行):
```python
async for event in useit_loop_async_langchain(...):
    # 直接发送原始事件
    sse_data = f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    yield sse_data
```

**新代码**:
```python
# 1. 创建管理器
stream_manager = StreamEventManager(trace_id=task_id)

# 2. 转换为标准事件
raw_stream = useit_loop_async_langchain(...)
standard_stream = stream_manager.stream_events(raw_stream)

# 3. 发送标准事件
async for event in standard_stream:
    sse_data = f"data: {json.dumps(event.dict())}\n\n"
    yield sse_data
```

### 阶段2：在 Engineering Agent 后端过滤事件

**目标**：只转发 schema 定义的前端可见事件

#### 2.1 在 `ai_run_client.py` 中添加过滤

```python
# ai_run_client.py

from useit_ai_run.events import EventFilter

class AIRunClient:
    """AI_Run服务HTTP客户端"""

    async def stream_computer_use_action(
        self,
        instruction: str,
        screenshot_base64: Optional[str] = None,
        # ... 其他参数
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        调用AI_Run的流式CUA端点，并过滤事件
        """
        # ... 构造请求 ...

        try:
            async with self.session.post(url, json=payload) as response:
                # 处理流式响应
                async for line in response.content:
                    # ... 解析SSE ...

                    try:
                        event = json.loads(json_str)

                        # ===== 关键修改：过滤事件 =====
                        # 只转发schema定义的前端可见事件
                        if self._should_forward_to_frontend(event):
                            yield event
                        else:
                            # 内部事件仅记录日志
                            logger.debug(f"[Internal Event] {event.get('type')}")

                    except json.JSONDecodeError as e:
                        logger.warning(f"解析失败: {e}")

        except Exception as e:
            logger.error(f"调用失败: {e}")
            yield {"type": "error", "content": str(e)}

    def _should_forward_to_frontend(self, event: Dict[str, Any]) -> bool:
        """
        判断事件是否应该转发给前端

        根据 message-schema-v4.md 定义：
        - 前端可见：text, client_request, cua_*, error
        - 内部事件：internal.*, node_complete, planner_complete, etc.
        """
        event_type = event.get("type", "")

        # 前端可见的事件类型（来自 schema）
        FRONTEND_EVENTS = {
            "text",
            "client_request",
            "cua_start",
            "cua_delta",
            "cua_update",
            "cua_request",
            "cua_end",
            "error",
            "done",  # 流结束标记
        }

        # 内部事件（不转发给前端）
        if event_type.startswith("internal."):
            return False

        # 其他内部事件
        INTERNAL_EVENTS = {
            "node_complete",
            "planner_complete",
            "actor_complete",
            "flow_control_complete",
            "functional_complete",
            "mcp_complete",
            "tool_complete",
            "config_info",
            "status",
            "metadata",
            "final_result",
        }

        if event_type in INTERNAL_EVENTS:
            return False

        # 只转发前端事件
        return event_type in FRONTEND_EVENTS
```

#### 2.2 更新 `CUAEventConverter`

```python
# ai_run_client.py

class CUAEventConverter:
    """CUA事件格式转换器"""

    # 前端可见事件类型（来自 message-schema-v4.md）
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
    def is_frontend_visible(event: Dict[str, Any]) -> bool:
        """判断事件是否对前端可见"""
        event_type = event.get("type", "")

        # internal.* 开头的都是内部事件
        if event_type.startswith("internal."):
            return False

        return event_type in CUAEventConverter.FRONTEND_VISIBLE_EVENTS

    @staticmethod
    def convert_to_engineering_format(ai_run_event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        转换并过滤事件

        Returns:
            Dict: 前端可见事件
            None: 内部事件（不转发）
        """
        # 过滤内部事件
        if not CUAEventConverter.is_frontend_visible(ai_run_event):
            return None

        # 前端可见事件直接返回（AI Run已经生成标准格式）
        return ai_run_event
```

### 阶段3：更新事件 Adapter 映射

根据你的实际代码，更新事件转换映射：

```python
# useit_ai_run/events/adapter.py

class EventAdapter:
    """事件适配器"""

    @staticmethod
    def convert(raw_event: Dict[str, Any], trace_id: Optional[str] = None) -> Optional[StandardEvent]:
        """转换原始事件为标准格式"""

        event_type = raw_event.get("type")

        # 映射表
        converter_map = {
            # === 前端可见事件（直接映射）===
            "text": EventAdapter._convert_text_event,
            "cua_start": EventAdapter._convert_cua_start_event,
            "cua_delta": EventAdapter._convert_cua_delta_event,
            "cua_update": EventAdapter._convert_cua_update_event,
            "cua_end": EventAdapter._convert_cua_end_event,
            "error": EventAdapter._convert_error_event,

            # === 内部事件（转为 InternalNodeEvent）===
            "node_complete": EventAdapter._convert_node_complete_event,
            "planner_complete": EventAdapter._convert_planner_complete_event,
            "actor_complete": EventAdapter._convert_actor_complete_event,
            "flow_control_complete": EventAdapter._convert_flow_control_complete_event,
            "functional_complete": EventAdapter._convert_functional_complete_event,
            "mcp_complete": EventAdapter._convert_mcp_complete_event,
            "tool_complete": EventAdapter._convert_tool_complete_event,

            # === AI Run 特定事件（转为内部事件）===
            "config_info": EventAdapter._convert_config_info_event,
            "status": EventAdapter._convert_status_event,
            "metadata": EventAdapter._convert_metadata_event,
            "final_result": EventAdapter._convert_final_result_event,
            "done": EventAdapter._convert_done_event,
        }

        converter = converter_map.get(event_type)
        if converter:
            return converter(raw_event, trace_id)
        else:
            logger.debug(f"No converter for event type: {event_type}")
            return None

    # ... 转换方法实现 ...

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
            metadata={"status": raw.get("content", "")},
            trace_id=trace_id
        )
```

## 文件修改清单

### 需要修改的文件

1. ✅ **已创建** - `AI_Run/useit_ai_run/events/`
   - `schemas.py` - 事件Schema定义
   - `adapter.py` - 事件转换适配器
   - `manager.py` - 事件流管理器
   - `filter.py` - 事件过滤器

2. **需要修改** - `AI_Run/app_async_langchain.py`
   - 第241-404行：`event_stream()` 函数
   - 集成 `StreamEventManager`
   - 输出标准格式事件

3. **需要修改** - `engineering_agent/backend/app/services/workflow/ai_run_client.py`
   - 第46-126行：`stream_computer_use_action()` 方法
   - 第166-203行：`CUAEventConverter` 类
   - 添加事件过滤逻辑

4. **可选修改** - `engineering_agent/backend/app/services/workflow/executor.py`
   - 如果需要在 executor 层也做过滤

## 事件流转示意

```
[AI Run 内部]
useit_loop_async_langchain
    ↓ (原始事件)
EventAdapter.convert()
    ↓ (标准事件)
StreamEventManager
    ↓ (所有标准事件)
app_async_langchain.py
    ↓ SSE (所有事件)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[Engineering Agent 后端]
AIRunClient.stream_computer_use_action()
    ↓ (接收所有事件)
_should_forward_to_frontend()
    ↓ (过滤)
executor.py
    ↓ SSE (只有前端可见事件)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[前端]
EventSource
    ↓
接收标准格式的前端可见事件
```

## 优势

1. **职责分离**
   - AI Run 服务：生成标准格式事件（所有事件）
   - Engineering Agent：过滤并转发（只转发前端可见事件）

2. **向后兼容**
   - 通过 Adapter 兼容现有代码
   - 逐步迁移，不影响现有功能

3. **易于维护**
   - 事件定义集中在 `schemas.py`
   - 过滤规则集中在 `ai_run_client.py`
   - 清晰的事件分类（前端/内部）

4. **可观测性**
   - 内部事件记录到日志
   - trace_id 追踪完整请求链路
   - 统计信息监控事件流

## 下一步

1. 修改 `app_async_langchain.py` 集成事件系统
2. 修改 `ai_run_client.py` 添加事件过滤
3. 测试事件流转
4. 逐步迁移各层直接生成标准事件
