"""
OSWorld-style single-task benchmark loop.

Replaces the workflow-driven `useit_loop_async_langchain` + FlowProcessor
combo that was removed in P1. For each step we:

    1. Ask the Local Engine inside the VM for the current screenshot + screen
       size and cache the resolution so coordinate conversion uses real px.
    2. Feed the screenshot + task description to the BenchmarkPlanner; it
       routes to the right mm_agent (Claude / Qwen3-VL / UITars / EvoCUA /
       GPT-5.3 Codex / Gemini 3 Flash) and returns a UnifiedPlannerOutput.
    3. Convert planner output -> DeviceAction list -> OpenAI-CUA action dicts.
    4. POST the actions to the Local Engine `/api/v1/computer/step`.
    5. Repeat until the planner says the milestone is completed, all actions
       are STOP, or we hit `max_steps`.
    6. Pass the final trajectory + screenshot to a `BaseEvaluator` (defaults
       to StubEvaluator, returning inconclusive).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, AsyncGenerator, Dict, List, Optional, Sequence

from .local_engine_client import LocalEngineClient

if TYPE_CHECKING:
    # `useit_ai_run` lives under AI_Run/ and may not be on sys.path until
    # `agent/__init__.py` has been imported. Avoid hard import here.
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.benchmark.planner import (  # noqa: E501
        BenchmarkPlanner,
    )
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.models import (
        DeviceAction,
        UnifiedPlannerOutput,
    )
    from .evaluator.base import BaseEvaluator, EvaluationResult


# ---------------------------------------------------------------------------


@dataclass
class StepRecord:
    """Per-step diagnostics captured during a benchmark run."""

    index: int
    screenshot_path: str
    screen_width: int
    screen_height: int
    reasoning: str
    observation: str
    actions_raw: List[Dict[str, Any]]
    is_milestone_completed: bool
    duration_ms: float
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "screenshot_path": self.screenshot_path,
            "screen_width": self.screen_width,
            "screen_height": self.screen_height,
            "reasoning": self.reasoning,
            "observation": self.observation,
            "actions": self.actions_raw,
            "is_milestone_completed": self.is_milestone_completed,
            "duration_ms": self.duration_ms,
            "error": self.error,
        }


@dataclass
class Trajectory:
    """Result of one benchmark task run."""

    instruction: str
    model: str
    steps: List[StepRecord] = field(default_factory=list)
    agent_completed: bool = False
    halted_reason: str = ""  # "completed" | "max_steps" | "stop_action" | "error"
    started_at: float = field(default_factory=time.time)
    duration_seconds: float = 0.0
    evaluation: Optional["EvaluationResult"] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        ev = None
        if self.evaluation is not None:
            ev = {
                "success": self.evaluation.success,
                "score": self.evaluation.score,
                "reasoning": self.evaluation.reasoning,
                "metadata": self.evaluation.metadata,
            }
        return {
            "instruction": self.instruction,
            "model": self.model,
            "agent_completed": self.agent_completed,
            "halted_reason": self.halted_reason,
            "started_at": self.started_at,
            "duration_seconds": self.duration_seconds,
            "num_steps": len(self.steps),
            "steps": [s.to_dict() for s in self.steps],
            "evaluation": ev,
            "error": self.error,
        }


# ---------------------------------------------------------------------------


def _device_action_to_cua_dict(action: "DeviceAction") -> Dict[str, Any]:
    """
    Map a gui_v3 DeviceAction onto the OpenAI-CUA action schema that
    Local Engine's `/api/v1/computer/step` accepts.

    The Local Engine controller (`controllers/computer_use/controller.py`)
    is tolerant of synonyms — the most common types are passed through
    unchanged. Coordinates are integer pixels in the VM's logical screen.
    """
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.models import (
        ActionType,
    )

    base: Dict[str, Any] = {"type": action.action_type.value}

    if action.x is not None:
        base["x"] = int(action.x)
    if action.y is not None:
        base["y"] = int(action.y)
    if action.text is not None:
        base["text"] = action.text
    if action.key is not None:
        base["key"] = action.key
    if action.keys is not None:
        base["keys"] = list(action.keys)
    if action.button is not None:
        base["button"] = action.button
    if action.duration_ms:
        base["duration_ms"] = action.duration_ms
    if action.action_type == ActionType.SCROLL:
        base["scroll_x"] = action.scroll_x or 0
        base["scroll_y"] = action.scroll_y or 0
    if action.action_type == ActionType.DRAG:
        if action.path:
            base["path"] = [[int(p[0]), int(p[1])] for p in action.path]
        if action.end_x is not None:
            base["end_x"] = int(action.end_x)
        if action.end_y is not None:
            base["end_y"] = int(action.end_y)
        if action.speed:
            base["speed"] = action.speed
    if action.action_type == ActionType.WAIT and action.duration_ms:
        base["seconds"] = action.duration_ms / 1000.0
    return base


def _format_step_md(step: StepRecord) -> str:
    """Tiny Markdown renderer used to build the history hint."""
    bits = [
        f"### Step {step.index + 1}",
        f"- Observation: {step.observation.strip() or '(none)'}",
        f"- Reasoning: {step.reasoning.strip() or '(none)'}",
        f"- Actions: {len(step.actions_raw)} action(s)",
    ]
    for a in step.actions_raw[:4]:
        bits.append(f"  - `{a.get('type')}` {a}")
    if step.is_milestone_completed:
        bits.append("- MilestoneCompleted: true")
    return "\n".join(bits) + "\n"


async def _emit(callback, event: Dict[str, Any]) -> None:
    """Forward an event to an optional async callback."""
    if callback is None:
        return
    res = callback(event)
    if hasattr(res, "__await__"):
        await res


# ---------------------------------------------------------------------------


async def benchmark_loop(
    *,
    instruction: str,
    planner: "BenchmarkPlanner",
    computer: LocalEngineClient,
    evaluator: Optional["BaseEvaluator"] = None,
    max_steps: int = 30,
    log_dir: Optional[str] = None,
    task_config: Optional[Dict[str, Any]] = None,
    event_callback=None,
) -> Trajectory:
    """
    Run a single OSWorld-style task.

    Parameters
    ----------
    instruction
        Natural-language task description shown to the agent.
    planner
        A constructed BenchmarkPlanner (dispatcher routes to the right
        per-model planner internally).
    computer
        LocalEngineClient connected to the Windows VM hosting the agent.
    evaluator
        Optional BaseEvaluator. Defaults to StubEvaluator (inconclusive).
    max_steps
        Hard cap on the number of perception/reason/act iterations.
    log_dir
        Directory passed to each planner step for per-step JSON dumps.
    task_config
        Optional task suite metadata threaded into the evaluator.
    event_callback
        Optional async callback receiving `{"type": "...", ...}` events
        suitable for SSE streaming to the frontend.

    Returns
    -------
    Trajectory
    """
    from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.models import (
        ActionType,
        set_screen_resolution,
    )
    from .evaluator.stub_evaluator import StubEvaluator

    judge: "BaseEvaluator" = evaluator or StubEvaluator()

    trajectory = Trajectory(
        instruction=instruction,
        model=getattr(planner.profile, "model_id", "unknown"),
    )
    history_md = ""
    log_dir_path = Path(log_dir).expanduser().resolve() if log_dir else None
    if log_dir_path is not None:
        log_dir_path.mkdir(parents=True, exist_ok=True)

    await _emit(event_callback, {
        "type": "task_start",
        "instruction": instruction,
        "model": trajectory.model,
        "max_steps": max_steps,
    })

    started = time.time()
    last_screenshot: Optional[str] = None

    try:
        for step_idx in range(max_steps):
            step_started = time.time()
            screen_w, screen_h = await computer.screen_size()
            set_screen_resolution(screen_w, screen_h)
            screenshot_path = await computer.screenshot(resize=True)
            last_screenshot = screenshot_path

            await _emit(event_callback, {
                "type": "step_perception",
                "index": step_idx,
                "screenshot_path": screenshot_path,
                "screen_width": screen_w,
                "screen_height": screen_h,
            })

            output: "UnifiedPlannerOutput" = await planner.plan(
                screenshot_path=screenshot_path,
                task_description=instruction,
                milestone_objective=instruction,
                guidance_steps=[],
                history_md=history_md,
                knowledge_context="",
                log_dir=str(log_dir_path) if log_dir_path else None,
                attached_files_content="",
            )

            device_actions: Sequence["DeviceAction"] = output.to_device_actions()
            raw_actions = [_device_action_to_cua_dict(a) for a in device_actions]
            is_done = bool(output.is_milestone_completed)
            all_stop = bool(device_actions) and all(
                a.action_type == ActionType.STOP for a in device_actions
            )

            step = StepRecord(
                index=step_idx,
                screenshot_path=screenshot_path,
                screen_width=screen_w,
                screen_height=screen_h,
                reasoning=getattr(output, "reasoning", "") or "",
                observation=getattr(output, "observation", "") or "",
                actions_raw=raw_actions,
                is_milestone_completed=is_done,
                duration_ms=(time.time() - step_started) * 1000.0,
            )
            trajectory.steps.append(step)

            await _emit(event_callback, {
                "type": "step_plan",
                "index": step_idx,
                "observation": step.observation,
                "reasoning": step.reasoning,
                "actions": raw_actions,
                "is_milestone_completed": is_done,
            })

            history_md += _format_step_md(step)

            if is_done:
                trajectory.agent_completed = True
                trajectory.halted_reason = "completed"
                break
            if all_stop:
                trajectory.halted_reason = "stop_action"
                break
            if not raw_actions:
                # Planner returned no actions and didn't claim completion —
                # nothing to execute, bail out so we don't loop forever.
                trajectory.halted_reason = "no_actions"
                break

            exec_result = await computer.execute(raw_actions)
            await _emit(event_callback, {
                "type": "step_executed",
                "index": step_idx,
                "result": exec_result,
            })

        else:
            trajectory.halted_reason = "max_steps"
    except Exception as exc:  # pragma: no cover - defensive
        trajectory.halted_reason = "error"
        trajectory.error = f"{type(exc).__name__}: {exc}"
        await _emit(event_callback, {"type": "error", "message": trajectory.error})

    trajectory.duration_seconds = time.time() - started

    # Final evaluation (default StubEvaluator returns inconclusive).
    final_screenshot = (
        trajectory.steps[-1].screenshot_path if trajectory.steps else (last_screenshot or "")
    )
    try:
        trajectory.evaluation = await judge.evaluate(
            task_instruction=instruction,
            trajectory=trajectory,
            final_screenshot_path=final_screenshot,
            task_config=task_config,
        )
    except NotImplementedError as exc:
        # VLMEvaluator placeholder etc. — keep trajectory usable.
        from .evaluator.base import EvaluationResult

        trajectory.evaluation = EvaluationResult(
            success=None,
            reasoning=f"Evaluator not implemented: {exc}",
        )
    except Exception as exc:  # pragma: no cover - defensive
        from .evaluator.base import EvaluationResult

        trajectory.evaluation = EvaluationResult(
            success=None,
            reasoning=f"Evaluator raised {type(exc).__name__}: {exc}",
        )

    await _emit(event_callback, {
        "type": "task_end",
        "halted_reason": trajectory.halted_reason,
        "agent_completed": trajectory.agent_completed,
        "num_steps": len(trajectory.steps),
        "evaluation": (
            None
            if trajectory.evaluation is None
            else {
                "success": trajectory.evaluation.success,
                "score": trajectory.evaluation.score,
                "reasoning": trajectory.evaluation.reasoning,
            }
        ),
    })

    return trajectory


async def benchmark_loop_streaming(
    *,
    instruction: str,
    planner: "BenchmarkPlanner",
    computer: LocalEngineClient,
    evaluator: Optional["BaseEvaluator"] = None,
    max_steps: int = 30,
    log_dir: Optional[str] = None,
    task_config: Optional[Dict[str, Any]] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Streaming variant: yields the same dict events that the FastAPI SSE
    endpoint hands to the frontend.
    """
    import asyncio

    queue: "asyncio.Queue[Optional[Dict[str, Any]]]" = asyncio.Queue()
    sentinel: Dict[str, Any] = {"__sentinel__": True}

    async def _cb(event: Dict[str, Any]) -> None:
        await queue.put(event)

    async def _runner() -> None:
        try:
            traj = await benchmark_loop(
                instruction=instruction,
                planner=planner,
                computer=computer,
                evaluator=evaluator,
                max_steps=max_steps,
                log_dir=log_dir,
                task_config=task_config,
                event_callback=_cb,
            )
            await queue.put({"type": "trajectory", "trajectory": traj.to_dict()})
        finally:
            await queue.put(sentinel)

    task = asyncio.create_task(_runner())
    try:
        while True:
            event = await queue.get()
            if event is sentinel:
                break
            yield event
    finally:
        if not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
