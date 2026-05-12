"""
agent.api — the single external entry point for the OSWorld-Win benchmark.

Three consumption modes share the same `BenchmarkAgent` class:

    1. Pure Python (in-process, e.g. OSWorld harness):
           from agent.api import BenchmarkAgent
           traj = await BenchmarkAgent(model="gpt-5.2", ...).run_task("Open Excel")

    2. CLI (`scripts/run_benchmark.py`):
           BenchmarkAgent(...).run_task_sync(instruction)

    3. FastAPI HTTP (Electron frontend connects to localhost:8326):
           uvicorn agent.api:app

Available endpoints:
    GET  /health
    GET  /models                  -> available BenchmarkPlanner profiles
    POST /run_task                -> SSE stream
    POST /predict_step            -> single-step JSON (OSWorld-style)
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any, AsyncGenerator, Awaitable, Callable, Dict, Optional


# --------------------------------------------------------------------------
# Public Python API
# --------------------------------------------------------------------------


class BenchmarkAgent:
    """
    OSWorld-style single agent wrapper around BenchmarkPlanner.

    Construction is cheap (no LLM call yet); the planner is created lazily
    on first use so unsupported models surface early but configuration
    errors don't crash at import time.
    """

    def __init__(
        self,
        *,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        computer_url: str = "http://localhost:8324",
        os_name: str = "Windows",
        max_steps: int = 30,
        screen_max_side: int = 1024,
        local_benchmark_dir: Optional[str] = None,
        artifacts_dir: Optional[str] = None,
        evaluator: Optional["BaseEvaluator"] = None,  # noqa: F821
    ) -> None:
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self.computer_url = computer_url
        self.os_name = os_name
        self.max_steps = max_steps
        self.screen_max_side = screen_max_side
        self.local_benchmark_dir = local_benchmark_dir
        self.artifacts_dir = artifacts_dir
        self._planner = None
        self._evaluator = evaluator

    # ----- planner / client lazy construction --------------------------

    def _build_planner(self):
        from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.benchmark.planner import (  # noqa: E501
            BenchmarkPlanner,
        )
        from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.benchmark.model_profiles import (  # noqa: E501
            get_profile,
        )

        profile = get_profile(self.model)
        api_keys = (
            {self._guess_key_env_name(profile.prompt_family): self.api_key}
            if self.api_key
            else None
        )
        return BenchmarkPlanner(
            model=self.model,
            api_keys=api_keys,
            profile=profile,
            os_name=self.os_name,
            screen_max_side=self.screen_max_side,
            node_id="benchmark",
            local_benchmark_dir=self.local_benchmark_dir,
            base_url=self.base_url,
            api_key=self.api_key,
        )

    def _ensure_planner(self):
        if self._planner is None:
            self._planner = self._build_planner()
        return self._planner

    @staticmethod
    def _guess_key_env_name(prompt_family: str) -> str:
        return {
            "openai": "OPENAI_API_KEY",
            "claude": "ANTHROPIC_API_KEY",
            "gemini": "GOOGLE_API_KEY",
            "uitars15": "DOUBAO_API_KEY",
        }.get(prompt_family, "API_KEY")

    def _build_client(self) -> "LocalEngineClient":  # noqa: F821
        from .local_engine_client import LocalEngineClient

        return LocalEngineClient(
            base_url=self.computer_url, artifacts_dir=self.artifacts_dir
        )

    def _build_evaluator(self):
        if self._evaluator is not None:
            return self._evaluator
        from .evaluator.stub_evaluator import StubEvaluator

        return StubEvaluator()

    # ----- public API --------------------------------------------------

    async def run_task(
        self,
        instruction: str,
        *,
        task_config: Optional[Dict[str, Any]] = None,
        log_dir: Optional[str] = None,
        event_callback: Optional[
            Callable[[Dict[str, Any]], Awaitable[None] | None]
        ] = None,
    ):
        """Run one task end-to-end and return the Trajectory."""
        from .loop import benchmark_loop

        client = self._build_client()
        try:
            return await benchmark_loop(
                instruction=instruction,
                planner=self._ensure_planner(),
                computer=client,
                evaluator=self._build_evaluator(),
                max_steps=self.max_steps,
                log_dir=log_dir,
                task_config=task_config,
                event_callback=event_callback,
            )
        finally:
            await client.aclose()

    async def run_task_streaming(
        self,
        instruction: str,
        *,
        task_config: Optional[Dict[str, Any]] = None,
        log_dir: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """SSE-friendly variant that yields events as they happen."""
        from .loop import benchmark_loop_streaming

        client = self._build_client()
        try:
            async for event in benchmark_loop_streaming(
                instruction=instruction,
                planner=self._ensure_planner(),
                computer=client,
                evaluator=self._build_evaluator(),
                max_steps=self.max_steps,
                log_dir=log_dir,
                task_config=task_config,
            ):
                yield event
        finally:
            await client.aclose()

    def run_task_sync(self, instruction: str, **kwargs: Any):
        """Blocking convenience wrapper for CLI scripts."""
        return asyncio.run(self.run_task(instruction, **kwargs))

    async def predict(
        self,
        instruction: str,
        screenshot_path: str,
        *,
        screen_size: Optional[tuple[int, int]] = None,
        history_md: str = "",
        log_dir: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        OSWorld-style single-step prediction.

        Returns a dict containing both the planner's structured output and
        a ready-to-execute list of OpenAI-CUA action dicts.
        """
        from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.models import (
            set_screen_resolution,
        )
        from .loop import _device_action_to_cua_dict

        planner = self._ensure_planner()
        if screen_size is not None:
            set_screen_resolution(*screen_size)
        out = await planner.plan(
            screenshot_path=screenshot_path,
            task_description=instruction,
            milestone_objective=instruction,
            guidance_steps=[],
            history_md=history_md,
            knowledge_context="",
            log_dir=log_dir,
            attached_files_content="",
        )
        actions = [_device_action_to_cua_dict(a) for a in out.to_device_actions()]
        return {
            "observation": getattr(out, "observation", ""),
            "reasoning": getattr(out, "reasoning", ""),
            "actions": actions,
            "is_milestone_completed": bool(out.is_milestone_completed),
        }


