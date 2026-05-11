# Frontend Changes - User API Key Management

> **核心原则**: 前端只做 API Key 的 CRUD（存储/列表/删除），通过 `supabase.rpc()` 直接与 Supabase 交互。
> **前端永远无法获取解密后的 Key**。解密只在 Backend（SERVICE_ROLE_KEY）执行任务时发生。

## 1. 修改 `ProfileSettingsDialog.tsx`

### 1.1 新增 Tab 定义

```diff
- type SettingsTab = 'account' | 'general' | 'transactions' | 'billing';
+ type SettingsTab = 'account' | 'general' | 'apikeys' | 'transactions' | 'billing';
```

```diff
+ import { Key } from 'lucide-react';
```

```diff
  const tabs = [
    { id: 'account', label: t('settings.tabs.account'), icon: User },
    { id: 'general', label: t('settings.tabs.general'), icon: Settings },
+   { id: 'apikeys', label: t('settings.tabs.apiKeys'), icon: Key },
    { id: 'transactions', label: t('settings.tabs.transactions'), icon: Activity },
    { id: 'billing', label: t('settings.tabs.billing'), icon: CreditCard },
  ] as const;
```

### 1.2 新增 State 和接口

```typescript
// API Key 类型定义
interface UserApiKey {
  id: string;
  provider: 'openai' | 'anthropic' | 'google';
  key_hint: string;
  is_validated: boolean;
  created_at: string;
  updated_at: string;
}

type ApiProvider = 'openai' | 'anthropic' | 'google';

const PROVIDER_LABELS: Record<ApiProvider, string> = {
  openai: 'OpenAI',
  anthropic: 'Anthropic',
  google: 'Google AI',
};

// --- 在组件内部 ---

// API Keys State
const [apiKeys, setApiKeys] = useState<UserApiKey[]>([]);
const [isLoadingApiKeys, setIsLoadingApiKeys] = useState(false);
const [showAddKeyForm, setShowAddKeyForm] = useState(false);
const [newKeyProvider, setNewKeyProvider] = useState<ApiProvider>('openai');
const [newKeyValue, setNewKeyValue] = useState('');
const [isSavingKey, setIsSavingKey] = useState(false);
const [isDeletingKey, setIsDeletingKey] = useState<string | null>(null);
const [apiKeyError, setApiKeyError] = useState<string | null>(null);
```

### 1.3 API Keys 数据加载

```typescript
// 当切换到 apikeys tab 时加载
useEffect(() => {
  if (activeTab === 'apikeys' && user) {
    loadApiKeys();
  }
}, [activeTab, user]);

const loadApiKeys = async () => {
  setIsLoadingApiKeys(true);
  setApiKeyError(null);
  try {
    const { data, error } = await supabase.rpc('get_user_api_keys_list');
    if (error) throw error;
    setApiKeys(data as UserApiKey[]);
  } catch (err: any) {
    console.error('Failed to load API keys:', err);
    setApiKeyError('Failed to load API keys');
  } finally {
    setIsLoadingApiKeys(false);
  }
};
```

### 1.4 保存 API Key

```typescript
const handleSaveApiKey = async () => {
  if (!newKeyValue.trim() || !user) return;

  setIsSavingKey(true);
  setApiKeyError(null);

  try {
    const { data, error } = await supabase.rpc('store_user_api_key', {
      p_provider: newKeyProvider,
      p_api_key: newKeyValue.trim(),
    });

    if (error) throw error;

    // 刷新列表
    await loadApiKeys();

    // 重置表单
    setNewKeyValue('');
    setShowAddKeyForm(false);
  } catch (err: any) {
    console.error('Failed to save API key:', err);
    setApiKeyError(err.message || 'Failed to save API key');
  } finally {
    setIsSavingKey(false);
  }
};
```

### 1.5 删除 API Key

