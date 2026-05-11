# Credits（积分）接口文档

## 概述

Credits 是平台的虚拟货币系统，用于支付 AI 服务调用费用。用户可以通过多种方式获取积分，使用平台官方 API Key 时会消耗积分。

---

## 数据结构

### 用户积分余额

存储在 `profiles` 表中：

| 字段 | 类型 | 说明 |
|------|------|------|
| `credits_balance` | numeric | 当前积分余额，默认 0 |
| `last_daily_login_bonus_at` | timestamptz | 上次领取每日登录奖励的时间 |

### 积分交易记录

存储在 `credit_transactions` 表中：

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | uuid | 交易记录 ID |
| `user_id` | uuid | 用户 ID |
| `amount` | numeric | 变动金额（正数为增加，负数为扣除） |
| `type` | text | 交易类型 |
| `description` | text | 交易描述 |
| `reference_id` | uuid | 关联 ID（如 workflow_run_id） |
| `created_at` | timestamptz | 创建时间 |

### 交易类型枚举

| 类型 | 说明 |
|------|------|
| `recharge` | 充值（激活码、购买等） |
| `usage` | 使用消耗 |
| `bonus` | 奖励（注册奖励、每日登录等） |
| `refund` | 退款 |

---

## 积分添加接口

### 1. 激活码激活

通过激活码为用户添加积分。

**接口地址**: `POST /api/v1/auth/activate`

**请求头**:
```
Authorization: Bearer <access_token>
Content-Type: application/json
```

**请求体**:
```json
{
  "code": "ACTIVATION-CODE-HERE"
}
```

**响应示例（成功）**:
```json
{
  "success": true,
  "message": "Account activated successfully",
  "credits_granted": 1000
}
```

**响应示例（失败）**:
```json
{
  "success": false,
  "message": "Invalid or already used activation code",
  "credits_granted": null
}
```

**错误码**:
| HTTP 状态码 | 说明 |
|------------|------|
| 200 | 激活成功 |
| 400 | 激活码无效或已使用 |
| 401 | 未授权 |
| 500 | 服务器错误 |

---

### 2. 每日登录奖励

用户每日首次登录可领取 200 积分奖励。

**调用方式**: Supabase RPC

**函数名**: `claim_daily_login_bonus`

**前端调用示例**:
```typescript
const { data, error } = await supabase.rpc('claim_daily_login_bonus');
```

**响应示例（成功领取）**:
```json
{
  "awarded": 200,
  "balance": 1200,
  "already_claimed": false
}
```

**响应示例（今日已领取）**:
```json
{
  "awarded": 0,
  "balance": 1200,
  "already_claimed": true
}
```

**说明**:
- 每日 UTC 00:00 重置
- 使用行锁防止并发重复领取
- 自动记录交易到 `credit_transactions` 表

---

### 3. 新用户注册奖励

新用户注册时自动获得 1000 积分。

**触发方式**: 自动（通过数据库触发器）

**说明**:
- 在 `auth.users` 表插入新记录时自动触发
- 自动调用 `handle_new_user()` 函数
- 无需前端调用

---

### 4. 手动添加积分（管理员）

管理员可通过后端服务直接添加积分。

**后端调用示例**:
```python
from supabase import create_client

async def add_credits(user_id: str, amount: int, description: str):
    """为用户添加积分"""
    supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
    
    # 1. 获取当前余额
    result = supabase.table('profiles').select('credits_balance').eq('id', user_id).single().execute()
    current_balance = float(result.data.get('credits_balance', 0) or 0)
    
    # 2. 更新余额
    new_balance = current_balance + amount
    supabase.table('profiles').update({
        'credits_balance': new_balance
    }).eq('id', user_id).execute()
    
    # 3. 记录交易
    supabase.table('credit_transactions').insert({
        'user_id': user_id,
        'amount': amount,
        'type': 'recharge',
        'description': description
    }).execute()
    
    return new_balance
```

---

## 积分扣除接口

### 1. AI 服务调用扣费

使用平台官方 API Key 调用 AI 服务时自动扣除积分。

**扣费逻辑**（在 AI 服务调用完成后执行）:

