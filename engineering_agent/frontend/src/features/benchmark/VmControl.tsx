import React, { useCallback, useEffect, useRef, useState } from 'react';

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
  enabled: true,
  vmName: 'UseIt-Dev-VM-14',
  snapshot: '',
  waitSeconds: 90,
  port: 8324,
};

export function VmControl({ value, onChange, disabled }: Props) {
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const bootstrappingVmNameRef = useRef(false);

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

  // If the user has not selected a VM explicitly, bootstrap the control
  // from the computer pool so we do not keep falling back to the hardcoded
  // legacy name.
  useEffect(() => {
    if (!value.enabled) return;
    if (!window.electron) return;
    if (value.vmName && value.vmName !== DEFAULT_VM_CONTROL.vmName) return;
    if (bootstrappingVmNameRef.current) return;

    let cancelled = false;
    bootstrappingVmNameRef.current = true;

    const unwrapSuccess = <T,>(input: any): T | null => {
      if (!input) return null;
      if (typeof input === 'object' && 'success' in input) {
        if ((input as any).success === false) return null;
        return ((input as any).data ?? input) as T;
      }
      return input as T;
    };

    const pickVmNameFromComputer = (computer: any): string | null => {
      if (!computer || computer.type !== 'vm') return null;
      const vm = String(computer.vmName || '').trim();
      return vm || null;
    };

    const pickVmNameFromPool = (poolLike: any): string | null => {
      const computers = Array.isArray(poolLike?.computers)
        ? poolLike.computers
        : Array.isArray(poolLike)
        ? poolLike
        : [];
      for (const item of computers) {
        const vmName = pickVmNameFromComputer(item);
        if (vmName) return vmName;
      }
      return null;
    };

    const bootstrapVmName = async () => {
      try {
        let resolvedVmName: string | null = null;

        const lastUsedRaw = window.electron.computerPoolGetLastUsed
          ? await window.electron.computerPoolGetLastUsed()
          : null;
        const lastUsedPayload = unwrapSuccess<any>(lastUsedRaw);
        const lastUsedComputerName =
          typeof lastUsedPayload === 'string'
            ? lastUsedPayload
            : String(lastUsedPayload?.computer || '').trim();

        if (lastUsedComputerName && window.electron.computerPoolGetComputer) {
          const computerRaw = await window.electron.computerPoolGetComputer(lastUsedComputerName);
          const computerPayload = unwrapSuccess<any>(computerRaw);
          const computer = computerPayload?.computer ?? computerPayload;
          resolvedVmName = pickVmNameFromComputer(computer);
        }

        if (!resolvedVmName && window.electron.computerPoolGet) {
          const poolRaw = await window.electron.computerPoolGet();
          const poolPayload = unwrapSuccess<any>(poolRaw);
          const pool = poolPayload?.pool ?? poolPayload;
          resolvedVmName = pickVmNameFromPool(pool);
        }

        if (!resolvedVmName || cancelled) return;
        patch({ vmName: resolvedVmName });
      } catch {
        // Keep the legacy fallback if the pool is unavailable.
      }
    };

    void bootstrapVmName();

    return () => {
      cancelled = true;
    };
  }, [value.enabled, value.vmName, patch]);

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
