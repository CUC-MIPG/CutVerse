import React from 'react';
import type { StepRecord, EvaluationDict } from './types';

interface Props {
  steps: StepRecord[];
  status: 'idle' | 'running' | 'finished' | 'error';
  haltedReason?: string;
  agentCompleted?: boolean;
  evaluation?: EvaluationDict | null;
  errorMessage?: string | null;
}

function ActionPill({ action }: { action: Record<string, any> }) {
  const t = String(action.type ?? '?');
  const extra: string[] = [];
  if (action.x != null && action.y != null) extra.push(`(${action.x}, ${action.y})`);
  if (typeof action.text === 'string' && action.text) {
    extra.push(`text="${action.text.length > 24 ? action.text.slice(0, 24) + '…' : action.text}"`);
  }
  if (Array.isArray(action.keys)) extra.push(`keys=[${action.keys.join('+')}]`);
  if (typeof action.key === 'string') extra.push(`key=${action.key}`);
  if (action.scroll_x || action.scroll_y) {
    extra.push(`dx=${action.scroll_x ?? 0} dy=${action.scroll_y ?? 0}`);
  }
  return (
    <span className="inline-block text-[11px] font-mono px-1.5 py-0.5 rounded-sm bg-black/5 mr-1 mb-1">
      {t}
      {extra.length ? ` ${extra.join(' ')}` : ''}
    </span>
  );
}

function StepCard({ step }: { step: StepRecord }) {
  return (
    <div className="border border-black/10 rounded-sm p-2 mb-2 bg-white">
      <div className="flex justify-between items-center mb-1">
        <div className="text-[12px] font-semibold">
          Step {step.index + 1}
          {step.is_milestone_completed && (
            <span className="ml-2 text-green-700 text-[11px]">milestone ✓</span>
          )}
        </div>
        <div className="text-[10px] text-black/50 font-mono">
          {step.screen_width}×{step.screen_height} · {Math.round(step.duration_ms)} ms
        </div>
      </div>
      {step.observation && (
        <div className="text-[12px] mb-1">
          <span className="text-black/50 mr-1">Observation:</span>
          {step.observation}
        </div>
      )}
      {step.reasoning && (
        <div className="text-[12px] mb-1 text-black/80 whitespace-pre-wrap">
          <span className="text-black/50 mr-1">Reasoning:</span>
          {step.reasoning}
        </div>
      )}
      {step.actions.length > 0 && (
        <div className="text-[12px]">
          <span className="text-black/50 mr-1">Actions:</span>
          {step.actions.map((a, i) => (
            <ActionPill key={i} action={a} />
          ))}
        </div>
      )}
      {step.error && (
        <div className="text-[11px] text-red-700 mt-1">Error: {step.error}</div>
      )}
    </div>
  );
}

export function TrajectoryView({
  steps,
  status,
  haltedReason,
  agentCompleted,
  evaluation,
  errorMessage,
}: Props) {
  return (
    <div className="flex-1 min-h-0 overflow-y-auto px-2 py-2 bg-black/5">
      {status === 'idle' && steps.length === 0 && (
        <div className="text-[12px] text-black/50 p-2">
          No task running. Configure the model + task above and press “Start task”.
        </div>
      )}
      {steps.map((s) => (
        <StepCard key={s.index} step={s} />
      ))}
      {(status === 'finished' || status === 'error') && (
        <div className="border border-black/15 rounded-sm p-2 mt-2 bg-white">
          <div className="text-[12px] font-semibold mb-1">Run finished</div>
          <div className="text-[12px]">
            <span className="text-black/50">Halted reason:</span> {haltedReason || '—'}
          </div>
          <div className="text-[12px]">
            <span className="text-black/50">Agent-reported completion:</span>{' '}
            {agentCompleted ? 'yes' : 'no'}
          </div>
          {evaluation && (
            <div className="text-[12px] mt-1">
              <span className="text-black/50">Evaluation:</span>{' '}
              {evaluation.success === true
                ? 'PASS'
                : evaluation.success === false
                  ? 'FAIL'
                  : 'inconclusive'}
              {evaluation.score != null && <span> · score {evaluation.score.toFixed(2)}</span>}
              {evaluation.reasoning && (
                <div className="mt-0.5 text-black/70 whitespace-pre-wrap">{evaluation.reasoning}</div>
              )}
            </div>
          )}
          {errorMessage && (
            <div className="text-[12px] text-red-700 mt-1">Error: {errorMessage}</div>
          )}
        </div>
      )}
    </div>
  );
}
