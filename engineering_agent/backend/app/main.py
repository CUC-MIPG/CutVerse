"""
UseIt Studio Backend

主要功能：
1. 工作流执行 - 向 AI_Run 服务发请求，转发消息给前端
2. 文件管理 - S3 文件上传/同步、项目文件管理
3. 认证/权限 - Supabase JWT 验证
4. Demo Parser 集成 - 视频分析
"""

import uvicorn
import sys
import os
import logging
from dotenv import load_dotenv

# Load environment variables at startup
load_dotenv()

# Add backend root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


# ==================== 日志过滤器：过滤频繁的轮询请求 ====================
class SuppressNoiseFilter(logging.Filter):
    """过滤掉频繁的轮询日志"""
    def filter(self, record: logging.LogRecord) -> bool:
        # 过滤 pending-tasks 轮询请求
        if "/pending-tasks/" in record.getMessage():
            return False
        # 可以添加更多需要过滤的路径
        # if "/health" in record.getMessage():
        #     return False
        return True

# 应用过滤器到 uvicorn.access 日志
logging.getLogger("uvicorn.access").addFilter(SuppressNoiseFilter())
from app.api.v1.endpoints import workflow, project, files_upload, files_sync, files_delete, auth, remote  # agent, computer_use, rag,
from app.api.v1.endpoints.channels import telegram_router, webhook_router  # 多渠道支持 

app = FastAPI(
    title="UseIt Studio Backend",
    description="UseIt Studio Backend API - 工作流执行、文件管理、认证服务",
    version="2.0.0"
)

# Add CORS middleware - 允许所有来源（开发环境）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,  # 设为 False 才能使用 allow_origins=["*"]
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== API Routes ====================

# Workflow API - 工作流执行
app.include_router(workflow.router, prefix="/api/v1", tags=["workflow"])

# Remote API - 远程任务管理（手机/网页端控制 PC）
app.include_router(remote.router, prefix="/api/v1", tags=["remote"])

# Channels API - 多渠道远程控制（Telegram、Email、Webhook 等）
app.include_router(telegram_router, prefix="/api/v1", tags=["telegram"])
app.include_router(webhook_router, prefix="/api/v1", tags=["webhook"])

# Project API - 项目文件管理
app.include_router(project.router, prefix="/api/v1/project", tags=["project"])
app.include_router(files_upload.router, prefix="/api", tags=["files_upload"])
app.include_router(files_sync.router, prefix="/api", tags=["files_sync"])
app.include_router(files_delete.router, prefix="/api", tags=["files_delete"])
app.include_router(auth.router, prefix="/api", tags=["auth"])

# Also mount to root for backward compatibility / simpler frontend paths
# app.include_router(agent.router, tags=["agent_root"])
# app.include_router(computer_use.router, tags=["computer_use_root"])
# app.include_router(rag.router, tags=["rag_root"])
app.include_router(workflow.router, tags=["workflow_root"])
app.include_router(files_upload.router, tags=["files_upload_root"])
app.include_router(files_sync.router, tags=["files_sync_root"])
app.include_router(files_delete.router, tags=["files_delete_root"])
app.include_router(auth.router, tags=["auth_root"])

@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    print("UseIt Studio Backend started")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭事件"""
    print("UseIt Studio Backend shutdown")


# ==================== Health Check ====================

@app.get("/health", tags=["health"])
async def health_check():
    """健康检查端点"""
    return {"status": "ok", "service": "useit-studio-backend"}


# ==================== Entry Point ====================

if __name__ == "__main__":
    port = int(os.environ.get("BACKEND_PORT", "8001"))
    host = os.environ.get("BACKEND_HOST", "0.0.0.0")
    print(f"Starting UseIt Studio Backend on {host}:{port}...")
    uvicorn.run(app, host=host, port=port)
