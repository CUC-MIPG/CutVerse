/**
 * Workflow 执行数据持久化工具
 * 实现三层数据模型的增量存储
 */

import { supabase } from '@/lib/supabase';
import { compressScreenshot } from './screenshotCompressor';

// ============================================================
// 类型定义
// ============================================================

export interface RunNode {
  id: string;
  run_id: string;
  node_id: string;
  node_type: 'computer-use' | 'tool' | 'rag' | 'export' | 'llm' | 'general';
  title?: string;
  instruction?: string;
  step_index: number;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped';
  reasoning?: string;
  output?: string;
  progress_current?: number;
  progress_total?: number;
  progress_message?: string;
  error_message?: string;
  tokens_used?: number;
  started_at?: string;
  completed_at?: string;
}

export interface NodeAction {
  id: string;
  node_id: string;  // 这是 run_nodes.id (UUID)
  action_type: 'cua_step' | 'tool_call' | 'llm_thought';
  step_index: number;
  status: 'pending' | 'running' | 'completed' | 'failed';
  title?: string;
  reasoning?: string;
  content?: string;
  input?: Record<string, any>;
  output?: Record<string, any>;
  error_message?: string;
  duration_ms?: number;
  screenshot_url?: string;
  screenshot_path?: string;
  screenshot_expires_at?: number;
  action_detail?: {
    type: 'click' | 'type' | 'key' | 'scroll' | 'screenshot' | 'wait';
    x?: number;
    y?: number;
    text?: string;
    key?: string;
  };
  tool_name?: string;
  started_at?: string;
  completed_at?: string;
}

// ============================================================
// 配置
// ============================================================

const SCREENSHOTS_BUCKET = import.meta.env.VITE_SUPABASE_SCREENSHOTS_BUCKET || 'useit-chat';
const SCREENSHOT_QUALITY = parseFloat(import.meta.env.VITE_SCREENSHOT_QUALITY || '0.8');
const SCREENSHOT_MAX_WIDTH = parseInt(import.meta.env.VITE_SCREENSHOT_MAX_WIDTH || '1920');
const SCREENSHOT_MAX_HEIGHT = parseInt(import.meta.env.VITE_SCREENSHOT_MAX_HEIGHT || '1080');
const SIGNED_URL_EXPIRATION = 86400; // 24 hours

// ============================================================
// Run Nodes 操作
// ============================================================

/**
 * 创建新的 Node 执行记录
 */
export async function createRunNode(
  runId: string,
  nodeId: string,
  nodeType: RunNode['node_type'],
  stepIndex: number,
  options?: {
    title?: string;
    instruction?: string;
  }
): Promise<RunNode> {
  console.log(`[Persistence] 📝 Creating run_node: ${nodeId} (${nodeType})`);
  
  const { data, error } = await supabase
    .from('run_nodes')
    .insert({
      run_id: runId,
      node_id: nodeId,
      node_type: nodeType,
      step_index: stepIndex,
      status: 'running',
      title: options?.title,
      instruction: options?.instruction,
      started_at: new Date().toISOString(),
    })
    .select()
    .single();

  if (error) {
    console.error('[Persistence] ❌ Failed to create run_node:', error);
    throw error;
  }

  console.log(`[Persistence] ✅ Created run_node: ${data.id}`);
  return data as RunNode;
}

/**
 * 更新 Node 状态
 */
export async function updateRunNodeStatus(
  runNodeId: string,
  status: RunNode['status'],
  options?: {
    reasoning?: string;
    output?: string;
    error_message?: string;
    tokens_used?: number;
    progress_current?: number;
    progress_total?: number;
    progress_message?: string;
  }
): Promise<void> {
  console.log(`[Persistence] 📝 Updating run_node ${runNodeId} status: ${status}`);
  
  const updateData: Record<string, any> = { status };
  
  if (options?.reasoning !== undefined) updateData.reasoning = options.reasoning;
  if (options?.output !== undefined) updateData.output = options.output;
  if (options?.error_message !== undefined) updateData.error_message = options.error_message;
  if (options?.tokens_used !== undefined) updateData.tokens_used = options.tokens_used;
  if (options?.progress_current !== undefined) updateData.progress_current = options.progress_current;
  if (options?.progress_total !== undefined) updateData.progress_total = options.progress_total;
  if (options?.progress_message !== undefined) updateData.progress_message = options.progress_message;
  
  if (status === 'completed' || status === 'failed') {
    updateData.completed_at = new Date().toISOString();
  }

  const { error } = await supabase
    .from('run_nodes')
    .update(updateData)
    .eq('id', runNodeId);

  if (error) {
    console.error('[Persistence] ❌ Failed to update run_node:', error);
    throw error;
  }

  console.log(`[Persistence] ✅ Updated run_node ${runNodeId}`);
}

/**
 * 更新 Node 进度
 */
