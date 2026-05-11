import React from 'react';
import { ChevronRight, Server, Trash2 } from 'lucide-react';
import { CustomModelConfig } from '../types';

interface CustomModelItemProps {
  model: CustomModelConfig;
  onClick: () => void;
  onDelete: () => void;
}

const TYPE_LABELS: Record<CustomModelConfig['type'], string> = {
  vllm: 'vLLM',
  ollama: 'Ollama',
  localai: 'LocalAI',
  openai_compatible: 'OpenAI Compatible',
};

export function CustomModelItem({ model, onClick, onDelete }: CustomModelItemProps) {
  return (
    <div className="group flex items-center gap-2.5 px-2 py-2 hover:bg-black/5 dark:hover:bg-white/5 rounded-sm transition-colors">
      {/* Icon */}
      <div className="w-5 h-5 flex items-center justify-center text-black/60 dark:text-white/60">
        <Server className="w-4 h-4" />
      </div>

      {/* Info */}
      <button onClick={onClick} className="flex-1 min-w-0 text-left">
        <div className="text-sm font-medium text-black/80 dark:text-white/80 truncate">
          {model.name}
        </div>
        <div className="flex items-center gap-2 text-[10px] text-black/40 dark:text-white/40">
          <span className="font-mono truncate">{model.modelId}</span>
          <span className="px-1 py-0.5 bg-black/5 dark:bg-white/5 rounded text-[9px] uppercase">
            {TYPE_LABELS[model.type]}
          </span>
        </div>
      </button>

      {/* Status & Actions */}
      <div className="flex items-center gap-1">
        <div
          className={`w-2 h-2 rounded-full ${
            model.isEnabled ? 'bg-green-500' : 'bg-black/20 dark:bg-white/20'
          }`}
        />
        <button
          onClick={(e) => {
            e.stopPropagation();
            onDelete();
          }}
          className="p-1 opacity-0 group-hover:opacity-100 text-black/30 dark:text-white/30 hover:text-red-500 transition-all"
          title="Delete"
        >
          <Trash2 className="w-3.5 h-3.5" />
        </button>
        <ChevronRight className="w-3.5 h-3.5 text-black/30 dark:text-white/30 opacity-0 group-hover:opacity-100 transition-opacity" />
      </div>
    </div>
  );
}
