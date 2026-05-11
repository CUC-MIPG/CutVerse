# 🚀 AI_Run 异步流式集成方案

## 📋 目标

1. **AI_Run 侧**：支持异步流式输出
   - ✅ 先输出思考过程 (reasoning)
   - ✅ 再输出具体操作 (action)
   - ✅ 返回 CUA 格式
   - ✅ 通过 app_async.py (FastAPI) 提供服务

2. **engineering_agent 侧**：重构 CUAAgent
   - ✅ 将 CUAAgent 改为 HTTP 客户端
   - ✅ 调用 AI_Run 服务
   - ✅ 保持相同的接口和输出格式

## 🏗️ 当前架构分析

### AI_Run 现状

```
✅ 已有文件:
├── app_async.py (存在但需要更新)
├── useit_loop_async.py (存在但需要更新)
└── useit_ai_run/gui_agent/actor/
    └── teachmode_actor.py (已支持 CUA 格式)

❌ 缺失文件:
└── streaming_modern_actor.py (已删除，需要重新创建)
```

### engineering_agent 现状

```
现有架构:
cua_agent.py (主入口)
├── OpenAICUA (openai_cua.py)
└── GeminiCUA (gemini_cua.py)

目标架构:
cua_agent.py (改为 HTTP 客户端)
└── 调用 AI_Run 服务 (HTTP)
```

## 🎯 方案设计

### 方案 A：AI_Run 异步流式支持

#### 架构流程

```
Client (engineering_agent)
    ↓ HTTP Request
FastAPI (app_async.py)
    ↓ /generate_action_stream
useit_loop_async()
    ↓ yield events
TeachmodeActorAsync (新创建)
    ↓ 异步流式调用底层 Agent
OpenAI/Gemini Computer Use API
    ↓ 流式响应
TeachmodeActorAsync
    ↓ yield {"type": "reasoning_delta", ...}
    ↓ yield {"type": "thinking", ...}
    ↓ yield {"type": "action", ...}
useit_loop_async()
    ↓ 转发事件
app_async.py
    ↓ SSE 格式
Client
```

#### 事件流格式

```python
# 1. 状态事件
{"type": "status", "content": "Starting workflow"}

# 2. 节点开始
{"type": "node_start", "content": {"node_id": "...", "node_type": "computer-use"}}

# 3. 思考过程 (实时流式)
{"type": "reasoning_delta", "content": "I can see"}
{"type": "reasoning_delta", "content": " a button"}
{"type": "reasoning_delta", "content": " on the screen"}

# 4. 思考摘要
{"type": "reasoning_summary", "content": "I can see a button on the screen."}

# 5. Action (CUA 格式)
{"type": "tool_call", "action": {
    "action_type": "click",
    "button": "left",
    "x": 100,
    "y": 200
}}

# 6. 元数据
{"type": "metadata", "content": {
    "token_usage": {...},
    "cost_usd": 0.024,
    "latency_ms": 1250
}}

# 7. 节点完成
{"type": "node_complete", "content": {...}}

# 8. 完成
{"type": "done"}
```

### 方案 B：engineering_agent 调用 AI_Run

#### 重构 CUAAgent

**旧架构**:
```python
# cua_agent.py
class CUAAgent:
    def __init__(self, provider="gemini"):
        if provider == "openai":
            self.cua_impl = OpenAICUA(...)
        elif provider == "gemini":
            self.cua_impl = GeminiCUA(...)

    async def a_run(...):
        async for event in self.cua_impl.generate_action(...):
            yield event
```

