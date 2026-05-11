import os
import uuid
import hmac
import hashlib
import base64
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List, Set, Tuple

import boto3
import requests
from fastapi import APIRouter, Header, HTTPException, Request, Security, Depends
from fastapi.responses import StreamingResponse, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app.services.demo_parser_client import DemoParserClient


router = APIRouter()

# Security scheme for Bearer token
security = HTTPBearer(auto_error=False)


def get_authorization_header(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security)
) -> Optional[str]:
    """
    从 Security 中获取 Authorization header
    返回格式: "Bearer <token>"
    """
    if credentials:
        return f"Bearer {credentials.credentials}"
    return None


def _strip_env_value(v: str) -> str:
    # Handle values like: "useit.storage" or 'useit.storage'
    s = str(v).strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        s = s[1:-1].strip()
    return s


def _get_env(name: str, default: Optional[str] = None) -> str:
    v = os.getenv(name)
    if v is None or not str(v).strip():
        if default is not None:
            return default
        raise RuntimeError(f"Missing required env var: {name}")
    return _strip_env_value(v)


def _get_env_any(names: list[str], default: Optional[str] = None) -> str:
    for n in names:
        v = os.getenv(n)
        if v is not None and str(v).strip():
            return _strip_env_value(v)
    if default is not None:
        return default
    raise RuntimeError(f"Missing required env var (any of): {', '.join(names)}")


def _get_supabase_api_key() -> str:
    # Prefer service role key on backend.
    return _get_env_any(["SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_API_KEY", "SUPABASE_ANON_KEY"])


def _get_supabase_service_role_key() -> str:
    return _get_env_any(["SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_API_KEY"])


def _get_supabase_url() -> str:
    return _get_env_any(["SUPABASE_URL", "SUPABASE_PROJECT_URL", "SUPABASE_PORJECT_URL"])


def _supabase_rest_headers_user_jwt(user_jwt: str) -> dict:
    """
    Use the end-user JWT to satisfy RLS policies (auth.uid()) when writing via PostgREST.
    """
    api_key = _get_supabase_api_key()
    return {
        "apikey": api_key,
        "Authorization": f"Bearer {user_jwt}",
        "Content-Type": "application/json",
    }


