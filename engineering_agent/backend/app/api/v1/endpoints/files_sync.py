import os
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List

import boto3
import requests
from fastapi import APIRouter, Header, HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

# 复用 files_upload.py 中的工具函数
from app.api.v1.endpoints.files_upload import (
    get_authorization_header,
    _verify_supabase_bearer,
    _verify_project_permission,
    _s3_client,
    _get_env_any,
    _cloudfront_url_for_key,
    _normalize_s3_key,
    _guess_content_type,
    _get_ignore_prefixes,
    _filter_cloud_objects_by_ignore_prefixes,
)

router = APIRouter()

# Security scheme for Bearer token
security = HTTPBearer(auto_error=False)


class LocalFileInfo(BaseModel):
    """本地文件信息"""
    filename: str = Field(..., description="文件名")
    path: Optional[str] = Field(None, description="在项目中的相对路径")
    last_modified: Optional[str] = Field(None, description="最后修改时间 (ISO 8601)")
    etag: Optional[str] = Field(None, description="文件 ETag (MD5 hash)")
    size_bytes: Optional[int] = Field(None, description="文件大小（字节）")


class BatchSyncRequest(BaseModel):
    """批量同步请求"""
    project_id: str = Field(..., description="项目 ID (UUID)")
    local_files: List[LocalFileInfo] = Field(..., description="本地文件列表")


class SyncFileResponse(BaseModel):
    """需要同步的文件响应"""
    filename: str
    path: Optional[str]
    s3_key: str
    download_url: str
    last_modified: str  # ISO 8601
    size_bytes: int
    etag: Optional[str]
    content_type: Optional[str]
    expires_at: str  # ISO 8601


class BatchSyncResponse(BaseModel):
    """批量同步响应"""
    project_id: str
    files_to_sync: List[SyncFileResponse]
    total_count: int


def _list_s3_objects(bucket: str, prefix: str) -> List[Dict[str, Any]]:
    """
    列出 S3 中指定前缀下的所有对象
    
    Args:
        bucket: S3 bucket 名称
        prefix: 对象前缀（例如 "projects/{project_id}/"）
        
    Returns:
        对象列表，每个对象包含 Key, LastModified, ETag, Size 等信息
    """
    s3_client = _s3_client()
    objects = []
    
    try:
        paginator = s3_client.get_paginator('list_objects_v2')
        page_iterator = paginator.paginate(Bucket=bucket, Prefix=prefix)
        
        for page in page_iterator:
            if 'Contents' in page:
                for obj in page['Contents']:
                    objects.append({
                        'Key': obj['Key'],
                        'LastModified': obj['LastModified'],
                        'ETag': obj.get('ETag', '').strip('"'),  # 移除引号
                        'Size': obj.get('Size', 0),
                    })
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list S3 objects: {e}"
        )
    
    return objects


def _build_s3_key(project_id: str, path: Optional[str], filename: str) -> str:
    """
    构建 S3 key
    
    Args:
        project_id: 项目 ID
        path: 文件在项目中的相对路径
        filename: 文件名
        
    Returns:
        S3 key，例如 "projects/{project_id}/{path}"
    """
    if path:
        # 确保 path 是相对路径，并且规范化
        safe_path = path.lstrip("/").replace("\\", "/")
        return f"projects/{project_id}/{safe_path}"
    else:
        safe_filename = os.path.basename(filename).replace("\\", "_").replace("/", "_")
        return f"projects/{project_id}/{safe_filename}"


def _extract_relative_path(s3_key: str, project_id: str) -> Optional[str]:
    """
    从 S3 key 中提取相对路径
    
    Args:
        s3_key: S3 key，例如 "projects/{project_id}/subdir/file.txt"
        project_id: 项目 ID
        
    Returns:
        相对路径，例如 "subdir/file.txt"，如果直接在项目目录下则返回文件名
    """
    prefix = f"projects/{project_id}/"
    if not s3_key.startswith(prefix):
        return None
    
    relative = s3_key[len(prefix):]
    if not relative:
        return None
    
    # 如果相对路径就是文件名（没有子目录），返回文件名（而不是 None）
    # 这样可以直接在项目目录下创建文件
    return relative


