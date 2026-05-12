import React, { useCallback, useEffect, useState } from 'react';

export interface VmControlValue {
  /** When true the agent will revert + start the VM before each task. */
  enabled: boolean;
  vmName: string;
  snapshot: string;
  waitSeconds: number;
  port: number;
}

interface Snapshot {
  name: string;
  creation_time?: string | null;
}

interface Props {
  value: VmControlValue;
  onChange: (next: VmControlValue) => void;
  disabled?: boolean;
}

export const DEFAULT_VM_CONTROL: VmControlValue = {
  enabled: false,
  vmName: 'UseIt-Dev-VM',
  snapshot: '',
  waitSeconds: 90,
  port: 8324,
};

export function VmControl({ value, onChange, disabled }: Props) {
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const patch = useCallback(
    (partial: Partial<VmControlValue>) => onChange({ ...value, ...partial }),
    [value, onChange],
  );

  const refreshSnapshots = useCallback(async () => {
    if (!value.vmName) return;
    if (!window.electron?.listVmSnapshots) {
      setError('VM control unavailable: this build is not running inside Electron.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const result = await window.electron.listVmSnapshots(value.vmName);
      const list: Snapshot[] = Array.isArray(result)
        ? result.map((s: any) => ({
            name: String(s?.name ?? s?.Name ?? s),
            creation_time: s?.creation_time ?? s?.CreationTime ?? null,
          }))
        : [];
      setSnapshots(list);
      // Auto-pick the first snapshot if the user has not picked one yet.
      if (value.enabled && !value.snapshot && list[0]) {
        patch({ snapshot: list[0].name });
      }
    } catch (e: any) {
      setError(e?.message || String(e));
      setSnapshots([]);
    } finally {
      setLoading(false);
    }
  }, [value.vmName, value.enabled, value.snapshot, patch]);

  // Pull the snapshot list when the panel is first enabled or VM changes.
  useEffect(() => {
    if (value.enabled) {
      void refreshSnapshots();
    }
  }, [value.enabled, value.vmName, refreshSnapshots]);

  return (
    <div className="border border-black/10 rounded-sm p-2 bg-white space-y-2 text-[12px]">
      <label className="flex items-center gap-2 cursor-pointer select-none">
        <input
          type="checkbox"
          disabled={disabled}
          checked={value.enabled}
          onChange={(e) => patch({ enabled: e.target.checked })}
        />
        <span className="font-semibold">Restore Hyper-V snapshot before run</span>
      </label>

      {value.enabled && (
        <div className="space-y-2">
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-black/70 mb-0.5">VM name</label>
              <input
                type="text"
                className="w-full border border-black/10 rounded-sm px-2 py-1 bg-white"
                disabled={disabled}
                value={value.vmName}
                onChange={(e) => patch({ vmName: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-black/70 mb-0.5">Local-engine port</label>
              <input
                type="number"
                min={1}
                max={65535}
                className="w-full border border-black/10 rounded-sm px-2 py-1 bg-white"
                disabled={disabled}
                value={value.port}
                onChange={(e) => patch({ port: Number(e.target.value) || 8324 })}
              />
            </div>
          </div>

          <div>
            <label className="block text-black/70 mb-0.5 flex items-center justify-between">
              <span>Snapshot</span>
              <button
                type="button"
                className="text-[11px] underline text-black/50 hover:text-black"
                onClick={() => void refreshSnapshots()}
                disabled={disabled || loading}
              >
                {loading ? 'refreshing…' : 'refresh'}
              </button>
            </label>
            <select
              className="w-full border border-black/10 rounded-sm px-2 py-1 bg-white"
              disabled={disabled || loading || snapshots.length === 0}
              value={value.snapshot}
              onChange={(e) => patch({ snapshot: e.target.value })}
            >
              {snapshots.length === 0 ? (
                <option value="">{loading ? 'Loading…' : 'No snapshots'}</option>
              ) : (
                snapshots.map((s) => (
                  <option key={s.name} value={s.name}>
                    {s.name}
                    {s.creation_time ? ` (${s.creation_time})` : ''}
                  </option>
                ))
              )}
            </select>
          </div>

          <div>
            <label className="block text-black/70 mb-0.5">
              Wait for Local Engine /health (seconds)
            </label>
            <input
              type="number"
              min={5}
              max={600}
              className="w-full border border-black/10 rounded-sm px-2 py-1 bg-white"
              disabled={disabled}
              value={value.waitSeconds}
              onChange={(e) => patch({ waitSeconds: Math.max(5, Number(e.target.value) || 90) })}
            />
          </div>

          {error && (
            <div className="text-[11px] text-red-600 break-words">
              {error}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