```typescript
const handleDeleteApiKey = async (keyId: string) => {
  setIsDeletingKey(keyId);
  setApiKeyError(null);

  try {
    const { data, error } = await supabase.rpc('delete_user_api_key', {
      p_key_id: keyId,
    });

    if (error) throw error;

    // 刷新列表
    await loadApiKeys();
  } catch (err: any) {
    console.error('Failed to delete API key:', err);
    setApiKeyError(err.message || 'Failed to delete API key');
  } finally {
    setIsDeletingKey(null);
  }
};
```

### 1.6 API Keys Tab JSX

```tsx
{activeTab === 'apikeys' && (
  <div className="p-8 max-w-2xl mx-auto w-full min-h-full flex flex-col">
    {/* Header */}
    <div className="mb-6">
      <p className="text-sm text-black/60 dark:text-white/60">
        {t('settings.apiKeys.description')}
      </p>
    </div>

    {/* Error Banner */}
    {apiKeyError && (
      <div className="mb-4 p-3 bg-red-50 dark:bg-red-500/10 border border-red-100 dark:border-red-500/20 rounded-sm text-xs text-red-600 dark:text-red-400 flex items-center gap-2 font-medium">
        <span className="block w-1.5 h-1.5 rounded-sm bg-red-500" />
        {apiKeyError}
      </div>
    )}

    {/* Loading */}
    {isLoadingApiKeys ? (
      <div className="flex-1 flex items-center justify-center">
        <Loader2 className="w-6 h-6 animate-spin text-black/40 dark:text-white/40" />
      </div>
    ) : (
      <div className="space-y-3">
        {/* Provider List */}
        {(['openai', 'anthropic', 'google'] as ApiProvider[]).map((provider) => {
          const existingKey = apiKeys.find((k) => k.provider === provider);
          return (
            <div
              key={provider}
              className="flex items-center justify-between p-4 border border-black/10 dark:border-white/10 rounded-sm bg-neutral-50/50 dark:bg-white/5"
            >
              <div className="flex flex-col gap-1">
                <span className="text-sm font-bold text-black/80 dark:text-white/80">
                  {PROVIDER_LABELS[provider]}
                </span>
                {existingKey ? (
                  <span className="text-xs text-black/40 dark:text-white/40 font-mono">
                    {existingKey.key_hint} &middot; {t('settings.apiKeys.addedOn')}{' '}
                    {new Date(existingKey.created_at).toLocaleDateString()}
                  </span>
                ) : (
                  <span className="text-xs text-black/30 dark:text-white/30">
                    {t('settings.apiKeys.notSet')}
                  </span>
                )}
              </div>
              <div>
                {existingKey ? (
                  <button
                    onClick={() => handleDeleteApiKey(existingKey.id)}
                    disabled={isDeletingKey === existingKey.id}
                    className="px-3 py-1.5 text-xs font-bold text-red-600/80 dark:text-red-400/80 hover:text-red-700 dark:hover:text-red-300 hover:bg-red-50 dark:hover:bg-red-500/10 rounded-sm transition-colors disabled:opacity-50"
                  >
                    {isDeletingKey === existingKey.id ? (
                      <Loader2 className="w-3 h-3 animate-spin" />
                    ) : (
                      t('settings.apiKeys.delete')
                    )}
                  </button>
                ) : (
                  <button
                    onClick={() => {
                      setNewKeyProvider(provider);
                      setShowAddKeyForm(true);
                      setNewKeyValue('');
                    }}
                    className="px-3 py-1.5 text-xs font-bold text-black/60 dark:text-white/60 hover:text-black dark:hover:text-white hover:bg-black/5 dark:hover:bg-white/5 border border-black/10 dark:border-white/10 rounded-sm transition-colors"
                  >
                    {t('settings.apiKeys.addKey')}
                  </button>
                )}
              </div>
            </div>
          );
        })}

        {/* Add Key Form (Inline) */}
        {showAddKeyForm && (
          <div className="mt-4 p-4 border border-black/10 dark:border-white/10 rounded-sm bg-white dark:bg-white/5">
            <div className="flex flex-col gap-3">
              <div className="flex items-center gap-2">
                <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide w-20">
                  {t('settings.apiKeys.provider')}
                </label>
                <div className="relative flex-1">
                  <select
                    value={newKeyProvider}
                    onChange={(e) => setNewKeyProvider(e.target.value as ApiProvider)}
                    className="w-full pl-3 pr-8 py-1.5 bg-[#FAF9F6] dark:bg-white/5 border border-black/15 dark:border-white/15 rounded-sm text-sm font-medium text-black dark:text-white appearance-none focus:outline-none"
                  >
                    {(['openai', 'anthropic', 'google'] as ApiProvider[])
                      .filter((p) => !apiKeys.find((k) => k.provider === p))
                      .map((p) => (
                        <option key={p} value={p}>{PROVIDER_LABELS[p]}</option>
                      ))}
                  </select>
                  <ChevronDown className="absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-black/40 dark:text-white/40 pointer-events-none" />
                </div>
              </div>
              <div className="flex items-center gap-2">
                <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide w-20">
                  {t('settings.apiKeys.apiKey')}
                </label>
                <input
                  type="password"
                  value={newKeyValue}
                  onChange={(e) => setNewKeyValue(e.target.value)}
                  placeholder={t('settings.apiKeys.placeholder')}
                  className="flex-1 px-3 py-1.5 bg-[#FAF9F6] dark:bg-white/5 border border-black/15 dark:border-white/15 rounded-sm text-sm font-mono text-black dark:text-white placeholder:text-black/30 dark:placeholder:text-white/30 focus:outline-none focus:border-black/40 dark:focus:border-white/40"
                />
              </div>
              <div className="flex justify-end gap-2 pt-1">
                <button
                  onClick={() => {
                    setShowAddKeyForm(false);
                    setNewKeyValue('');
                  }}
                  className="px-3 py-1.5 text-xs font-bold text-black/60 dark:text-white/60 hover:text-black dark:hover:text-white rounded-sm transition-colors"
                >
                  {t('settings.apiKeys.cancel')}
                </button>
                <button
                  onClick={handleSaveApiKey}
                  disabled={!newKeyValue.trim() || isSavingKey}
                  className="flex items-center gap-1.5 px-4 py-1.5 bg-black dark:bg-white text-white dark:text-black text-xs font-bold rounded-sm hover:bg-black/80 dark:hover:bg-white/90 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {isSavingKey && <Loader2 className="w-3 h-3 animate-spin" />}
                  {t('settings.apiKeys.saveKey')}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    )}

    {/* Security Notice */}
    <div className="mt-auto pt-6 border-t border-black/5 dark:border-white/5">
      <p className="text-[11px] text-black/40 dark:text-white/40 leading-relaxed">
        {t('settings.apiKeys.securityNotice')}
      </p>
    </div>
  </div>
)}
```