def _needs_sync(
    cloud_obj: Dict[str, Any],
    local_file: LocalFileInfo,
    project_id: str
) -> bool:
    """
    判断文件是否需要同步
    
    Args:
        cloud_obj: 云端对象信息（包含 Key, LastModified, ETag, Size）
        local_file: 本地文件信息
        
    Returns:
        True 如果文件需要同步（云端更新或本地不存在）
    """
    # 构建本地文件对应的 S3 key
    local_s3_key = _build_s3_key(project_id, local_file.path, local_file.filename)
    
    # 如果 S3 key 不匹配，说明不是同一个文件
    if cloud_obj['Key'] != local_s3_key:
        return False
    
    # 如果本地没有提供元数据，认为需要同步
    if not local_file.last_modified and not local_file.etag:
        return True
    
    # 比较 ETag（最可靠的方式）
    if local_file.etag:
        cloud_etag = cloud_obj.get('ETag', '').strip('"')
        if local_file.etag != cloud_etag:
            return True
        else:
            return False
    
    # 比较最后修改时间
    if local_file.last_modified:
        try:
            local_modified = datetime.fromisoformat(local_file.last_modified.replace('Z', '+00:00'))
            cloud_modified = cloud_obj['LastModified']
            
            # 如果云端更新，需要同步
            if cloud_modified > local_modified:
                return True
        except (ValueError, AttributeError):
            # 如果解析失败，使用 ETag 判断
            pass
    
    # 比较文件大小（辅助检查）
    if local_file.size_bytes is not None:
        cloud_size = cloud_obj.get('Size', 0)
        if cloud_size != local_file.size_bytes:
            return True
    
    return False


@router.post("/sync/batch-presign", response_model=BatchSyncResponse)
def batch_sync_presign(
    body: BatchSyncRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    """
    批量同步文件 - 生成需要同步文件的 GET 预签名 URL
    
    流程：
    1. 验证用户身份和项目权限
    2. 查询 S3 中该项目前缀下的所有对象
    3. 过滤掉匹配忽略前缀的文件（通过 S3_IGNORE_PREFIXES 环境变量配置）
    4. 根据本地文件信息，判断哪些文件需要同步
    5. 为需要同步的文件生成 GET 预签名 URL
    6. 返回增量文件列表
    
    注意：通过设置 S3_IGNORE_PREFIXES 环境变量（逗号分隔），可以忽略某些目录的文件，
    例如：S3_IGNORE_PREFIXES=.git,node_modules,.cache
    
    Args:
        body: 批量同步请求，包含项目 ID 和本地文件列表
        authorization: Bearer token
        
    Returns:
        需要同步的文件列表，包含下载 URL 和元数据
    """
    # 1. 验证用户身份
    user = _verify_supabase_bearer(authorization)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Supabase user id missing")
    
    user_jwt = authorization.split(" ", 1)[1].strip() if authorization else ""
    
    # 2. 验证项目权限
    _verify_project_permission(body.project_id, user_id, user_jwt)
    
    # 3. 获取 S3 配置
    bucket = _get_env_any(["S3_UPLOAD_BUCKET", "S3_BUCKET_NAME"])
    get_expires = int(os.getenv("S3_PRESIGN_GET_EXPIRES", "1800"))
    s3_client = _s3_client()
    
    # 4. 查询 S3 中该项目前缀下的所有对象
    s3_prefix = f"projects/{body.project_id}/"
    cloud_objects = _list_s3_objects(bucket, s3_prefix)
    
    # 5. 获取忽略的前缀列表
    ignore_prefixes = _get_ignore_prefixes()
    if ignore_prefixes:
        print(f"[BatchSync] 忽略的前缀列表: {ignore_prefixes}")
    
    # 6. 先批量过滤云端忽略文件，避免在主循环中逐个前缀匹配
    cloud_objects, ignored_cloud_count = _filter_cloud_objects_by_ignore_prefixes(
        cloud_objects, body.project_id, ignore_prefixes
    )
    if ignored_cloud_count:
        print(f"[BatchSync] 批量过滤忽略云端文件数量: {ignored_cloud_count}")
    
    # 7. 构建本地文件的映射（以 S3 key 为键，方便查找）
    local_file_map: Dict[str, LocalFileInfo] = {}
    for local_file in body.local_files:
        s3_key = _build_s3_key(body.project_id, local_file.path, local_file.filename)
        local_file_map[s3_key] = local_file
    
    # 8. 找出需要同步的文件
    files_to_sync = []
    default_expires_at = (datetime.now(timezone.utc) + timedelta(seconds=get_expires)).isoformat()
    
    # 遍历所有云端文件
    for cloud_obj in cloud_objects:
        s3_key = cloud_obj['Key']
        
        # 检查本地是否有对应文件
        local_file = local_file_map.get(s3_key)
        
        # 如果本地没有该文件，或者需要同步（元数据不匹配）
        needs_sync = False
        if local_file is None:
            # 云端存在但本地不存在，需要同步
            needs_sync = True
        else:
            # 本地存在，检查是否需要同步
            needs_sync = _needs_sync(cloud_obj, local_file, body.project_id)
        
        if needs_sync:
            # 生成下载 URL
            try:
                # 优先使用 S3 预签名 URL（更可靠，避免 CloudFront 权限问题）
                # 如果 CloudFront 配置正确且公开，可以优先使用 CloudFront
                # 但为了可靠性，我们优先使用 S3 预签名 URL
                download_url = s3_client.generate_presigned_url(
                    ClientMethod="get_object",
                    Params={"Bucket": bucket, "Key": s3_key},
                    ExpiresIn=get_expires,
                )
                file_expires_at = default_expires_at
                
                # 可选：如果配置了 CloudFront 且希望使用，可以取消下面的注释
                # cf_url = _cloudfront_url_for_key(s3_key)
                # if cf_url:
                #     download_url = cf_url
                #     file_expires_at = (datetime.now(timezone.utc) + timedelta(days=3650)).isoformat()
            except Exception as e:
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to generate presigned URL for {s3_key}: {e}"
                )
            
            # 获取文件元数据
            cloud_etag = cloud_obj.get('ETag', '').strip('"')
            cloud_modified = cloud_obj['LastModified']
            cloud_size = cloud_obj.get('Size', 0)
            
            # 从 S3 key 提取相对路径和文件名
            relative_path = _extract_relative_path(s3_key, body.project_id)
            
            # 如果没有本地文件信息，从 S3 key 提取文件名
            if local_file:
                filename = local_file.filename
                file_path = relative_path or local_file.path
                content_type = _guess_content_type(local_file.filename)
            else:
                # 从 S3 key 提取文件名
                filename = os.path.basename(s3_key)
                file_path = relative_path
                content_type = _guess_content_type(filename)
            
            files_to_sync.append(SyncFileResponse(
                filename=filename,
                path=file_path,
                s3_key=s3_key,
                download_url=download_url,
                last_modified=cloud_modified.isoformat(),
                size_bytes=cloud_size,
                etag=cloud_etag if cloud_etag else None,
                content_type=content_type,
                expires_at=file_expires_at,
            ))
    
    # 9. 返回结果
    return BatchSyncResponse(
        project_id=body.project_id,
        files_to_sync=files_to_sync,
        total_count=len(files_to_sync),
    )


