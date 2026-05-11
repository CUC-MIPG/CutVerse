import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { ProviderConfig, CustomModelConfig, DEFAULT_PROVIDERS } from '../types';
import { supabase } from '@/lib/supabase';

interface CloudProviderState {
  cloudKeyHint?: string;
  cloudSynced?: boolean;
}

interface ApiConfigStore {
  // State
  providers: ProviderConfig[];
  customModels: CustomModelConfig[];
  defaultProviderId: string | null;
  cloudState: Record<string, CloudProviderState>;

  // Provider Actions
  updateProvider: (id: string, config: Partial<ProviderConfig>) => void;
  resetProviders: () => void;

  // Cloud Sync Actions
  syncKeyToCloud: (providerId: string, apiKey: string) => Promise<boolean>;
  loadCloudKeys: () => Promise<void>;

  // Custom Model Actions
  addCustomModel: (model: CustomModelConfig) => void;
  updateCustomModel: (id: string, config: Partial<CustomModelConfig>) => void;
  removeCustomModel: (id: string) => void;

  // Default Provider
  setDefaultProvider: (id: string | null) => void;

  // Utility
  getEnabledProviders: () => ProviderConfig[];
  getEnabledCustomModels: () => CustomModelConfig[];
}

export const useApiConfig = create<ApiConfigStore>()(
  persist(
    (set, get) => ({
      providers: DEFAULT_PROVIDERS,
      customModels: [],
      defaultProviderId: null,
      cloudState: {},

      updateProvider: (id, config) => {
        set((state) => ({
          providers: state.providers.map((p) =>
            p.id === id ? { ...p, ...config } : p
          ),
        }));
      },

      resetProviders: () => {
        set({ providers: DEFAULT_PROVIDERS, cloudState: {} });
      },

      syncKeyToCloud: async (providerId, apiKey) => {
        try {
          const { data, error } = await supabase.rpc('store_user_api_key', {
            p_provider: providerId,
            p_api_key: apiKey,
          });
          if (error) {
            console.error('Failed to sync key to cloud:', error);
            return false;
          }
          const keyHint = data?.key_hint || `${apiKey.slice(0, 4)}...${apiKey.slice(-4)}`;
          set((state) => ({
            // Clear local apiKey since it's now stored in cloud
            providers: state.providers.map((p) =>
              p.id === providerId ? { ...p, apiKey: undefined, isEnabled: true } : p
            ),
            cloudState: {
              ...state.cloudState,
              [providerId]: { cloudKeyHint: keyHint, cloudSynced: true },
            },
          }));
          return true;
        } catch (err) {
          console.error('Failed to sync key to cloud:', err);
          return false;
        }
      },

      loadCloudKeys: async () => {
        try {
          const { data, error } = await supabase.rpc('get_user_api_keys_list');
          if (error) {
            console.error('Failed to load cloud keys:', error);
            return;
          }
          if (!data || !Array.isArray(data)) return;

          const newCloudState: Record<string, CloudProviderState> = {};
          const providerUpdates: Record<string, boolean> = {};

          for (const item of data) {
            newCloudState[item.provider] = {
              cloudKeyHint: item.key_hint,
              cloudSynced: true,
            };
            providerUpdates[item.provider] = true;
          }

          set((state) => ({
            cloudState: { ...state.cloudState, ...newCloudState },
            // Enable providers that have cloud keys
            providers: state.providers.map((p) =>
              providerUpdates[p.id] ? { ...p, isEnabled: true } : p
            ),
          }));
        } catch (err) {
          console.error('Failed to load cloud keys:', err);
        }
      },

      addCustomModel: (model) => {
        set((state) => ({
          customModels: [...state.customModels, model],
        }));
      },

      updateCustomModel: (id, config) => {
        set((state) => ({
          customModels: state.customModels.map((m) =>
            m.id === id ? { ...m, ...config } : m
          ),
        }));
      },

      removeCustomModel: (id) => {
        set((state) => ({
          customModels: state.customModels.filter((m) => m.id !== id),
          // 如果删除的是默认 provider，清除默认设置
          defaultProviderId:
            state.defaultProviderId === id ? null : state.defaultProviderId,
        }));
      },

      setDefaultProvider: (id) => {
        set({ defaultProviderId: id });
      },

      getEnabledProviders: () => {
        const { providers, cloudState } = get();
        return providers.filter((p) => p.isEnabled && (p.apiKey || cloudState[p.id]?.cloudSynced));
      },

      getEnabledCustomModels: () => {
        return get().customModels.filter((m) => m.isEnabled);
      },
    }),
    {
      name: 'useit-api-config',
      version: 4,
      migrate: () => {
        // 版本升级时重置为新的默认 providers
        return {
          providers: DEFAULT_PROVIDERS,
          customModels: [],
          defaultProviderId: null,
          cloudState: {},
        };
      },
    }
  )
);

// 辅助函数：掩码 API Key
export function maskApiKey(key: string | undefined): string {
  if (!key) return '';
  if (key.length <= 8) return '••••••••';
  return `${key.slice(0, 4)}••••${key.slice(-4)}`;
}

// 辅助函数：生成唯一 ID
export function generateModelId(): string {
  return `custom-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}
