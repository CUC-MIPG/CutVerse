import React, { useState, useEffect } from 'react';
import { Plus, Key } from 'lucide-react';
import { useApiConfig } from './hooks/useApiConfig';
import { ProviderConfig, CustomModelConfig } from './types';
import { ProviderItem } from './components/ProviderItem';
import { ProviderConfigDialog } from './components/ProviderConfigDialog';
import { CustomModelItem } from './components/CustomModelItem';
import { CustomModelDialog } from './components/CustomModelDialog';

export function ApiPanel() {
  const { providers, customModels, updateProvider, addCustomModel, updateCustomModel, removeCustomModel, loadCloudKeys } =
    useApiConfig();

  useEffect(() => {
    loadCloudKeys();
  }, [loadCloudKeys]);

  // Dialog states
  const [selectedProvider, setSelectedProvider] = useState<ProviderConfig | null>(null);
  const [selectedCustomModel, setSelectedCustomModel] = useState<CustomModelConfig | null>(null);
  const [isAddingCustomModel, setIsAddingCustomModel] = useState(false);

  const handleProviderSave = (config: Partial<ProviderConfig>) => {
    if (selectedProvider) {
      updateProvider(selectedProvider.id, config);
    }
  };

  const handleCustomModelSave = (model: CustomModelConfig) => {
    if (selectedCustomModel) {
      updateCustomModel(model.id, model);
    } else {
      addCustomModel(model);
    }
  };

  const handleDeleteCustomModel = (id: string) => {
    if (confirm('Are you sure you want to delete this model?')) {
      removeCustomModel(id);
    }
  };

  // Filter out local providers (ollama) - they are coming soon
  const cloudProviders = providers.filter((p) => p.type !== 'ollama');

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <header className="flex items-center px-3 h-[32px] bg-[#F2F1EE] dark:bg-[#1A1A1A] border-b border-divider flex-shrink-0">
        <span className="text-[10px] font-bold uppercase tracking-widest text-black/40 dark:text-white/40 select-none">
          API Providers
        </span>
      </header>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {/* Cloud Providers Section */}
        <div className="p-3">
          <div className="text-[10px] font-bold text-black/40 dark:text-white/40 uppercase tracking-wider mb-2 px-2">
            Cloud Providers
          </div>
          <div className="space-y-0.5">
            {cloudProviders.map((provider) => (
              <ProviderItem
                key={provider.id}
                provider={provider}
                onClick={() => setSelectedProvider(provider)}
              />
            ))}
          </div>
        </div>

        <div className="border-t border-divider mx-3" />

        {/* Self-hosted Models Section */}
        <div className="p-3">
          <div className="flex items-center justify-between mb-2 px-2">
            <div className="flex items-center gap-2">
              <span className="text-[10px] font-bold text-black/40 dark:text-white/40 uppercase tracking-wider">
                Self-hosted
              </span>
              <span className="text-[9px] font-medium text-black/30 dark:text-white/30 bg-black/5 dark:bg-white/5 px-1.5 py-0.5 rounded">
                Coming Soon
              </span>
            </div>
            <button
              disabled
              className="flex items-center gap-1 text-[10px] font-medium text-black/20 dark:text-white/20 cursor-not-allowed"
            >
              <Plus className="w-3 h-3" />
              Add
            </button>
          </div>

          {customModels.length > 0 ? (
            <div className="space-y-0.5">
              {customModels.map((model) => (
                <CustomModelItem
                  key={model.id}
                  model={model}
                  onClick={() => setSelectedCustomModel(model)}
                  onDelete={() => handleDeleteCustomModel(model.id)}
                />
              ))}
            </div>
          ) : (
            <div className="px-2 py-4 text-center">
              <p className="text-xs text-black/40 dark:text-white/40">
                No custom models configured
              </p>
              <p className="text-[10px] text-black/30 dark:text-white/30 mt-1">
                Add Ollama, vLLM, LocalAI, or other OpenAI-compatible endpoints
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Provider Config Dialog */}
      {selectedProvider && (
        <ProviderConfigDialog
          provider={selectedProvider}
          isOpen={!!selectedProvider}
          onClose={() => setSelectedProvider(null)}
          onSave={handleProviderSave}
        />
      )}

      {/* Custom Model Dialog - Edit */}
      {selectedCustomModel && (
        <CustomModelDialog
          model={selectedCustomModel}
          isOpen={!!selectedCustomModel}
          onClose={() => setSelectedCustomModel(null)}
          onSave={handleCustomModelSave}
        />
      )}

      {/* Custom Model Dialog - Add */}
      <CustomModelDialog
        isOpen={isAddingCustomModel}
        onClose={() => setIsAddingCustomModel(false)}
        onSave={handleCustomModelSave}
      />
    </div>
  );
}
