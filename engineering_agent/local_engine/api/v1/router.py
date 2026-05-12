"""
API v1 主路由 — 聚合所有子路由。

OSWorld-Win benchmark build：只保留 system + computer 两个子路由。其余
controller（excel / word / ppt / autocad / browser / notification / project）
在 P1 已被删除，benchmark 评测不需要。

端点格式: /api/v1/{controller}/{action}
"""

from fastapi import APIRouter

from .system import router as system_router
from .computer import router as computer_router

router = APIRouter(prefix="/api/v1", tags=["API v1"])

# System endpoints (health, info, capabilities)
router.include_router(system_router, tags=["System"])

# Computer-use endpoints: /api/v1/computer/{step,screen,screenshot}
router.include_router(computer_router, prefix="/computer", tags=["Computer"])