# ==================== Skills Sync API ====================
# 独立的 Skills 文件同步端点，与项目同步分离
# S3 路径前缀: skills/{userId}/

class SkillsLocalFileInfo(BaseModel):
    """Skills 本地文件信息"""
    filename: str = Field(..., description="文件名")
    path: Optional[str] = Field(None, description="在 skills 目录中的相对路径")
    last_modified: Optional[str] = Field(None, description="最后修改时间 (ISO 8601)")
    etag: Optional[str] = Field(None, description="文件 ETag (MD5 hash)")
    size_bytes: Optional[int] = Field(None, description="文件大小（字节）")


class SkillsBatchSyncRequest(BaseModel):
    """Skills 批量同步请求"""
    local_files: List[SkillsLocalFileInfo] = Field(..., description="本地文件列表")


class SkillsSyncFileResponse(BaseModel):
    """需要同步的 Skills 文件响应"""
    filename: str
    path: Optional[str]
    s3_key: str
    download_url: str
    last_modified: str  # ISO 8601
    size_bytes: int
    etag: Optional[str]
    content_type: Optional[str]
    expires_at: str  # ISO 8601


class SkillsBatchSyncResponse(BaseModel):
    """Skills 批量同步响应"""
    user_id: str
    files_to_sync: List[SkillsSyncFileResponse]
    total_count: int


def _build_s3_key_for_skills(user_id: str, path: Optional[str], filename: str) -> str:
    """
    构建 Skills 文件的 S3 key
    """
    if path:
        safe_path = path.lstrip("/").replace("\\", "/")
        return f"skills/{user_id}/{safe_path}"
    else:
        safe_filename = os.path.basename(filename).replace("\\", "_").replace("/", "_")
        return f"skills/{user_id}/{safe_filename}"


def _extract_skills_relative_path(s3_key: str, user_id: str) -> Optional[str]:
    """
    从 Skills S3 key 中提取相对路径
    """
    prefix = f"skills/{user_id}/"
    if not s3_key.startswith(prefix):
        return None
    
    relative = s3_key[len(prefix):]
    if not relative:
        return None
    
    return relative