---

## 2. API Key 来源选择 — 前端函数（不含 UI）

> **需求**: 用户可以选择使用「官方 API」（服务器默认 Key）还是「自己的 API」（用户存储在 Vault 中的 Key）。
> 前端只实现函数逻辑和状态管理，不涉及具体 UI 组件的接入。

### 2.1 新增 `apiKeySourceService.ts` — API Key 来源选择服务

**文件**: `engineering_agent/frontend/src/services/apiKeySourceService.ts`（新文件）

```typescript
/**
 * API Key 来源选择服务
 *
 * 管理用户选择使用「官方 API」还是「自己的 API Key」的偏好。
 * 该服务只提供纯函数和持久化逻辑，不涉及任何 UI 组件。
 */

// ======================== 类型定义 ========================

/**
 * API Key 来源类型
 * - 'official': 使用平台官方 API Key（服务器默认 Key），消耗用户 credits/余额
 * - 'own':      使用用户在 Settings 中存储的自定义 API Key
 */
export type ApiKeySource = 'official' | 'own';

/**
 * 每个 Provider 的 Key 来源配置
 * 允许用户为不同 Provider 分别设置来源
 */
export interface ApiKeySourceConfig {
  /** 全局默认来源（当某个 provider 未单独配置时使用） */
  default: ApiKeySource;
  /** 每个 Provider 的独立配置（可选） */
  overrides?: Partial<Record<ApiProvider, ApiKeySource>>;
}

export type ApiProvider = 'openai' | 'anthropic' | 'google';

// ======================== 常量 ========================

const STORAGE_KEY = 'useit.apiKeySource';

const DEFAULT_CONFIG: ApiKeySourceConfig = {
  default: 'official',
};

// ======================== 持久化（localStorage + Electron） ========================

/**
 * 从本地存储加载 API Key 来源配置
 */
export function loadApiKeySourceConfig(): ApiKeySourceConfig {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed.default === 'string') {
        return parsed as ApiKeySourceConfig;
      }
    }
  } catch {
    // ignore
  }
  return { ...DEFAULT_CONFIG };
}

/**
 * 保存 API Key 来源配置到本地存储
 */
export function saveApiKeySourceConfig(config: ApiKeySourceConfig): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(config));
  } catch {
    // ignore
  }

  // Electron: 同时保存到 app-config
  try {
    (window as any).electron?.setAppConfig?.({ apiKeySource: config });
  } catch {
    // ignore
  }
}

// ======================== 核心函数 ========================

/**
 * 获取某个 Provider 的 API Key 来源
 *
 * @param provider - 可选，指定 Provider；不指定则返回全局默认
 * @param config   - 可选，传入已有配置（避免重复读 localStorage）
 *
 * @example
 * getApiKeySourceForProvider('openai')       // => 'official' | 'own'
 * getApiKeySourceForProvider()               // => 全局默认值
 */
export function getApiKeySourceForProvider(
  provider?: ApiProvider,
  config?: ApiKeySourceConfig
): ApiKeySource {
  const cfg = config || loadApiKeySourceConfig();
  if (provider && cfg.overrides?.[provider]) {
    return cfg.overrides[provider]!;
  }
  return cfg.default;
}

/**
 * 设置全局默认 API Key 来源
 *
 * @example
 * setDefaultApiKeySource('own')  // 全局切换为使用用户自己的 Key
 */
export function setDefaultApiKeySource(source: ApiKeySource): ApiKeySourceConfig {
  const config = loadApiKeySourceConfig();
  config.default = source;
  saveApiKeySourceConfig(config);
  return config;
}

/**
 * 为某个 Provider 单独设置 API Key 来源（覆盖全局默认）
 *
 * @example
 * setProviderApiKeySource('openai', 'own')      // OpenAI 用自己的 Key
 * setProviderApiKeySource('anthropic', 'official') // Anthropic 用官方 Key
 */
export function setProviderApiKeySource(
  provider: ApiProvider,
  source: ApiKeySource
): ApiKeySourceConfig {
  const config = loadApiKeySourceConfig();
  if (!config.overrides) {
    config.overrides = {};
  }
  config.overrides[provider] = source;
  saveApiKeySourceConfig(config);
  return config;
}

/**
 * 清除某个 Provider 的独立配置（回退到全局默认）
 */
export function clearProviderApiKeySource(provider: ApiProvider): ApiKeySourceConfig {
  const config = loadApiKeySourceConfig();
  if (config.overrides) {
    delete config.overrides[provider];
    if (Object.keys(config.overrides).length === 0) {
      delete config.overrides;
    }
  }
  saveApiKeySourceConfig(config);
  return config;
}

/**
 * 构建发送给后端的 api_key_source 字段
 *
 * 根据当前配置，生成后端可理解的格式。
 * 后端会根据此字段决定使用官方 Key 还是用户 Key。
 *
 * @returns 发给后端请求体中的 `api_key_source` 值
 *
 * @example
 * // 全局使用官方 Key，无 overrides
 * buildApiKeySourcePayload()
 * // => { default: 'official' }
 *
 * // 全局用自己的 Key，但 Google 用官方
 * buildApiKeySourcePayload()
 * // => { default: 'own', overrides: { google: 'official' } }
 */
export function buildApiKeySourcePayload(): ApiKeySourceConfig {
  return loadApiKeySourceConfig();
}

/**
 * 检查用户是否有自定义 Key（需要传入从 Supabase 获取的 key 列表）
 * 用于 UI 层判断是否允许切换到 'own' 模式
 *
 * @param userApiKeys - 从 get_user_api_keys_list RPC 获取的 key 列表
 * @param provider    - 可选，检查某个特定 provider
 */
export function hasUserApiKey(
  userApiKeys: Array<{ provider: string }>,
  provider?: ApiProvider
): boolean {
  if (provider) {
    return userApiKeys.some((k) => k.provider === provider);
  }
  return userApiKeys.length > 0;
}
```

