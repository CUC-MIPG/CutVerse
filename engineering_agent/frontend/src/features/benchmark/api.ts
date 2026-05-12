/**
 * Thin HTTP client for the host-side `agent.api` FastAPI service.
 *
 * The agent is expected to run on the same machine as the frontend at
 * http://127.0.0.1:8326 (configurable via the AGENT_URL constant below).
 */

import type { ModelProfileInfo, RunTaskEvent, RunTaskRequest } from './types';

export const DEFAULT_AGENT_URL = 'http://127.0.0.1:8326';

function agentBase(): string {
  // Allow overriding via an env-var-style global in case devs run the API
  // on a different port. Falls back to the default.
  const fromWindow =
    typeof window !== 'undefined' && (window as any).__OSWORLD_AGENT_URL__;
  return (fromWindow as string) || DEFAULT_AGENT_URL;
}

export async function fetchModelProfiles(): Promise<Record<string, ModelProfileInfo>> {
  const r = await fetch(`${agentBase()}/models`);
  if (!r.ok) throw new Error(`GET /models failed: ${r.status}`);
  const data = await r.json();
  return data.profiles || {};
}

export async function fetchAgentHealth(): Promise<{ status: string; service: string }> {
  const r = await fetch(`${agentBase()}/health`);
  if (!r.ok) throw new Error(`GET /health failed: ${r.status}`);
  return r.json();
}

/**
 * Stream a /run_task SSE response and invoke `onEvent` for each decoded
 * JSON event. Returns an AbortController whose `.abort()` cancels the stream.
 */
export function runTaskStream(
  req: RunTaskRequest,
  onEvent: (event: RunTaskEvent) => void,
): { abort: () => void; done: Promise<void> } {
  const ctrl = new AbortController();

  const done = (async () => {
    const resp = await fetch(`${agentBase()}/run_task`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
      signal: ctrl.signal,
    });
    if (!resp.ok || !resp.body) {
      const text = await resp.text().catch(() => '');
      throw new Error(`POST /run_task failed: ${resp.status} ${text}`);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buf = '';

    try {
      // eslint-disable-next-line no-constant-condition
      while (true) {
        const { done: streamDone, value } = await reader.read();
        if (streamDone) break;
        buf += decoder.decode(value, { stream: true });
        // SSE event boundary = blank line
        const parts = buf.split('\n\n');
        buf = parts.pop() ?? '';
        for (const chunk of parts) {
          const line = chunk
            .split('\n')
            .filter((l) => l.startsWith('data: '))
            .map((l) => l.slice(6))
            .join('\n');
          if (!line) continue;
          try {
            const evt = JSON.parse(line) as RunTaskEvent;
            onEvent(evt);
          } catch (e) {
            // Forward as a synthetic error event so the UI doesn't choke.
            onEvent({ type: 'error', message: `SSE parse error: ${(e as Error).message}` });
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  })();

  return { abort: () => ctrl.abort(), done };
}
