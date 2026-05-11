# User API Key Management - PRD

> 允许用户提供自己的 API Key，在后端使用用户的 Key 调用 LLM 模型。

## 1. 概述

### 1.1 目标

- 用户可以在前端 Settings 中添加/删除/查看自己的 API Key（OpenAI、Anthropic、Google）
- API Key 使用 Supabase Vault（pgsodium）加密存储，数据库中不存明文
- **用户可以选择使用「官方 API」还是「自己的 Key」**（前端提供选择函数）
- 任务执行时，后端根据用户选择决定使用官方 Key 还是用户 Key
- **后端从 JWT Token 中安全解析用户身份**（不信任前端传的 user_id）
- 前端永远不会回显完整 Key，只显示 `sk-...a1b2` 形式的 hint

### 1.2 涉及的系统

| 层 | 组件 | 路径 |
|---|---|---|
| Frontend | ProfileSettingsDialog | `engineering_agent/frontend/src/features/workspace/settings/` |
| Frontend | apiKeySourceService | `engineering_agent/frontend/src/services/apiKeySourceService.ts` |
| Frontend | useApiKeySource hook | `engineering_agent/frontend/src/hooks/useApiKeySource.ts` |
| Frontend | useChat hook | `engineering_agent/frontend/src/features/chat/hooks/useChat.ts` |
| Backend | Workflow API | `engineering_agent/backend/app/api/v1/endpoints/workflow.py` |
| Backend | AIRunClient | `engineering_agent/backend/app/services/workflow/ai_run_client.py` |
| AI_Run | app.py | `AI_Run/app.py` |
| AI_Run | VLMClient | `AI_Run/useit_ai_run/.../gui_v2/utils/llm_client.py` |
| AI_Run | UnifiedClient | `AI_Run/useit_ai_run/llm_utils/unified_client.py` |
| AI_Run | Adapters | `AI_Run/useit_ai_run/llm_utils/adapters/{openai,claude,gemini}_adapter.py` |
| Database | Supabase | `user_api_keys` 表 + Vault 加密 |

---

## 2. 架构流程图

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           Frontend (React)                             │
│                                                                         │
│  ┌─────────────────────┐    ┌──────────────────────────────────────┐   │
│  │  Settings Dialog     │    │  useChat.ts                          │   │
│  │  "API Keys" Tab      │    │  sendMessage()                      │   │
│  │                      │    │                                      │   │
│  │  [OpenAI]  sk-..ab   │    │  POST /api/v1/workflow               │   │
│  │  [Claude]  sk-..cd   │    │  Header: Authorization: Bearer <jwt> │   │
│  │  [Google]  AI-..ef   │    │  Body: { message, api_key_source }   │   │
│  │                      │    │  (不传 api_keys! 不信任 user_id!)     │   │
│  │  [来源: 官方/自己]    │    │                                      │   │
│  │  apiKeySourceService │    │                                      │   │
│  └──────────┬───────────┘    └─────────────┬────────────────────────┘   │
│             │ CRUD via Supabase             │ Token 认证 + api_key_source│
│             │ (RLS + Vault)                 │                           │
└─────────────┼───────────────────────────────┼───────────────────────────┘
              │                               │
              ▼                               ▼