### 2.2 新增 `useApiKeySource.ts` — React Hook

**文件**: `engineering_agent/frontend/src/hooks/useApiKeySource.ts`（新文件）

```typescript
/**
 * useApiKeySource Hook
 *
 * React 状态管理封装，方便组件使用 API Key 来源选择功能。
 * 这个 Hook 只管理状态，不包含 UI —— UI 组件在需要时自行导入使用。
 */

import { useState, useCallback } from 'react';
import {
  ApiKeySource,
  ApiKeySourceConfig,
  ApiProvider,
  loadApiKeySourceConfig,
  setDefaultApiKeySource,
  setProviderApiKeySource,
  clearProviderApiKeySource,
  buildApiKeySourcePayload,
  getApiKeySourceForProvider,
} from '@/services/apiKeySourceService';

export function useApiKeySource() {
  const [config, setConfig] = useState<ApiKeySourceConfig>(loadApiKeySourceConfig);

  /** 设置全局默认来源 */
  const setDefault = useCallback((source: ApiKeySource) => {
    const updated = setDefaultApiKeySource(source);
    setConfig({ ...updated });
  }, []);

  /** 为某个 Provider 单独设置来源 */
  const setProvider = useCallback((provider: ApiProvider, source: ApiKeySource) => {
    const updated = setProviderApiKeySource(provider, source);
    setConfig({ ...updated });
  }, []);

  /** 清除某个 Provider 的独立配置 */
  const clearProvider = useCallback((provider: ApiProvider) => {
    const updated = clearProviderApiKeySource(provider);
    setConfig({ ...updated });
  }, []);

  /** 获取某个 Provider 当前的来源 */
  const getSource = useCallback(
    (provider?: ApiProvider): ApiKeySource => {
      return getApiKeySourceForProvider(provider, config);
    },
    [config]
  );

  /** 获取发给后端的 payload */
  const getPayload = useCallback((): ApiKeySourceConfig => {
    return buildApiKeySourcePayload();
  }, []);

  return {
    /** 当前完整配置 */
    config,
    /** 全局默认来源 */
    defaultSource: config.default,
    /** 设置全局默认 */
    setDefault,
    /** 为某个 Provider 设置来源 */
    setProvider,
    /** 清除某个 Provider 的独立配置 */
    clearProvider,
    /** 获取某个 Provider 的来源 */
    getSource,
    /** 获取发给后端的 payload */
    getPayload,
  };
}
```

