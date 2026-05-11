"""
System API 端点

- GET /api/v1/health       健康检查
- GET /api/v1/info         服务信息
- GET /api/v1/capabilities 支持的操作列表
"""

from fastapi import APIRouter
from typing import Dict, Any
import os
import sys
import logging

from core import controller_registry

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    """
    健康检查
    
    Returns:
        {
            "status": "ok",
            "version": "2.0.0",
            "api_version": "v1"
        }
    """
    return {
        "status": "ok",
        "version": "2.0.0",
        "api_version": "v1",
        "controllers": controller_registry.list_controllers()
    }


@router.get("/info")
async def get_info() -> Dict[str, Any]:
    """
    服务信息
    
    Returns:
        服务详细信息
    """
    controllers_info = {}
    for name, controller in controller_registry.get_all().items():
        controllers_info[name] = controller.get_supported_actions()
    
    return {
        "service": "UseIt Local Engine",
        "version": "2.0.0",
        "api_version": "v1",
        "python_version": sys.version,
        "platform": sys.platform,
        "pid": os.getpid(),
        "controllers": controllers_info
    }


@router.get("/capabilities")
async def get_capabilities() -> Dict[str, Any]:
    """
    列出所有支持的操作
    
    Returns:
        {
            "excel": ["snapshot", "execute", "sheets", "summary"],
            "computer": ["click", "type", "screenshot", ...],
            ...
        }
    """
    capabilities = {}
    for name, controller in controller_registry.get_all().items():
        capabilities[name] = controller.get_supported_actions()
    
    return capabilities
