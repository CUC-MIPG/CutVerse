/**
 * Skills Storage Service
 * 
 * 使用独立的 /upload/skills/batch-presign API 将 skills 文件夹同步到 S3。
 * S3 key 前缀: skills/{userId}/
 * 
 * Skills 是用户私有的，后端从 JWT 获取 userId，不需要传 project_id。
 */

import { API_URL } from '@/config/runtimeEnv';
import { supabase } from '@/lib/supabase';

// ==================== Types ====================

export interface SkillsFileInfo {
  filename: string;
  path?: string;
  content_type?: string;
  size_bytes?: number;
  etag?: string;
  last_modified?: string;
}

export interface SkillsPresignFileResponse {
  filename: string;
  path?: string;
  s3_key: string;
  upload_url: string;
  headers: Record<string, string>;
  expires_at: string;
}

export interface SkillsDeletedFileInfo {
  s3_key: string;
  filename?: string;
  path?: string;
  delete_url: string;
  expires_at: string;
}

export interface SkillsPresignResponse {
  user_id: string;
  files: SkillsPresignFileResponse[];
  deleted_files?: SkillsDeletedFileInfo[];
}

export interface SkillsSyncFileResponse {
  filename: string;
  path?: string;
  s3_key: string;
  download_url: string;
  last_modified: string;
  size_bytes: number;
  etag?: string;
  content_type?: string;
  expires_at: string;
}

export interface SkillsSyncResponse {
  user_id: string;
  files_to_sync: SkillsSyncFileResponse[];
  total_count: number;
}

// ==================== Helpers ====================

async function getSupabaseAccessToken(): Promise<string> {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (!token) throw new Error('Not authenticated (no Supabase session).');
  return token;
}

function guessContentType(filename: string): string {
  const ext = filename.toLowerCase().split('.').pop() || '';
  const mimeTypes: Record<string, string> = {
    txt: 'text/plain',
    md: 'text/markdown',
    json: 'application/json',
    py: 'text/x-python',
    js: 'text/javascript',
    ts: 'text/typescript',
    html: 'text/html',
    css: 'text/css',
    xml: 'application/xml',
    yaml: 'text/yaml',
    yml: 'text/yaml',
    jpg: 'image/jpeg',
    jpeg: 'image/jpeg',
    png: 'image/png',
    gif: 'image/gif',
    svg: 'image/svg+xml',
    pdf: 'application/pdf',
    zip: 'application/zip',
  };
  return mimeTypes[ext] || 'application/octet-stream';
}

function normalizePath(p: string): string {
  return p.replace(/\\/g, '/');
}

function getRelativePath(absolutePath: string, basePath: string): string {
  const normalizedAbs = normalizePath(absolutePath);
  const normalizedBase = normalizePath(basePath).replace(/\/+$/, '');
  if (!normalizedAbs.startsWith(normalizedBase)) {
    return absolutePath.split(/[/\\]/).pop() || '';
  }
  return normalizedAbs.slice(normalizedBase.length).replace(/^\//, '');
}

// ==================== Collect files from skills directory ====================

/**
 * 递归扫描 skills 目录，收集所有文件信息
 */
export async function collectSkillsFiles(
  rootPath: string
): Promise<Array<{ absolutePath: string; relativePath: string; name: string }>> {
  const electron = window.electron as any;
  if (!electron?.fsReadDirectoryRecursive && !electron?.fsReadDirectory) {
    throw new Error('File system API not available');
  }

  const files: Array<{ absolutePath: string; relativePath: string; name: string }> = [];

  const scanDir = async (dirPath: string) => {
    const children: Array<{ name: string; type: 'file' | 'folder' }> = await electron.fsReadDirectory(dirPath);
    for (const child of children) {
      const sep = dirPath.includes('\\') ? '\\' : '/';
      const childPath = `${dirPath}${sep}${child.name}`;
      if (child.type === 'file') {
        files.push({
          absolutePath: childPath,
          relativePath: getRelativePath(childPath, rootPath),
          name: child.name,
        });
      } else if (child.type === 'folder') {
        await scanDir(childPath);
      }
    }
  };

  await scanDir(rootPath);
  return files;
}

// ==================== Upload (local → S3) ====================

/**
 * 批量获取 skills 上传预签名 URL
 * 
 * 使用独立的 /upload/skills/batch-presign 端点，后端从 JWT 获取 userId
 */
export async function batchPresignSkillsUpload(
  files: SkillsFileInfo[]
): Promise<SkillsPresignResponse> {
  const token = await getSupabaseAccessToken();
  const res = await fetch(`${API_URL}/upload/skills/batch-presign`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ files }),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Skills upload presign failed: HTTP ${res.status}`);
  }
  return (await res.json()) as SkillsPresignResponse;
}

/**
 * 上传单个文件到 S3
 */
export async function uploadSkillFileToS3(
  filePath: string,
  uploadUrl: string,
  headers: Record<string, string> = {}
): Promise<void> {
  const electron = window.electron as any;
  if (!electron?.uploadPresignedPut) {
    throw new Error('Electron upload API not available');
  }
  const requestId = `skills-upload-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  const result = await electron.uploadPresignedPut({ requestId, filePath, uploadUrl, headers });
  if (!result.success) {
    throw new Error(result.error || 'Failed to upload skills file to S3');
  }
}

