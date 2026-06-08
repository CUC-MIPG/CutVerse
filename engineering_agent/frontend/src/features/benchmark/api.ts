/**
 * Thin HTTP client for the host-side `agent.api` FastAPI service.
 *
 * The agent is expected to run on the same machine as the frontend at
 * http://127.0.0.1:8326 (configurable via the AGENT_URL constant below).
 */

import type { ModelProfileInfo, RunTaskEvent, RunTaskRequest } from './types';

export const DEFAULT_AGENT_URL = 'http://127.0.0.1:8326';

const FALLBACK_AGENT_BASES = [
  'http://127.0.0.1:8326',
  'http://localhost:8326',
  'http://127.0.0.1:18326',
  'http://localhost:18326',
];

function agentBase(): string {
  // Allow overriding via an env-var-style global in case devs run the API
  // on a different port. Falls back to the default.
  const fromWindow =
    typeof window !== 'undefined' && (window as any).__OSWORLD_AGENT_URL__;
  const fromVite = (import.meta as any)?.env?.VITE_AGENT_URL as string | undefined;
  return (fromWindow as string) || fromVite || DEFAULT_AGENT_URL;
}

function agentBases(): string[] {
  const primary = agentBase();
  const all = [primary, ...FALLBACK_AGENT_BASES];
  return Array.from(new Set(all));
}

export async function fetchModelProfiles(): Promise<Record<string, ModelProfileInfo>> {
  const errors: string[] = [];
  for (const base of agentBases()) {
    try {
      const r = await fetch(`${base}/models`);
      if (!r.ok) {
        errors.push(`GET ${base}/models failed: ${r.status}`);
        continue;
      }
      const data = await r.json();
      return data.profiles || {};
    } catch (e: any) {
      errors.push(`GET ${base}/models failed: ${e?.message || String(e)}`);
    }
  }
  throw new Error(errors.length > 0 ? errors.join(' | ') : 'GET /models failed: unknown error');
}

export async function fetchAgentHealth(): Promise<{ status: string; service: string }> {
  const errors: string[] = [];
  for (const base of agentBases()) {
    try {
      const r = await fetch(`${base}/health`);
      if (!r.ok) {
        errors.push(`GET ${base}/health failed: ${r.status}`);
        continue;
      }
      return r.json();
    } catch (e: any) {
      errors.push(`GET ${base}/health failed: ${e?.message || String(e)}`);
    }
  }
  throw new Error(errors.length > 0 ? errors.join(' | ') : 'GET /health failed: unknown error');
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
    let resp: Response | null = null;
    let finalUrl = '';
    let lastError = '';
    for (const base of agentBases()) {
      finalUrl = `${base}/run_task`;
      try {
        const candidate = await fetch(finalUrl, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(req),
          signal: ctrl.signal,
        });
        if (!candidate.ok || !candidate.body) {
          const text = await candidate.text().catch(() => '');
          lastError = `POST ${finalUrl} failed: ${candidate.status} ${text}`;
          continue;
        }
        resp = candidate;
        break;
      } catch (e: any) {
        if (e?.name === 'AbortError') throw e;
        lastError = `POST ${finalUrl} failed: ${e?.message || String(e)}`;
      }
    }
    if (!resp || !resp.body) {
      throw new Error(lastError || `POST ${finalUrl} failed: unknown error`);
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