┌─────────────────────────┐    ┌──────────────────────────────────────┐
│   Supabase Database      │    │  Backend (FastAPI :8001)              │
│                          │◄───│                                      │
│  ┌────────────────────┐ │    │  workflow.py:                         │
│  │  user_api_keys     │ │    │  1. verify_user_token(jwt_token)     │
│  │  ───────────────── │ │    │     → safe_user_id (不信任body)       │
│  │  user_id           │ │    │  2. if api_key_source == 'own':       │
│  │  provider          │ │    │     fetch_user_api_keys(safe_user_id) │
│  │  secret_id (vault) │ │    │     ← SERVICE_ROLE_KEY 调用 RPC      │
│  │  key_hint          │ │    │  3. AIRunClient.stream(api_keys=...) │
│  │                    │ │    └─────────────┬────────────────────────┘
│                          │                  │ HTTP POST with api_keys
│                          │                  │
│                          │                  ▼
│  └────────────────────┘ │    ┌──────────────────────────────────────┐
│                          │    │  AI_Run (FastAPI :8324/8326)          │
│  ┌────────────────────┐ │    │                                      │
│  │  vault.secrets     │ │    │  app.py                              │
│  │  (pgsodium 加密)    │ │    │  → merge(server_keys, user_keys)    │
│  │  ───────────────── │ │    │  → flow_processor.step(api_keys=...) │
│  │  id                │ │    │                                      │
│  │  secret (加密存储)   │ │    │  VLMClient                          │
│  │  key_id (加密密钥)   │ │    │  → _get_api_key_for_model()         │
│  └────────────────────┘ │    │  → UnifiedClient(api_key=...)        │
│                          │    │  → Adapter.call() / .stream()        │
└──────────────────────────┘    └──────────────────────────────────────┘
```

### 2.2 API Key 存储流程（Supabase Vault 加密）

```mermaid
sequenceDiagram
    participant U as User (Browser)
    participant F as Frontend (React)
    participant S as Supabase (Database)
    participant V as Vault (pgsodium)

    U->>F: 输入 API Key (sk-proj-xxxxx)
    F->>F: 提取 key_hint = "sk-...xxxx"
    F->>S: RPC: store_user_api_key(provider, api_key)
    S->>V: vault.create_secret(api_key, name, description)
    V->>V: pgsodium 加密 → 密文存储
    V-->>S: 返回 secret_id (UUID)
    S->>S: INSERT user_api_keys (user_id, provider, secret_id, key_hint)
    S-->>F: 返回 { id, provider, key_hint }
    F-->>U: 显示 "OpenAI: sk-...xxxx ✓"
```

### 2.3 API Key 读取流程（任务执行时 — Token 认证 + 来源选择）

```mermaid
sequenceDiagram
    participant F as Frontend
    participant B as Backend (SERVICE_ROLE)
    participant Auth as Supabase Auth
    participant S as Supabase DB
    participant V as Vault
    participant A as AI_Run

    F->>B: POST /api/v1/workflow<br/>Header: Authorization: Bearer <jwt_token><br/>Body: { message, api_key_source: { default: 'own' } }
    Note over F: 不传 api_keys!<br/>body 中的 user_id 仅向后兼容

    Note over B: 步骤1: 从 Token 安全解析用户身份
    B->>Auth: GET /auth/v1/user (Bearer <jwt_token>)
    Auth->>Auth: 验证 JWT 签名
    Auth-->>B: { id: "user_A_uuid", email: "..." }
    Note over B: safe_user_id = "user_A_uuid"<br/>(即使 body 传了 user_B 也被忽略)

    Note over B: 步骤2: 根据 api_key_source 决策
    alt api_key_source.default == 'own'
        B->>S: RPC: get_user_api_keys_decrypted(safe_user_id)
        Note over B: 使用 SERVICE_ROLE_KEY 调用
        S->>V: SELECT decrypted_secret FROM vault.decrypted_secrets
        V->>V: pgsodium 解密
        V-->>S: 返回明文 API Keys
        S-->>B: { OPENAI_API_KEY: "sk-...", GOOGLE_API_KEY: "AI..." }
    else api_key_source.default == 'official'
        Note over B: 不查用户 Key<br/>AI_Run 将使用服务器默认 Key
    end

    B->>A: POST /step { query, user_api_keys: {...} }
    A->>A: merged = {**server_keys, **user_keys}
    A->>A: VLMClient(api_keys=merged)
    A->>A: UnifiedClient(api_key=selected_key)
    A-->>B: SSE 事件流
    B-->>F: SSE 事件流
    Note over B: Key 从内存释放，不落盘
```

### 2.4 API Key 删除流程

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant S as Supabase
    participant V as Vault

    U->>F: 点击 "删除" OpenAI Key
    F->>S: RPC: delete_user_api_key(key_id)
    S->>S: SELECT secret_id FROM user_api_keys WHERE id = key_id
    S->>V: DELETE FROM vault.secrets WHERE id = secret_id
    V->>V: 密文销毁
    S->>S: DELETE FROM user_api_keys WHERE id = key_id
    S-->>F: { success: true }
    F-->>U: OpenAI Key 已删除
```

### 2.5 API Key 优先级（合并策略 — 含来源选择）

```mermaid
flowchart TD
    A[任务开始] --> AA{api_key_source?}
    AA -->|official| E0[使用服务器默认 Key]
    AA -->|own| AB[从 Vault 获取用户 Key]
    AB --> B{用户有自定义 Key?}
    B -->|是| C[用户 Key 覆盖服务器 Key]
    B -->|否| D{服务器有默认 Key?}
    D -->|是| E[回退到服务器默认 Key]
    D -->|否| F[返回错误: 缺少 API Key]
    C --> G[VLMClient 根据模型选择 Key]
    E --> G
    E0 --> G
    G --> H{模型类型?}
    H -->|gemini/google| I[使用 GOOGLE_API_KEY]
    H -->|claude/anthropic| J[使用 ANTHROPIC_API_KEY]
    H -->|gpt/o1/default| K[使用 OPENAI_API_KEY]
    I --> L[调用 LLM API]
    J --> L
    K --> L
```