/**
 * 删除 S3 上的 skills 文件
 */
export async function deleteSkillFileFromS3(deleteUrl: string): Promise<void> {
  const response = await fetch(deleteUrl, { method: 'DELETE' });
  const isSuccess = response.status === 200 || response.status === 204;
  if (!isSuccess) {
    const errorText = await response.text().catch(() => '');
    throw new Error(`Delete failed: HTTP ${response.status} - ${errorText}`);
  }
}

// ==================== Sync (S3 → local) ====================

/**
 * 批量获取 skills 同步预签名 URL（检查哪些文件需要从云端下载）
 * 
 * 使用独立的 /sync/skills/batch-presign 端点，后端从 JWT 获取 userId
 */
export async function batchSyncSkillsPresign(
  localFiles: SkillsFileInfo[]
): Promise<SkillsSyncResponse> {
  const token = await getSupabaseAccessToken();
  const res = await fetch(`${API_URL}/sync/skills/batch-presign`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ local_files: localFiles }),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Skills sync presign failed: HTTP ${res.status}`);
  }
  return (await res.json()) as SkillsSyncResponse;
}

/**
 * 从 S3 下载 skills 文件到本地
 */
export async function downloadSkillFileFromS3(
  filePath: string,
  downloadUrl: string
): Promise<void> {
  const electron = window.electron as any;
  if (!electron?.downloadPresignedGet) {
    throw new Error('Electron download API not available');
  }
  const requestId = `skills-download-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  const result = await electron.downloadPresignedGet({
    requestId,
    filePath,
    downloadUrl,
    headers: {},
  });
  if (!result.success) {
    throw new Error(result.error || 'Failed to download skills file from S3');
  }
}

// ==================== High-level operations ====================

/**
 * 收集 skills 文件并附加 ETag/元数据，用于上传或同步对比
 */
export async function collectSkillsFilesWithMetadata(
  rootPath: string
): Promise<{ files: SkillsFileInfo[]; rawFiles: Array<{ absolutePath: string; relativePath: string; name: string }> }> {
  const rawFiles = await collectSkillsFiles(rootPath);
  const electron = window.electron as any;

  const files: SkillsFileInfo[] = await Promise.all(
    rawFiles.map(async (file) => {
      let etag: string | undefined;
      let sizeBytes: number | undefined;
      let lastModified: string | undefined;
      try {
        if (electron?.getFileMetadata) {
          const metadata = (await electron.getFileMetadata(file.absolutePath)) as {
            size?: number;
            lastModified?: number;
            etag?: string;
          } | null;
          if (metadata) {
            etag = metadata.etag;
            sizeBytes = metadata.size;
            if (metadata.lastModified) {
              lastModified = new Date(metadata.lastModified).toISOString();
            }
          }
        }
      } catch {
        // ignore metadata errors
      }
      return {
        filename: file.name,
        path: file.relativePath || file.name,
        content_type: guessContentType(file.name),
        etag,
        size_bytes: sizeBytes,
        last_modified: lastModified,
      };
    })
  );

  return { files, rawFiles };
}
