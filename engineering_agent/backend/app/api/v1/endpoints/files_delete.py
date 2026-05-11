import os
from datetime import datetime, timedelta, timezone
from typing import List, Optional

import boto3
import requests
from fastapi import APIRouter, HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

# 复用 files_upload.py 中的工具函数
from app.api.v1.endpoints.files_upload import (
    get_authorization_header,
    _verify_supabase_bearer,
    _verify_project_permission,
    _s3_client,
    _get_env_any,
    _get_supabase_url,
    _supabase_rest_headers_user_jwt,
    _list_s3_objects,
)

router = APIRouter()

# Security scheme for Bearer token
security = HTTPBearer(auto_error=False)


class DeleteFileInfo(BaseModel):
    """需要删除的文件信息（包含预签名删除 URL）"""
    s3_key: str
    filename: Optional[str] = None
    path: Optional[str] = None
    delete_url: str = Field(..., description="预签名删除 URL")
    expires_at: str = Field(..., description="URL 过期时间 (ISO 8601)")


class BatchDeletePresignRequest(BaseModel):
    """批量删除预签名请求"""
    project_id: str = Field(..., description="项目 ID (UUID)")


class BatchDeletePresignResponse(BaseModel):
    """批量删除预签名响应"""
    project_id: str
    deleted_files: List[DeleteFileInfo] = Field(default_factory=list, description="需要删除的文件列表（包含预签名删除 URL）")
    total_count: int = Field(..., description="需要删除的文件总数")


@router.post("/delete/batch-presign", response_model=BatchDeletePresignResponse)
def batch_delete_presign(
    body: BatchDeletePresignRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    """
    批量生成 DeleteObject 预签名 URL，用于删除项目下的所有文件
    
    流程：
    1. 验证用户身份和项目权限
    2. 列出云端的所有文件（S3 中 projects/{project_id}/ 下的所有对象）
    3. 为每个文件生成预签名删除 URL（前端使用这些 URL 执行删除）
    
    注意：此操作会删除项目下的所有文件，包括所有目录和子目录，不会忽略任何文件。
    注意：此端点只生成删除 URL，不实际删除文件。前端需要调用这些 URL 来执行删除操作。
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
    delete_expires = int(os.getenv("S3_PRESIGN_DELETE_EXPIRES", "1800"))  # 删除 URL 有效期，默认 30 分钟
    s3_client = _s3_client()
    
    # 4. 列出云端的所有文件
    s3_prefix = f"projects/{body.project_id}/"
    cloud_objects = _list_s3_objects(bucket, s3_prefix)
    
    # 5. 为每个文件生成预签名删除 URL（删除所有文件，不忽略任何前缀）
    deleted_files = []
    delete_expires_at = (datetime.now(timezone.utc) + timedelta(seconds=delete_expires)).isoformat()
    
    for cloud_obj in cloud_objects:
        cloud_key = cloud_obj['Key']
        
        # 生成预签名删除 URL
        try:
            delete_url = s3_client.generate_presigned_url(
                ClientMethod="delete_object",
                Params={"Bucket": bucket, "Key": cloud_key},
                ExpiresIn=delete_expires,
            )
            
            # 从 S3 key 提取文件名和路径
            relative_path = cloud_key[len(s3_prefix):] if cloud_key.startswith(s3_prefix) else None
            filename = os.path.basename(cloud_key) if relative_path else None
            
            deleted_files.append(DeleteFileInfo(
                s3_key=cloud_key,
                filename=filename,
                path=relative_path if relative_path and relative_path != filename else None,
                delete_url=delete_url,
                expires_at=delete_expires_at,
            ))
        except Exception as e:
            # 生成预签名 URL 失败不影响其他操作，但记录错误
            print(f"[WARN] Failed to generate presigned delete URL for {cloud_key}: {e}")
    
    return BatchDeletePresignResponse(
        project_id=body.project_id,
        deleted_files=deleted_files,
        total_count=len(deleted_files),
    )

