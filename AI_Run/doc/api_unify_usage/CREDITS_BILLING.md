# Token Usage 逐 Step 积分扣费

## 一句话总结

每个 step 结束时，AI_Run 返回本 step 的 **增量** token 用量（`current_step`），Backend 立即按模型费率计算积分并从用户余额扣除。只对 `key_source == "official"` 的调用计费。

---

## 数据流

```
AI_Run  WorkflowTokenTracker
│  begin_step() → 重置 _step_usage
│  record()     → 同时写入 _usage（累计）和 _step_usage（本 step）
│  get_summary() → 返回 { ..., current_step: { 本step增量 } }
│
│  SSE: internal.step_token_usage
▼
Backend  ai_run_client.py
│  提取 → yield { type: "_internal_step_token_usage", step_token_usage: {...} }
▼
Backend  executor.py  _process_one_iteration()
│  收到 _internal_step_token_usage
│  → self._deduct_step_credits(step_token_usage)
▼
Backend  credits.py
│  calculate_credits_from_step()  → 读 current_step.usage_by_model，过滤 official，算积分
│  deduct_credits(user_id, amount, reference_id=workflow_run_id)
│    → GET  profiles?id=eq.{user_id}          (查余额)
│    → PATCH profiles?id=eq.{user_id}          (扣余额)
│    → POST  credit_transactions               (记录交易)
▼
Supabase
  profiles.credits_balance  (按 user_id 扣)
  credit_transactions       (user_id + reference_id=workflow_run_id)
```

---

## 关键设计决策

### 为什么逐 step 扣而不是 workflow 结束一次性扣？

| | 逐 step 扣（当前方案） | workflow 结束扣 |
|---|---|---|
| 中途崩溃 | 已完成的 step 已扣，不丢 | 全丢 |
| 审计粒度 | 每条交易对应一个 step | 一条交易对应整个 workflow |
| 实现复杂度 | 需要 tracker 提供增量 | 只需累计值 |

### tracker 的两层数据

```
get_summary() 返回:
{
  // ---- 累计（整个 workflow）----
  "task_id": "workflow-run-xxx",
  "total_tokens": 4800,
  "usage_by_model": [ ... ],

  // ---- 增量（仅本 step）----
  "current_step": {
    "step_number": 3,
    "total_tokens": 1500,
    "usage_by_model": [
      { "model": "gpt-4o", "key_source": "official", "input_tokens": 1000, "output_tokens": 500, ... }
    ]
  }
}
```

- `usage_by_model`：从 workflow 第一个 step 累加到现在
- `current_step.usage_by_model`：仅本次 step 的增量（`begin_step()` 时重置）
- Backend 用 `current_step` 计费，不会重复扣

### ID 关系

| 字段 | 值 | 用途 |
|---|---|---|
| `task_id` = `workflow_run_id` | tracker 的 key | AI_Run 内部按 workflow 隔离追踪 |
| `user_id` | executor 入参 | 扣 `profiles.credits_balance` |
| `reference_id` | = `workflow_run_id` | `credit_transactions` 中关联回 workflow |

---

## 涉及的文件

| 文件 | 改动 | 职责 |
|---|---|---|
| `AI_Run/.../request_token_tracker.py` | 修改 | 新增 `_step_usage`，`begin_step()` 重置，`record()` 双写，`get_summary()` 输出 `current_step` |
| `Backend/.../credits.py` | **新建** | 费率表 + `calculate_credits_from_step()` + `deduct_credits()` + `get_balance()` |
| `Backend/.../executor.py` | 修改 | 收到 token usage 时调用 `_deduct_step_credits()`，保存 `_user_id` |

---

## 计费规则

### 只对 official key 计费

```python
for entry in current_step["usage_by_model"]:
    if entry["key_source"] != "official":
        continue  # 用户自有 key，不扣费
    # ... 计算积分
```

### 费率表（Credits / 1K tokens）

| 模型前缀 | input | output |
|---|---|---|
| `gpt-4` | 10 | 10 |
| `gpt-4o` | 8 | 8 |
| `gpt-4o-mini` | 2 | 2 |
| `gpt-4.1` | 8 | 8 |
| `gpt-4.1-mini` | 2 | 2 |
| `gpt-4.1-nano` | 1 | 1 |
| `gpt-3.5` | 1 | 1 |
| `claude` | 8 | 8 |
| `claude-sonnet` | 8 | 8 |
| `claude-haiku` | 2 | 2 |
| `gemini-2.5-pro` | 5 | 5 |
| `gemini-2.5-flash` | 2 | 2 |
| `_default` | 5 | 5 |

匹配顺序：精确 → 前缀（从长到短）→ `_default`

### 计算公式

```
credits = ceil( Σ (input_tokens/1000 × rate_input + output_tokens/1000 × rate_output) )
```

向上取整，最小扣 1 credit（有 official 调用时）。

---

## 容错

- 扣费失败（网络/Supabase 异常）**不中断工作流**，只记 error 日志
- 余额不足时扣到 0，记 warning 日志
- 交易记录写入失败时余额已扣，记 warning（eventual consistency）

---

## 示例：3 step workflow 的扣费过程

```
instruction = "帮我打开浏览器搜索Python教程"

Step 1: gpt-4o official, in=2000 out=500
  → credits = ceil(2000/1000×8 + 500/1000×8) = ceil(20) = 20
  → deduct 20, tx: "Run [帮我打开浏览器搜索Python教程] Step #1", ref=workflow-run-abc

Step 2: gemini-2.5-flash user key, in=3000 out=800
  → key_source=user, 不计费
  → credits = 0, 跳过

Step 3: gpt-4o official, in=1500 out=300
  → credits = ceil(1500/1000×8 + 300/1000×8) = ceil(14.4) = 15
  → deduct 15, tx: "Run [帮我打开浏览器搜索Python教程] Step #3", ref=workflow-run-abc

总计扣费: 20 + 0 + 15 = 35 credits
credit_transactions 有 2 条记录（Step 2 跳过）
```
