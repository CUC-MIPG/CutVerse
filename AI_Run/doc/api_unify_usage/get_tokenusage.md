# Backend 获取 Token Usage 完整流程

## 一句话总结

每次 Backend 调用 AI_Run，AI_Run 都会在 SSE 流末尾返回一个 `internal.step_token_usage` 事件，携带从第一次调用到当前的**累计** token 用量。Backend 提取后记录日志，不传给前端。

---

## 完整数据流

```
┌─────────────────────────────────────────────────────────────────────┐
│  AI_Run 内部（每次 LLM 调用自动记录）                                  │
│                                                                     │
│  UnifiedClient.call/stream/call_with_tools()                        │
│       ↓ 自动通过 ContextVar                                          │
│  WorkflowTokenTracker.record(model, provider, tokens)               │
│       ↓ 按 (model, key_source) 分桶累加                              │
│  _tracker.get_summary()  →  累计数据                                 │
└──────────────────────────────┬──────────────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────────────┐
│  AI_Run app.py  event_stream()                                      │
│                                                                     │
│  每次 step 结束时，在 SSE 流中发送：                                    │
│                                                                     │
│    { "type": "internal.step_token_usage",                           │
│      "content": _tracker.get_summary() }                            │
│                                                                     │
│  发送时机（3 个出口，确保所有场景都覆盖）：                               │
│    ① workflow 完成（node_complete + is_workflow_completed）            │
│       → 先发 token_usage，再发 workflow_complete                      │
│    ② workflow 完成（flow_processor 直接发 workflow_complete）          │
│       → 先发 token_usage，再 yield workflow_complete                  │
│    ③ 普通 step（节点未完成）                                           │
│       → 事件流结束后发 token_usage，再发 done                          │
└──────────────────────────────┬──────────────────────────────────────┘
                               ↓  SSE 流
┌─────────────────────────────────────────────────────────────────────┐
│  Backend ai_run_client.py  stream_computer_use_action()             │
│                                                                     │
│  读取 SSE 流，遇到两种事件都会提取 token usage：                        │
│                                                                     │
│    event_type == "internal.step_token_usage"                        │
│       → 从 event["content"] 提取                                    │
│    event_type == "final_result"                                     │
│       → 从 event["content"]["step_token_usage"] 提取                │
│                                                                     │
│  统一转换为内部事件 yield 给 executor：                                 │
│    { "type": "_internal_step_token_usage",                          │
│      "step_token_usage": { ... } }                                  │
└──────────────────────────────┬──────────────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────────────┐
│  Backend executor.py  _process_one_iteration()                      │
│                                                                     │
│  if evt_type == "_internal_step_token_usage":                       │
│      logger.info(f"[Executor] Token usage: {...}")                  │
│      continue   ← 不传给前端，不传给 workflow.py                      │
│                                                                     │
│  后续计费模块可在此处写入 Supabase                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 为什么要在 workflow_complete 之前发送？

Executor 收到 `workflow_complete` 后会立即 `return`，不再读后续事件。如果 token_usage 在 `workflow_complete` 之后发送，executor 永远看不到。

```
❌ 错误顺序（executor 看不到 token_usage）：
  workflow_complete  →  internal.step_token_usage  →  done
       ↑ executor return，后面的都丢了

✅ 正确顺序（当前实现）：
  internal.step_token_usage  →  workflow_complete  →  done
       ↑ executor 先处理           ↑ 然后 return
```

---

## 三种场景的 SSE 事件顺序

### 场景 1：普通 step（节点未完成，最常见）

```
cua_start → cua_delta... → cua_end → internal.step_token_usage → done
                                            ↑ executor 正常读到
```

### 场景 2：节点完成 + 工作流完成

```
cua_start → ... → node_complete → internal.step_token_usage → workflow_complete → done
                                        ↑ executor 读到              ↑ executor return
```

### 场景 3：节点完成，工作流未完成（继续下一个节点）

```
cua_start → ... → node_complete → internal.step_token_usage → done
                                        ↑ executor 正常读到
```

---

## 累加机制

Tracker 按 `task_id`（= `workflow_run_id`）持久化，跨多次 AI_Run 调用累加。

```
第 1 次调用：token_usage = { total_tokens: 1000, step_count: 1 }
第 2 次调用：token_usage = { total_tokens: 2500, step_count: 2 }  ← 包含第 1 次的
第 3 次调用：token_usage = { total_tokens: 4800, step_count: 3 }  ← 包含前 2 次的
```

**每次收到的都是总量，不是增量。** 最后一次收到的就是整个 workflow 的总用量。

---

## token_usage 数据结构

```json
{
  "task_id": "workflow-run-xxx",
  "step_count": 2,
  "total_call_count": 5,
  "total_input_tokens": 8234,
  "total_output_tokens": 1567,
  "total_tokens": 9801,
  "usage_by_model": [
    {
      "model": "gpt-5.2",
      "key_source": "official",
      "input_tokens": 5000,
      "output_tokens": 1000,
      "total_tokens": 6000,
      "call_count": 2
    },
    {
      "model": "gemini-3-flash-preview",
      "key_source": "user",
      "input_tokens": 3234,
      "output_tokens": 567,
      "total_tokens": 3801,
      "call_count": 3
    }
  ]
}
```

`usage_by_model` 以 `(model, key_source)` 为唯一键。同一模型用了 official 和 user key 会有两条记录。

---

## 计费用法

```python
# 只对使用官方密钥的调用计费
billable = [
    entry for entry in token_usage.get("usage_by_model", [])
    if entry["key_source"] == "official"
]

total_billable_input = sum(e["input_tokens"] for e in billable)
total_billable_output = sum(e["output_tokens"] for e in billable)
```

---

## 涉及的文件

| 文件 | 职责 |
|------|------|
| `AI_Run/useit_ai_run/llm_utils/request_token_tracker.py` | Tracker 核心：ContextVar + 按 task_id 累加 |
| `AI_Run/useit_ai_run/llm_utils/unified_client.py` | 每次 LLM 调用后自动记录到 tracker |
| `AI_Run/app.py` | 绑定 tracker、在 SSE 流中发送 `internal.step_token_usage` |
| `Backend ai_run_client.py` | 从 SSE 流提取 token_usage，yield `_internal_step_token_usage` |
| `Backend executor.py` | 捕获 `_internal_step_token_usage`，记录日志 |
