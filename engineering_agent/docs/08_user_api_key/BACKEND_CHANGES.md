# Backend Changes - User API Key Management

## 概述

Backend 层在此功能中承担 **安全认证 + 获取用户 Key 并透传给 AI_Run** 的职责：

```
Frontend → Backend (Token 认证 → 获取 safe_user_id → 按 api_key_source 决策 → 获取解密 Key) → AI_Run
```

**安全要点**:
1. **不信任前端传的 `user_id`** — 后端从 `Authorization: Bearer <token>` 中解析出可信的 user_id
2. 前端不接触解密后的 Key — Backend 使用 `SERVICE_ROLE_KEY` 调用 Supabase RPC 获取解密 Key
3. 根据前端传递的 `api_key_source`，决定是使用官方 Key 还是用户 Key

---

## 1. 修改 `workflow.py` — Token 认证 + API Key 来源解析

**文件**: `engineering_agent/backend/app/api/v1/endpoints/workflow.py`

### 1.1 新增依赖

```diff
+ from fastapi import APIRouter, HTTPException, Request
+ from app.services.workflow.user_keys import fetch_user_api_keys, verify_user_token
```

### 1.2 新增请求模型字段

```diff
  class WorkflowExecuteRequest(BaseModel):
      """执行工作流请求"""
      message: str = Field(..., description="用户输入")
      workflow_json: Optional[str] = Field(None, description="工作流 JSON 配置（可选）")
      project_id: Optional[str] = Field(None, description="Supabase Project ID（uuid）")
      chat_id: Optional[str] = Field(None, description="Supabase Chat ID（uuid）")
      workflow_id: Optional[str] = Field(None, description="用户选择的 Workflow ID")
      workflow_run_id: Optional[str] = Field(None, description="工作流执行实例 ID")
      user_id: Optional[str] = Field(None, description="用户 ID（向后兼容，后端应以 Token 为准）")
      use_ai_run_cua: bool = Field(False, description="CUA步骤是否使用 AI_Run 后端")
      ai_run_url: Optional[str] = Field(None, description="AI_Run 服务 URL")
      attached_files: Optional[list[AttachedFileInfo]] = Field(None, description="附加的文件/文件夹列表")
+     # API Key 来源选择
+     api_key_source: Optional[dict] = Field(
+         None,
+         description="API Key 来源配置: { default: 'official'|'own', overrides?: { openai?: ..., anthropic?: ..., google?: ... } }"
+     )
```

### 1.3 修改 `execute_workflow()` — 从 Token 解析用户身份

```diff
  @router.post("/workflow")
- async def execute_workflow(request: WorkflowExecuteRequest):
+ async def execute_workflow(request: WorkflowExecuteRequest, raw_request: Request):
      """
      执行工作流
      """
      try:
          workflow_run_id = request.workflow_run_id or str(uuid.uuid4())
-         user_id = request.user_id or "anonymous"
+
+         # ===== 安全认证：从 Token 解析用户身份 =====
+         # 不信任 body 中的 user_id，以 Token 为准
+         auth_header = raw_request.headers.get("Authorization")
+         safe_user_id = None
+         if auth_header and auth_header.startswith("Bearer "):
+             token = auth_header.split(" ", 1)[1]
+             safe_user_id = verify_user_token(token)
+
+         # 如果 Token 验证失败，回退到 body 中的 user_id（向后兼容）
+         # 生产环境建议强制要求 Token 认证
+         user_id = safe_user_id or request.user_id or "anonymous"
+
+         # ===== 根据 api_key_source 决定是否获取用户 Key =====
+         user_api_keys = {}
+         api_key_source = request.api_key_source or {"default": "official"}
+         should_use_own_keys = api_key_source.get("default") == "own"
+
+         if should_use_own_keys and safe_user_id:
+             user_api_keys = fetch_user_api_keys(safe_user_id)
+             logger.info(f"[Workflow] 使用用户自定义 Key: {list(user_api_keys.keys())}")
+         else:
+             logger.info(f"[Workflow] 使用官方 API Key (source={api_key_source.get('default')})")
```

### 1.4 透传 `user_api_keys` 和 `api_key_source` 给 executor

```diff
          async for event in executor.execute(
              workflow_id,
              request.message,
              use_ai_run_cua=request.use_ai_run_cua,
              ai_run_url=request.ai_run_url,
              workflow_run_id=workflow_run_id,
              user_id=user_id,
              interaction_manager=interaction_manager,
              chat_id=request.chat_id,
              project_id=request.project_id,
              attached_files=attached_files_data,
+             user_api_keys=user_api_keys,
+             api_key_source=api_key_source,
          ):
```

---

## 2. 新增 `user_keys.py` — Token 验证 + 用户 Key 获取