---

## 3. 数据库设计

### 3.1 `user_api_keys` 表

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | uuid, PK | 主键，`gen_random_uuid()` |
| `user_id` | uuid, FK → auth.users | 所属用户 |
| `provider` | text, NOT NULL | `openai` / `anthropic` / `google` |
| `secret_id` | uuid, NOT NULL | 引用 `vault.secrets.id` |
| `key_hint` | text, NOT NULL | 展示用，如 `sk-...a1b2` |
| `is_validated` | boolean, DEFAULT false | 是否已验证有效 |
| `created_at` | timestamptz | 创建时间 |
| `updated_at` | timestamptz | 更新时间 |

**约束：**
- `UNIQUE(user_id, provider)` — 每个用户每个 provider 只能有一个 Key
- RLS 策略确保用户只能访问自己的记录

### 3.2 Vault 加密链路

```
用户输入: "sk-proj-abc123def456..."
                │
                ▼
vault.create_secret()
                │
                ▼ pgsodium 加密
┌──────────────────────────────────┐
│  vault.secrets                    │
│  ────────────────────────────── │
│  id:      550e8400-...           │
│  secret:  \x8a3f...  (密文)      │
│  key_id:  (pgsodium 主密钥引用)   │
│  name:    "user_api_key_..."     │
│  description: "openai key for    │
│               user abc-123"      │
└──────────────────────────────────┘
                │
                ▼ pgsodium 解密
vault.decrypted_secrets (VIEW)
                │
                ▼
明文: "sk-proj-abc123def456..."
```

### 3.3 ERD 关系

```
profiles (auth.users)
    │
    │ user_id
    ▼
user_api_keys
    │
    │ secret_id
    ▼
vault.secrets (pgsodium 加密)
```

---

## 4. 各层改动详解

### 4.1 Supabase (Database)

迁移脚本: [`supabase/migrations/20260209_user_api_keys.sql`](../../supabase/migrations/20260209_user_api_keys.sql)
设计参考: [MIGRATION.sql](./MIGRATION.sql)

- 启用 `supabase_vault` 扩展
- 创建 `user_api_keys` 表 + RLS
- 复用已有 `handle_updated_at()` 触发器
- 创建 4 个 RPC 函数（SECURITY DEFINER）：
  - `store_user_api_key(provider, api_key)` — 加密存储（前端可调用）
  - `get_user_api_keys_list()` — 列出 keys（不含明文，前端可调用）
  - `get_user_api_keys_decrypted(user_id)` — 解密获取（**仅 service_role 可调用**）
  - `delete_user_api_key(key_id)` — 删除 key + vault secret（前端可调用）
- 前端通过 `supabase.rpc()` 调用 store/list/delete（不经过 Backend）
- 解密函数仅 Backend（SERVICE_ROLE_KEY）可调用

### 4.2 Frontend

详见 [FRONTEND_CHANGES.md](./FRONTEND_CHANGES.md)

**文件清单：**

| 文件 | 操作 | 说明 |
|------|------|------|
| `src/services/apiKeySourceService.ts` | **新增** | API Key 来源选择服务（纯函数 + 持久化） |
| `src/hooks/useApiKeySource.ts` | **新增** | React Hook 封装 |
| `ProfileSettingsDialog.tsx` | 修改 | 新增 "API Keys" Tab |
| `useChat.ts` | 修改 | 添加 `Authorization` Header + `api_key_source` 到请求体 |
| `i18n/locales/en/settings.json` | 修改 | 新增翻译 key |
| `i18n/locales/zh/settings.json` | 修改 | 新增翻译 key |

### 4.3 Backend (engineering_agent/backend)

详见 [BACKEND_CHANGES.md](./BACKEND_CHANGES.md)

**文件清单：**

| 文件 | 操作 | 说明 |
|------|------|------|
| `workflow.py` | 修改 | Token 认证 + `api_key_source` 解析 + 决策获取用户 Key |
| `user_keys.py` | **新增** | `verify_user_token()` + `fetch_user_api_keys()` |
| `executor.py` | 修改 | 接收 `user_api_keys` 并透传给 AIRunClient |
| `ai_run_client.py` | 修改 | `stream_computer_use_action()` 在请求体中传递 `user_api_keys` |

