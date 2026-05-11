# Token 用量追踪

## 功能说明

AI_Run 内部的每次 LLM 调用现在都会记录 token 用量。数据按 `task_id` 跨多个 step 累加，通过 `final_result` 返回给 Backend。前端不会看到这些数据。

## 数据流

```
                          ┌─ UnifiedClient.call/stream/call_with_tools()
                          │     (GUI 节点、query decomposer、query extender、loop planner 等)
LLM 调用入口 ─────────────┤
                          │     (通过 ContextVar 自动记录，无需改函数签名)
                          └─ LangChain ChatOpenAI (ToolUsePlanner)
                                (在 ainvoke/astream 之后手动调用 _record_token_usage)
                                        |
                                        v
                          WorkflowTokenTracker.record()   <-- 按 (model, key_source) 分桶累加
                                        |
                                        | (跨 step 累加)
                                        v
                          app.py  两个出口:
                                    1. final_result.content.step_token_usage (仅 node 完成时)
                                    2. internal.step_token_usage (每次 step 都发送) ← 主要路径
                                        |
                                        v
                          Backend ai_run_client.py  从两个事件中提取 → yield _internal_step_token_usage
                                        |
                                        v
                          Backend executor.py  记录日志，不转发给前端
```

## 涉及的文件

### 核心追踪基础设施

| 文件 | 职责 |
|------|------|
| `llm_utils/request_token_tracker.py` | **新建。** Tracker 类 + ContextVar 机制 |
| `llm_utils/unified_client.py` | 每次 `call`/`stream`/`call_with_tools` 后自动记录到 tracker |
| `app.py` | 每次请求绑定 tracker，将数据写入 `final_result` |
| Backend `ai_run_client.py` | 从 `final_result` 中提取 `step_token_usage` |
| Backend `executor.py` | 捕获内部事件，记录日志，`continue`（不转发前端） |

### 已迁移到 UnifiedClient 的节点文件

| 文件 | 改动前 | 改动后 |
|------|--------|-------|
| `tools/web_search/query_decomposer.py` | 直接使用 `AsyncOpenAI` | `UnifiedClient.call()`（自动追踪） |
| `tools/rag/query_extender.py` | 直接使用 `AsyncOpenAI` | `UnifiedClient.call()`（自动追踪） |

### 手动添加追踪的节点文件

| 文件 | 为什么没用 UnifiedClient | 追踪方式 |
|------|-------------------------|----------|
| `tool_use/core/planner_only/planner.py` | 需要 LangChain 的 `bind_tools` + 流式 `tool_call_chunks` + 多轮 `ToolMessage` 历史——UnifiedClient 的 MessageBuilder 不支持这些 | `_record_token_usage()` 从 LangChain 响应的 `usage_metadata` / `response_metadata.token_usage` 中读取数据，手动调用 `tracker.record()` |

### 已使用 UnifiedClient 的节点（无需改动）

| 文件 | 备注 |
|------|------|
| `computer_use/gui_v2/utils/llm_client.py` | 使用 `UnifiedClient`——自动追踪 |
| 所有 `logic_nodes/` | 使用 `call_llm()` / `stream_llm()` / `planner.llm_client`——全部经过 `UnifiedClient` |

## key_source 判定逻辑

每次 LLM 调用会被标记为 `"official"`（官方密钥）或 `"user"`（用户自有密钥）：

```
请求携带:  user_api_keys = {"OPENAI_API_KEY": "sk-xxx", ...}
                                         |
tracker.begin_step(user_api_keys)  -->  _user_key_names = {"OPENAI_API_KEY"}
                                         |
tracker.record(provider="openai")  -->  PROVIDER_KEY_MAP["openai"] = "OPENAI_API_KEY"
                                         |
                                  "OPENAI_API_KEY" 在 _user_key_names 中?
                                    是 -> key_source = "user"
                                    否 -> key_source = "official"
```

## 输出格式

```json
{
  "task_id": "abc-123",
  "step_count": 2,
  "total_call_count": 3,
  "total_input_tokens": 3456,
  "total_output_tokens": 892,
  "total_tokens": 4348,
  "usage_by_model": [
    {
      "model": "gpt-5.2",
      "key_source": "official",
      "input_tokens": 2000,
      "output_tokens": 500,
      "total_tokens": 2500,
      "call_count": 1
    },
    {
      "model": "gemini-3-flash-preview",
      "key_source": "user",
      "input_tokens": 1456,
      "output_tokens": 392,
      "total_tokens": 1848,
      "call_count": 2
    }
  ]
}
```

`usage_by_model` 是一个扁平列表，唯一键 = `(model, key_source)`。同一模型如果在不同 step 分别用了 official 和 user key，会有两条记录。

## 在 SSE 流中的位置

数据通过两种事件传递（都是内部事件，Backend 读取但不转发给前端）：

### 1. `internal.step_token_usage`（主要路径，每次 step 都发送）

```json
{
  "type": "internal.step_token_usage",
  "content": {
    "task_id": "xxx",
    "step_count": 2,
    "total_input_tokens": 3456,
    "usage_by_model": [...]
  }
}
```

这个事件在 `done` 事件之前始终发送，不依赖 `final_loop_result` 是否存在。

### 2. `final_result`（仅在 node 完成时发送）

```json
{
  "type": "final_result",
  "content": {
    "loop_result": {
      "token_usage": { ... }
    },
    "step_token_usage": { ... }
  }
}
```

仅在 `is_node_completed == True` 时发送。不可靠作为唯一来源。

## ContextVar 生命周期

```python
# app.py event_stream() —— 每个 SSE 请求一次

_tracker = get_or_create(task_id)     # 获取或创建（跨 step 持久化）
_tracker_token = set_current(_tracker) # 绑定到当前 async 上下文
_tracker.begin_step(user_api_keys)     # 标记本次 step 哪些是用户密钥

# ... flow_processor.step() 执行，UnifiedClient 通过 ContextVar 自动记录 ...

reset_current(_tracker_token)          # 解绑（在 finally 块中）
# _tracker 本身保留在 _trackers dict 中，供下一个 step 继续累加
```

清理时机：Backend 调用 `DELETE /state-store/task/{task_id}` 时触发 `remove(task_id)`。

## 计费用途

筛选 `usage_by_model` 中 `key_source == "official"` 的条目——这些是使用了我们官方密钥的调用，需要计费。`key_source == "user"` 的调用使用的是用户自有密钥，不计费。

## 并发安全性

- `ContextVar` 原生支持 asyncio——每个协程链看到自己的 tracker
- 不同 `task_id` 的并发请求互相隔离
- `_trackers` dict 是进程级的；多 worker 部署时各 worker 独立追踪
