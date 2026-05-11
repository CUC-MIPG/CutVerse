# AI_Run Changes - User API Key Management

## 概述

AI_Run 是 **实际使用 API Key 调用 LLM** 的层。好消息是，现有架构已经完整支持通过参数传递 API Key，只需在入口处把用户 Key 注入即可。

> **安全说明**: 用户 Key 由 Backend 通过 SERVICE_ROLE_KEY 从 Supabase Vault 解密后，通过 HTTP POST 传给 AI_Run。前端不参与解密过程。

### 现有 Key 传递链（已存在，不需要改）

```
app.py
  api_keys = get_api_keys()                      # 从环境变量
  └→ flow_processor.step(planner_api_keys=api_keys)
       └→ NodeContext.planner_api_keys = api_keys
            └→ create_agent(api_keys=ctx.planner_api_keys)
                 └→ VLMClient(api_keys=api_keys)
                      └→ _get_api_key_for_model(model, api_keys)
                           └→ UnifiedClient(api_key=selected_key)
                                └→ Adapter(api_key=selected_key)
                                     └→ LLM API call
```

**唯一需要改的是 `app.py` 的入口处**：把用户 Key 合并到 `api_keys` 中。

> **注意**: `api_key_source` 的决策逻辑在 Backend 层完成（workflow.py）。
> AI_Run 不需要知道用户选择了「官方」还是「自己的」Key —— Backend 只在用户选择 `'own'` 时才会传递 `user_api_keys`。
> 如果 `user_api_keys` 为空或不存在，AI_Run 自动使用服务器默认 Key。

---

## 1. 修改 `app.py` — 合并用户 API Keys

**文件**: `AI_Run/app.py`

### 1.1 找到 step 端点

在处理 `/step` 请求的地方（大约 line 350-383），目前的代码是：

```python
api_keys = get_api_keys()  # Line 63: 从环境变量获取（模块级）

# ... 在 step 端点内 ...
raw_event_stream = flow_processor.step(
    ...
    planner_api_keys=api_keys,  # 使用模块级的 server keys
    ...
)
```

### 1.2 改动：合并用户 Key

```diff
  # 在 step 端点处理函数中，解析请求体后：

+ # 合并 API Keys：用户 Key 优先于服务器默认 Key
+ effective_api_keys = api_keys.copy()  # 先复制服务器默认 keys
+ user_api_keys = data.get("user_api_keys")
+ if user_api_keys and isinstance(user_api_keys, dict):
+     # 用户 Key 覆盖服务器 Key（同名则用户优先）
+     effective_api_keys.update(user_api_keys)
+     app_logger.logger.info(
+         f"[API Keys] 使用用户自定义 Keys: "
+         f"{[k for k in user_api_keys.keys()]}"  # 只记录 key 名，不记录值
+     )

  raw_event_stream = flow_processor.step(
      ...
-     planner_api_keys=api_keys,
+     planner_api_keys=effective_api_keys,
      ...
  )
```

### 1.3 Key 合并逻辑示意

```python
# 服务器默认 Keys（从环境变量）
server_keys = {
    "OPENAI_API_KEY": "sk-server-xxx",
    "GOOGLE_API_KEY": "AI-server-xxx",
    "CLAUDE_API_KEY": "sk-ant-server-xxx",
}

# 用户自定义 Keys（从前端传递）
user_keys = {
    "OPENAI_API_KEY": "sk-user-abc",
    # 用户只设置了 OpenAI，没设置 Google 和 Claude
}

# 合并结果：用户 Key 覆盖同名的服务器 Key
effective_keys = {**server_keys, **user_keys}
# = {
#     "OPENAI_API_KEY": "sk-user-abc",     ← 用户的
#     "GOOGLE_API_KEY": "AI-server-xxx",    ← 服务器的（用户没设置）
#     "CLAUDE_API_KEY": "sk-ant-server-xxx", ← 服务器的（用户没设置）
# }
```