**新架构**:
```python
# cua_agent.py (改为 HTTP 客户端)
class CUAAgent:
    def __init__(self, ai_run_url="http://localhost:8000"):
        self.ai_run_url = ai_run_url

    async def a_run(self, input_text, messages, images=[...], ...):
        """调用 AI_Run 服务并转发事件"""
        # 构造请求
        payload = {
            "task_id": session_id,
            "workflow_id": workflow_id,
            "query": input_text,
            "screenshot": images[0] if images else "",
            "uia_data": {},
            "actor_model": "oai-operator"
        }

        # 调用 AI_Run 流式 API
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.ai_run_url}/generate_action_stream",
                json=payload
            ) as response:
                async for line in response.content:
                    if line.startswith(b"data: "):
                        event = json.loads(line[6:])

                        # 转换事件格式（AI_Run → CUAAgent）
                        yield self._convert_event(event)

    def _convert_event(self, ai_run_event):
        """将 AI_Run 事件转换为 CUAAgent 格式"""
        event_type = ai_run_event.get("type")

        if event_type == "reasoning_delta":
            # AI_Run 格式 → CUAAgent 格式
            return {
                "type": "reasoning_delta",
                "content": ai_run_event["content"]
            }
        elif event_type == "tool_call":
            # Action 已经是 CUA 格式
            return {
                "type": "tool_call",
                "action": ai_run_event["action"]
            }
        # ... 其他事件类型
```

## 📁 需要创建/修改的文件

### AI_Run 侧

#### 1. 创建 `TeachmodeActorAsync`

**文件**: `useit_ai_run/gui_agent/actor/teachmode_actor_async.py`

```python
"""
异步版本的 TeachmodeActor
支持流式输出思考过程和 action
"""
from typing import AsyncGenerator, Dict, Any
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.actor.agents import OAIOperatorAgent
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.actor.action_format_converter import (
    airun_to_cua_format,
    format_action_summary
)

class TeachmodeActorAsync:
    """异步流式 Actor"""

    async def stream_call(
        self,
        model: str,
        instruction: dict,
        screenshot_path: str,
        logging_dir: str,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式调用 Actor

        Yields:
            {"type": "reasoning_delta", "content": "..."}
            {"type": "reasoning_summary", "content": "..."}
            {"type": "tool_call", "action": {...}}  # CUA 格式
            {"type": "metadata", "content": {...}}
            {"type": "complete"}
        """
        # 根据 model 选择对应的 agent
        if model == "oai-operator":
            agent = self.oai_operator_agent

            # 调用底层 agent 的流式 API
            async for event in agent.stream_execute(
                instruction=instruction,
                screenshot_path=screenshot_path,
                logging_dir=logging_dir
            ):
                # 转换并转发事件
                if event["type"] == "reasoning_delta":
                    yield {
                        "type": "reasoning_delta",
                        "content": event["content"]
                    }

                elif event["type"] == "action":
                    # 转换为 CUA 格式
                    cua_action = airun_to_cua_format(event["action"])
                    yield {
                        "type": "tool_call",
                        "action": cua_action
                    }

                elif event["type"] == "complete":
                    yield event
```

#### 2. 修改底层 Agent 支持流式

**文件**: `useit_ai_run/gui_agent/actor/agents/oai_operator_agent.py`

需要添加 `stream_execute` 方法，调用 OpenAI 的流式 API。

#### 3. 更新 `useit_loop_async.py`

```python
async def useit_loop_async(..., teachmode_actor_async: TeachmodeActorAsync):
    # ...

    if current_node_type in COMPUTER_USE_NODE_TYPE:
        # 使用异步流式 Actor
        async for event in teachmode_actor_async.stream_call(
            model=actor_model,
            instruction=instruction,
            screenshot_path=screenshot_path,
            logging_dir=log_folder
        ):
            # 转发事件
            if event["type"] == "reasoning_delta":
                yield {
                    "type": "thinking",  # 或保持 reasoning_delta
                    "content": event["content"]
                }

            elif event["type"] == "tool_call":
                yield {
                    "type": "action",
                    "content": event["action"]
                }

            elif event["type"] == "metadata":
                yield event
```

#### 4. 更新 `app_async.py`

```python
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.actor.teachmode_actor_async import TeachmodeActorAsync

# 初始化异步 Actor
teachmode_actor_async = TeachmodeActorAsync(...)

@app.post("/generate_action_stream")
async def generate_action_stream(request: Request):
    """流式生成 action"""

    async def event_stream():
        async for event in useit_loop_async(
            teachmode_actor_async=teachmode_actor_async,
            ...
        ):
            # 格式化为 SSE
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"}
    )
```