**文件**: `engineering_agent/backend/app/services/workflow/user_keys.py`（新文件）

```python
"""
用户认证 + API Keys 获取
- verify_user_token(): 从 Supabase JWT Token 安全解析 user_id
- fetch_user_api_keys(): 通过 SERVICE_ROLE_KEY 调用 Vault 解密
"""
import os
import logging
from typing import Dict, Optional

import requests

logger = logging.getLogger(__name__)


def _get_supabase_url() -> str:
    for name in ("SUPABASE_URL", "SUPABASE_PROJECT_URL"):
        v = os.getenv(name)
        if v and v.strip():
            return v.strip().rstrip("/")
    raise RuntimeError("Missing SUPABASE_URL")


def _get_service_role_key() -> str:
    v = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if v and v.strip():
        return v.strip()
    raise RuntimeError("Missing SUPABASE_SERVICE_ROLE_KEY")


def verify_user_token(token: str) -> Optional[str]:
    """
    使用 Supabase Auth API 验证 JWT Token，返回安全的 user_id。

    原理：
    - Token 由 Supabase 签名，无法伪造
    - 即使前端 body 中传了 user_B，我们通过 Token 拿到的一定是 user_A（真实用户）
    - 这样就防止了 IDOR（Insecure Direct Object Reference）攻击

    Args:
        token: Supabase JWT access_token（来自 Authorization Header）

    Returns:
        user_id (str) 或 None（验证失败时）
    """
    try:
        url = f"{_get_supabase_url()}/auth/v1/user"
        service_key = _get_service_role_key()
        resp = requests.get(
            url,
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {token}",
            },
            timeout=5,
        )
        resp.raise_for_status()
        user_data = resp.json()
        user_id = user_data.get("id")
        if user_id:
            logger.info(f"[Auth] Token 验证成功: user_id={user_id[:8]}...")
            return user_id
        logger.warning("[Auth] Token 验证成功但无 user_id")
        return None
    except Exception as e:
        logger.warning(f"[Auth] Token 验证失败: {e}")
        return None


def fetch_user_api_keys(user_id: str) -> Dict[str, str]:
    """
    使用 SERVICE_ROLE_KEY 调用 Supabase RPC 获取用户解密后的 API Keys。

    安全保障：
    - user_id 来自 verify_user_token()，不可能被伪造
    - 使用 SERVICE_ROLE_KEY 调用 RPC，前端无法直接调用此函数
    - 日志只记录 key 名称，不记录 key 值

    Returns:
        {"OPENAI_API_KEY": "sk-...", "GOOGLE_API_KEY": "AI-..."} 或空 dict
    """
    if not user_id or user_id == "anonymous":
        return {}

    try:
        url = f"{_get_supabase_url()}/rest/v1/rpc/get_user_api_keys_decrypted"
        service_key = _get_service_role_key()
        resp = requests.post(
            url,
            json={"p_user_id": user_id},
            headers={
                "apikey": service_key,
                "Authorization": f"Bearer {service_key}",
                "Content-Type": "application/json",
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict):
            logger.info(f"[UserKeys] 获取到用户 Key: {list(data.keys())}")
            return data
        return {}
    except Exception as e:
        logger.warning(f"[UserKeys] 获取用户 API Keys 失败 (user_id={user_id[:8]}...): {e}")
        return {}
```

> **关键安全设计**:
> - `verify_user_token()` 使用 Supabase Auth API 验证 Token 签名
> - 即使攻击者在 body 中传了别人的 `user_id`，也只能查到自己的 Key
> - 日志绝不记录 key 值，只记录 key 名称

---

## 3. 修改 `executor.py` — 接收并透传用户 Key

**文件**: `engineering_agent/backend/app/services/workflow/executor.py`

### 3.1 导入

```diff
+ from .user_keys import fetch_user_api_keys
```

### 3.2 修改 `execute()` 方法签名

```diff
  async def execute(
      self,
      workflow_id: Optional[str],
      message: str,
      ...
      attached_files: Optional[list] = None,
+     user_api_keys: Optional[Dict[str, str]] = None,
+     api_key_source: Optional[dict] = None,
  ) -> AsyncGenerator:
```

### 3.3 保存用户 Key 到实例

```diff
  # 保存上下文
  self.workflow_id = workflow_id
  self.workflow_run_id = workflow_run_id
  self._interaction_manager = interaction_manager
  self._attached_files = attached_files

+ # 用户自定义 API Keys（已由 workflow.py 根据 api_key_source 决策后传入）
+ self._user_api_keys = user_api_keys or {}
```

### 3.4 透传给 AI_Run

在 `_process_one_iteration()` 中调用 `stream_computer_use_action` 的地方：

