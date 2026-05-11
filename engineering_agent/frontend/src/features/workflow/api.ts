/**
 * Workflow API 封装
 * 
 * 使用 Supabase 直接操作 workflows 表
 */

import { supabase } from '@/lib/supabase';
import { API_URL } from '@/config/runtimeEnv';
import type {
  Graph,
  Workflow,
  WorkflowListItem,
  PublicWorkflowListItem,
  WorkflowPublication,
  CreateWorkflowParams,
  UpdateWorkflowParams,
  UpdatePublicationParams,
  BundledAsset,
  DEFAULT_GRAPH,
} from './types';

// ==================== 错误处理 ====================

export class WorkflowApiError extends Error {
  code: string;
  details?: any;

  constructor(code: string, message: string, details?: any) {
    super(message);
    this.name = 'WorkflowApiError';
    this.code = code;
    this.details = details;
  }
}

function handleSupabaseError(error: any): never {
  console.error('Supabase error:', JSON.stringify(error, null, 2));

  if (error.code === 'PGRST116') {
    throw new WorkflowApiError('WORKFLOW_NOT_FOUND', 'Workflow not found');
  }

  if (error.code === '42501' || error.message?.includes('permission')) {
    throw new WorkflowApiError('PERMISSION_DENIED', 'Permission denied');
  }

  throw new WorkflowApiError(
    'SUPABASE_ERROR',
    error.message || 'Database operation failed',
    error
  );
}

// ==================== API 方法 ====================

/**
 * 获取当前用户的工作流列表（仅自己拥有的，不含他人的公共工作流）
 */
export async function getWorkflowList(): Promise<WorkflowListItem[]> {
  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    throw new WorkflowApiError('PERMISSION_DENIED', 'Please sign in first');
  }

  const { data, error } = await supabase
    .from('workflows')
    .select('id, name, description, updated_at, is_public, definition')
    .eq('owner_id', user.id)
    .order('updated_at', { ascending: false });

  if (error) handleSupabaseError(error);
  return data as WorkflowListItem[];
}

/**
 * 获取单个工作流详情（含图数据）
 */
export async function getWorkflow(id: string): Promise<Workflow> {
  const { data, error } = await supabase
    .from('workflows')
    .select('*')
    .eq('id', id)
    .single();

  if (error) handleSupabaseError(error);
  return data as Workflow;
}

/**
 * 获取工作流的图数据
 */
export async function getWorkflowGraph(id: string): Promise<Graph> {
  const workflow = await getWorkflow(id);
  return workflow.definition;
}

/**
 * 创建新工作流
 * @returns 创建的工作流（包含自动生成的 UUID）
 */
export async function createWorkflow(params: CreateWorkflowParams): Promise<Workflow> {
  // Get current user
  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    throw new WorkflowApiError('PERMISSION_DENIED', 'Please sign in first');
  }

  const defaultGraph: Graph = {
    nodes: [],
    edges: [],
    viewport: { x: 0, y: 0, zoom: 1 },
  };

  const { data, error } = await supabase
    .from('workflows')
    .insert({
      name: params.name,
      description: params.description || null,
      definition: params.definition || defaultGraph,
      owner_id: user.id,
    })
    .select()
    .single();

  if (error) handleSupabaseError(error);
  return data as Workflow;
}

/**
 * 更新工作流
 */
export async function updateWorkflow(
  id: string,
  params: UpdateWorkflowParams
): Promise<Workflow> {
  const updateData: Record<string, any> = {
    updated_at: new Date().toISOString(),
  };

  if (params.name !== undefined) updateData.name = params.name;
  if (params.description !== undefined) updateData.description = params.description;
  if (params.definition !== undefined) updateData.definition = params.definition;
  if (params.is_public !== undefined) updateData.is_public = params.is_public;
  if (params.quick_start_messages !== undefined) updateData.quick_start_messages = params.quick_start_messages;

  const { data, error } = await supabase
    .from('workflows')
    .update(updateData)
    .eq('id', id)
    .select()
    .single();

  if (error) handleSupabaseError(error);
  return data as Workflow;
}

/**
 * 保存工作流图数据
 */