def _verify_supabase_bearer(authorization: Optional[str]) -> dict:
    """
    Verify Supabase JWT by calling GoTrue /auth/v1/user.
    This avoids shipping JWT crypto deps, at the cost of an HTTP call.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization Bearer token")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty Bearer token")

    # Accept common variants (including user typo in env var name).
    supabase_url = _get_env_any(["SUPABASE_URL", "SUPABASE_PROJECT_URL", "SUPABASE_PORJECT_URL"])
    api_key = _get_supabase_api_key()

    try:
        r = requests.get(
            f"{supabase_url.rstrip('/')}/auth/v1/user",
            headers={"Authorization": f"Bearer {token}", "apikey": api_key},
            timeout=10,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Supabase auth unreachable: {e}")

    if r.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid Supabase token")

    return r.json()


def _verify_project_permission(project_id: str, user_id: str, user_jwt: str) -> bool:
    """
    验证用户是否有项目的上传权限（检查 projects 表的 owner_id）
    
    Args:
        project_id: 项目 ID
        user_id: 用户 ID
        user_jwt: 用户 JWT token
        
    Returns:
        True 如果用户有权限，否则抛出 HTTPException
    """
    supabase_url = _get_supabase_url().rstrip("/")
    # PostgREST 查询格式：?id=eq.{value}&select=column1,column2
    url = f"{supabase_url}/rest/v1/projects?id=eq.{project_id}&select=id,owner_id"
    
    # 使用用户 JWT 来满足 RLS 策略
    headers = _supabase_rest_headers_user_jwt(user_jwt)
    
    try:
        r = requests.get(url, headers=headers, timeout=10)
        
        if r.status_code == 200:
            projects = r.json()
            # 如果查询结果为空或 owner_id 不匹配，说明用户没有权限
            # RLS 策略会自动过滤，但如果项目不存在或用户不是 owner，结果为空
            if not projects or len(projects) == 0:
                raise HTTPException(status_code=403, detail="Project not found or access denied")
            
            project = projects[0]
            # 双重检查：即使 RLS 通过了，我们也显式验证 owner_id
            if project.get("owner_id") != user_id:
                raise HTTPException(status_code=403, detail="Access denied: user is not the project owner")
            
            return True
        else:
            raise HTTPException(status_code=503, detail=f"Supabase query failed: {r.status_code} {r.text}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Failed to verify project permission: {e}")


def _s3_client():
    region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "ap-northeast-2"
    endpoint_url = os.getenv("S3_ENDPOINT_URL")
    kwargs: dict = {"region_name": region}
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    access_key = os.getenv("S3_ACCESS_KEY_ID") or os.getenv("AWS_ACCESS_KEY_ID")
    secret_key = os.getenv("S3_SECRET_ACCESS_KEY") or os.getenv("AWS_SECRET_ACCESS_KEY")
    if access_key and secret_key:
        kwargs["aws_access_key_id"] = access_key
        kwargs["aws_secret_access_key"] = secret_key
    return boto3.client("s3", **kwargs)


def _cloudfront_url_for_key(s3_key: str) -> Optional[str]:
    """
    If CLOUDFRONT_DOMAIN is set and the distribution exposes the bucket contents publicly,
    return a CloudFront URL for the object.

    NOTE: This assumes the CloudFront origin is configured such that path == s3_key.
    """
    domain = os.getenv("CLOUDFRONT_DOMAIN") or os.getenv("CLOUDFRONT_URL")
    if not domain or not str(domain).strip():
        return None
    d = str(domain).strip()
    if d.startswith("http://") or d.startswith("https://"):
        # Accept full URL; normalize later
        base = d.rstrip("/")
    else:
        base = f"https://{d}".rstrip("/")

    # Encode path but keep slashes
    encoded_key = urllib.parse.quote(s3_key, safe="/")
    return f"{base}/{encoded_key}"


def _normalize_s3_key(s3_key_or_uri: str) -> str:
    """
    Accept either a raw S3 key like:
      users/<uid>/workflow_videos/<file>/<name>.mkv
    or an S3 URI like:
      s3://bucket-name/users/<uid>/workflow_videos/<file>/<name>.mkv

    Returns the raw key portion (no leading slash).
    """
    v = str(s3_key_or_uri).strip()
    if v.lower().startswith("s3://"):
        u = urllib.parse.urlparse(v)
        # u.netloc is bucket, u.path is /key
        key = (u.path or "").lstrip("/")
        if not key:
            raise HTTPException(status_code=400, detail="Invalid s3:// URI (missing key path)")
        return key
    # Also tolerate leading slash
    return v.lstrip("/")


class WorkflowVideoPresignRequest(BaseModel):
    filename: str = Field(..., description="Original filename, e.g. Recording-12-33-06.mkv")
    content_type: str = Field("video/x-matroska", description="MIME type")
    size_bytes: Optional[int] = Field(None, description="Optional size limit check")
    workflow_id: Optional[str] = Field(None, description="Workflow ID for grouping")


class WorkflowVideoPresignResponse(BaseModel):
    file_id: str
    s3_key: str
    method: str = "PUT"
    upload_url: str
    headers: dict
    expires_at: str


class WorkflowVideoFinalizeRequest(BaseModel):
    file_id: str
    s3_key: str
    etag: Optional[str] = None
    workflow_id: Optional[str] = None


class WorkflowVideoFinalizeResponse(BaseModel):
    success: bool
    file_id: str
    s3_key: str
    preview_url: str
    preview_expires_at: str


class AnalyzeWorkflowVideoRequest(BaseModel):
    app_id: str
    # Prefer passing s3_key; backend will generate a proxy URL that supports HEAD+GET.
    s3_key: Optional[str] = None
    # Backward compat: presigned GET URL (will fail if upstream does HEAD validation)
    preview_url: Optional[str] = None
    task_description: str


class AnalyzeWorkflowVideoResponse(BaseModel):
    status: str
    task_id: str
    efs_output_dir: Optional[str] = None


class AnalyzeProgressRequest(BaseModel):
    app_id: str


class AnalyzeProgressResponse(BaseModel):
    current_stepId: int
    total_action_num: int
    running: str  # "waiting", "running", "finished", "error"
    error_info: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    efs_domain: Optional[str] = None
    # 新增进度详情字段
    description: Optional[str] = None  # 当前步骤描述 (来自 progress_message)
    progress_percent: Optional[float] = None  # 进度百分比 (0-100)


class GetTraceRequest(BaseModel):
    app_id: str
    domain: Optional[str] = "test_space"
    video_url_external: Optional[str] = None  # External video URL (e.g., CloudFront)
    cover_img_url: Optional[str] = None       # Cover image URL


class BatchPresignFileInfo(BaseModel):
    filename: str = Field(..., description="文件名")
    path: Optional[str] = Field(None, description="在项目中的相对路径")
    content_type: Optional[str] = Field(None, description="MIME 类型，如果不提供则自动推断")
    size_bytes: Optional[int] = Field(None, description="文件大小（字节）")
    etag: Optional[str] = Field(None, description="本地文件 ETag（如 MD5），与云端一致则跳过上传")


class BatchPresignRequest(BaseModel):
    project_id: str = Field(..., description="项目 ID (UUID)")
    files: List[BatchPresignFileInfo] = Field(..., description="文件列表")


class BatchPresignFileResponse(BaseModel):
    filename: str
    path: Optional[str]
    s3_key: str
    upload_url: str
    headers: dict
    expires_at: str


class DeletedFileInfo(BaseModel):
    """需要删除的文件信息（包含预签名删除 URL）"""
    s3_key: str
    filename: Optional[str] = None
    path: Optional[str] = None
    delete_url: str = Field(..., description="预签名删除 URL")
    expires_at: str = Field(..., description="URL 过期时间 (ISO 8601)")


class BatchPresignResponse(BaseModel):
    project_id: str
    files: List[BatchPresignFileResponse]
    deleted_files: List[DeletedFileInfo] = Field(default_factory=list, description="需要删除的云端文件列表（本地没有但云端存在的文件，包含预签名删除 URL）")


@router.post("/files/upload/workflow-video/presign", response_model=WorkflowVideoPresignResponse)
def presign_workflow_video_upload(
    body: WorkflowVideoPresignRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    user = _verify_supabase_bearer(authorization)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Supabase user id missing")

    bucket = _get_env_any(["S3_UPLOAD_BUCKET", "S3_BUCKET_NAME"])
    put_expires = int(os.getenv("S3_PRESIGN_PUT_EXPIRES", "3600"))

    # Key naming: stable + isolated by user
    file_id = str(uuid.uuid4())
    safe_name = os.path.basename(body.filename).replace("\\", "_").replace("/", "_")
    s3_key = f"users/{user_id}/workflow_videos/{file_id}/{safe_name}"

    params = {
        "Bucket": bucket,
        "Key": s3_key,
        "ContentType": body.content_type,
    }

    try:
        url = _s3_client().generate_presigned_url(
            ClientMethod="put_object",
            Params=params,
            ExpiresIn=put_expires,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to presign S3 PUT: {e}")

    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=put_expires)).isoformat()
    return WorkflowVideoPresignResponse(
        file_id=file_id,
        s3_key=s3_key,
        upload_url=url,
        headers={"Content-Type": body.content_type},
        expires_at=expires_at,
    )


@router.post("/files/upload/workflow-video/finalize", response_model=WorkflowVideoFinalizeResponse)
def finalize_workflow_video_upload(
    body: WorkflowVideoFinalizeRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    user = _verify_supabase_bearer(authorization)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Supabase user id missing")

    # Ensure user can only finalize their own key
    if not body.s3_key.startswith(f"users/{user_id}/"):
        raise HTTPException(status_code=403, detail="Forbidden s3_key for current user")

    bucket = _get_env_any(["S3_UPLOAD_BUCKET", "S3_BUCKET_NAME"])
    get_expires = int(os.getenv("S3_PRESIGN_GET_EXPIRES", "1800"))

    # Prefer CloudFront URL if configured (works with HEAD+GET; avoids S3 presigned GET HEAD mismatch).
    preview_url = _cloudfront_url_for_key(body.s3_key)
    if preview_url:
        preview_expires_at = (datetime.now(timezone.utc) + timedelta(days=3650)).isoformat()
        return WorkflowVideoFinalizeResponse(
            success=True,
            file_id=body.file_id,
            s3_key=body.s3_key,
            preview_url=preview_url,
            preview_expires_at=preview_expires_at,
        )

    try:
        preview_url = _s3_client().generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": bucket, "Key": body.s3_key},
            ExpiresIn=get_expires,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to presign S3 GET: {e}")

    preview_expires_at = (datetime.now(timezone.utc) + timedelta(seconds=get_expires)).isoformat()
    return WorkflowVideoFinalizeResponse(
        success=True,
        file_id=body.file_id,
        s3_key=body.s3_key,
        preview_url=preview_url,
        preview_expires_at=preview_expires_at,
    )


# --- Demo Parser Integration ---

DEMO_PARSER_URL = os.getenv("DEMO_PARSER_URL", "http://ec2-35-87-60-218.us-west-2.compute.amazonaws.com:7777")
BACKEND_PUBLIC_BASE_URL = os.getenv("BACKEND_PUBLIC_BASE_URL", "http://localhost:8325").rstrip("/")
VIDEO_PROXY_SECRET = os.getenv("VIDEO_PROXY_SECRET", "dev-secret-change-me")
VIDEO_PROXY_EXPIRES = int(os.getenv("VIDEO_PROXY_EXPIRES", "3600"))


def _b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("utf-8").rstrip("=")


def _sign_video_proxy(s3_key: str, exp: int) -> str:
    msg = f"{s3_key}|{exp}".encode("utf-8")
    sig = hmac.new(VIDEO_PROXY_SECRET.encode("utf-8"), msg, hashlib.sha256).digest()
    return _b64url(sig)


def _verify_video_proxy_sig(s3_key: str, exp: int, sig: str) -> bool:
    if exp < int(datetime.now(timezone.utc).timestamp()):
        return False
    expected = _sign_video_proxy(s3_key, exp)
    # Constant-time compare
    return hmac.compare_digest(expected, sig)


@router.api_route("/files/video-proxy", methods=["GET", "HEAD"])
def video_proxy(request: Request, s3_key: str, exp: int, sig: str):
    """
    Public (tokened) proxy for S3 objects that supports BOTH HEAD and GET.
    This exists because some downstream services validate with HEAD, which breaks S3 presigned GET URLs.
    """
    s3_key = _normalize_s3_key(s3_key)
    if not _verify_video_proxy_sig(s3_key, exp, sig):
        raise HTTPException(status_code=403, detail="Invalid or expired proxy signature")

    bucket = _get_env_any(["S3_UPLOAD_BUCKET", "S3_BUCKET_NAME"])

    # HEAD: return metadata without body
    if request.method == "HEAD":
        try:
            head = _s3_client().head_object(Bucket=bucket, Key=s3_key)
        except Exception as e:
            raise HTTPException(status_code=404, detail=f"Object not found: {e}")

        headers = {
            "Content-Type": head.get("ContentType") or "application/octet-stream",
            "Content-Length": str(head.get("ContentLength") or ""),
            "Accept-Ranges": "bytes",
        }
        if head.get("ETag"):
            headers["ETag"] = str(head["ETag"])
        return Response(status_code=200, headers=headers)

    # GET: stream from S3
    try:
        obj = _s3_client().get_object(Bucket=bucket, Key=s3_key)
        body = obj["Body"]
        content_type = obj.get("ContentType") or "application/octet-stream"
        content_length = obj.get("ContentLength")
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Object not found: {e}")

    def iter_bytes():
        # botocore StreamingBody supports iter_chunks
        for chunk in body.iter_chunks(chunk_size=1024 * 1024):
            if chunk:
                yield chunk

    headers = {"Accept-Ranges": "bytes"}
    if content_length is not None:
        headers["Content-Length"] = str(content_length)
    if obj.get("ETag"):
        headers["ETag"] = str(obj["ETag"])

    return StreamingResponse(iter_bytes(), media_type=content_type, headers=headers)


def _guess_content_type(filename: str) -> str:
    """
    根据文件名猜测 MIME 类型
    """
    import mimetypes
    content_type, _ = mimetypes.guess_type(filename)
    return content_type or "application/octet-stream"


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


_DEFAULT_IGNORE_PREFIXES = [".cua"]

def _get_ignore_prefixes() -> List[str]:
    """
    从环境变量获取要忽略的文件目录前缀列表
    
    Returns:
        忽略的前缀列表（已规范化，去除空白）
    """
    ignore_str = os.getenv("S3_IGNORE_PREFIXES", "").strip()
    prefixes = [p.strip() for p in ignore_str.split(",") if p.strip()] if ignore_str else []
    for default_prefix in _DEFAULT_IGNORE_PREFIXES:
        if default_prefix not in prefixes:
            prefixes.append(default_prefix)
    return prefixes


def _compile_ignore_matcher(ignore_prefixes: List[str]) -> Tuple[Set[str], Tuple[str, ...]]:
    """
    预编译忽略前缀匹配器，避免在循环中重复规范化前缀。
    """
    normalized_prefixes: List[str] = []
    for prefix in ignore_prefixes:
        normalized = prefix.lstrip("/").rstrip("/")
        if normalized:
            normalized_prefixes.append(normalized)

    exact_match_set = set(normalized_prefixes)
    startswith_tuple = tuple(f"{p}/" for p in normalized_prefixes)
    return exact_match_set, startswith_tuple


def _should_ignore_relative_path(
    relative_path: str,
    exact_match_set: Set[str],
    startswith_tuple: Tuple[str, ...],
) -> bool:
    if not relative_path:
        return False
    if relative_path in exact_match_set:
        return True
    if startswith_tuple and relative_path.startswith(startswith_tuple):
        return True
    return False


def _filter_cloud_objects_by_ignore_prefixes(
    cloud_objects: List[Dict[str, Any]],
    project_id: str,
    ignore_prefixes: List[str],
) -> Tuple[List[Dict[str, Any]], int]:
    """
    批量过滤掉匹配忽略前缀的云端对象，避免在业务主循环中重复判断。
    """
    if not ignore_prefixes:
        return cloud_objects, 0

    project_prefix = f"projects/{project_id}/"
    exact_match_set, startswith_tuple = _compile_ignore_matcher(ignore_prefixes)
    if not exact_match_set and not startswith_tuple:
        return cloud_objects, 0

    filtered: List[Dict[str, Any]] = []
    ignored_count = 0
    for cloud_obj in cloud_objects:
        s3_key = cloud_obj.get("Key", "")
        if not s3_key.startswith(project_prefix):
            filtered.append(cloud_obj)
            continue

        relative_path = s3_key[len(project_prefix):]
        if _should_ignore_relative_path(relative_path, exact_match_set, startswith_tuple):
            ignored_count += 1
            continue
        filtered.append(cloud_obj)

    return filtered, ignored_count


def _should_ignore_s3_key(s3_key: str, project_id: str, ignore_prefixes: List[str]) -> bool:
    """
    检查 S3 key 是否应该被忽略（匹配任何忽略的前缀）
    
    Args:
        s3_key: S3 key，例如 "projects/{project_id}/.git/config"
        project_id: 项目 ID
        ignore_prefixes: 要忽略的前缀列表（相对于项目目录）
        
    Returns:
        True 如果应该忽略，False 否则
    """
    if not ignore_prefixes:
        return False
    
    # 提取项目目录下的相对路径
    project_prefix = f"projects/{project_id}/"
    if not s3_key.startswith(project_prefix):
        return False
    
    relative_path = s3_key[len(project_prefix):]
    
    exact_match_set, startswith_tuple = _compile_ignore_matcher(ignore_prefixes)
    return _should_ignore_relative_path(relative_path, exact_match_set, startswith_tuple)


def _build_s3_key_for_upload(project_id: str, path: Optional[str], filename: str) -> str:
    """
    构建 S3 key（用于上传）
    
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


