import { useMemo } from 'react';
import { GitBranch } from 'lucide-react';
import { BUILTIN_AGENTS, type AgentConfig } from '../config';
import { useWorkflowList } from '@/features/workflow';

/**
 * Merge builtin chat agents with user's workflows ("My Workflows") to show in dropdown menu.
 *
 * Dynamic workflow agent id format: `workflow:{workflowId}`
 * - workflow_id: the underlying workflow UUID from Supabase (sent to backend as workflow_id)
 */
export function useChatAgents(): { agents: AgentConfig[]; loading: boolean } {
  const { workflows, loading } = useWorkflowList();

  const normalizeName = (name: string) => {
    return (name || '')
      .replace(/\s+/g, '')
      .replace(/（官方）|\(官方\)|官方/g, '')
      .replace(/助手/g, '')
      .toLowerCase();
  };

  // If we already have an official/public workflow in DB, hide the legacy builtin item
  // to avoid duplicated entries in the selector dropdown.
  const officialWorkflowNameSet = useMemo(() => {
    const set = new Set<string>();
    for (const w of workflows || []) {
      if (w?.is_public && /官方/.test(w?.name || '')) {
        set.add(normalizeName(w.name));
      }
    }
    return set;
  }, [workflows]);

  const dynamicWorkflowAgents = useMemo<AgentConfig[]>(() => {
    return (workflows || []).map((w) => {
      // 使用 workflow 的 description 作为欢迎消息，如果没有则使用默认消息
      const welcomeMessage = w.description
        ? w.description
        : `Please enter your input to start running this workflow.`;

      return {
        id: `workflow:${w.id}`,
        workflow_id: w.id,
        label: w.name,
        desc: w.description || 'My Workflow',
        icon: GitBranch,
        color: 'text-black/60',
        welcomeMessage,
        endpoint: '/api/v1/workflow',
      };
    });
  }, [workflows]);

  const agents = useMemo(() => {
    const visibleBuiltins = BUILTIN_AGENTS.filter((a) => !officialWorkflowNameSet.has(normalizeName(a.label)));
    // Builtins first, then workflows
    return [...visibleBuiltins, ...dynamicWorkflowAgents];
  }, [dynamicWorkflowAgents, officialWorkflowNameSet]);

  return { agents, loading };
}


