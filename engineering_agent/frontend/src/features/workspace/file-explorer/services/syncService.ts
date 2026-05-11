import { API_URL } from '@/config/runtimeEnv';
import { supabase } from '@/lib/supabase';
import type { FileNode } from '../types';

export interface LocalFileInfo {
  filename: string;
  path?: string;
  last_modified?: string; // ISO 8601
  etag?: string; // MD5 hash
  size_bytes?: number;
}

export interface BatchSyncRequest {
  project_id: string;
  local_files: LocalFileInfo[];
}

export interface SyncFileResponse {
  filename: string;
  path?: string;
  s3_key: string;
  download_url: string;
  last_modified: string; // ISO 8601
  size_bytes: number;
  etag?: string;
  content_type?: string;
  expires_at: string; // ISO 8601
}

export interface BatchSyncResponse {
  project_id: string;
  files_to_sync: SyncFileResponse[];
  total_count: number;
}

/**
 * 获取 Supabase access token
 */
async function getSupabaseAccessToken(): Promise<string> {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (!token) throw new Error('Not authenticated (no Supabase session).');
  return token;
}

/**
 * 批量同步文件 - 获取需要同步的文件列表和下载 URL
 */
export async function batchSyncPresign(request: BatchSyncRequest): Promise<BatchSyncResponse> {
  const token = await getSupabaseAccessToken();
  
  const res = await fetch(`${API_URL}/sync/batch-presign`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify(request),
  });
  
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Sync presign failed: HTTP ${res.status}`);
  }
  
  return (await res.json()) as BatchSyncResponse;
}

/**
 * 从文件树中收集所有文件信息（包含元数据）
 * @param nodes 文件树节点数组
 * @param basePath 基础路径（用于计算相对路径）
 * @returns 文件信息列表（包含路径、元数据等）
 */
const SYNC_IGNORED_FOLDERS = new Set(['.cua']);

export async function collectFilesWithMetadata(
  nodes: FileNode[],
  basePath: string = ''
): Promise<LocalFileInfo[]> {
  const files: LocalFileInfo[] = [];
  
  const normalizePath = (p: string): string => {
    return p.replace(/\\/g, '/');
  };
  
  const getRelativePath = (absolutePath: string, base: string): string => {
    const normalizedAbs = normalizePath(absolutePath);
    const normalizedBase = normalizePath(base);
    
    if (!normalizedAbs.startsWith(normalizedBase)) {
      // 如果绝对路径不以 basePath 开头，尝试使用文件名作为相对路径
      return absolutePath.split(/[/\\]/).pop() || '';
    }
    
    const relative = normalizedAbs.slice(normalizedBase.length).replace(/^[/\\]/, '');
    return relative || '';
  };
  
  const traverse = async (node: FileNode) => {
    if (node.type === 'folder' && SYNC_IGNORED_FOLDERS.has(node.name)) return;
    if (!node.path || node.type !== 'file') {
      if (node.type === 'folder' && node.children && node.children.length > 0) {
        for (const child of node.children) {
          await traverse(child);
        }
      }
      return;
    }
    
    // 计算相对路径
    const relativePath = basePath ? getRelativePath(node.path, basePath) : node.name;
    
    // 获取文件元数据（通过 Electron API）
    let lastModified: string | undefined;
    let sizeBytes: number | undefined;
    let etag: string | undefined;
    
    try {
      const electron = window.electron as any;
      if (electron?.getFileMetadata) {
        const metadata = await electron.getFileMetadata(node.path) as { size: number; lastModified: number; etag?: string } | null;
        if (metadata) {
          if (metadata.lastModified) {
            // 转换为 ISO 8601 格式
            lastModified = new Date(metadata.lastModified).toISOString();
          }
          if (metadata.size !== undefined) {
            sizeBytes = metadata.size;
          }
          if (metadata.etag) {
            etag = metadata.etag;
          }
        }
      } else {
        // 后备方案：使用当前时间作为 lastModified
        // 注意：这不够准确，但至少可以工作
        console.warn('Electron getFileMetadata API not available, using fallback');
      }
    } catch (error) {
      console.warn(`Failed to get metadata for ${node.path}:`, error);
    }
    
    files.push({
      filename: node.name,
      path: relativePath || undefined,
      last_modified: lastModified,
      etag: etag,
      size_bytes: sizeBytes,
    });
  };
  
  // 递归遍历所有节点
  for (const node of nodes) {
    await traverse(node);
  }
  
  console.log('[SyncService] collectFilesWithMetadata 结果:', {
    totalFiles: files.length,
    files: files.map(f => ({ 
      name: f.filename, 
      relativePath: f.path,
      hasMetadata: !!(f.last_modified || f.etag || f.size_bytes)
    })),
  });
  
  return files;
}

/**
 * 下载文件到本地（在 Electron 中使用主进程下载）
 */
export async function downloadFileFromS3(
  filePath: string,
  downloadUrl: string,
  headers: Record<string, string> = {}
): Promise<void> {
  const electron = window.electron as any;
  
  // 如果 Electron API 可用，使用主进程下载（支持大文件和进度跟踪）
  if (electron?.downloadPresignedGet) {
    const requestId = `download-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
    const result = await electron.downloadPresignedGet({
      requestId,
      filePath,
      downloadUrl,
      headers,
    });
    
    if (!result.success) {
      throw new Error(result.error || 'Failed to download file from S3');
    }
    
    return;
  }
  
  // 后备方案：在渲染进程中下载（仅适用于小文件）
  throw new Error('Electron download API not available');
}