### 4.4 AI_Run

详见 [AIRUN_CHANGES.md](./AIRUN_CHANGES.md)

**文件清单：**

| 文件 | 操作 | 说明 |
|------|------|------|
| `app.py` | 修改 | 从请求体解析 `user_api_keys`，合并到 `api_keys` |
| `llm_client.py` | 无改动 | VLMClient 已支持 `api_keys` dict |
| `unified_client.py` | 无改动 | UnifiedClient 已支持 `api_key` 参数 |
| `openai_adapter.py` | 无改动 | 已支持 `api_key` 参数 |
| `claude_adapter.py` | 无改动 | 已支持 `api_key` 参数 |
| `gemini_adapter.py` | 无改动 | 已支持 `api_key` 参数 |

> 重点：AI_Run 层的 adapter 代码 **不需要修改**。整个 Key 传递链路已存在，只需在入口处注入用户 Key 即可。

---

## 5. 安全设计

### 5.1 加密与认证

| 层级 | 措施 |
|------|------|
| **认证** | 后端从 `Authorization: Bearer <token>` 解析用户身份，**不信任 body 中的 user_id** |
| **身份验证** | 使用 Supabase Auth API (`/auth/v1/user`) 验证 JWT Token 签名，防止 IDOR 攻击 |
| 存储 | Supabase Vault (pgsodium)，AES-256 加密，Key 不以明文存储 |
| 传输 | HTTPS (TLS 1.2+) |
| 访问控制 | RLS — 用户只能操作自己的 Key |
| 展示 | 前端只展示 `key_hint`（后 4 位），不回显完整 Key |
| 操作 | 所有写操作通过 RPC 函数，避免直接暴露 vault 表 |

### 5.2 Key 生命周期

```
创建 → 加密存储 → 使用(解密→内存→即时销毁) → 删除(密文+记录一并销毁)
```

### 5.3 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| **IDOR 攻击（伪造 user_id）** | **后端从 JWT Token 中解析 user_id，不信任 body 传值** |
| Key 在前端内存中暴露 | **前端永远无法获取解密 Key**（RPC 已禁止 authenticated 角色调用） |
| Key 在后端日志中泄露 | 后端日志只记录 Key 名称（如 `OPENAI_API_KEY`），不记录值 |
| Key 传输被拦截 | 强制 HTTPS，Supabase 默认 TLS；解密 Key 仅在 Backend ↔ AI_Run 内网传输 |
| Supabase 管理员访问 | Vault 加密即使 DB Admin 也无法读取明文 |
| Token 过期/失效 | Supabase Auth 自动处理 Token 刷新；后端验证失败时返回 401 |

---

## 6. 前端 UI 设计

### 6.1 Settings → API Keys Tab