### engineering_agent 侧

#### 1. 重构 `cua_agent.py`

**文件**: `engineering_agent/backend/app/services/agent/cua_agent.py`

```python
"""
CUA Agent - HTTP 客户端版本
调用 AI_Run 服务
"""
import aiohttp
import json
from typing import AsyncGenerator, Dict, Any, List, Optional

class CUAAgent:
    """CUA Agent - 调用 AI_Run 服务"""

    def __init__(
        self,
        ai_run_url: str = "http://localhost:8000",
        provider: str = "gemini",  # 保持接口兼容
        model: Optional[str] = None,
        **kwargs
    ):
        self.ai_run_url = ai_run_url
        self.provider = provider
        self.model_name = model

        # 映射：provider → AI_Run actor_model
        self.provider_to_actor_model = {
            "openai": "oai-operator",
            "gemini": "oai-operator",  # AI_Run 暂时只支持 oai-operator
        }

    async def a_run(
        self,
        input_text: str,
        messages: Optional[List[Dict[str, Any]]] = None,
        system: Optional[str] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        images: Optional[List[str]] = None,
        workflow_id: str = "default-workflow",
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        运行 CUA Agent (通过 AI_Run 服务)

        Yields:
            CUAAgent 格式的事件流
        """
        # 构造 AI_Run 请求
        payload = {
            "task_id": session_id or "default-task",
            "workflow_id": workflow_id,
            "user_id": user_id or "default-user",
            "query": input_text,
            "screenshot": images[0] if images else "",
            "uia_data": {},
            "actor_model": self.provider_to_actor_model.get(self.provider, "oai-operator")
        }

        # 调用 AI_Run 流式 API
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.ai_run_url}/generate_action_stream",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=300)
            ) as response:

                if response.status != 200:
                    error_text = await response.text()
                    yield {
                        "type": "error",
                        "content": f"AI_Run error: {error_text}"
                    }
                    return

                # 读取 SSE 流
                async for line in response.content:
                    line = line.decode('utf-8').strip()

                    if line.startswith("data: "):
                        event_json = line[6:]

                        try:
                            ai_run_event = json.loads(event_json)

                            # 转换事件格式
                            cua_event = self._convert_ai_run_to_cua(ai_run_event)

                            if cua_event:
                                yield cua_event

                            # 检测结束
                            if ai_run_event.get("type") == "done":
                                break

                        except json.JSONDecodeError:
                            continue

    def _convert_ai_run_to_cua(self, ai_run_event: Dict) -> Optional[Dict]:
        """
        将 AI_Run 事件转换为 CUAAgent 格式

        AI_Run 事件:
            {"type": "thinking", "content": "..."}
            {"type": "action", "content": {...}}
            {"type": "metadata", "content": {...}}

        CUAAgent 事件:
            {"type": "reasoning_delta", "content": "..."}
            {"type": "tool_call", "action": {...}}
            {"type": "final", "output": {...}}
        """
        event_type = ai_run_event.get("type")

        if event_type == "thinking" or event_type == "reasoning_delta":
            # 思考过程
            return {
                "type": "reasoning_delta",
                "content": ai_run_event.get("content", "")
            }

        elif event_type == "reasoning_summary":
            # 思考摘要
            return {
                "type": "reasoning_summary",
                "content": ai_run_event.get("content", "")
            }

        elif event_type == "action" or event_type == "tool_call":
            # Action (已经是 CUA 格式)
            return {
                "type": "tool_call",
                "action": ai_run_event.get("content") or ai_run_event.get("action")
            }

        elif event_type == "metadata":
            # 元数据 - 可以选择性转发
            return None  # 或者转换为其他格式

        elif event_type == "workflow_complete":
            # 工作流完成 - 转换为 final 事件
            return {
                "type": "final",
                "output": {
                    "summaries": [],
                    "tool_calls": []
                }
            }

        elif event_type == "done":
            # 结束标记
            return {
                "type": "status",
                "content": "Done"
            }

        elif event_type == "error":
            # 错误
            return {
                "type": "error",
                "content": ai_run_event.get("content", "Unknown error")
            }

        else:
            # 其他事件，选择性转发
            return None

    def set_system_prompt(self, prompt: str):
        """兼容性方法"""
        # AI_Run 不支持自定义 system prompt
        pass
```