---

## 3. `useChat.ts` — 修改：发送 Token + API Key 来源

> **安全升级**: 前端不再在请求体中传 `user_id`（body 中的 user_id 可被篡改）。
> 改为在请求头中发送 `Authorization: Bearer <token>`，由后端从 Token 中安全解析出 user_id。
> 同时在请求体中传递 `api_key_source`，告知后端使用官方 Key 还是用户 Key。

### 3.1 导入

```diff
+ import { buildApiKeySourcePayload } from '@/services/apiKeySourceService';
```

### 3.2 修改 `sendMessage()` — 添加 Authorization Header

在 `sendMessage()` 函数中，发送 fetch 请求前获取 session token：

```diff
  // --- 在构建 body 之后，发送 fetch 之前 ---

+ // 获取 Supabase Session Token（用于后端安全认证）
+ let authToken: string | null = null;
+ try {
+   const { data: sessionData } = await supabase.auth.getSession();
+   authToken = sessionData.session?.access_token || null;
+ } catch {
+   // 忽略：未登录时仍可尝试请求（后端会拒绝需认证的操作）
+ }
```

### 3.3 修改 `sendMessage()` — 请求体增加 `api_key_source`

```diff
  const body: Record<string, any> = {
    message: userMessage.content,
    project_id: currentProject.id,
    workflow_id: workflowId,
    chat_id: effectiveChatId,
    workflow_run_id: effectiveWorkflowRunId,
-   user_id: effectiveUserId,
+   // user_id 不再从 body 传递，后端从 Token 中安全解析
+   // 保留 user_id 作为向后兼容（后端应以 Token 为准）
+   user_id: effectiveUserId,
+   // API Key 来源选择（official = 官方 Key, own = 用户自己的 Key）
+   api_key_source: buildApiKeySourcePayload(),
  };
```

