# AI_Run 集成说明

本文档说明如何使用新的 AI_Run 后端集成来替换传统的 CUA Agent。

## 概览

新的集成允许 Engineering Agent 使用 AI_Run 服务作为 Computer Use Agent 的后端，而不是直接调用 OpenAI 或 Gemini API。这提供了以下优势：

- **统一的流式输出**：使用 LangChain + LangGraph 的统一事件格式
- **更好的性能**：AI_Run 已经优化的 planner/actor 架构
- **新的 CUA 事件格式**：支持角色分离（planner/actor）的事件流

## 架构组件

### 1. AIRunClient
位于 `app/services/workflow/ai_run_client.py`

- 负责与 AI_Run 服务的 HTTP 通信
- 支持异步流式请求
- 自动处理连接管理和错误重试

### 2. CUAEventConverter  
位于 `app/services/workflow/ai_run_client.py`

- 将 AI_Run 的 CUA 事件格式转换为 Engineering Agent 兼容格式
- 支持角色分离事件的转换
- 维持向后兼容性

### 3. 增强的 CUAAgent
位于 `app/services/agent/cua_agent.py`

- 支持双模式：传统模式（OpenAI/Gemini）和 AI_Run 模式
- 自动选择合适的后端
- 统一的 API 接口

## 新的端点

### `/chat/computer-use` 
位于 `app/api/v1/endpoints/workflow.py`

Computer Use Agent 专用端点，使用 AI_Run 作为后端。

#### 请求格式：
```json
{
    "instruction": "用户指令",
    "screenshot_base64": "截图的base64编码（可选）",
    "session_id": "会话ID（可选）", 
    "user_id": "用户ID（可选）",
    "use_ai_run": true,
    "provider": "ai_run",
    "ai_run_url": "http://localhost:8001"
}
```

#### 响应格式：
流式 NDJSON，每行一个事件：
```json
{"type": "cua_start", "cuaId": "cua_12345678", "step": 1, "title": "Processing action"}
{"type": "cua_delta", "cuaId": "cua_12345678", "reasoning": "分析中...", "role": "planner"}
{"type": "cua_action", "cuaId": "cua_12345678", "action": {...}, "role": "actor"}
{"type": "cua_complete", "cuaId": "cua_12345678", "result": {...}}
```

## 使用方法

### 1. 启动 AI_Run 服务
确保 AI_Run 服务在 `http://localhost:8001` 运行：

```bash
cd /home/ubuntu/workspace/gxw/useit-new/AI_Run
python app_async_langchain.py
```

### 2. 使用 AI_Run 模式的 CUA Agent

```python
from app.services.agent.cua_agent import CUAAgent

# 创建 AI_Run 模式的 CUA Agent
cua_agent = CUAAgent(
    provider="ai_run",           # 或 use_ai_run=True
    ai_run_url="http://localhost:8001"
)

# 使用方法与传统模式相同
async for event in cua_agent.a_run(
    input_text="点击屏幕上的按钮",
    images=[screenshot_base64],
    session_id="test-session"
):
    print(event)
```

### 3. 直接调用新端点

```bash
curl -X POST "http://localhost:8000/api/v1/chat/computer-use" \
  -H "Content-Type: application/json" \
  -d '{
    "instruction": "打开浏览器并访问 google.com",
    "use_ai_run": true,
    "ai_run_url": "http://localhost:8001"
  }'
```

## 事件格式对比

### AI_Run 原始格式：
```json
{
  "type": "cua_delta",
  "cuaId": "cua_12345678",
  "reasoning": "正在分析截图...",
  "role": "planner"
}
```

### Engineering Agent 兼容格式：
```json
{
  "type": "cua_thinking",
  "cuaId": "cua_12345678", 
  "content": "正在分析截图...",
  "role": "planner"
}
```

## 配置选项

### 环境变量：
- `AI_RUN_URL`: AI_Run 服务地址（默认: http://localhost:8001）
- `AI_RUN_TIMEOUT`: 请求超时时间（默认: 30秒）

### CUAAgent 参数：
- `use_ai_run`: 是否使用 AI_Run 模式
- `ai_run_url`: AI_Run 服务地址
- `provider`: 提供商（"ai_run" 自动启用 AI_Run 模式）

## 向后兼容性

现有的 CUA Agent 调用代码无需修改，只需在创建时指定 `use_ai_run=True` 即可切换到新的后端：

```python
# 旧代码（仍然工作）
cua_agent = CUAAgent(provider="openai")

# 新代码（使用 AI_Run）
cua_agent = CUAAgent(provider="ai_run")
# 或
cua_agent = CUAAgent(provider="openai", use_ai_run=True)
```

## 故障排除

### 1. AI_Run 服务连接失败
检查 AI_Run 服务是否正常运行：
```bash
curl http://localhost:8001/health
```

### 2. 事件格式错误
检查 AI_Run 服务是否使用了最新的 LangChain 版本和新的事件格式。

### 3. 截图问题
确保前端正确发送 base64 编码的截图，或者使用交互管理器请求截图。

## 性能优化建议

1. **连接复用**：AIRunClient 使用连接池自动管理 HTTP 连接
2. **超时设置**：根据任务复杂度调整超时时间  
3. **错误重试**：AIRunClient 内置基本的错误重试机制
4. **流式处理**：使用流式响应避免内存积累