export async function saveWorkflowGraph(id: string, graph: Graph): Promise<void> {
  const { error } = await supabase
    .from('workflows')
    .update({
      definition: graph,
      updated_at: new Date().toISOString(),
    })
    .eq('id', id);

  if (error) handleSupabaseError(error);
}

/**
 * 删除工作流
 */
export async function deleteWorkflow(id: string): Promise<void> {
  const { error } = await supabase
    .from('workflows')
    .delete()
    .eq('id', id);

  if (error) handleSupabaseError(error);
}

/**
 * 复制工作流
 */
export async function duplicateWorkflow(id: string): Promise<Workflow> {
  // 1. 获取原工作流
  const original = await getWorkflow(id);

  // 2. 创建副本
  return createWorkflow({
    name: `${original.name} (副本)`,
    description: original.description || undefined,
    definition: original.definition,
  });
}

/**
 * 检查工作流是否存在
 */
export async function workflowExists(id: string): Promise<boolean> {
  const { data, error } = await supabase
    .from('workflows')
    .select('id')
    .eq('id', id)
    .maybeSingle();

  if (error) handleSupabaseError(error);
  return data !== null;
}

// ==================== 实时订阅 ====================

export type WorkflowChangeCallback = (workflow: Workflow) => void;

/**
 * 订阅工作流变更（用于多人协作）
 * @returns 取消订阅函数
 */
export function subscribeToWorkflow(
  id: string,
  onUpdate: WorkflowChangeCallback
): () => void {
  const channel = supabase
    .channel(`workflow:${id}`)
    .on(
      'postgres_changes',
      {
        event: 'UPDATE',
        schema: 'public',
        table: 'workflows',
        filter: `id=eq.${id}`,
      },
      (payload) => {
        onUpdate(payload.new as Workflow);
      }
    )
    .subscribe();

  return () => {
    channel.unsubscribe();
  };
}

// ==================== 公共工作流 ====================

/**
 * 获取首页推荐工作流（已发布且标记为 featured 的）
 * 从 workflow_publications join workflows 查询
 */
export async function getPublicWorkflows(): Promise<PublicWorkflowListItem[]> {
  const { data, error } = await supabase
    .from('workflow_publications')
    .select(`
      status, is_featured, sort_order, category, tags, icon, cover_url,
      fork_count, run_count, bundled_skills, example_files, featured_at,
      workflow:workflows!inner(id, name, description, updated_at, is_public, quick_start_messages)
    `)
    .eq('is_featured', true)
    .eq('status', 'published')
    .order('sort_order', { ascending: true })
    .order('featured_at', { ascending: false });

  if (error) handleSupabaseError(error);

  return (data || []).map((row: any) => ({
    id: row.workflow.id,
    name: row.workflow.name,
    description: row.workflow.description,
    updated_at: row.workflow.updated_at,
    is_public: row.workflow.is_public,
    status: row.status,
    is_featured: row.is_featured,
    sort_order: row.sort_order,
    category: row.category,
    tags: row.tags,
    icon: row.icon,
    cover_url: row.cover_url,
    fork_count: row.fork_count,
    run_count: row.run_count,
    bundled_skills: row.bundled_skills,
    example_files: row.example_files,
    quick_start_messages: row.workflow.quick_start_messages,
  }));
}

// ==================== Publication CRUD ====================

/**
 * 获取工作流的发布信息
 */
export async function getWorkflowPublication(workflowId: string): Promise<WorkflowPublication | null> {
  const { data, error } = await supabase
    .from('workflow_publications')
    .select('*')
    .eq('workflow_id', workflowId)
    .maybeSingle();

  if (error) handleSupabaseError(error);
  return data as WorkflowPublication | null;
}

/**
 * 创建或更新工作流的发布信息（upsert）
 */
