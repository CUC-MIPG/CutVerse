"""
VLMEvaluator — placeholder.

The user has indicated they will plug in their own VLM-based judging logic
later. This file reserves the class so external code and CLI flags can
already refer to `agent.evaluator.VLMEvaluator` without churn.

Recommended implementation outline (when the user is ready):

    class VLMEvaluator(BaseEvaluator):
        def __init__(
            self,
            *,
            model: str,
            api_key: Optional[str] = None,
            base_url: Optional[str] = None,
            prompt_template: Optional[str] = None,
        ):
            ...

        async def evaluate(self, *, task_instruction, trajectory,
                          final_screenshot_path, task_config=None):
            # 1. Render the rubric / prompt with task_instruction.
            # 2. Send (prompt, screenshot(s)) to the VLM.
            # 3. Parse the structured response into EvaluationResult.
            ...
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional

from .base import BaseEvaluator, EvaluationResult

if TYPE_CHECKING:
    from ..loop import Trajectory


class VLMEvaluator(BaseEvaluator):
    """Reserved placeholder for the upcoming VLM-based judge."""

    name = "vlm"

    def __init__(
        self,
        *,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self.extra: Dict[str, Any] = dict(kwargs)

    async def evaluate(
        self,
        *,
        task_instruction: str,
        trajectory: "Trajectory",
        final_screenshot_path: str,
        task_config: Optional[Dict[str, Any]] = None,
    ) -> EvaluationResult:
        raise NotImplementedError(
            "VLMEvaluator is a placeholder. Fill in evaluate() with your VLM "
            "judging logic, or pass a different evaluator instance to "
            "BenchmarkAgent."
        )
