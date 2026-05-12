"""
BaseEvaluator — abstract protocol for benchmark task evaluators.

Implementations decide whether a finished trajectory met the task instruction.
We deliberately keep the interface narrow so different judges (VLM, rule-based,
human-in-the-loop) can plug in transparently.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Dict, Optional

if TYPE_CHECKING:
    from ..loop import Trajectory


@dataclass
class EvaluationResult:
    """Result returned by `BaseEvaluator.evaluate`."""

    #: True / False when the judge is confident; None means "inconclusive".
    success: Optional[bool]
    #: Optional numeric score in [0.0, 1.0]. Convention-only — not enforced.
    score: Optional[float] = None
    #: Free-form reasoning written by the evaluator (for logs / UI display).
    reasoning: str = ""
    #: Raw provider response (e.g. VLM JSON) for debugging / replay.
    raw_response: Optional[Dict[str, Any]] = None
    #: Optional structured metadata (token usage, latency, prompts used, …).
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        """Strict pass: True only when `success is True`."""
        return self.success is True

    @property
    def is_inconclusive(self) -> bool:
        return self.success is None


class BaseEvaluator(ABC):
    """
    Abstract evaluator interface.

    All concrete evaluators must implement `evaluate()` as an async method.
    Implementations are free to call VLMs, run filesystem checks inside the
    VM, compare against golden trajectories, etc.
    """

    name: str = "base"

    @abstractmethod
    async def evaluate(
        self,
        *,
        task_instruction: str,
        trajectory: "Trajectory",
        final_screenshot_path: str,
        task_config: Optional[Dict[str, Any]] = None,
    ) -> EvaluationResult:
        """
        Judge whether `trajectory` completed `task_instruction`.

        Args:
            task_instruction: The natural-language task given to the agent.
            trajectory: Full step record (observations, reasoning, actions).
            final_screenshot_path: Local path to the last screenshot.
            task_config: Optional task-specific config (e.g. evaluation
                hints, expected files, golden answers). Schema is whatever
                the task suite chooses to ship.

        Returns:
            EvaluationResult with a verdict.
        """

    def __repr__(self) -> str:  # pragma: no cover
        return f"<{type(self).__name__} name={self.name!r}>"