```
┌─────────────────────────────────────────────────────────────────┐
│  Account │ General │ API Keys │ Transactions │ Billing          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  API KEYS                                                       │
│  Provide your own API keys to use your preferred models.        │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  OpenAI                                    sk-...a1b2     │  │
│  │  Added Jan 15, 2026                        [Delete]       │  │
│  ├───────────────────────────────────────────────────────────┤  │
│  │  Anthropic                                 Not set        │  │
│  │                                            [Add Key]      │  │
│  ├───────────────────────────────────────────────────────────┤  │
│  │  Google AI                                 Not set        │  │
│  │                                            [Add Key]      │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌─ Add API Key ───────────────────────────────────────────┐   │
│  │  Provider:  [OpenAI ▾]                                   │   │
│  │  API Key:   [sk-proj-xxxxx...         ]                  │   │
│  │                                                          │   │
│  │                        [Cancel]  [Save Key]              │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ⚠ Your API keys are encrypted and stored securely.            │
│    Keys are only used to run models you select.                │
│    We never share your keys with third parties.                │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 7. 实施步骤

### Phase 1: 数据库 (Day 1)

1. 在 Supabase SQL Editor 中执行 `supabase/migrations/20260209_user_api_keys.sql`
2. 验证 Vault 扩展已启用
3. 验证 RPC 函数可调用（见 MIGRATION.sql 中的验证查询）
4. 验证 RLS 策略生效

### Phase 2: 前端 — API Keys Tab + 来源选择函数 (Day 2)

1. 新增 `apiKeySourceService.ts`：API Key 来源选择纯函数服务
2. 新增 `useApiKeySource.ts`：React Hook 封装
3. 修改 `ProfileSettingsDialog.tsx`，新增 "API Keys" tab
4. 实现 Key CRUD（调用 Supabase RPC：store / list / delete）
5. 修改 `useChat.ts`：
   - 添加 `Authorization: Bearer <token>` Header
   - 添加 `api_key_source` 到请求体
6. 更新 i18n 翻译文件

### Phase 3: Backend Token 认证 + Key 获取 (Day 3)

1. 修改 `workflow.py`：
   - 从 `Authorization` Header 提取 JWT Token
   - 调用 `verify_user_token(token)` 获取 `safe_user_id`
   - 解析 `api_key_source` 决定是否获取用户 Key
2. 新增 `user_keys.py`：
   - `verify_user_token()`：安全解析用户身份
   - `fetch_user_api_keys()`：SERVICE_ROLE_KEY 调用 RPC 获取解密 Key
3. `executor.py`：接收 `user_api_keys` 并透传给 AIRunClient
4. `ai_run_client.py`：在 payload 中包含 `user_api_keys`

### Phase 4: AI_Run 合并 Key (Day 3)

1. `app.py`：从请求体解析 `user_api_keys`
2. 实现合并策略：`{**server_keys, **user_keys}`（用户 Key 优先）

### Phase 5: 测试 (Day 4)

1. 端到端测试：输入 Key → 发起任务 → 验证使用了用户 Key
2. 安全测试：验证 Key 不出现在日志中
3. 边界测试：无效 Key、过期 Key、删除后立即使用

---

## 8. 端到端数据流总览

```
┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐
│ Frontend │    │ Supabase │    │ Backend  │    │ AI_Run   │    │ LLM API  │
│ (React)  │    │ (DB+Auth)│    │ (8001)   │    │ (8326)   │    │ (外部)    │
└────┬─────┘    └────┬─────┘    └────┬─────┘    └────┬─────┘    └────┬─────┘
     │               │               │               │               │
     │ ① 保存 Key    │               │               │               │
     ├──────────────►│               │               │               │
     │  RPC: store   │               │               │               │
     │  _user_api    │               │               │               │
     │  _key()       │               │               │               │
     │               │               │               │               │
     │ ①' 选择来源   │               │               │               │
     │ apiKeySource  │               │               │               │
     │ Service.set   │               │               │               │
     │ ('own')       │               │               │               │
     │ → localStorage│               │               │               │
     │               │               │               │               │
     │ ② POST /workflow               │               │               │
     │   Header: Authorization: Bearer <jwt_token>   │               │
     │   Body: { message,            │               │               │
     │           api_key_source:     │               │               │
     │           { default: 'own' } }│               │               │
     ├───────────────────────────────►│               │               │
     │  (不传 api_keys! Token 认证!) │               │               │
     │               │               │               │               │
     │               │               │ ③ 验证 Token   │               │
     │               │               │ GET /auth/v1/  │               │
     │               │               │ user           │               │
     │               │◄──────────────┤ Bearer <jwt>   │               │
     │               │──────────────►│               │               │
     │               │ {id: user_A}  │               │               │
     │               │               │ safe_user_id   │               │
     │               │               │ = user_A       │               │
     │               │               │               │               │
     │               │               │ ④ 按来源决策   │               │
     │               │               │ if 'own':      │               │
     │               │               │ RPC: get_user  │               │
     │               │               │ _api_keys_     │               │
     │               │               │ decrypted      │               │
     │               │               │ (safe_user_id) │               │
     │               │◄──────────────┤ SERVICE_ROLE   │               │
     │               │──────────────►│               │               │
     │               │ {OPENAI: sk}  │               │               │
     │               │               │               │               │
     │               │               │ ⑤ POST /step  │               │
     │               │               │ { query,       │               │
     │               │               │  user_api_keys}│               │
     │               │               ├──────────────►│               │
     │               │               │               │               │
     │               │               │               │ ⑥ 合并 keys   │
     │               │               │               │ merged = {    │
     │               │               │               │   **server,   │
     │               │               │               │   **user      │
     │               │               │               │ }             │
     │               │               │               │               │
     │               │               │               │ ⑦ 调用 LLM    │
     │               │               │               ├──────────────►│
     │               │               │               │  api_key=user │
     │               │               │               │◄──────────────┤
     │               │               │               │  response     │
     │               │               │◄──────────────┤               │
     │◄──────────────────────────────┤  SSE events   │               │
     │  SSE events   │               │               │               │
     │               │               │               │               │
```