@router.post("/upload/batch-presign", response_model=BatchPresignResponse)
def batch_presign_upload(
    body: BatchPresignRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    """
    批量生成 PutObject 预签名 URL，并为需要删除的文件生成预签名删除 URL
    
    流程：
    1. 验证用户身份和项目权限
    2. 列出云端的所有文件
    3. 比较本地文件和云端文件，找出云端有但本地没有的文件
    4. 过滤掉匹配忽略前缀的文件（通过 S3_IGNORE_PREFIXES 环境变量配置）
    5. 为需要删除的文件生成预签名删除 URL（前端使用这些 URL 执行删除）
    6. 为本地文件生成预签名上传 URL
    
    这样前端可以控制何时删除文件，确保云端文件与本地文件保持一致。
    
    注意：通过设置 S3_IGNORE_PREFIXES 环境变量（逗号分隔），可以忽略某些目录的文件，
    例如：S3_IGNORE_PREFIXES=.git,node_modules,.cache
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
    put_expires = int(os.getenv("S3_PRESIGN_PUT_EXPIRES", "3600"))
    delete_expires = int(os.getenv("S3_PRESIGN_DELETE_EXPIRES", "1800"))  # 删除 URL 有效期，默认 30 分钟
    s3_client = _s3_client()
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=put_expires)).isoformat()
    
    # 4. 列出云端的所有文件
    s3_prefix = f"projects/{body.project_id}/"
    cloud_objects = _list_s3_objects(bucket, s3_prefix)
    
    # 5. 构建本地文件的 S3 key 集合
    local_s3_keys = set()
    for file_info in body.files:
        s3_key = _build_s3_key_for_upload(body.project_id, file_info.path, file_info.filename)
        local_s3_keys.add(s3_key)
    
    # 6. 获取忽略的前缀列表
    ignore_prefixes = _get_ignore_prefixes()
    if ignore_prefixes:
        print(f"[BatchPresign] 忽略的前缀列表: {ignore_prefixes}")
    
    # 7. 先批量过滤云端忽略文件，降低后续循环中的匹配开销
    cloud_objects, ignored_cloud_count = _filter_cloud_objects_by_ignore_prefixes(
        cloud_objects, body.project_id, ignore_prefixes
    )
    if ignored_cloud_count:
        print(f"[BatchPresign] 批量过滤忽略云端文件数量: {ignored_cloud_count}")
    
    cloud_key_to_etag: Dict[str, str] = {obj["Key"]: (obj.get("ETag") or "") for obj in cloud_objects}
    
    # 8. 找出需要删除的云端文件（云端有但本地没有），生成预签名删除 URL
    deleted_files = []
    delete_expires_at = (datetime.now(timezone.utc) + timedelta(seconds=delete_expires)).isoformat()
    for cloud_obj in cloud_objects:
        cloud_key = cloud_obj['Key']
        if cloud_key not in local_s3_keys:
            # 云端存在但本地不存在，生成预签名删除 URL
            try:
                delete_url = s3_client.generate_presigned_url(
                    ClientMethod="delete_object",
                    Params={"Bucket": bucket, "Key": cloud_key},
                    ExpiresIn=delete_expires,
                )
                
                # 从 S3 key 提取文件名和路径
                relative_path = cloud_key[len(s3_prefix):] if cloud_key.startswith(s3_prefix) else None
                filename = os.path.basename(cloud_key) if relative_path else None
                
                deleted_files.append(DeletedFileInfo(
                    s3_key=cloud_key,
                    filename=filename,
                    path=relative_path if relative_path and relative_path != filename else None,
                    delete_url=delete_url,
                    expires_at=delete_expires_at,
                ))
            except Exception as e:
                # 生成预签名 URL 失败不影响其他操作，但记录错误
                print(f"[WARN] Failed to generate presigned delete URL for {cloud_key}: {e}")
    
    # 9. 为每个本地文件生成预签名 URL（若提供 etag 且与云端一致则跳过，无需重新上传）
    def _normalize_etag(etag: Optional[str]) -> str:
        if not etag:
            return ""
        return str(etag).strip().strip('"').strip()
    
    presigned_files = []
    for file_info in body.files:
        # 构建 S3 key
        s3_key = _build_s3_key_for_upload(body.project_id, file_info.path, file_info.filename)
        
        # 检查是否应该忽略此文件（匹配 S3_IGNORE_PREFIXES）
        if _should_ignore_s3_key(s3_key, body.project_id, ignore_prefixes):
            print(f"[BatchPresign] 忽略本地文件（匹配忽略前缀）: {s3_key}")
            continue
        
        # 若客户端提供了 etag，且云端存在该 key 且 etag 一致，则跳过生成预签名（无需上传）
        if file_info.etag is not None and str(file_info.etag).strip():
            cloud_etag = cloud_key_to_etag.get(s3_key)
            if cloud_etag is not None:
                local_etag_norm = _normalize_etag(file_info.etag)
                cloud_etag_norm = _normalize_etag(cloud_etag)
                if local_etag_norm and cloud_etag_norm and local_etag_norm == cloud_etag_norm:
                    print(f"[BatchPresign] 跳过未修改文件（etag 一致）: {s3_key}")
                    continue
        
        # 确定 content type
        content_type = file_info.content_type or _guess_content_type(file_info.filename)
        
        # 生成预签名 URL
        try:
            params = {
                "Bucket": bucket,
                "Key": s3_key,
                "ContentType": content_type,
            }
            
            url = s3_client.generate_presigned_url(
                ClientMethod="put_object",
                Params=params,
                ExpiresIn=put_expires,
            )
            
            presigned_files.append(BatchPresignFileResponse(
                filename=file_info.filename,
                path=file_info.path,
                s3_key=s3_key,
                upload_url=url,
                headers={"Content-Type": content_type},
                expires_at=expires_at,
            ))
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate presigned URL for {file_info.filename}: {e}"
            )
    
    result = BatchPresignResponse(
        project_id=body.project_id,
        files=presigned_files,
        deleted_files=deleted_files,
    )
    
    # 调试日志：确保返回了 deleted_files 字段
    print(f"[BatchPresign] 返回响应: project_id={result.project_id}, files_count={len(result.files)}, deleted_files_count={len(result.deleted_files)}")
    print(f"[BatchPresign] deleted_files 值: {result.deleted_files}")
    print(f"[BatchPresign] 模型序列化: {result.model_dump()}")
    
    return result

@router.post("/files/analyze/workflow-video", response_model=AnalyzeWorkflowVideoResponse)
def analyze_workflow_video(
    body: AnalyzeWorkflowVideoRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    _verify_supabase_bearer(authorization)
    
    client = DemoParserClient(DEMO_PARSER_URL)
    try:
        video_url: Optional[str] = None
        if body.s3_key:
            key = _normalize_s3_key(body.s3_key)
            # If CloudFront is configured and public, use it (Demo Parser does HEAD validation).
            cf = _cloudfront_url_for_key(key)
            if cf:
                video_url = cf
                print(f"[INFO] Using CloudFront URL for analysis: {video_url}")
            else:
                exp = int(datetime.now(timezone.utc).timestamp()) + VIDEO_PROXY_EXPIRES
                sig = _sign_video_proxy(key, exp)
                # This URL supports HEAD and GET with the same token.
                video_url = f"{BACKEND_PUBLIC_BASE_URL}/files/video-proxy?s3_key={requests.utils.quote(key, safe='')}&exp={exp}&sig={sig}"
                print(f"[INFO] Using video proxy URL for analysis: {video_url}")
        elif body.preview_url:
            # Backward compat (may fail if upstream does HEAD validation)
            video_url = body.preview_url
            print(f"[INFO] Using preview URL for analysis: {video_url}")
        else:
            raise HTTPException(status_code=400, detail="Missing s3_key or preview_url")

        print(f"[INFO] Starting analysis for app_id={body.app_id}, task_description={body.task_description[:50]}...")
        result = client.analyze(
            app_id=body.app_id,
            video_url=video_url,
            task_description=body.task_description
        )
        print(f"[INFO] Analysis started successfully: {result}")
        return AnalyzeWorkflowVideoResponse(
            status=result.get("status", "processing started"),
            task_id=result.get("task_id", body.app_id),
            efs_output_dir=result.get("efs_output_dir")
        )
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"[ERROR] analyze_workflow_video failed: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Demo Parser Error: {str(e)}")


@router.post("/files/analyze/workflow-video/progress", response_model=AnalyzeProgressResponse)
def get_analyze_progress(
    body: AnalyzeProgressRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    _verify_supabase_bearer(authorization)
    
    client = DemoParserClient(DEMO_PARSER_URL)
    try:
        result = client.get_progress(app_id=body.app_id)
        # DEBUG: 打印从 demo_parser 拿到的原始数据
        print(f"[DEBUG] get_analyze_progress raw result from demo_parser: {result}")
        # Map fields from Demo Parser response to our schema
        response = AnalyzeProgressResponse(
            current_stepId=result.get("current_stepId", 0),
            total_action_num=result.get("total_action_num", 100),
            running=result.get("running", "waiting"),
            error_info=result.get("error_info"),
            start_time=result.get("start_time"),
            end_time=result.get("end_time"),
            efs_domain=result.get("efs_domain"),
            # 新增进度详情字段
            description=result.get("progress_message"),
            progress_percent=result.get("progress_percent"),
        )
        # Log progress for debugging
        if response.running == "error":
            print(f"[WARN] Analysis error for app_id={body.app_id}: {response.error_info}")
        return response
    except Exception as e:
        # If task not found (404 from upstream), might be just not started or invalid ID
        import traceback
        print(f"[ERROR] get_analyze_progress failed for app_id={body.app_id}: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Demo Parser Error: {str(e)}")


@router.post("/files/analyze/workflow-video/trace")
def get_analyze_trace(
    body: GetTraceRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    """
    Proxy to get the final trace result from Demo Parser.
    
    Returns ReactFlow Graph format by default:
    {
        status: 'success',
        graph: { nodes, edges, viewport },
        trace_data: { task_description, trajectory, ... }
    }
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization Bearer token")
    user_jwt = authorization.split(" ", 1)[1].strip()

    user = _verify_supabase_bearer(authorization)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Supabase user id missing")
    
    client = DemoParserClient(DEMO_PARSER_URL)
    try:
        # Request ReactFlow format from Demo Parser
        result = client.get_trace(
            app_id=body.app_id, 
            domain=body.domain or "test_space",
            output_format="reactflow",
            video_url_external=body.video_url_external,
            cover_img_url=body.cover_img_url
        )

        # Extract graph and trace_data from response
        graph = result.get("graph")
        trace_data = result.get("trace_data")
        
        # Fallback: if no graph, try to extract trace_data for backward compatibility
        if graph is None:
            if isinstance(result, dict):
                trace_data = result.get("trace_data") or result.get("data") or result.get("trace")
                if trace_data is None and "steps" in result:
                    trace_data = result
            if trace_data is None:
                trace_data = result

        # Persist to Supabase (public.workflow_demonstrations) for later debugging/querying.
        # We upsert by workflow_id.
        try:
            supabase_url = _get_supabase_url().rstrip("/")
            url = f"{supabase_url}/rest/v1/workflow_demonstrations"

            payload = {
                "workflow_id": body.app_id,
                "owner_id": user_id,
                "trace_data": trace_data,
            }
            # Store video URL if provided
            if body.video_url_external:
                payload["video_url"] = body.video_url_external
                
            headers = _supabase_rest_headers_user_jwt(user_jwt)
            headers["Prefer"] = "resolution=merge-duplicates,return=representation"

            # Upsert by unique(workflow_id)
            r = requests.post(
                f"{url}?on_conflict=workflow_id",
                headers=headers,
                json=payload,
                timeout=10,
            )
            if r.status_code not in (200, 201):
                # Don't fail the request; just warn.
                print(f"[WARN] failed to persist workflow_demonstrations: {r.status_code} {r.text}")
        except Exception as e:
            print(f"[WARN] persist workflow_demonstrations exception: {e}")

        # Return response with graph (if available) and trace_data
        response = {
            "status": "success",
            "trace_data": trace_data
        }
        if graph is not None:
            response["graph"] = graph
            
        return response
        
    except Exception as e:
        # Log the full error for debugging
        import traceback
        print(f"[ERROR] get_analyze_trace failed: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Demo Parser Error: {str(e)}")


# ==================== Skills Upload API ====================
# 独立的 Skills 文件上传端点，与项目上传分离
# S3 路径前缀: skills/{userId}/

class SkillsFileInfo(BaseModel):
    filename: str = Field(..., description="文件名")
    path: Optional[str] = Field(None, description="在 skills 目录中的相对路径")
    content_type: Optional[str] = Field(None, description="MIME 类型，如果不提供则自动推断")
    size_bytes: Optional[int] = Field(None, description="文件大小（字节）")
    etag: Optional[str] = Field(None, description="本地文件 ETag（如 MD5），与云端一致则跳过上传")


class SkillsBatchPresignRequest(BaseModel):
    files: List[SkillsFileInfo] = Field(..., description="文件列表")


class SkillsPresignFileResponse(BaseModel):
    filename: str
    path: Optional[str]
    s3_key: str
    upload_url: str
    headers: dict
    expires_at: str


class SkillsDeletedFileInfo(BaseModel):
    """需要删除的 skills 文件信息"""
    s3_key: str
    filename: Optional[str] = None
    path: Optional[str] = None
    delete_url: str = Field(..., description="预签名删除 URL")
    expires_at: str = Field(..., description="URL 过期时间 (ISO 8601)")


class SkillsBatchPresignResponse(BaseModel):
    user_id: str
    files: List[SkillsPresignFileResponse]
    deleted_files: List[SkillsDeletedFileInfo] = Field(default_factory=list)


def _build_s3_key_for_skills(user_id: str, path: Optional[str], filename: str) -> str:
    """
    构建 Skills 文件的 S3 key
    
    Args:
        user_id: 用户 ID
        path: 文件在 skills 目录中的相对路径
        filename: 文件名
        
    Returns:
        S3 key，例如 "skills/{user_id}/{path}"
    """
    if path:
        safe_path = path.lstrip("/").replace("\\", "/")
        return f"skills/{user_id}/{safe_path}"
    else:
        safe_filename = os.path.basename(filename).replace("\\", "_").replace("/", "_")
        return f"skills/{user_id}/{safe_filename}"


@router.post("/upload/skills/batch-presign", response_model=SkillsBatchPresignResponse)
def batch_presign_skills_upload(
    body: SkillsBatchPresignRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    """
    批量生成 Skills 文件的 PutObject 预签名 URL
    
    Skills 是用户私有的，只需验证用户身份，不需要项目权限验证。
    S3 路径前缀: skills/{userId}/
    
    流程：
    1. 验证用户身份（从 JWT 获取 userId）
    2. 列出云端 skills/{userId}/ 下的所有文件
    3. 比较本地文件和云端文件，找出需要删除的文件
    4. 为需要删除的文件生成预签名删除 URL
    5. 为本地文件生成预签名上传 URL（跳过 etag 一致的文件）
    """
    # 1. 验证用户身份
    user = _verify_supabase_bearer(authorization)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Supabase user id missing")
    
    # 2. 获取 S3 配置
    bucket = _get_env_any(["S3_UPLOAD_BUCKET", "S3_BUCKET_NAME"])
    put_expires = int(os.getenv("S3_PRESIGN_PUT_EXPIRES", "3600"))
    delete_expires = int(os.getenv("S3_PRESIGN_DELETE_EXPIRES", "1800"))
    s3_client = _s3_client()
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=put_expires)).isoformat()
    
    # 3. 列出云端的所有 skills 文件
    s3_prefix = f"skills/{user_id}/"
    cloud_objects = _list_s3_objects(bucket, s3_prefix)
    cloud_key_to_etag: Dict[str, str] = {obj["Key"]: (obj.get("ETag") or "") for obj in cloud_objects}
    
    # 4. 构建本地文件的 S3 key 集合
    local_s3_keys = set()
    for file_info in body.files:
        s3_key = _build_s3_key_for_skills(user_id, file_info.path, file_info.filename)
        local_s3_keys.add(s3_key)
    
    # 5. 找出需要删除的云端文件（云端有但本地没有）
    deleted_files = []
    delete_expires_at = (datetime.now(timezone.utc) + timedelta(seconds=delete_expires)).isoformat()
    for cloud_obj in cloud_objects:
        cloud_key = cloud_obj['Key']
        if cloud_key not in local_s3_keys:
            try:
                delete_url = s3_client.generate_presigned_url(
                    ClientMethod="delete_object",
                    Params={"Bucket": bucket, "Key": cloud_key},
                    ExpiresIn=delete_expires,
                )
                
                relative_path = cloud_key[len(s3_prefix):] if cloud_key.startswith(s3_prefix) else None
                filename = os.path.basename(cloud_key) if relative_path else None
                
                deleted_files.append(SkillsDeletedFileInfo(
                    s3_key=cloud_key,
                    filename=filename,
                    path=relative_path if relative_path and relative_path != filename else None,
                    delete_url=delete_url,
                    expires_at=delete_expires_at,
                ))
            except Exception as e:
                print(f"[WARN] Failed to generate presigned delete URL for skills file {cloud_key}: {e}")
    
    # 6. 为本地文件生成预签名 URL（跳过 etag 一致的文件）
    def _normalize_etag(etag: Optional[str]) -> str:
        if not etag:
            return ""
        return str(etag).strip().strip('"').strip()
    
    presigned_files = []
    for file_info in body.files:
        s3_key = _build_s3_key_for_skills(user_id, file_info.path, file_info.filename)
        
        # 若 etag 一致则跳过
        if file_info.etag is not None and str(file_info.etag).strip():
            cloud_etag = cloud_key_to_etag.get(s3_key)
            if cloud_etag is not None:
                local_etag_norm = _normalize_etag(file_info.etag)
                cloud_etag_norm = _normalize_etag(cloud_etag)
                if local_etag_norm and cloud_etag_norm and local_etag_norm == cloud_etag_norm:
                    print(f"[SkillsPresign] 跳过未修改文件（etag 一致）: {s3_key}")
                    continue
        
        content_type = file_info.content_type or _guess_content_type(file_info.filename)
        
        try:
            url = s3_client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": bucket,
                    "Key": s3_key,
                    "ContentType": content_type,
                },
                ExpiresIn=put_expires,
            )
            
            presigned_files.append(SkillsPresignFileResponse(
                filename=file_info.filename,
                path=file_info.path,
                s3_key=s3_key,
                upload_url=url,
                headers={"Content-Type": content_type},
                expires_at=expires_at,
            ))
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate presigned URL for skills file {file_info.filename}: {e}"
            )
    
    print(f"[SkillsPresign] user_id={user_id}, files_to_upload={len(presigned_files)}, files_to_delete={len(deleted_files)}")
    
    return SkillsBatchPresignResponse(
        user_id=user_id,
        files=presigned_files,
        deleted_files=deleted_files,
    )


