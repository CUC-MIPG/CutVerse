# 用户 API Key 管理 - 实现总结

## 概述

用户可以存储自己的 LLM API Key（OpenAI/Anthropic/Google/Qwen），通过 Supabase Vault 加密保存。在 API Panel 中启用某个运营商后，聊天请求会自动使用用户自己的 Key；未启用的运营商继续使用服务器官方 Key。

## 架构流程

```
                         前端                                     后端                       AI_Run
                         ----                                     ----                       ------

 [API Panel]
   启用 OpenAI    ──┐
   云端 key 提示    │
                   ▼
 [useApiConfig store]  ◄── loadCloudKeys() 挂载时调用
   cloudState: {           (supabase.rpc get_user_api_keys_list)
     openai: {synced,hint}
   }
        │
        ▼
 [useChat.ts] sendMessage()
   │  buildApiKeySourcePayload()
   │  → { default:'own', providers:['openai'] }
   │
   │  body: { message, api_key_source: {...} }
   │  headers: { Authorization: Bearer <JWT> }
   │
   ▼
                    POST /api/v1/workflow ──────────►
                    workflow.py:
                      1. 验证 JWT → safe_user_id
                      2. 获取全部解密 Key
                      3. 按 providers 列表过滤
                      4. 传 user_api_keys 给 executor
                                           ──────────►
                                           AI_Run/app.py:
                                             effective_keys = server_keys.copy()
                                             effective_keys.update(user_api_keys)
                                             → LLM 调用使用用户的 OpenAI Key
```

## 文件修改清单

### 第一阶段：数据库（已部署）

| 文件 | 说明 |
|------|------|
| `supabase/migrations/20260211_user_api_keys.sql` | 表 `user_api_keys` + 4 个 RPC 函数（store/list/get_decrypted/delete） |
| `supabase/migrations/20260211_user_api_vault.create_secret.sql` | **修复**：`store_user_api_key` 改用 `vault.create_secret()` 替代直接 INSERT（修复 `_crypto_aead_det_noncegen` 权限错误） |

### 第二阶段：后端管道（已实现）

| 文件 | 修改内容 |
|------|----------|
| `backend/app/services/workflow/user_keys.py` | **新建** - `verify_user_token(token)` + `fetch_user_api_keys(user_id)` |
| `backend/app/api/v1/endpoints/workflow.py` | JWT 验证、获取用户 Key、**按 providers 列表过滤**、传给 executor |
| `backend/app/services/workflow/executor.py` | 透传 `user_api_keys` 给 `ai_run_client` |
| `backend/app/services/workflow/ai_run_client.py` | 将 `user_api_keys` 加入 AI_Run POST 请求体 |
| `AI_Run/app.py` | 用 `user_api_keys` 覆盖 `api_keys` 后传给 `flow_processor.step()` |

### 第三阶段：设置对话框（已实现）

| 文件 | 修改内容 |
|------|----------|
| `frontend/src/features/workspace/settings/ProfileSettingsDialog.tsx` | API Keys 标签页：通过 `supabase.rpc()` 增删查 Key |
| `frontend/src/hooks/useApiKeySource.ts` | 旧版 hook（保留兼容，不再驱动 Key 选择逻辑） |
| `frontend/src/i18n/locales/{en,zh}/settings.json` | API Keys 标签页的国际化文案 |

### 第四阶段：API Panel 对接（最新）

| 文件 | 修改内容 |
|------|----------|
| `frontend/src/features/workspace/api-panel/hooks/useApiConfig.ts` | 新增 `cloudState`、`syncKeyToCloud()`、`loadCloudKeys()` |
| `frontend/src/features/workspace/api-panel/components/ProviderConfigDialog.tsx` | 保存时同步云端、显示已同步提示、加载状态 |
| `frontend/src/features/workspace/api-panel/components/ProviderItem.tsx` | 云端同步时显示云图标 + key 提示 |
| `frontend/src/features/workspace/api-panel/ApiPanel.tsx` | 挂载时调用 `loadCloudKeys()` |
| `frontend/src/services/apiKeySourceService.ts` | `buildApiKeySourcePayload()` 改为读取 zustand store（不再读 localStorage） |
| `backend/app/api/v1/endpoints/workflow.py` | 按前端传来的 `providers` 列表过滤 `user_api_keys` |

---

## 关键代码位置（调试用）

### 前端：API Panel Store

**文件**：`frontend/src/features/workspace/api-panel/hooks/useApiConfig.ts`

```
cloudState: Record<string, { cloudKeyHint?: string; cloudSynced?: boolean }>
```

