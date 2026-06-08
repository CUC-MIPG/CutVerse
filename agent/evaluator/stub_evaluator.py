"""
StubEvaluator — default no-op evaluator.

Returns `success=None` (inconclusive) so a benchmark run completes without
crashing when no real judge is plugged in. The full trajectory + final
screenshot path are echoed into `metadata` for downstream inspection.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional

from .base import BaseEvaluator, EvaluationResult

if TYPE_CHECKING:
    from ..loop import Trajectory


class StubEvaluator(BaseEvaluator):
    name = "stub"

    async def evaluate(
        self,
        *,
        task_instruction: str,
        trajectory: "Trajectory",
        final_screenshot_path: str,
        task_config: Optional[Dict[str, Any]] = None,
    ) -> EvaluationResult:
        return EvaluationResult(
            success=None,
            score=None,
            reasoning=(
                "No evaluator configured — task completed the loop but no "
                "judgement was performed. Plug in a real evaluator "
                "(e.g. VLMEvaluator) to get a verdict."
            ),
            metadata={
                "task_instruction": task_instruction,
                "num_steps": len(trajectory.steps),
                "agent_self_reported_completed": trajectory.agent_completed,
                "final_screenshot_path": final_screenshot_path,
                "task_config_keys": list(task_config.keys()) if task_config else [],
            },
        )
