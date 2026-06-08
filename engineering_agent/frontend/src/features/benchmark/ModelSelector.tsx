import React, { useEffect, useState } from 'react';
import { fetchModelProfiles } from './api';
import type { ModelProfileInfo } from './types';

export interface ModelSelectorValue {
  model: string;
  apiKey: string;
  baseUrl: string;
  computerUrl: string;
  maxSteps: number;
}

interface Props {
  value: ModelSelectorValue;
  onChange: (next: ModelSelectorValue) => void;
  disabled?: boolean;
}

export function ModelSelector({ value, onChange, disabled }: Props) {
  const [profiles, setProfiles] = useState<Record<string, ModelProfileInfo>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    fetchModelProfiles()
      .then((p) => {
        if (cancelled) return;
        setProfiles(p);
      })
      .catch((e) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, []);

  const patch = (partial: Partial<ModelSelectorValue>) => onChange({ ...value, ...partial });

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[12px]">
      <div className="md:col-span-2">
        <label className="block text-black/70 mb-1">Model</label>
        <select
          className="w-full border border-black/10 rounded-sm px-2 py-1.5 bg-white"
          disabled={disabled || loading}
          value={value.model}
          onChange={(e) => patch({ model: e.target.value })}
        >
          {loading ? (
            <option value="">Loading profiles…</option>
          ) : Object.keys(profiles).length === 0 ? (
            <option value="">No profiles ({error ?? 'agent unreachable'})</option>
          ) : (
            Object.entries(profiles).map(([key, p]) => (
              <option key={key} value={key}>
                {p.name} ({p.agent_type})
              </option>
            ))
          )}
        </select>
        {error && (
          <div className="text-[11px] text-red-600 mt-1">
            Failed to load /models from agent: {error}
          </div>
        )}
      </div>

      <div>
        <label className="block text-black/70 mb-1">API key (optional)</label>
        <input
          type="password"
          className="w-full border border-black/10 rounded-sm px-2 py-1.5 bg-white"
          placeholder="sk-…"
          autoComplete="off"
          disabled={disabled}
          value={value.apiKey}
          onChange={(e) => patch({ apiKey: e.target.value })}
        />
      </div>

      <div>
        <label className="block text-black/70 mb-1">Base URL (optional)</label>
        <input
          type="text"
          className="w-full border border-black/10 rounded-sm px-2 py-1.5 bg-white"
          placeholder="https://api.openai.com/v1"
          disabled={disabled}
          value={value.baseUrl}
          onChange={(e) => patch({ baseUrl: e.target.value })}
        />
      </div>

      <div>
        <label className="block text-black/70 mb-1">Local Engine URL (inside VM)</label>
        <input
          type="text"
          className="w-full border border-black/10 rounded-sm px-2 py-1.5 bg-white"
          placeholder="http://192.168.1.50:8324"
          disabled={disabled}
          value={value.computerUrl}
          onChange={(e) => patch({ computerUrl: e.target.value })}
        />
      </div>

      <div>
        <label className="block text-black/70 mb-1">Max steps</label>
        <input
          type="number"
          min={1}
          max={200}
          className="w-full border border-black/10 rounded-sm px-2 py-1.5 bg-white"
          disabled={disabled}
          value={value.maxSteps}
          onChange={(e) =>
            patch({
              maxSteps: Math.max(1, Math.min(200, Number(e.target.value) || 30)),
            })
          }
        />
      </div>
    </div>
  );
}
