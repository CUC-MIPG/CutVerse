import React, { useCallback, useRef, useState } from 'react';
import ScreenViewer from '@/features/workspace/screen-viewer/ScreenViewer';
import { ModelSelector, type ModelSelectorValue } from './ModelSelector';
import { TaskInput } from './TaskInput';
import { TrajectoryView } from './TrajectoryView';
import { VmControl, DEFAULT_VM_CONTROL, type VmControlValue } from './VmControl';
import { runTaskStream } from './api';
import type {
  EvaluationDict,
  RunTaskEvent,
  StepActionDict,
  StepRecord,
} from './types';

async function resolveVmComputerUrl(vmName: string, fallback: string): Promise<string> {
  if (!window.electron?.computerPoolGetLocalEngineUrl || !vmName) return fallback;
  const response = await window.electron.computerPoolGetLocalEngineUrl(vmName);
  const payload = response as any;
  if (payload && typeof payload === 'object' && 'success' in payload) {
    if (!payload.success || !payload.url) return fallback;
    return String(payload.url);
  }
  return String(payload || fallback);
}

const DEFAULT_MODEL: ModelSelectorValue = {
  model: 'gpt-5.3-codex[benchmark]',
  apiKey: '',
  baseUrl: '',
  computerUrl: 'http://127.0.0.1:8324',
  maxSteps: 30,
};