---

## 2. 下游传递链（不需要改动）

以下组件已经支持 `api_keys` 参数，**零改动**：

### 2.1 VLMClient — `llm_client.py`

```python
# 已有代码，不需要修改
class VLMClient:
    def __init__(self, config, api_keys=None, logger=None):
        api_key = self._get_api_key_for_model(self.config.model, api_keys)
        self._client = UnifiedClient(model=..., api_key=api_key, ...)
```

`_get_api_key_for_model()` 已经实现了按模型类型选择 Key 的逻辑：
- `gemini/google` → `GOOGLE_API_KEY`
- `claude/anthropic` → `ANTHROPIC_API_KEY` 或 `CLAUDE_API_KEY`
- `gpt/o1/default` → `OPENAI_API_KEY`

### 2.2 UnifiedClient — `unified_client.py`

```python
# 已有代码，不需要修改
class UnifiedClient:
    def __init__(self, model, api_key=None, ...):
        self.adapter = self.adapter_class(model=model, api_key=api_key, ...)
```

### 2.3 Adapters — 各适配器

**OpenAI** (`openai_adapter.py`):
```python
# 已有代码
class OpenAIAdapter:
    def __init__(self, model, api_key=None, ...):
        if api_key is None:
            api_key = os.getenv("OPENAI_API_KEY")  # fallback to env
        # 使用 api_key 创建 ChatOpenAI
```

**Claude** (`claude_adapter.py`):
```python
# 已有代码
class ClaudeAdapter:
    def __init__(self, model, api_key=None, ...):
        if api_key is None:
            api_key = os.getenv("ANTHROPIC_API_KEY")  # fallback to env
        # 使用 api_key 创建 ChatAnthropic
```

**Gemini** (`gemini_adapter.py`):
```python
# 已有代码
class GeminiAdapter:
    def __init__(self, model, api_key=None, ...):
        if api_key is None:
            api_key = os.getenv("GOOGLE_API_KEY")  # fallback to env
        # 使用 api_key 创建 ChatGoogleGenerativeAI
```

---

## 3. 安全日志

确保 app.py 中不会将完整的 api key 值打印到日志：

```python
# 好 — 只记录 key 名称
app_logger.logger.info(f"[API Keys] User keys: {list(user_api_keys.keys())}")

# 坏 — 会泄露 key 值！
# app_logger.logger.info(f"[API Keys] User keys: {user_api_keys}")
```

---

## 4. 改动总结

| 文件 | 改动量 | 说明 |
|------|--------|------|
| `app.py` | ~8 行 | 解析 `user_api_keys` + 合并到 `effective_api_keys` |
| `llm_client.py` | 0 行 | 已支持 `api_keys` 参数 |
| `unified_client.py` | 0 行 | 已支持 `api_key` 参数 |
| `openai_adapter.py` | 0 行 | 已支持 `api_key` 参数 |
| `claude_adapter.py` | 0 行 | 已支持 `api_key` 参数 |
| `gemini_adapter.py` | 0 行 | 已支持 `api_key` 参数 |

**AI_Run 层总计仅 ~8 行改动**。现有架构设计得很好，已经预留了 API Key 注入接口。

---

## 5. 验证方式

### 5.1 日志验证

在 `app.py` 中增加临时调试日志（上线后删除）：

```python
if user_api_keys:
    for key_name in user_api_keys:
        hint = user_api_keys[key_name][:3] + "..." + user_api_keys[key_name][-4:]
        app_logger.logger.info(f"[API Keys] Using user key for {key_name}: {hint}")
```

### 5.2 VLMClient 日志

VLMClient 初始化时已有日志：
```
[VLMClient] 初始化完成，模型: gemini-3-flash-preview
```

可以临时在 `_get_api_key_for_model` 中添加：
```python
self.logger.logger.debug(f"[VLMClient] Selected key source for {model}: {'user' if api_keys else 'env'}")
```
