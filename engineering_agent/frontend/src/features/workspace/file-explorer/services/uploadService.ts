import { API_URL } from '@/config/runtimeEnv';
import { supabase } from '@/lib/supabase';
import type { FileNode } from '../types';

export interface BatchPresignFileInfo {
  filename: string;
  path?: string;
  content_type?: string;
  size_bytes?: number;
  /** 本地文件 ETag（如 MD5），与云端一致则后端跳过生成预签名，避免重复上传 */
  etag?: string;
}

export interface BatchPresignRequest {
  project_id: string;
  files: BatchPresignFileInfo[];
}

export interface BatchPresignFileResponse {
  filename: string;
  path?: string;
  s3_key: string;
  upload_url: string;
  headers: Record<string, string>;
  expires_at: string;
}

export interface DeletedFileInfo {
  s3_key: string;
  filename?: string;
  path?: string;
  delete_url: string;
  expires_at: string;
}

export interface BatchPresignResponse {
  project_id: string;
  files: BatchPresignFileResponse[];
  deleted_files?: DeletedFileInfo[];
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
 * 根据文件名猜测 MIME 类型
 */
export function guessContentType(filename: string): string {
  const lower = filename.toLowerCase();
  const ext = lower.split('.').pop() || '';
  
  const mimeTypes: Record<string, string> = {
    // 文本文件
    'txt': 'text/plain',
    'md': 'text/markdown',
    'json': 'application/json',
    'py': 'text/x-python',
    'js': 'text/javascript',
    'ts': 'text/typescript',
    'tsx': 'text/typescript',
    'jsx': 'text/javascript',
    'html': 'text/html',
    'css': 'text/css',
    'xml': 'application/xml',
    'yaml': 'text/yaml',
    'yml': 'text/yaml',
    
    // 图片
    'jpg': 'image/jpeg',
    'jpeg': 'image/jpeg',
    'png': 'image/png',
    'gif': 'image/gif',
    'svg': 'image/svg+xml',
    'webp': 'image/webp',
    
    // 视频
    'mp4': 'video/mp4',
    'mkv': 'video/x-matroska',
    'webm': 'video/webm',
    
    // 其他
    'pdf': 'application/pdf',
    'zip': 'application/zip',
  };
  
  return mimeTypes[ext] || 'application/octet-stream';
}

/**
 * 批量获取预签名 URL
 */
export async function batchPresignUpload(request: BatchPresignRequest): Promise<BatchPresignResponse> {
  const token = await getSupabaseAccessToken();
  
  const res = await fetch(`${API_URL}/upload/batch-presign`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify(request),
  });
  
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Upload presign failed: HTTP ${res.status}`);
  }
  
  return (await res.json()) as BatchPresignResponse;
}

/**
 * 使用预签名 URL 上传文件到 S3（在 Electron 中使用主进程上传）
 */
export async function uploadFileToS3(
  filePath: string,
  uploadUrl: string,
  headers: Record<string, string> = {}
): Promise<void> {
  const electron = window.electron as any;
  
  // 如果 Electron API 可用，使用主进程上传（支持大文件和进度跟踪）
  if (electron?.uploadPresignedPut) {
    const requestId = `upload-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
    const result = await electron.uploadPresignedPut({
      requestId,
      filePath,
      uploadUrl,
      headers,
    });
    
    if (!result.success) {
      throw new Error(result.error || 'Failed to upload file to S3');
    }
    
    return;
  }
  
  // 后备方案：在渲染进程中读取并上传（仅适用于小文件）
  throw new Error('Electron upload API not available');
}

/**
 * 使用预签名 URL 删除 S3 文件
 */
export async function deleteFileFromS3(deleteUrl: string): Promise<void> {
  try {
    console.log('[Delete] 删除 URL:', deleteUrl);
    
    const response = await fetch(deleteUrl, {
      method: 'DELETE',
      // 不添加额外的 headers，避免签名验证失败
    });

    // S3 DELETE 操作成功时返回 204 No Content 或 200 OK
    // 204 表示成功但没有响应体
    const isSuccess = response.status === 200 || response.status === 204;
    
    if (!isSuccess) {
      const errorText = await response.text().catch(() => '');
      let errorMessage = `Delete failed: HTTP ${response.status}`;
      
      // 尝试从 XML 中提取错误消息（S3 错误响应是 XML 格式）
      if (errorText) {
        const codeMatch = errorText.match(/<Code>(.*?)<\/Code>/);
        const messageMatch = errorText.match(/<Message>(.*?)<\/Message>/);
        if (codeMatch || messageMatch) {
          const code = codeMatch?.[1]?.trim() || '';
          const message = messageMatch?.[1]?.trim() || '';
          errorMessage = `Delete failed: HTTP ${response.status}${code ? ` - ${code}` : ''}${message ? ` - ${message}` : ''}`;
        } else {
          // 如果不是 XML 格式，直接使用错误文本
          errorMessage = `Delete failed: HTTP ${response.status} - ${errorText}`;
        }
      }
      
      console.error('[Delete] 删除失败:', errorMessage);
      throw new Error(errorMessage);
    }
    
    console.log('[Delete] 删除成功，状态码:', response.status);
  } catch (error: any) {
    console.error('[Delete] 删除异常:', error);
    if (error.message) {
      throw error;
    }
    throw new Error(`Failed to delete file from S3: ${error}`);
  }
}

const SYNC_IGNORED_FOLDERS = new Set(['.cua']);

/**
 * 从文件树中收集所有文件路径
 * @param nodes 文件树节点数组
 * @param basePath 基础路径（用于计算相对路径）
 * @returns 文件路径列表（包含路径信息）
 */
export function collectFilesFromTree(
  nodes: FileNode[],
  basePath: string = ''
): Array<{ path: string; name: string; relativePath: string }> {
  const files: Array<{ path: string; name: string; relativePath: string }> = [];
  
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
  
  const traverse = (node: FileNode) => {
    if (!node.path) return;
    if (node.type === 'folder' && SYNC_IGNORED_FOLDERS.has(node.name)) return;
    
    if (node.type === 'file') {
      // 计算相对路径
      const relativePath = basePath ? getRelativePath(node.path, basePath) : node.name;
      
      files.push({
        path: node.path,
        name: node.name,
        relativePath: relativePath || node.name,
      });
    } else if (node.type === 'folder') {
      // 递归遍历文件夹内的所有子节点（包括文件和子文件夹）
      if (node.children && node.children.length > 0) {
        node.children.forEach(child => {
          traverse(child);
        });
      }
      // 如果文件夹没有 children 属性或 children 为空，跳过该文件夹（不添加文件夹本身）
    }
  };
  
  nodes.forEach(node => {
    traverse(node);
  });
  
  console.log('[UploadService] collectFilesFromTree 结果:', {
    totalFiles: files.length,
    files: files.map(f => ({ name: f.name, relativePath: f.relativePath })),
  });
  
  return files;
}