# ==================== Workflow Assets Upload/Download API ====================
# Bundled skills and example files for published agents.
# S3 path prefix: workflow_assets/{workflow_id}/skills/ or workflow_assets/{workflow_id}/examples/


class WorkflowAssetFileInfo(BaseModel):
    filename: str = Field(..., description="File name")
    relative_path: str = Field(..., description="Relative path within skills root or project root")
    content_type: Optional[str] = Field(None, description="MIME type (auto-detected if omitted)")
    size_bytes: Optional[int] = Field(None, description="File size in bytes")


class WorkflowAssetUploadRequest(BaseModel):
    workflow_id: str = Field(..., description="Workflow ID (UUID)")
    asset_type: str = Field(..., description="'skill' or 'example'")
    files: List[WorkflowAssetFileInfo] = Field(..., description="Files to upload")


class WorkflowAssetUploadFileResponse(BaseModel):
    filename: str
    relative_path: str
    s3_key: str
    upload_url: str
    headers: dict
    expires_at: str


class WorkflowAssetUploadResponse(BaseModel):
    workflow_id: str
    asset_type: str
    files: List[WorkflowAssetUploadFileResponse]


class WorkflowAssetDownloadFileInfo(BaseModel):
    s3_key: str = Field(..., description="S3 key of the file to download")


