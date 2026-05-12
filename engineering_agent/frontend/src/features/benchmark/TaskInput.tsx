import React from 'react';

interface Props {
  value: string;
  onChange: (v: string) => void;
  onStart: () => void;
  onAbort: () => void;
  running: boolean;
  startDisabled?: boolean;
}

export function TaskInput({ value, onChange, onStart, onAbort, running, startDisabled }: Props) {
  return (
    <div className="flex flex-col gap-2">
      <label className="text-[12px] text-black/70">Task instruction</label>
      <textarea
        className="w-full min-h-[80px] border border-black/10 rounded-sm px-2 py-1.5 text-[13px] bg-white focus:outline-none focus:border-black/40 disabled:bg-black/5"
        placeholder="e.g. Open Notepad and type 'Hello, OSWorld!'"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={running}
      />
      <div className="flex gap-2 justify-end">
        {running ? (
          <button
            type="button"
            onClick={onAbort}
            className="text-[12px] px-3 py-1.5 rounded-sm bg-red-600 text-white hover:bg-red-700"
          >
            Abort
          </button>
        ) : (
          <button
            type="button"
            onClick={onStart}
            disabled={startDisabled || !value.trim()}
            className="text-[12px] px-3 py-1.5 rounded-sm bg-black text-white hover:bg-black/80 disabled:bg-black/30"
          >
            Start task
          </button>
        )}
      </div>
    </div>
  );
}