### 3.4 修改 `sendMessage()` — fetch 请求添加 Authorization Header

```diff
  const response = await fetch(endpoint, {
    method: 'POST',
-   headers: { 'Content-Type': 'application/json' },
+   headers: {
+     'Content-Type': 'application/json',
+     // 发送 Supabase JWT Token，后端用此验证身份并安全获取 user_id
+     ...(authToken ? { 'Authorization': `Bearer ${authToken}` } : {}),
+   },
    body: JSON.stringify(body),
    signal: abortControllerRef.current.signal,
  });
```

### 3.5 完整改动示意（sendMessage 关键片段）

```typescript
// sendMessage() 内部，构建请求体之后、发送请求之前：

// 1. 获取 Session Token
let authToken: string | null = null;
try {
  const { data: sessionData } = await supabase.auth.getSession();
  authToken = sessionData.session?.access_token || null;
} catch {
  // ignore
}

// 2. 构建请求体（增加 api_key_source）
const body: Record<string, any> = {
  message: userMessage.content,
  project_id: currentProject.id,
  workflow_id: workflowId,
  chat_id: effectiveChatId,
  workflow_run_id: effectiveWorkflowRunId,
  user_id: effectiveUserId,               // 向后兼容，后端应以 Token 为准
  api_key_source: buildApiKeySourcePayload(), // { default: 'official' | 'own', overrides?: {...} }
};

// 3. 发送请求（带 Authorization Header）
const response = await fetch(endpoint, {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    ...(authToken ? { 'Authorization': `Bearer ${authToken}` } : {}),
  },
  body: JSON.stringify(body),
  signal: abortControllerRef.current.signal,
});
```

---

## 4. 修改 i18n 翻译

### `src/i18n/locales/en/settings.json`

```diff
  "settings": {
    "tabs": {
      "account": "Account",
      "general": "General",
+     "apiKeys": "API Keys",
      "transactions": "Transactions",
      "billing": "Billing"
    },
    ...
+   "apiKeys": {
+     "description": "Provide your own API keys to use your preferred models. Keys are encrypted and stored securely.",
+     "notSet": "Not configured",
+     "addedOn": "Added",
+     "addKey": "Add Key",
+     "delete": "Delete",
+     "provider": "Provider",
+     "apiKey": "API Key",
+     "placeholder": "Enter your API key...",
+     "cancel": "Cancel",
+     "saveKey": "Save Key",
+     "securityNotice": "Your API keys are encrypted using Supabase Vault (pgsodium) and stored securely. Keys are only decrypted when running tasks and are never shared with third parties.",
+     "source": {
+       "label": "API Key Source",
+       "official": "Official API",
+       "officialDesc": "Use platform credits (no setup needed)",
+       "own": "My Own Key",
+       "ownDesc": "Use your own API key (configured above)"
+     }
+   },
    ...
  }
```

### `src/i18n/locales/zh/settings.json`