#### 2. 保留旧的 CUA 实现作为备份

**文件**: `engineering_agent/backend/app/services/agent/cua_agent_direct.py`

将原来的 `cua_agent.py` 重命名为 `cua_agent_direct.py` 作为备份。

#### 3. 更新导入

在需要使用 CUAAgent 的地方，导入路径保持不变，但内部实现已改为调用 AI_Run。

## 🔄 事件格式映射

| AI_Run 事件 | CUAAgent 事件 | 说明 |
|------------|--------------|------|
| `{"type": "thinking", "content": "..."}` | `{"type": "reasoning_delta", "content": "..."}` | 思考过程 |
| `{"type": "reasoning_summary", "content": "..."}` | `{"type": "reasoning_summary", "content": "..."}` | 思考摘要 |
| `{"type": "action", "content": {...}}` | `{"type": "tool_call", "action": {...}}` | Action |
| `{"type": "metadata", "content": {...}}` | (选择性转发) | 元数据 |
| `{"type": "workflow_complete", ...}` | `{"type": "final", "output": {...}}` | 完成 |
| `{"type": "done"}` | `{"type": "status", "content": "Done"}` | 结束 |

## 🧪 测试流程

### 1. 测试 AI_Run 流式输出

```bash
# 启动 AI_Run
cd AI_Run
python app_async.py

# 测试流式 API
python test_streaming_api.py --mode stream
```

### 2. 测试 engineering_agent 调用

```python
# engineering_agent/test_cua_via_ai_run.py
import asyncio
from app.services.agent.cua_agent import CUAAgent

async def test():
    agent = CUAAgent(ai_run_url="http://localhost:8000")

    async for event in agent.a_run(
        input_text="Click the submit button",
        images=["base64..."],
        session_id="test-session"
    ):
        print(f"Event: {event['type']}")
        if event["type"] == "reasoning_delta":
            print(f"  Thinking: {event['content']}")
        elif event["type"] == "tool_call":
            print(f"  Action: {event['action']}")

asyncio.run(test())
```

## ⚙️ 配置

### AI_Run 配置

```bash
# .env
PORT=8000
ACTOR_PROVIDER=openai
ACTOR_MODEL=computer-use-preview
OPENAI_API_KEY=your_key
```

### engineering_agent 配置

```bash
# .env
AI_RUN_URL=http://localhost:8000
# 或者使用远程服务
# AI_RUN_URL=http://ai-run-server:8000
```

## 📊 架构对比

### 旧架构 (直接调用)

```
engineering_agent
├── CUAAgent
    ├── OpenAICUA → OpenAI API
    └── GeminiCUA → Gemini API
```

### 新架构 (通过 AI_Run)

```
engineering_agent
└── CUAAgent (HTTP Client)
    ↓ HTTP
AI_Run Service
├── TeachmodeActorAsync
    ├── OAI Operator → OpenAI API
    └── (未来) Gemini Agent → Gemini API
```

## ✅ 优势

1. **统一服务** - 所有 Computer Use 逻辑集中在 AI_Run
2. **解耦架构** - engineering_agent 不再直接依赖 OpenAI/Gemini SDK
3. **独立部署** - AI_Run 可以独立部署和扩展
4. **统一监控** - 所有调用都经过 AI_Run，便于监控和日志
5. **灵活切换** - 可以轻松切换底层实现（OpenAI/Gemini/其他）

## 🚀 实施步骤

1. ✅ 创建 `TeachmodeActorAsync`
2. ✅ 修改底层 Agent 支持流式
3. ✅ 更新 `useit_loop_async.py`
4. ✅ 更新 `app_async.py`
5. ✅ 重构 `cua_agent.py` 为 HTTP 客户端
6. ✅ 测试流式输出
7. ✅ 集成测试

你想让我开始实施吗？
