"""
LocalEngineClient — thin HTTP client for the Local Engine running inside a
Windows VM (or on the host for dev).

Wire protocol matches engineering_agent/local_engine/api/v1/computer.py:

    GET  /health                              -> {"status": "ok", ...}
    GET  /api/v1/computer/screen              -> {success, data: {width, height, ...}}
    POST /api/v1/computer/screenshot          -> {success, data: {image_base64, ...}}
    POST /api/v1/computer/step                -> {success, data: {action_results, screenshot?}}

The agent loop holds one client per task. Default base URL points at
`http://localhost:8324` so dev runs against a local instance; for VM
deployments pass `http://<vm-ip>:8324`.
"""

from __future__ import annotations

import asyncio
import base64
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx


@dataclass
class ScreenInfo:
    width: int
    height: int
    scale: float = 1.0
    scale_percent: int = 100
    physical_width: Optional[int] = None
    physical_height: Optional[int] = None
    coordinate_system: str = "logical"


class LocalEngineError(RuntimeError):
    """Raised when the Local Engine returns a non-success response."""


class LocalEngineClient:
    """
    Async HTTP client for `local_engine.exe`'s OpenAI-CUA computer API.

    Methods are intentionally minimal — just enough for the OSWorld-style
    benchmark loop (screenshot → predict → execute → repeat).
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8324",
        *,
        timeout_seconds: float = 60.0,
        artifacts_dir: Optional[str | os.PathLike[str]] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._timeout = httpx.Timeout(timeout_seconds, connect=10.0)
        self._client: Optional[httpx.AsyncClient] = None
        self._artifacts_dir = Path(artifacts_dir) if artifacts_dir else None
        if self._artifacts_dir is not None:
            self._artifacts_dir.mkdir(parents=True, exist_ok=True)

    # ----- lifecycle ---------------------------------------------------

    async def __aenter__(self) -> "LocalEngineClient":
        self._ensure_client()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self._timeout,
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    # ----- endpoints ---------------------------------------------------

    async def health(self) -> bool:
        client = self._ensure_client()
        try:
            r = await client.get("/health")
            return r.status_code < 300
        except httpx.HTTPError:
            return False

    async def screen_info(self) -> ScreenInfo:
        client = self._ensure_client()
        r = await client.get("/api/v1/computer/screen")
        r.raise_for_status()
        payload = r.json()
        if not payload.get("success"):
            raise LocalEngineError(f"/api/v1/computer/screen failed: {payload}")
        data = payload.get("data", {})
        return ScreenInfo(
            width=int(data["width"]),
            height=int(data["height"]),
            scale=float(data.get("scale", 1.0)),
            scale_percent=int(data.get("scale_percent", 100)),
            physical_width=data.get("physical_width"),
            physical_height=data.get("physical_height"),
            coordinate_system=str(data.get("coordinate_system", "logical")),
        )

    async def screen_size(self) -> Tuple[int, int]:
        info = await self.screen_info()
        return info.width, info.height

    async def screenshot(
        self,
        *,
        resize: bool = True,
        save_to: Optional[str | os.PathLike[str]] = None,
    ) -> str:
        """
        Capture a screenshot and persist it to disk; return the saved path.

        If `save_to` is provided, the screenshot is written there. Otherwise,
        if the client was created with `artifacts_dir`, a timestamped file
        under that directory is used; lastly, a tempfile is used.
        """
        client = self._ensure_client()
        r = await client.post(
            "/api/v1/computer/screenshot",
            json={"resize": resize, "include_project_files": False},
        )
        r.raise_for_status()
        payload = r.json()
        if not payload.get("success"):
            raise LocalEngineError(f"screenshot failed: {payload}")
        b64 = payload["data"].get("image_base64")
        if not b64:
            raise LocalEngineError("screenshot: response had no image_base64")

        target = self._resolve_screenshot_path(save_to)
        target.write_bytes(base64.b64decode(b64))
        return str(target)

    async def execute(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Send 1..N OpenAI-CUA actions to the Local Engine and return the
        raw `data` payload (`{action_results: [...]}`). Errors per action
        do not raise — caller inspects `ok` flags.
        """
        client = self._ensure_client()
        r = await client.post(
            "/api/v1/computer/step",
            json={"actions": actions, "return_screenshot": False},
        )
        r.raise_for_status()
        payload = r.json()
        return payload.get("data", payload)

    # ----- helpers -----------------------------------------------------

    def _resolve_screenshot_path(
        self, save_to: Optional[str | os.PathLike[str]]
    ) -> Path:
        if save_to is not None:
            p = Path(save_to)
            p.parent.mkdir(parents=True, exist_ok=True)
            return p
        if self._artifacts_dir is not None:
            from datetime import datetime, timezone

            ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%f")
            return self._artifacts_dir / f"screenshot_{ts}.png"
        import tempfile

        fd, path = tempfile.mkstemp(prefix="osworld_bench_", suffix=".png")
        os.close(fd)
        return Path(path)


def sync_run(coro):
    """Convenience helper for CLI scripts: run an async coroutine to completion."""
    return asyncio.get_event_loop().run_until_complete(coro)