- `syncKeyToCloud(providerId, apiKey)` — 约第 59 行：调用 `supabase.rpc('store_user_api_key')`，成功后设 `cloudSynced: true` 并清除本地 `apiKey`
- `loadCloudKeys()` — 约第 87 行：调用 `supabase.rpc('get_user_api_keys_list')`，填充 `cloudState`
- `getEnabledProviders()` — 约第 146 行：将 `cloudSynced` 的运营商也视为已配置（不仅限本地 `apiKey`）

### 前端：Key 来源判定

**文件**：`frontend/src/services/apiKeySourceService.ts`

```ts
buildApiKeySourcePayload()
  → 读取 useApiConfig.getState()
  → 筛选 isEnabled && cloudSynced 的运营商
  → 返回 { default: 'own', providers: ['openai', ...] } 或 undefined
```

### 前端：聊天请求

**文件**：`frontend/src/features/chat/hooks/useChat.ts`

- 约第 648 行：`buildApiKeySourcePayload()` → 加入 `body.api_key_source`
- 约第 677 行：若 payload 存在，添加 `Authorization: Bearer <JWT>` 请求头

### 后端：Key 验证 + 过滤

**文件**：`backend/app/api/v1/endpoints/workflow.py`（约第 195 行）

```
1. 从 Authorization 头提取 JWT
2. verify_user_token(token) → safe_user_id
3. 若 api_key_source.default == 'own'：
     fetch_user_api_keys(safe_user_id) → {"OPENAI_API_KEY": "sk-...", ...}
4. 按 api_key_source.providers 过滤：
     allowed = {p.upper() + "_API_KEY" for p in providers}
     只保留匹配的 Key
5. 将过滤后的 user_api_keys 传给 executor
```

### 后端：Key 获取

**文件**：`backend/app/services/workflow/user_keys.py`

- `verify_user_token(token)` — 调用 Supabase Auth `/auth/v1/user` 验证 JWT
- `fetch_user_api_keys(user_id)` — 用 SERVICE_ROLE_KEY 调用 `rpc/get_user_api_keys_decrypted` 获取解密 Key

### AI_Run：Key 合并

**文件**：`AI_Run/app.py`（约第 367 行）

```python
effective_api_keys = api_keys.copy()          # 服务器 Key
user_api_keys = data.get("user_api_keys")
if user_api_keys:
    effective_api_keys.update(user_api_keys)   # 用户 Key 覆盖
```

---

## 数据库：RPC 函数

| 函数 | 调用方 | 用途 |
|------|--------|------|
| `store_user_api_key(p_provider, p_api_key)` | 前端（authenticated） | 加密存入 Vault，返回 `key_hint` |
| `get_user_api_keys_list()` | 前端（authenticated） | 列出 Key 提示信息（无明文） |
| `get_user_api_keys_decrypted(p_user_id)` | 后端（仅 service_role） | 解密 Key 用于 LLM 调用 |
| `delete_user_api_key(p_key_id)` | 前端（authenticated） | 从 Vault 和表中删除 Key |

### Vault 修复说明

`store_user_api_key` 必须使用 `vault.create_secret()`（而非 `INSERT INTO vault.secrets`），否则会报 `_crypto_aead_det_noncegen` 权限错误。修复见迁移文件 `20260211_user_api_vault.create_secret.sql`。

---

## 运营商 ID → API Key 名称对照

| 前端 Provider ID | 后端 Key 名称 |
|-----------------|---------------|
| `openai` | `OPENAI_API_KEY` |
| `anthropic` | `ANTHROPIC_API_KEY` |
| `google` | `GOOGLE_API_KEY` |
| `qwen` | `QWEN_API_KEY` |

规则：`provider_id.upper() + "_API_KEY"`

---

## 验证清单

1. **存储 Key**：API Panel → 点击 OpenAI → 输入 Key → Save → 出现绿色提示
2. **持久化**：刷新页面 → 提示信息从 Supabase 重新加载
3. **替换 Key**：再次打开对话框 → 输入新 Key → 旧的被替换（upsert）
4. **按运营商生效**：仅启用 OpenAI → 发送聊天 → 后端日志显示 `[API Keys] Using user keys: ['OPENAI_API_KEY']`
5. **混合模式**：启用 OpenAI（用自己的），Anthropic 未启用（用官方的） → 两者各用各的
6. **安全性**：后端通过 JWT 验证身份；body 中的 `user_id` 被 token 解析结果覆盖
7. **回退**：无启用的运营商 → 不发送 `api_key_source` → 全部使用服务器 Key