export function BenchmarkRunner() {
  const [model, setModel] = useState<ModelSelectorValue>(DEFAULT_MODEL);
  const [vm, setVm] = useState<VmControlValue>(DEFAULT_VM_CONTROL);
  const [instruction, setInstruction] = useState('');
  const [steps, setSteps] = useState<StepRecord[]>([]);
  const [status, setStatus] = useState<'idle' | 'running' | 'finished' | 'error'>('idle');
  const [haltedReason, setHaltedReason] = useState<string>('');
  const [agentCompleted, setAgentCompleted] = useState(false);
  const [evaluation, setEvaluation] = useState<EvaluationDict | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [vmStatus, setVmStatus] = useState<string>('');

  const abortRef = useRef<(() => void) | null>(null);

  // Merge per-step plan & perception events into a single StepRecord list.
  const upsertStep = useCallback((index: number, patch: Partial<StepRecord>) => {
    setSteps((prev) => {
      const next = [...prev];
      const existing = next.find((s) => s.index === index);
      if (existing) {
        Object.assign(existing, patch);
      } else {
        next.push({
          index,
          screenshot_path: '',
          screen_width: 0,
          screen_height: 0,
          reasoning: '',
          observation: '',
          actions: [] as StepActionDict[],
          is_milestone_completed: false,
          duration_ms: 0,
          ...patch,
        });
        next.sort((a, b) => a.index - b.index);
      }
      return next;
    });
  }, []);

  const handleEvent = useCallback(
    (ev: RunTaskEvent) => {
      switch (ev.type) {
        case 'task_start':
          setSteps([]);
          setEvaluation(null);
          setHaltedReason('');
          setAgentCompleted(false);
          setErrorMessage(null);
          break;
        case 'step_perception':
          upsertStep((ev as any).index, {
            screenshot_path: (ev as any).screenshot_path,
            screen_width: (ev as any).screen_width,
            screen_height: (ev as any).screen_height,
          });
          break;
        case 'step_plan':
          upsertStep((ev as any).index, {
            observation: (ev as any).observation,
            reasoning: (ev as any).reasoning,
            actions: (ev as any).actions,
            is_milestone_completed: (ev as any).is_milestone_completed,
          });
          break;
        case 'step_executed':
          // Currently the executed result is folded into the next perception;
          // no UI mutation needed beyond what step_plan already showed.
          break;
        case 'vm_preparing':
          setVmStatus(
            `[${(ev as any).step ?? '...'}] ${(ev as any).message ?? ''}`.trim(),
          );
          break;
        case 'task_end':
          setHaltedReason((ev as any).halted_reason || '');
          setAgentCompleted(Boolean((ev as any).agent_completed));
          setEvaluation((ev as any).evaluation ?? null);
          setStatus('finished');
          break;
        case 'trajectory':
          // Final canonical dump; replaces the incrementally-built steps.
          {
            const traj = (ev as any).trajectory;
            if (traj && Array.isArray(traj.steps)) {
              setSteps(traj.steps);
            }
          }
          break;
        case 'error':
          setErrorMessage((ev as any).message || 'unknown error');
          setStatus('error');
          break;
        default:
          // Pass-through for any future event types.
          break;
      }
    },
    [upsertStep],
  );

  const handleStart = useCallback(async () => {
    if (!instruction.trim() || status === 'running') return;
    setStatus('running');
    setSteps([]);
    setHaltedReason('');
    setAgentCompleted(false);
    setEvaluation(null);
    setErrorMessage(null);
    setVmStatus(vm.enabled ? '[init] Preparing VM...' : '');

    const ctrl = runTaskStream(
      {
        instruction: instruction.trim(),
        model: model.model,
        api_key: model.apiKey || undefined,
        base_url: model.baseUrl || undefined,
        computer_url: vm.enabled ? await resolveVmComputerUrl(vm.vmName, model.computerUrl || 'http://127.0.0.1:8324') : (model.computerUrl || 'http://127.0.0.1:8324'),
        max_steps: model.maxSteps,
        vm: vm.enabled
          ? {
              name: vm.vmName,
              snapshot: vm.snapshot || undefined,
              local_engine_port: vm.port,
              wait_for_local_engine_seconds: vm.waitSeconds,
            }
          : undefined,
      },
      handleEvent,
    );
    abortRef.current = ctrl.abort;

    try {
      await ctrl.done;
      // If the stream ended without explicit task_end (e.g. abort), keep state.
      setStatus((prev) => (prev === 'running' ? 'finished' : prev));
    } catch (e: any) {
      if (e?.name === 'AbortError') {
        setStatus('idle');
      } else {
        setErrorMessage(e?.message || String(e));
        setStatus('error');
      }
    } finally {
      abortRef.current = null;
    }
  }, [instruction, model, vm, status, handleEvent]);

  const handleAbort = useCallback(() => {
    abortRef.current?.();
  }, []);

  return (
    <div className="flex flex-col md:flex-row h-screen w-screen bg-black/5">
      {/* Left: VNC viewer 鈥?when VM control is enabled, hand it the
          chosen VM name so the auto-connect hook (useLocalVmAutoConnect)
          kicks in without manual fiddling. */}
      <div className="flex-1 min-h-0 md:min-w-0 md:basis-2/3 border-r border-black/10 bg-black">
        <ScreenViewer
          initialVmName={vm.enabled ? vm.vmName : undefined}
          key={vm.enabled ? vm.vmName : 'no-vm'}
        />
      </div>

      {/* Right: control + trajectory */}
      <div className="flex flex-col md:basis-1/3 md:min-w-[340px] md:max-w-[520px] h-full bg-white">
        <div className="px-3 py-3 border-b border-black/10 space-y-3 overflow-y-auto max-h-[60%]">
          <h1 className="text-[14px] font-semibold">OSWorld-Win Benchmark</h1>
          <ModelSelector value={model} onChange={setModel} disabled={status === 'running'} />
          <VmControl value={vm} onChange={setVm} disabled={status === 'running'} />
          <TaskInput
            value={instruction}
            onChange={setInstruction}
            onStart={handleStart}
            onAbort={handleAbort}
            running={status === 'running'}
          />
          {vmStatus && (
            <div className="text-[11px] text-black/70 italic break-words">
              VM: {vmStatus}
            </div>
          )}
        </div>
        <TrajectoryView
          steps={steps}
          status={status}
          haltedReason={haltedReason}
          agentCompleted={agentCompleted}
          evaluation={evaluation}
          errorMessage={errorMessage}
        />
      </div>
    </div>
  );
}

export default BenchmarkRunner;
