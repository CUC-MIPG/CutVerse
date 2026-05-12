/**
 * Shared types for the BenchmarkRunner UI ↔ agent.api wire protocol.
 *
 * These mirror the event dicts emitted by `agent.loop.benchmark_loop` (see
 * /workspace/agent/loop.py) and the request schema of POST /run_task.
 */

export interface ModelProfileInfo {
  name: string;
  model_id: string;
  prompt_family: string;
  agent_type: string;
  coordinate_system: string;
  max_tokens: number;
}

export interface VmSpecPayload {
  name: string;
  snapshot?: string;
  local_engine_port?: number;
  wait_for_local_engine_seconds?: number;
  auto_start?: boolean;
}

export interface RunTaskRequest {
  instruction: string;
  model: string;
  api_key?: string;
  base_url?: string;
  computer_url: string;
  max_steps: number;
  os_name?: string;
  log_dir?: string;
  task_config?: Record<string, unknown>;
  /** Optional Hyper-V VM spec. When provided, the agent reverts/starts
   * the VM and derives `computer_url` itself; the top-level
   * `computer_url` field is then ignored. */
  vm?: VmSpecPayload;
}

export type StepActionDict = Record<string, any>;

export interface StepRecord {
  index: number;
  screenshot_path: string;
  screen_width: number;
  screen_height: number;
  reasoning: string;
  observation: string;
  actions: StepActionDict[];
  is_milestone_completed: boolean;
  duration_ms: number;
  error?: string | null;
}

export interface EvaluationDict {
  success: boolean | null;
  score: number | null;
  reasoning: string;
  metadata?: Record<string, unknown>;
}

export interface TrajectoryDict {
  instruction: string;
  model: string;
  agent_completed: boolean;
  halted_reason: string;
  started_at: number;
  duration_seconds: number;
  num_steps: number;
  steps: StepRecord[];
  evaluation: EvaluationDict | null;
  error?: string | null;
}

// ---- SSE event types -----------------------------------------------------

export interface SSEBaseEvent {
  type: string;
  [k: string]: unknown;
}

export interface TaskStartEvent extends SSEBaseEvent {
  type: 'task_start';
  instruction: string;
  model: string;
  max_steps: number;
}

export interface StepPerceptionEvent extends SSEBaseEvent {
  type: 'step_perception';
  index: number;
  screenshot_path: string;
  screen_width: number;
  screen_height: number;
}

export interface StepPlanEvent extends SSEBaseEvent {
  type: 'step_plan';
  index: number;
  observation: string;
  reasoning: string;
  actions: StepActionDict[];
  is_milestone_completed: boolean;
}

export interface StepExecutedEvent extends SSEBaseEvent {
  type: 'step_executed';
  index: number;
  result: Record<string, unknown>;
}

export interface TaskEndEvent extends SSEBaseEvent {
  type: 'task_end';
  halted_reason: string;
  agent_completed: boolean;
  num_steps: number;
  evaluation: EvaluationDict | null;
}

export interface TrajectoryEvent extends SSEBaseEvent {
  type: 'trajectory';
  trajectory: TrajectoryDict;
}

export interface ErrorEvent extends SSEBaseEvent {
  type: 'error';
  message: string;
}

export type RunTaskEvent =
  | TaskStartEvent
  | StepPerceptionEvent
  | StepPlanEvent
  | StepExecutedEvent
  | TaskEndEvent
  | TrajectoryEvent
  | ErrorEvent
  | SSEBaseEvent;
