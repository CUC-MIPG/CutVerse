│ Implementation Plan: User API Key Management                                                                                                              │
│                                                                                                                                                           │
│ Context                                                                                                                                                   │
│                                                                                                                                                           │
│ Users currently have no way to provide their own LLM API keys. All requests use server-side keys. This implementation allows users to:                    │
│ 1. Store their own API keys (OpenAI/Anthropic/Google) encrypted via Supabase Vault                                                                        │
│ 2. Choose between "official API" (server keys) or "own API" (user keys)                                                                                   │
│ 3. The backend securely verifies user identity from JWT token (not trusting body user_id)                                                                 │
│                                                                                                                                                           │
│ Database migration already exists: engineering_agent/supabase/migrations/20260209_user_api_keys.sql with all 4 RPC functions                              │
│ (store/list/get_decrypted/delete). This plan assumes the migration has been applied.                                                                      │
│                                                                                                                                                           │
│ ---                                                                                                                                                       │
│ Changes Overview (11 files, ~280 lines)                                                                                                                   │
│                                                                                                                                                           │
│ Frontend (2 new + 4 modify)                                                                                                                               │
│ ┌────────────────────────────────────────────────────────────────────┬────────┬───────┐                                                                   │
│ │                                File                                │ Action │ Lines │                                                                   │
│ ├────────────────────────────────────────────────────────────────────┼────────┼───────┤                                                                   │
│ │ frontend/src/services/apiKeySourceService.ts                       │ NEW    │ ~50   │                                                                   │
│ ├────────────────────────────────────────────────────────────────────┼────────┼───────┤                                                                   │
│ │ frontend/src/hooks/useApiKeySource.ts                              │ NEW    │ ~35   │                                                                   │
│ ├────────────────────────────────────────────────────────────────────┼────────┼───────┤                                                                   │
│ │ frontend/src/features/workspace/settings/ProfileSettingsDialog.tsx │ Modify │ ~120  │                                                                   │
│ ├────────────────────────────────────────────────────────────────────┼────────┼───────┤                                                                   │
│ │ frontend/src/features/chat/hooks/useChat.ts                        │ Modify │ ~12   │                                                                   │
│ ├────────────────────────────────────────────────────────────────────┼────────┼───────┤                                                                   │
│ │ frontend/src/i18n/locales/en/settings.json                         │ Modify │ ~15   │                                                                   │
│ ├────────────────────────────────────────────────────────────────────┼────────┼───────┤                                                                   │
│ │ frontend/src/i18n/locales/zh/settings.json                         │ Modify │ ~15   │                                                                   │
│ └────────────────────────────────────────────────────────────────────┴────────┴───────┘                                                                   │
│ Backend (1 new + 3 modify)                                                                                                                                │
│ ┌────────────────────────────────────────────────┬────────┬───────┐                                                                                       │
│ │                      File                      │ Action │ Lines │                                                                                       │
│ ├────────────────────────────────────────────────┼────────┼───────┤                                                                                       │
│ │ backend/app/services/workflow/user_keys.py     │ NEW    │ ~55   │                                                                                       │
│ ├────────────────────────────────────────────────┼────────┼───────┤                                                                                       │
│ │ backend/app/api/v1/endpoints/workflow.py       │ Modify │ ~20   │                                                                                       │
│ ├────────────────────────────────────────────────┼────────┼───────┤                                                                                       │
│ │ backend/app/services/workflow/executor.py      │ Modify │ ~3    │                                                                                       │
│ ├────────────────────────────────────────────────┼────────┼───────┤                                                                                       │
│ │ backend/app/services/workflow/ai_run_client.py │ Modify │ ~3    │                                                                                       │
│ └────────────────────────────────────────────────┴────────┴───────┘                                                                                       │
│ AI_Run (1 modify)                                                                                                                                         │
│ ┌───────────────┬────────┬───────┐                                                                                                                        │
│ │     File      │ Action │ Lines │                                                                                                                        │
│ ├───────────────┼────────┼───────┤                                                                                                                        │
│ │ AI_Run/app.py │ Modify │ ~10   │                                                                                                                        │
│ └───────────────┴────────┴───────┘                                                                                                                        │
│ ---                                                                                                                                                       │
│ Step-by-step Implementation                                                                                                                               │
│                                                                                                                                                           │
│ Step 1: Frontend — apiKeySourceService.ts (NEW)                                                                                                           │
│                                                                                                                                                           │
│ File: frontend/src/services/apiKeySourceService.ts                                                                                                        │
│                                                                                                                                                           │
│ Minimal pure-function service:                                                                                                                            │
│ - Types: ApiKeySource = 'official' | 'own', ApiKeySourceConfig = { default: ApiKeySource }                                                                │
│ - loadApiKeySourceConfig() — read from localStorage                                                                                                       │
│ - saveApiKeySourceConfig() — write to localStorage                                                                                                        │
│ - buildApiKeySourcePayload() — return config for request body                                                                                             │
│                                                                                                                                                           │
│ Step 2: Frontend — useApiKeySource.ts (NEW)                                                                                                               │
│                                                                                                                                                           │
│ File: frontend/src/hooks/useApiKeySource.ts                                                                                                               │
│                                                                                                                                                           │
│ Thin React hook wrapping the service with useState.                                                                                                       │
│                                                                                                                                                           │
│ Step 3: Frontend — ProfileSettingsDialog.tsx (MODIFY)                                                                                                     │
│                                                                                                                                                           │
│ File: frontend/src/features/workspace/settings/ProfileSettingsDialog.tsx                                                                                  │
│                                                                                                                                                           │
│ Changes:                                                                                                                                                  │
│ 1. Line 30: Add 'apikeys' to SettingsTab union type                                                                                                       │
│ 2. Line 1: Add Key to lucide-react imports                                                                                                                │
│ 3. Line 198-203: Add { id: 'apikeys', label: ..., icon: Key } to tabs array                                                                               │
│ 4. After line 60: Add API Keys state (apiKeys, isLoadingApiKeys, showAddKeyForm, etc.)                                                                    │
│ 5. After line 155: Add loadApiKeys(), handleSaveApiKey(), handleDeleteApiKey() functions (call supabase.rpc())                                            │
│ 6. Line 158: Add 'apikeys' to the handleSave bypass condition                                                                                             │
│ 7. Between billing tab and closing div (after line 537): Add API Keys tab JSX                                                                             │
│                                                                                                                                                           │
│ Step 4: Frontend — useChat.ts (MODIFY)                                                                                                                    │
│                                                                                                                                                           │
│ File: frontend/src/features/chat/hooks/useChat.ts                                                                                                         │
│                                                                                                                                                           │
│ Changes:                                                                                                                                                  │
│ 1. Add import: import { buildApiKeySourcePayload } from '@/services/apiKeySourceService'                                                                  │
│ 2. Before fetch (around line 665): Get session token via supabase.auth.getSession()                                                                       │
│ 3. Line 637-643 body: Add api_key_source: buildApiKeySourcePayload()                                                                                      │
│ 4. Line 668-670 headers: Add Authorization: Bearer ${token} conditionally                                                                                 │
│                                                                                                                                                           │
│ Step 5: Frontend — i18n (MODIFY)                                                                                                                          │
│                                                                                                                                                           │
│ Files: en/settings.json, zh/settings.json                                                                                                                 │
│                                                                                                                                                           │
│ Add "apiKeys" tab label + "apiKeys" section (description, notSet, addKey, delete, provider, apiKey, placeholder, cancel, saveKey, securityNotice).        │
│                                                                                                                                                           │
│ Step 6: Backend — user_keys.py (NEW)                                                                                                                      │
│                                                                                                                                                           │
│ File: backend/app/services/workflow/user_keys.py                                                                                                          │
│                                                                                                                                                           │
│ Reuse _get_env_any pattern from backend/app/api/v1/endpoints/auth.py:                                                                                     │
│ - verify_user_token(token: str) -> Optional[str]: Call supabase_url/auth/v1/user with Bearer token, return user_id or None                                │
│ - fetch_user_api_keys(user_id: str) -> Dict[str, str]: Call supabase_url/rest/v1/rpc/get_user_api_keys_decrypted with SERVICE_ROLE_KEY                    │
│                                                                                                                                                           │
│ Step 7: Backend — workflow.py (MODIFY)                                                                                                                    │
│                                                                                                                                                           │
│ File: backend/app/api/v1/endpoints/workflow.py                                                                                                            │
│                                                                                                                                                           │
│ Changes:                                                                                                                                                  │
│ 1. Import Request from fastapi, import verify_user_token, fetch_user_api_keys from user_keys                                                              │
│ 2. Add api_key_source: Optional[dict] = Field(None, ...) to WorkflowExecuteRequest                                                                        │
│ 3. Change execute_workflow signature to accept raw_request: Request                                                                                       │
│ 4. After line 189: Extract token from Authorization header, call verify_user_token(), get safe_user_id                                                    │
│ 5. Based on api_key_source.default, call fetch_user_api_keys(safe_user_id) if 'own'                                                                       │
│ 6. Pass user_api_keys=user_api_keys to executor.execute() (goes through **kwargs)                                                                         │
│                                                                                                                                                           │
│ Step 8: Backend — executor.py (MODIFY)                                                                                                                    │
│                                                                                                                                                           │
│ File: backend/app/services/workflow/executor.py                                                                                                           │
│                                                                                                                                                           │
│ Changes (minimal, uses existing **kwargs):                                                                                                                │
│ 1. Line ~123: Add self._user_api_keys = kwargs.get('user_api_keys') or {}                                                                                 │
│ 2. Line ~371: Add user_api_keys=self._user_api_keys to stream_computer_use_action() call                                                                  │
│                                                                                                                                                           │
│ Step 9: Backend — ai_run_client.py (MODIFY)                                                                                                               │
│                                                                                                                                                           │
│ File: backend/app/services/workflow/ai_run_client.py                                                                                                      │
│                                                                                                                                                           │
│ Changes:                                                                                                                                                  │
│ 1. Line 126: Add user_api_keys: Optional[Dict[str, str]] = None parameter                                                                                 │
│ 2. After line 168: Add if user_api_keys: payload["user_api_keys"] = user_api_keys                                                                         │
│                                                                                                                                                           │
│ Step 10: AI_Run — app.py (MODIFY)                                                                                                                         │
│                                                                                                                                                           │
│ File: AI_Run/app.py                                                                                                                                       │
│                                                                                                                                                           │
│ Changes at line ~367 (before flow_processor.step() call):                                                                                                 │
│ effective_api_keys = api_keys.copy()                                                                                                                      │
│ user_api_keys = data.get("user_api_keys")                                                                                                                 │
│ if user_api_keys and isinstance(user_api_keys, dict):                                                                                                     │
│     effective_api_keys.update(user_api_keys)                                                                                                              │
│     app_logger.logger.info(f"[API Keys] Using user keys: {list(user_api_keys.keys())}")                                                                   │
│ Then change line 375: planner_api_keys=effective_api_keys                                                                                                 │
│                                                                                                                                                           │
│ Same pattern at line ~815 for the non-streaming endpoint.                                                                                                 │
│                                                                                                                                                           │
│ ---                                                                                                                                                       │
│ Verification                                                                                                                                              │
│                                                                                                                                                           │
│ 1. Frontend: Open Settings > API Keys tab > Add/Delete keys works                                                                                         │
│ 2. End-to-end: Set api_key_source to 'own', send a message, check backend logs for [API Keys] Using user keys: [...]                                      │
│ 3. Security: Body user_id is ignored when token is present; verify via backend logs showing safe_user_id                                                  │
│ 4. Fallback: Without Authorization header, backend falls back to body user_id (backward compatible)    