class WorkflowAssetDownloadRequest(BaseModel):
    workflow_id: str = Field(..., description="Workflow ID (UUID)")
    files: List[WorkflowAssetDownloadFileInfo] = Field(..., description="Files to download")


class WorkflowAssetDownloadFileResponse(BaseModel):
    s3_key: str
    download_url: str
    expires_at: str


class WorkflowAssetDownloadResponse(BaseModel):
    workflow_id: str
    files: List[WorkflowAssetDownloadFileResponse]


def _verify_workflow_ownership(workflow_id: str, user_id: str, user_jwt: str) -> bool:
    """Verify user owns the workflow via Supabase PostgREST."""
    supabase_url = _get_supabase_url().rstrip("/")
    url = f"{supabase_url}/rest/v1/workflows?id=eq.{workflow_id}&select=id,owner_id"
    headers = _supabase_rest_headers_user_jwt(user_jwt)

    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            rows = r.json()
            if not rows:
                raise HTTPException(status_code=404, detail="Workflow not found")
            if rows[0].get("owner_id") != user_id:
                raise HTTPException(status_code=403, detail="Access denied: not the workflow owner")
            return True
        raise HTTPException(status_code=503, detail=f"Supabase query failed: {r.status_code}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Failed to verify workflow ownership: {e}")