def _skills_needs_sync(
    cloud_obj: Dict[str, Any],
    local_file: SkillsLocalFileInfo,
    user_id: str
) -> bool:
    """
    判断 Skills 文件是否需要同步
    """
    local_s3_key = _build_s3_key_for_skills(user_id, local_file.path, local_file.filename)
    
    if cloud_obj['Key'] != local_s3_key:
        return False
    
    if not local_file.last_modified and not local_file.etag:
        return True
    
    if local_file.etag:
        cloud_etag = cloud_obj.get('ETag', '').strip('"')
        if local_file.etag != cloud_etag:
            return True
        else:
            return False
    
    if local_file.last_modified:
        try:
            local_modified = datetime.fromisoformat(local_file.last_modified.replace('Z', '+00:00'))
            cloud_modified = cloud_obj['LastModified']
            if cloud_modified > local_modified:
                return True
        except (ValueError, AttributeError):
            pass
    
    if local_file.size_bytes is not None:
        cloud_size = cloud_obj.get('Size', 0)
        if cloud_size != local_file.size_bytes:
            return True
    
    return False


@router.post("/sync/skills/batch-presign", response_model=SkillsBatchSyncResponse)
def batch_sync_skills_presign(
    body: SkillsBatchSyncRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    """
    批量同步 Skills 文件 - 生成需要同步文件的 GET 预签名 URL
    
    Skills 是用户私有的，只需验证用户身份，不需要项目权限验证。
    S3 路径前缀: skills/{userId}/
    
    流程：
    1. 验证用户身份（从 JWT 获取 userId）
    2. 查询 S3 中 skills/{userId}/ 前缀下的所有对象
    3. 根据本地文件信息，判断哪些文件需要同步
    4. 为需要同步的文件生成 GET 预签名 URL
    5. 返回增量文件列表
    """
    # 1. 验证用户身份
    user = _verify_supabase_bearer(authorization)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Supabase user id missing")
    
    # 2. 获取 S3 配置
    bucket = _get_env_any(["S3_UPLOAD_BUCKET", "S3_BUCKET_NAME"])
    get_expires = int(os.getenv("S3_PRESIGN_GET_EXPIRES", "1800"))
    s3_client = _s3_client()
    
    # 3. 查询 S3 中 skills/{userId}/ 前缀下的所有对象
    s3_prefix = f"skills/{user_id}/"
    cloud_objects = _list_s3_objects(bucket, s3_prefix)
    
    # 4. 构建本地文件的映射
    local_file_map: Dict[str, SkillsLocalFileInfo] = {}
    for local_file in body.local_files:
        s3_key = _build_s3_key_for_skills(user_id, local_file.path, local_file.filename)
        local_file_map[s3_key] = local_file
    
    # 5. 找出需要同步的文件
    files_to_sync = []
    default_expires_at = (datetime.now(timezone.utc) + timedelta(seconds=get_expires)).isoformat()
    
    for cloud_obj in cloud_objects:
        s3_key = cloud_obj['Key']
        local_file = local_file_map.get(s3_key)
        
        needs_sync = False
        if local_file is None:
            needs_sync = True
        else:
            needs_sync = _skills_needs_sync(cloud_obj, local_file, user_id)
        
        if needs_sync:
            try:
                download_url = s3_client.generate_presigned_url(
                    ClientMethod="get_object",
                    Params={"Bucket": bucket, "Key": s3_key},
                    ExpiresIn=get_expires,
                )
                file_expires_at = default_expires_at
            except Exception as e:
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to generate presigned URL for skills file {s3_key}: {e}"
                )
            
            cloud_etag = cloud_obj.get('ETag', '').strip('"')
            cloud_modified = cloud_obj['LastModified']
            cloud_size = cloud_obj.get('Size', 0)
            
            relative_path = _extract_skills_relative_path(s3_key, user_id)
            
            if local_file:
                filename = local_file.filename
                file_path = relative_path or local_file.path
                content_type = _guess_content_type(local_file.filename)
            else:
                filename = os.path.basename(s3_key)
                file_path = relative_path
                content_type = _guess_content_type(filename)
            
            files_to_sync.append(SkillsSyncFileResponse(
                filename=filename,
                path=file_path,
                s3_key=s3_key,
                download_url=download_url,
                last_modified=cloud_modified.isoformat(),
                size_bytes=cloud_size,
                etag=cloud_etag if cloud_etag else None,
                content_type=content_type,
                expires_at=file_expires_at,
            ))
    
    print(f"[SkillsSync] user_id={user_id}, files_to_sync={len(files_to_sync)}")
    
    return SkillsBatchSyncResponse(
        user_id=user_id,
        files_to_sync=files_to_sync,
        total_count=len(files_to_sync),
    )