export async function upsertWorkflowPublication(
  workflowId: string,
  params: UpdatePublicationParams
): Promise<WorkflowPublication> {
  const upsertData: Record<string, any> = {
    workflow_id: workflowId,
    updated_at: new Date().toISOString(),
  };

  if (params.status !== undefined) upsertData.status = params.status;
  if (params.category !== undefined) upsertData.category = params.category;
  if (params.tags !== undefined) upsertData.tags = params.tags;
  if (params.icon !== undefined) upsertData.icon = params.icon;
  if (params.cover_url !== undefined) upsertData.cover_url = params.cover_url;
  if (params.bundled_skills !== undefined) upsertData.bundled_skills = params.bundled_skills;
  if (params.example_files !== undefined) upsertData.example_files = params.example_files;

  const { data, error } = await supabase
    .from('workflow_publications')
    .upsert(upsertData, { onConflict: 'workflow_id' })
    .select()
    .single();

  if (error) handleSupabaseError(error);
  return data as WorkflowPublication;
}

/**
 * 从公共工作流复制到自己的工作流
 */
export async function forkPublicWorkflow(id: string): Promise<Workflow> {
  const original = await getWorkflow(id);

  if (!original.is_public) {
    throw new WorkflowApiError('PERMISSION_DENIED', 'Cannot fork non-public workflow');
  }

  return createWorkflow({
    name: `${original.name} (Fork)`,
    description: original.description || undefined,
    definition: original.definition,
  });
}

// ==================== Workflow Assets (S3 presign) ====================

async function getSupabaseAccessToken(): Promise<string> {
  const { data: { session } } = await supabase.auth.getSession();
  if (!session?.access_token) {
    throw new WorkflowApiError('PERMISSION_DENIED', 'No active session');
  }
  return session.access_token;
}

export interface AssetPresignUploadRequest {
  workflow_id: string;
  asset_type: 'skill' | 'example';
  files: Array<{
    filename: string;
    relative_path: string;
    content_type?: string;
    size_bytes?: number;
  }>;
}

export interface AssetPresignUploadFile {
  filename: string;
  relative_path: string;
  s3_key: string;
  upload_url: string;
  headers: Record<string, string>;
  expires_at: string;
}

export interface AssetPresignUploadResponse {
  workflow_id: string;
  asset_type: string;
  files: AssetPresignUploadFile[];
}

export async function presignWorkflowAssetUpload(
  request: AssetPresignUploadRequest
): Promise<AssetPresignUploadResponse> {
  const token = await getSupabaseAccessToken();
  const res = await fetch(`${API_URL}/upload/workflow-assets/presign`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => 'Unknown error');
    throw new WorkflowApiError('PRESIGN_FAILED', `Failed to presign upload: ${detail}`);
  }
  return (await res.json()) as AssetPresignUploadResponse;
}

export interface AssetPresignDownloadRequest {
  workflow_id: string;
  files: Array<{ s3_key: string }>;
}

export interface AssetPresignDownloadFile {
  s3_key: string;
  download_url: string;
  expires_at: string;
}

export interface AssetPresignDownloadResponse {
  workflow_id: string;
  files: AssetPresignDownloadFile[];
}

export async function presignWorkflowAssetDownload(
  request: AssetPresignDownloadRequest
): Promise<AssetPresignDownloadResponse> {
  const token = await getSupabaseAccessToken();
  const res = await fetch(`${API_URL}/download/workflow-assets/presign`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => 'Unknown error');
    throw new WorkflowApiError('PRESIGN_FAILED', `Failed to presign download: ${detail}`);
  }
  return (await res.json()) as AssetPresignDownloadResponse;
}

// ==================== 导出统一 API 对象 ====================

export const workflowApi = {
  // 基础 CRUD
  list: getWorkflowList,
  get: getWorkflow,
  getGraph: getWorkflowGraph,
  create: createWorkflow,
  update: updateWorkflow,
  saveGraph: saveWorkflowGraph,
  delete: deleteWorkflow,
  duplicate: duplicateWorkflow,
  exists: workflowExists,

  // 实时订阅
  subscribe: subscribeToWorkflow,

  // 公共工作流
  listPublic: getPublicWorkflows,
  fork: forkPublicWorkflow,

  // Publication (workflow_publications table)
  getPublication: getWorkflowPublication,
  upsertPublication: upsertWorkflowPublication,

  // Workflow assets (S3)
  presignAssetUpload: presignWorkflowAssetUpload,
  presignAssetDownload: presignWorkflowAssetDownload,
};

export default workflowApi;