# --------------------------------------------------------------------------
# Module-level convenience
# --------------------------------------------------------------------------


def run_task(
    instruction: str,
    *,
    model: str,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    computer_url: str = "http://localhost:8324",
    max_steps: int = 30,
    **kwargs: Any,
):
    """Blocking single-task helper (mirrors `BenchmarkAgent.run_task_sync`)."""
    return BenchmarkAgent(
        model=model,
        api_key=api_key,
        base_url=base_url,
        computer_url=computer_url,
        max_steps=max_steps,
        **kwargs,
    ).run_task_sync(instruction)


# --------------------------------------------------------------------------
# Optional FastAPI app (only assembled if fastapi is installed)
# --------------------------------------------------------------------------


def _list_profiles() -> Dict[str, Any]:
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.benchmark.model_profiles import (  # noqa: E501
        PROFILE_REGISTRY,
    )

    return {
        name: {
            "name": p.name,
            "model_id": p.model_id,
            "prompt_family": p.prompt_family,
            "agent_type": p.agent_type,
            "coordinate_system": p.coordinate_system.value
            if hasattr(p.coordinate_system, "value")
            else str(p.coordinate_system),
            "max_tokens": p.max_tokens,
        }
        for name, p in PROFILE_REGISTRY.items()
    }


def make_app():
    """
    Build the FastAPI app. Importing this function does not pull FastAPI; the
    actual import happens here so `from agent.api import BenchmarkAgent` stays
    light-weight.
    """
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import StreamingResponse
    from pydantic import BaseModel, Field

    app = FastAPI(
        title="osworld-bench-win agent",
        description="Windows-VM OSWorld-style benchmark agent API.",
        version="0.1.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    class RunTaskRequest(BaseModel):
        instruction: str = Field(..., description="Natural-language task")
        model: str = Field(..., description="Benchmark model name (see /models)")
        api_key: Optional[str] = None
        base_url: Optional[str] = None
        computer_url: str = Field(default="http://localhost:8324")
        max_steps: int = Field(default=30, ge=1, le=200)
        os_name: str = Field(default="Windows")
        log_dir: Optional[str] = None
        task_config: Optional[Dict[str, Any]] = None

    class PredictStepRequest(BaseModel):
        instruction: str
        model: str
        screenshot_path: str
        screen_width: Optional[int] = None
        screen_height: Optional[int] = None
        history_md: str = ""
        api_key: Optional[str] = None
        base_url: Optional[str] = None

    @app.get("/health")
    async def health() -> Dict[str, Any]:
        return {"status": "ok", "service": "osworld-bench-win/agent"}

    @app.get("/models")
    async def models() -> Dict[str, Any]:
        return {"profiles": _list_profiles()}

    @app.post("/predict_step")
    async def predict_step(req: PredictStepRequest) -> Dict[str, Any]:
        agent_obj = BenchmarkAgent(
            model=req.model,
            api_key=req.api_key,
            base_url=req.base_url,
        )
        screen_size = (
            (req.screen_width, req.screen_height)
            if req.screen_width and req.screen_height
            else None
        )
        try:
            return await agent_obj.predict(
                req.instruction,
                req.screenshot_path,
                screen_size=screen_size,
                history_md=req.history_md,
            )
        except Exception as exc:  # pragma: no cover
            raise HTTPException(status_code=500, detail=str(exc))

    @app.post("/run_task")
    async def run_task_endpoint(req: RunTaskRequest):
        agent_obj = BenchmarkAgent(
            model=req.model,
            api_key=req.api_key,
            base_url=req.base_url,
            computer_url=req.computer_url,
            os_name=req.os_name,
            max_steps=req.max_steps,
        )

        async def _stream() -> AsyncGenerator[bytes, None]:
            try:
                async for ev in agent_obj.run_task_streaming(
                    req.instruction,
                    task_config=req.task_config,
                    log_dir=req.log_dir,
                ):
                    yield f"data: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n".encode(
                        "utf-8"
                    )
            except Exception as exc:  # pragma: no cover
                err = {"type": "error", "message": f"{type(exc).__name__}: {exc}"}
                yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n".encode("utf-8")

        return StreamingResponse(_stream(), media_type="text/event-stream")

    return app


# Lazy module-level `app` accessor so `uvicorn agent.api:app` keeps working
# when FastAPI is installed, without forcing it as an import-time dependency.
def __getattr__(name: str):  # pragma: no cover - import-time glue
    if name == "app":
        global _APP_CACHED
        try:
            return _APP_CACHED  # type: ignore[name-defined]
        except NameError:
            _APP_CACHED = make_app()
            return _APP_CACHED
    raise AttributeError(name)