export async function updateRunNodeProgress(
  runNodeId: string,
  current: number,
  total?: number,
  message?: string
): Promise<void> {
  const { error } = await supabase
    .from('run_nodes')
    .update({
      progress_current: current,
      progress_total: total,
      progress_message: message,
    })
    .eq('id', runNodeId);

  if (error) {
    console.error('[Persistence] ❌ Failed to update progress:', error);
    // 不抛出错误，进度更新失败不应阻塞主流程
  }
}

// ============================================================
// Node Actions 操作
// ============================================================

/**
 * 创建 CUA Step 记录（含截图上传）
 */
export async function createCuaStepAction(
  runNodeId: string,
  stepIndex: number,
  userId: string,
  options: {
    title?: string;
    screenshotBase64?: string;
    reasoning?: string;
    content?: string;
    actionDetail?: NodeAction['action_detail'];
  }
): Promise<NodeAction> {
  console.log(`[Persistence] 📸 Creating CUA step ${stepIndex} for node ${runNodeId}`);
  
  let screenshotUrl: string | undefined;
  let screenshotPath: string | undefined;
  let screenshotExpiresAt: number | undefined;

  // 上传截图
  if (options.screenshotBase64) {
    try {
      const uploadResult = await uploadScreenshot(
        options.screenshotBase64,
        userId,
        runNodeId,
        stepIndex
      );
      screenshotUrl = uploadResult.url;
      screenshotPath = uploadResult.path;
      screenshotExpiresAt = uploadResult.expiresAt;
    } catch (e) {
      console.error('[Persistence] ⚠️ Screenshot upload failed, continuing without:', e);
    }
  }

  const { data, error } = await supabase
    .from('node_actions')
    .insert({
      node_id: runNodeId,
      action_type: 'cua_step',
      step_index: stepIndex,
      status: 'running',
      title: options.title || `Step ${stepIndex}`,
      reasoning: options.reasoning,
      content: options.content,
      action_detail: options.actionDetail,
      screenshot_url: screenshotUrl,
      screenshot_path: screenshotPath,
      screenshot_expires_at: screenshotExpiresAt,
      started_at: new Date().toISOString(),
    })
    .select()
    .single();

  if (error) {
    console.error('[Persistence] ❌ Failed to create CUA step:', error);
    throw error;
  }

  console.log(`[Persistence] ✅ Created CUA step: ${data.id}`);
  return data as NodeAction;
}

/**
 * 更新 CUA Step（动作完成后）
 */
export async function updateCuaStepAction(
  actionId: string,
  options: {
    status?: NodeAction['status'];
    reasoning?: string;
    content?: string;
    actionDetail?: NodeAction['action_detail'];
    duration_ms?: number;
    error_message?: string;
  }
): Promise<void> {
  console.log(`[Persistence] 📝 Updating CUA step ${actionId}`);
  
  const updateData: Record<string, any> = {};
  
  if (options.status !== undefined) updateData.status = options.status;
  if (options.reasoning !== undefined) updateData.reasoning = options.reasoning;
  if (options.content !== undefined) updateData.content = options.content;
  if (options.actionDetail !== undefined) updateData.action_detail = options.actionDetail;
  if (options.duration_ms !== undefined) updateData.duration_ms = options.duration_ms;
  if (options.error_message !== undefined) updateData.error_message = options.error_message;
  
  if (options.status === 'completed' || options.status === 'failed') {
    updateData.completed_at = new Date().toISOString();
  }

  const { error } = await supabase
    .from('node_actions')
    .update(updateData)
    .eq('id', actionId);

  if (error) {
    console.error('[Persistence] ❌ Failed to update CUA step:', error);
    throw error;
  }

  console.log(`[Persistence] ✅ Updated CUA step ${actionId}`);
}

/**
 * 创建 Tool Call 记录
 */
export async function createToolCallAction(
  runNodeId: string,
  stepIndex: number,
  toolName: string,
  options: {
    title?: string;
    input?: Record<string, any>;
    reasoning?: string;
  }
): Promise<NodeAction> {
  console.log(`[Persistence] 🔧 Creating tool call: ${toolName}`);
  
  const { data, error } = await supabase
    .from('node_actions')
    .insert({
      node_id: runNodeId,
      action_type: 'tool_call',
      step_index: stepIndex,
      status: 'running',
      title: options.title || toolName,
      tool_name: toolName,
      input: options.input,
      reasoning: options.reasoning,
      started_at: new Date().toISOString(),
    })
    .select()
    .single();

  if (error) {
    console.error('[Persistence] ❌ Failed to create tool call:', error);
    throw error;
  }

  console.log(`[Persistence] ✅ Created tool call: ${data.id}`);
  return data as NodeAction;
}

/**
 * 更新 Tool Call（完成后）
 */
