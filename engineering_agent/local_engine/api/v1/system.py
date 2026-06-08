"""
System API endpoints (OSWorld-Win benchmark build).

- GET /api/v1/health       liveness check
- GET /api/v1/info         service info
- GET /api/v1/capabilities supported operations

The legacy controller registry is now empty (everything except Computer
Use was removed in P1). The `controllers` field is still returned for
backward compatibility but lists at most `["computer"]`.
"""

from fastapi import APIRouter
from typing import Any, Dict
import logging
import os
import sys

from core import controller_registry

logger = logging.getLogger(__name__)
router = APIRouter()

SERVICE_VERSION = "2.1.0"
API_VERSION = "v1"


def _registered_controllers() -> list[str]:
    """Always include 'computer' (Computer-Use is the only supported one)."""
    registered = controller_registry.list_controllers()
    if "computer" not in registered:
        registered = list(registered) + ["computer"]
    return registered


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "version": SERVICE_VERSION,
        "api_version": API_VERSION,
        "controllers": _registered_controllers(),
    }


@router.get("/info")
async def get_info() -> Dict[str, Any]:
    return {
        "service": "UseIt Local Engine (OSWorld-Win benchmark build)",
        "version": SERVICE_VERSION,
        "api_version": API_VERSION,
        "python_version": sys.version,
        "platform": sys.platform,
        "pid": os.getpid(),
        "controllers": _registered_controllers(),
    }


@router.get("/capabilities")
async def get_capabilities() -> Dict[str, Any]:
    """
    Action types supported by the Computer Use controller. This is
    deliberately a fixed list (it mirrors the OpenAI-CUA action schema in
    `controllers/computer_use/controller.py`).
    """
    return {
        "computer": [
            "click",
            "double_click",
            "drag",
            "move",
            "scroll",
            "type",
            "keypress",
            "hotkey",
            "key",
            "key_down",
            "key_up",
            "mouse_down",
            "mouse_up",
            "screenshot",
            "screen_info",
            "wait",
            "batch",
        ]
    }