def _verify_workflow_published(workflow_id: str, user_jwt: str) -> bool:
    """Verify workflow is published and public (for download access)."""
    supabase_url = _get_supabase_url().rstrip("/")
    url = f"{supabase_url}/rest/v1/workflows?id=eq.{workflow_id}&select=id,status,is_public"
    headers = _supabase_rest_headers_user_jwt(user_jwt)

    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            rows = r.json()
            if not rows:
                raise HTTPException(status_code=404, detail="Workflow not found")
            wf = rows[0]
            if wf.get("status") != "published" or not wf.get("is_public"):
                raise HTTPException(status_code=403, detail="Workflow is not published")
            return True
        raise HTTPException(status_code=503, detail=f"Supabase query failed: {r.status_code}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Failed to verify workflow status: {e}")


def _build_s3_key_for_workflow_asset(workflow_id: str, asset_type: str, relative_path: str) -> str:
    safe_path = relative_path.lstrip("/").replace("\\", "/")
    folder = "skills" if asset_type == "skill" else "examples"
    return f"workflow_assets/{workflow_id}/{folder}/{safe_path}"


@router.post("/upload/workflow-assets/presign", response_model=WorkflowAssetUploadResponse)
def presign_workflow_asset_upload(
    body: WorkflowAssetUploadRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    """
    Generate presigned PUT URLs for uploading workflow bundled assets (skills or example files).
    Requires workflow ownership.
    """
    user = _verify_supabase_bearer(authorization)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Supabase user id missing")

    if body.asset_type not in ("skill", "example"):
        raise HTTPException(status_code=400, detail="asset_type must be 'skill' or 'example'")

    user_jwt = authorization.split(" ", 1)[1].strip() if authorization else ""
    _verify_workflow_ownership(body.workflow_id, user_id, user_jwt)

    bucket = _get_env_any(["S3_UPLOAD_BUCKET", "S3_BUCKET_NAME"])
    put_expires = int(os.getenv("S3_PRESIGN_PUT_EXPIRES", "3600"))
    s3_client = _s3_client()
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=put_expires)).isoformat()

    presigned_files = []
    for f in body.files:
        s3_key = _build_s3_key_for_workflow_asset(body.workflow_id, body.asset_type, f.relative_path)
        content_type = f.content_type or _guess_content_type(f.filename)

        try:
            url = s3_client.generate_presigned_url(
                ClientMethod="put_object",
                Params={"Bucket": bucket, "Key": s3_key, "ContentType": content_type},
                ExpiresIn=put_expires,
            )
            presigned_files.append(WorkflowAssetUploadFileResponse(
                filename=f.filename,
                relative_path=f.relative_path,
                s3_key=s3_key,
                upload_url=url,
                headers={"Content-Type": content_type},
                expires_at=expires_at,
            ))
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate presigned URL for {f.relative_path}: {e}",
            )

    print(f"[WorkflowAssets] upload presign: workflow={body.workflow_id}, type={body.asset_type}, files={len(presigned_files)}")

    return WorkflowAssetUploadResponse(
        workflow_id=body.workflow_id,
        asset_type=body.asset_type,
        files=presigned_files,
    )