export async function updateToolCallAction(
  actionId: string,
  options: {
    status: NodeAction['status'];
    output?: Record<string, any>;
    reasoning?: string;
    duration_ms?: number;
    error_message?: string;
  }
): Promise<void> {
  console.log(`[Persistence] 📝 Updating tool call ${actionId}`);
  
  const updateData: Record<string, any> = {
    status: options.status,
    completed_at: new Date().toISOString(),
  };
  
  if (options.output !== undefined) updateData.output = options.output;
  if (options.reasoning !== undefined) updateData.reasoning = options.reasoning;
  if (options.duration_ms !== undefined) updateData.duration_ms = options.duration_ms;
  if (options.error_message !== undefined) updateData.error_message = options.error_message;

  const { error } = await supabase
    .from('node_actions')
    .update(updateData)
    .eq('id', actionId);

  if (error) {
    console.error('[Persistence] ❌ Failed to update tool call:', error);
    throw error;
  }

  console.log(`[Persistence] ✅ Updated tool call ${actionId}`);
}

// ============================================================
// 截图上传
// ============================================================

interface UploadResult {
  url: string;
  path: string;
  expiresAt: number;
}

/**
 * 上传并压缩截图
 */
async function uploadScreenshot(
  base64Image: string,
  userId: string,
  runNodeId: string,
  stepIndex: number
): Promise<UploadResult> {
  // 压缩截图
  const blob = await compressScreenshot(
    base64Image,
    SCREENSHOT_MAX_WIDTH,
    SCREENSHOT_MAX_HEIGHT,
    SCREENSHOT_QUALITY
  );

  // 生成路径: {userId}/{runNodeId}/{stepIndex}.jpg
  const timestamp = Date.now();
  const filePath = `${userId}/${runNodeId}/${stepIndex}_${timestamp}.jpg`;

  // 上传到 Storage
  const { data, error } = await supabase.storage
    .from(SCREENSHOTS_BUCKET)
    .upload(filePath, blob, {
      cacheControl: '3600',
      upsert: true,
    });

  if (error) {
    console.error('[Persistence] ❌ Screenshot upload failed:', error);
    throw error;
  }

  // 生成 Signed URL
  const { data: signedUrlData, error: signedUrlError } = await supabase.storage
    .from(SCREENSHOTS_BUCKET)
    .createSignedUrl(filePath, SIGNED_URL_EXPIRATION);

  if (signedUrlError) {
    console.error('[Persistence] ❌ Failed to create signed URL:', signedUrlError);
    throw signedUrlError;
  }

  const expiresAt = Math.floor(Date.now() / 1000) + SIGNED_URL_EXPIRATION;

  return {
    url: signedUrlData.signedUrl,
    path: filePath,
    expiresAt,
  };
}

/**
 * 刷新过期的 Signed URL
 */
export async function refreshSignedUrl(path: string): Promise<string> {
  const { data, error } = await supabase.storage
    .from(SCREENSHOTS_BUCKET)
    .createSignedUrl(path, SIGNED_URL_EXPIRATION);

  if (error) {
    console.error('[Persistence] ❌ Failed to refresh signed URL:', error);
    throw error;
  }

  return data.signedUrl;
}

// ============================================================
// 查询操作
// ============================================================

/**
 * 加载 Workflow Run 的完整执行数据
 */
export async function loadWorkflowRunData(runId: string): Promise<{
  run: any;
  nodes: (RunNode & { actions: NodeAction[] })[];
}> {
  console.log(`[Persistence] 📖 Loading workflow run data: ${runId}`);

  // 加载 workflow_run
  const { data: run, error: runError } = await supabase
    .from('workflow_runs')
    .select('*')
    .eq('id', runId)
    .single();

  if (runError) {
    console.error('[Persistence] ❌ Failed to load workflow_run:', runError);
    throw runError;
  }

  // 加载 nodes 和 actions
  const { data: nodes, error: nodesError } = await supabase
    .from('run_nodes')
    .select(`
      *,
      actions:node_actions(*)
    `)
    .eq('run_id', runId)
    .order('step_index', { ascending: true });

  if (nodesError) {
    console.error('[Persistence] ❌ Failed to load run_nodes:', nodesError);
    throw nodesError;
  }

  // 排序 actions
  const sortedNodes = (nodes || []).map(node => ({
    ...node,
    actions: (node.actions || []).sort((a: any, b: any) => a.step_index - b.step_index),
  }));

  console.log(`[Persistence] ✅ Loaded ${sortedNodes.length} nodes`);
  return { run, nodes: sortedNodes };
}

/**
 * 检查并刷新过期的截图 URL
 */
export async function refreshExpiredScreenshots(
  actions: NodeAction[]
): Promise<NodeAction[]> {
  const now = Math.floor(Date.now() / 1000);
  const refreshedActions: NodeAction[] = [];

  for (const action of actions) {
    if (
      action.screenshot_path &&
      action.screenshot_expires_at &&
      action.screenshot_expires_at < now
    ) {
      try {
        const newUrl = await refreshSignedUrl(action.screenshot_path);
        refreshedActions.push({
          ...action,
          screenshot_url: newUrl,
          screenshot_expires_at: now + SIGNED_URL_EXPIRATION,
        });
      } catch (e) {
        console.warn('[Persistence] ⚠️ Failed to refresh URL for:', action.screenshot_path);
        refreshedActions.push(action);
      }
    } else {
      refreshedActions.push(action);
    }
  }

  return refreshedActions;
}