```diff
  "settings": {
    "tabs": {
      "account": "账户",
      "general": "通用",
+     "apiKeys": "API 密钥",
      "transactions": "交易记录",
      "billing": "账单"
    },
    ...
+   "apiKeys": {
+     "description": "提供您自己的 API 密钥来使用偏好的模型。密钥会加密安全存储。",
+     "notSet": "未配置",
+     "addedOn": "添加于",
+     "addKey": "添加密钥",
+     "delete": "删除",
+     "provider": "提供商",
+     "apiKey": "API 密钥",
+     "placeholder": "输入您的 API 密钥...",
+     "cancel": "取消",
+     "saveKey": "保存密钥",
+     "securityNotice": "您的 API 密钥使用 Supabase Vault (pgsodium) 加密安全存储。密钥仅在执行任务时解密，且不会分享给第三方。",
+     "source": {
+       "label": "API Key 来源",
+       "official": "官方 API",
+       "officialDesc": "使用平台额度（无需额外配置）",
+       "own": "自己的 Key",
+       "ownDesc": "使用您自己的 API 密钥（需先在上方配置）"
+     }
+   },
    ...
  }
```

---

## 5. handleSave 兼容

在 `handleSave` 函数中增加 `apikeys` tab 的处理：

```diff
  const handleSave = async () => {
-   if (activeTab === 'general' || activeTab === 'transactions' || activeTab === 'billing') {
+   if (activeTab === 'general' || activeTab === 'apikeys' || activeTab === 'transactions' || activeTab === 'billing') {
      onClose();
      return;
    }
    // ... account save logic
  };
```

---

## 6. 改动文件清单（完整）

| 文件 | 操作 | 说明 |
|------|------|------|
| `src/services/apiKeySourceService.ts` | **新增** | API Key 来源选择服务（纯函数 + localStorage 持久化） |
| `src/hooks/useApiKeySource.ts` | **新增** | React Hook 封装，提供状态管理 |
| `src/features/workspace/settings/ProfileSettingsDialog.tsx` | 修改 | 新增 "API Keys" Tab（CRUD） |
| `src/features/chat/hooks/useChat.ts` | 修改 | 添加 `Authorization` Header + `api_key_source` 到请求体 |
| `src/i18n/locales/en/settings.json` | 修改 | 新增翻译 key（API Keys + Source） |
| `src/i18n/locales/zh/settings.json` | 修改 | 新增翻译 key（API 密钥 + 来源） |

---

## 7. 前端 API Key 来源选择 — 数据流示意

```
┌──────────────────────────────────────────────────────────────────────┐
│  Frontend                                                            │
│                                                                      │
│  ┌─ apiKeySourceService.ts ─────────────────────────────────────┐   │
│  │                                                               │   │
│  │  loadApiKeySourceConfig()  ←→  localStorage / Electron       │   │
│  │  saveApiKeySourceConfig()                                     │   │
│  │  setDefaultApiKeySource('own')                                │   │
│  │  setProviderApiKeySource('openai', 'own')                     │   │
│  │  buildApiKeySourcePayload()  → { default: 'own', ... }       │   │
│  │                                                               │   │
│  └───────────────────────────────────┬───────────────────────────┘   │
│                                      │                               │
│  ┌─ useApiKeySource.ts ─────────────┤────────────────────────────┐  │
│  │  React Hook 封装                  │                            │  │
│  │  config / setDefault / setProvider / getSource / getPayload   │  │
│  └───────────────────────────────────┤────────────────────────────┘  │
│                                      │                               │
│  ┌─ useChat.ts ─────────────────────┤────────────────────────────┐  │
│  │  sendMessage()                    ▼                            │  │
│  │    body.api_key_source = buildApiKeySourcePayload()           │  │
│  │    headers.Authorization = `Bearer ${token}`                  │  │
│  │    → POST /api/v1/workflow                                    │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────┐
│  Backend                                                             │
│                                                                      │
│  workflow.py:                                                        │
│    1. token = Authorization Header → supabase.auth.get_user(token)  │
│    2. safe_user_id = user.id  (不信任 body 中的 user_id)             │
│    3. api_key_source = body.api_key_source                           │
│    4. if api_key_source.default == 'own':                            │
│         fetch_user_api_keys(safe_user_id) → user_keys              │
│       else:                                                          │
│         user_keys = {}  (使用服务器默认 Key)                          │
│    5. 透传给 AI_Run                                                  │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```
