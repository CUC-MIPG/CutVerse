# 积分不足拦截 — 前端接入指南

## 前端需要做什么

监听 SSE 流中 `type: "error"` 事件的两个新 `error_code`，弹出对应提示。

---

## 两个 error_code

### 1. `INSUFFICIENT_CREDITS` — 工作流未启动

用户发起 workflow 时余额 < 0，Backend 直接拒绝，不调用 AI_Run。

```json
{
  "type": "error",
  "error_code": "INSUFFICIENT_CREDITS",
  "content": "积分不足（当前余额: -50），请充值后再试",
  "credits_balance": -50,
  "recoverable": false,
  "workflow_run_id": "xxx",
  "user_id": "xxx"
}
```

**前端行为**：弹充值弹窗，不显示工作流执行 UI。

### 2. `CREDITS_EXHAUSTED` — 工作流中途停止

执行过程中某个 step 扣费后余额 < -1000，当前 step 正常完成，下一个 step 不再启动。

```json
{
  "type": "error",
  "error_code": "CREDITS_EXHAUSTED",
  "content": "积分已耗尽，工作流已停止。请充值后再试。",
  "recoverable": false,
  "workflow_run_id": "xxx",
  "user_id": "xxx"
}
```

**前端行为**：保留已有聊天内容和截图，在底部弹提示"积分耗尽，请充值"。

---

## 前端判断逻辑（伪代码）

```typescript
// 在 SSE 事件处理中
if (event.type === "error") {
  switch (event.error_code) {
    case "INSUFFICIENT_CREDITS":
      // 工作流未启动，弹充值弹窗
      showRechargeDialog({
        message: event.content,
        balance: event.credits_balance,  // 当前余额
      });
      break;

    case "CREDITS_EXHAUSTED":
      // 工作流中途停止，提示充值
      showToast({
        type: "warning",
        message: event.content,
      });
      break;

    default:
      // 其他错误（截图失败、AI_Run 不可用等），保持现有逻辑
      handleGenericError(event);
  }
}
```

---

## 阈值

| 检查点 | 阈值 | 说明 |
|---|---|---|
| 启动前 | `balance < 0` | 余额为负才拦截，0 也允许启动 |
| Step 间 | `balance < -1000` | 容忍一定透支，保证用户体验 |

---

## 查询接口（可选接入）

如果前端需要主动查询余额（比如在设置页展示），Backend 提供了两个 GET 接口：

### 查余额

```
GET /api/auth/credits/balance
Authorization: Bearer <token>
```

```json
{ "user_id": "xxx", "credits_balance": 850 }
```

### 查交易记录

```
GET /api/auth/credits/transactions?limit=50&offset=0
Authorization: Bearer <token>
```

```json
{
  "user_id": "xxx",
  "total": 5,
  "transactions": [
    {
      "id": "uuid",
      "amount": -22,
      "type": "usage",
      "description": "Run [帮我打开浏览器搜索Python教程] Step #1",
      "reference_id": "workflow-run-uuid",
      "created_at": "2026-02-15T08:30:00Z"
    }
  ]
}
```

---

## Backend 改动文件（仅供参考）

| 文件 | 改动 |
|---|---|
| `backend/app/services/workflow/exceptions.py` | 新增 `InsufficientCreditsError` |
| `backend/app/services/workflow/executor.py` | 启动前检查 + step 间检查 + 扣费后标记 |
| `backend/app/services/workflow/credits.py` | 积分计算 + Supabase 扣费 + 余额查询 |
| `backend/app/api/v1/endpoints/auth.py` | 新增 GET `/auth/credits/balance` 和 `/auth/credits/transactions` |
