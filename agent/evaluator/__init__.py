"""
Task evaluators — judges whether a benchmark trajectory completed the task.

Per user spec: VLM evaluator implementation is provided externally and will
be plugged in later. This subpackage only exposes:

    - BaseEvaluator     abstract protocol
    - EvaluationResult  dataclass
    - StubEvaluator     default no-op (returns inconclusive)
    - VLMEvaluator      placeholder — raises NotImplementedError

Wire your real evaluator by subclassing BaseEvaluator (or filling in
VLMEvaluator) and passing an instance to `BenchmarkAgent(evaluator=...)`.
"""

from .base import BaseEvaluator, EvaluationResult
from .stub_evaluator import StubEvaluator
from .vlm_evaluator import VLMEvaluator

__all__ = [
    "BaseEvaluator",
    "EvaluationResult",
    "StubEvaluator",
    "VLMEvaluator",
]