```diff
  async for ai_run_event in self.ai_run_client.stream_computer_use_action(
      instruction=user_input,
      screenshot_base64=self.current_screenshot_base64,
      additional_context=additional_context,
      ...
      attached_files=self._attached_files,
+     user_api_keys=self._user_api_keys,
  ):
```

---

## 4. 修改 `ai_run_client.py` — 发送 Key 给 AI_Run

**文件**: `engineering_agent/backend/app/services/workflow/ai_run_client.py`

### 4.1 修改 `stream_computer_use_action()` 签名

```diff
  async def stream_computer_use_action(
      self,
      instruction: str,
      ...
      attached_files: Optional[list] = None,
+     user_api_keys: Optional[Dict[str, str]] = None,
  ) -> AsyncGenerator[Dict[str, Any], None]:
```

### 4.2 将 Key 加入请求体

```diff
  if attached_files:
      payload["attached_files"] = attached_files
+ if user_api_keys:
+     payload["user_api_keys"] = user_api_keys
```

---

## 5. 安全认证流程图

```mermaid
sequenceDiagram
    participant F as Frontend
    participant B as Backend (workflow.py)
    participant S as Supabase Auth
    participant V as Supabase Vault

    F->>B: POST /api/v1/workflow<br/>Header: Authorization: Bearer <token><br/>Body: { message, api_key_source: { default: 'own' } }

    Note over B: 步骤1: 从 Token 解析用户身份（不信任 body.user_id）

    B->>S: GET /auth/v1/user<br/>Authorization: Bearer <token>
    S->>S: 验证 JWT 签名
    S-->>B: { id: "user_A_uuid", email: "..." }

    Note over B: safe_user_id = "user_A_uuid"<br/>（即使 body 传了 user_B，也被忽略）

    Note over B: 步骤2: 根据 api_key_source 决定是否获取用户 Key

    alt api_key_source.default == 'own'
        B->>V: RPC: get_user_api_keys_decrypted(safe_user_id)<br/>使用 SERVICE_ROLE_KEY
        V->>V: pgsodium 解密
        V-->>B: { OPENAI_API_KEY: "sk-user-...", ... }
    else api_key_source.default == 'official'
        Note over B: 不查用户 Key，使用服务器默认
    end

    B->>B: 透传 user_api_keys 给 AI_Run
```

---

## 6. `api_key_source` 决策逻辑

```python
# workflow.py 中的决策逻辑伪代码

api_key_source = request.api_key_source or {"default": "official"}

# 简单模式：全局选择
if api_key_source["default"] == "own":
    # 用户选择了「使用自己的 Key」
    user_api_keys = fetch_user_api_keys(safe_user_id)
    # → 传给 AI_Run，AI_Run 会用 user_keys 覆盖 server_keys
else:
    # 用户选择了「使用官方 API」
    user_api_keys = {}
    # → 不传给 AI_Run，AI_Run 只使用 server_keys

# 高级模式：按 Provider 选择（未来扩展）
# overrides = api_key_source.get("overrides", {})
# if overrides.get("openai") == "own":
#     只获取 OpenAI 的用户 Key
# ...
```

---

## 7. 改动文件清单

| 文件 | 改动量 | 说明 |
|------|--------|------|
| `app/api/v1/endpoints/workflow.py` | ~25 行 | Token 认证 + `api_key_source` 解析 + 透传 |
| `app/services/workflow/user_keys.py` | ~80 行 | **新文件** — `verify_user_token()` + `fetch_user_api_keys()` |
| `app/services/workflow/executor.py` | ~5 行 | 接收 `user_api_keys` + 透传 |
| `app/services/workflow/ai_run_client.py` | ~4 行 | 接收 + 加入 payload |

总计 ~114 行改动（含新文件）。

---

## 8. 安全对比：旧方案 vs 新方案

### 旧方案（不安全）

```python
# ❌ 危险！信任前端传的 user_id
user_id = request.user_id  # body 中的 user_id 可以被篡改
keys = fetch_user_api_keys(user_id)  # 攻击者可以传别人的 user_id 获取 Key
```

### 新方案（安全）

```python
# ✅ 安全！从 Token 中解析 user_id
auth_header = raw_request.headers.get("Authorization")  # "Bearer <token>"
token = auth_header.split(" ", 1)[1]

# 让 Supabase 验证 Token 并返回真正的用户身份
safe_user_id = verify_user_token(token)
# → Token 由 Supabase 签名，无法伪造
# → 即使攻击者在 body 中传了 user_B 的 ID，token 对应的仍然是 user_A

# 使用安全的 user_id 查 Key（不可能查到别人的 Key）
keys = fetch_user_api_keys(safe_user_id)
```