@router.post("/download/workflow-assets/presign", response_model=WorkflowAssetDownloadResponse)
def presign_workflow_asset_download(
    body: WorkflowAssetDownloadRequest,
    authorization: Optional[str] = Security(get_authorization_header),
):
    """
    Generate presigned GET URLs (or CloudFront URLs) for downloading workflow bundled assets.
    Requires the workflow to be published and public.
    """
    user = _verify_supabase_bearer(authorization)
    user_id = user.get("id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Supabase user id missing")

    user_jwt = authorization.split(" ", 1)[1].strip() if authorization else ""
    _verify_workflow_published(body.workflow_id, user_jwt)

    bucket = _get_env_any(["S3_UPLOAD_BUCKET", "S3_BUCKET_NAME"])
    get_expires = int(os.getenv("S3_PRESIGN_GET_EXPIRES", "1800"))
    s3_client = _s3_client()
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=get_expires)).isoformat()

    download_files = []
    for f in body.files:
        cf_url = _cloudfront_url_for_key(f.s3_key)
        if cf_url:
            download_files.append(WorkflowAssetDownloadFileResponse(
                s3_key=f.s3_key,
                download_url=cf_url,
                expires_at=(datetime.now(timezone.utc) + timedelta(days=3650)).isoformat(),
            ))
            continue

        try:
            url = s3_client.generate_presigned_url(
                ClientMethod="get_object",
                Params={"Bucket": bucket, "Key": f.s3_key},
                ExpiresIn=get_expires,
            )
            download_files.append(WorkflowAssetDownloadFileResponse(
                s3_key=f.s3_key,
                download_url=url,
                expires_at=expires_at,
            ))
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to generate presigned GET URL for {f.s3_key}: {e}",
            )

    print(f"[WorkflowAssets] download presign: workflow={body.workflow_id}, files={len(download_files)}")

    return WorkflowAssetDownloadResponse(
        workflow_id=body.workflow_id,
        files=download_files,
    )