**后端调用示例**:
```python
async def deduct_credits(
    user_id: str, 
    amount: int, 
    description: str,
    reference_id: str = None
):
    """扣除用户积分"""
    supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
    
    # 1. 获取当前余额
    result = supabase.table('profiles').select('credits_balance').eq('id', user_id).single().execute()
    current_balance = float(result.data.get('credits_balance', 0) or 0)
    
    # 2. 检查余额是否充足
    if current_balance < amount:
        raise InsufficientCreditsError("Insufficient credits balance")
    
    # 3. 扣除余额
    new_balance = current_balance - amount
    supabase.table('profiles').update({
        'credits_balance': new_balance
    }).eq('id', user_id).execute()
    
    # 4. 记录交易（金额为负数）
    transaction_data = {
        'user_id': user_id,
        'amount': -amount,  # 负数表示扣除
        'type': 'usage',
        'description': description
    }
    if reference_id:
        transaction_data['reference_id'] = reference_id
    
    supabase.table('credit_transactions').insert(transaction_data).execute()
    
    return new_balance
```

**扣费说明**:
- 仅在使用平台官方 API Key 时扣费
- 使用用户自己的 API Key 不扣费
- 扣费金额根据模型和 token 数计算

---

### 2. 退款

当服务调用失败时，可退还已扣除的积分。

**后端调用示例**:
```python
async def refund_credits(
    user_id: str, 
    amount: int, 
    description: str,
    reference_id: str = None
):
    """退还用户积分"""
    supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
    
    # 1. 获取当前余额
    result = supabase.table('profiles').select('credits_balance').eq('id', user_id).single().execute()
    current_balance = float(result.data.get('credits_balance', 0) or 0)
    
    # 2. 增加余额
    new_balance = current_balance + amount
    supabase.table('profiles').update({
        'credits_balance': new_balance
    }).eq('id', user_id).execute()
    
    # 3. 记录退款交易
    transaction_data = {
        'user_id': user_id,
        'amount': amount,  # 正数表示增加
        'type': 'refund',
        'description': description
    }
    if reference_id:
        transaction_data['reference_id'] = reference_id
    
    supabase.table('credit_transactions').insert(transaction_data).execute()
    
    return new_balance
```

---

## 查询接口

### 1. 查询当前余额

**前端调用示例**:
```typescript
const { data: profile } = await supabase
  .from('profiles')
  .select('credits_balance')
  .eq('id', userId)
  .single();

const balance = Number(profile?.credits_balance ?? 0);
```

---

### 2. 查询交易记录

**前端调用示例**:
```typescript
interface Transaction {
  id: string;
  amount: number;
  type: 'recharge' | 'usage' | 'bonus' | 'refund';
  description: string;
  created_at: string;
  reference_id?: string;
}

const { data: transactions } = await supabase
  .from('credit_transactions')
  .select('*')
  .eq('user_id', userId)
  .order('created_at', { ascending: false })
  .limit(50);
```

**响应示例**:
```json
[
  {
    "id": "uuid-1",
    "user_id": "user-uuid",
    "amount": 200,
    "type": "bonus",
    "description": "Daily login bonus",
    "reference_id": null,
    "created_at": "2026-02-15T08:00:00Z"
  },
  {
    "id": "uuid-2",
    "user_id": "user-uuid",
    "amount": -50,
    "type": "usage",
    "description": "GPT-4 API call",
    "reference_id": "workflow-run-uuid",
    "created_at": "2026-02-15T07:30:00Z"
  }
]
```

---

## 安全说明

1. **客户端权限限制**
   - 客户端无法直接修改 `credits_balance` 字段
   - 所有积分变动必须通过服务端函数或 RPC 处理

2. **RLS 策略**
   - 用户只能查看自己的交易记录
   - 用户只能查看自己的积分余额

3. **并发控制**
   - 每日登录奖励使用行锁防止重复领取
   - 建议在扣费逻辑中也使用事务和行锁

4. **审计日志**
   - 所有积分变动都记录在 `credit_transactions` 表
   - 可追溯每笔交易的来源和去向

---

## 费用计算参考

| 模型 | 单位 | 费用（Credits） |
|------|------|----------------|
| GPT-4 | 1K tokens | 10 |
| GPT-3.5 | 1K tokens | 1 |
| Claude | 1K tokens | 8 |
| 图片生成 | 每张 | 50 |

> 注：具体费率以实际配置为准

---

## 错误处理

### 常见错误

| 错误类型 | 说明 | 处理建议 |
|----------|------|----------|
| `InsufficientCreditsError` | 余额不足 | 提示用户充值 |
| `InvalidActivationCode` | 激活码无效 | 检查激活码是否正确 |
| `AlreadyClaimedToday` | 今日已领取 | 无需处理，正常情况 |

### 错误响应格式

```json
{
  "error": {
    "code": "INSUFFICIENT_CREDITS",
    "message": "Your credits balance is insufficient. Please recharge.",
    "current_balance": 10,
    "required": 50
  }
}
```

---

## 版本历史

| 版本 | 日期 | 变更内容 |
|------|------|----------|
| 1.0 | 2026-02-15 | 初始版本 |
