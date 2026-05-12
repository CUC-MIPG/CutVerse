"""
osworld-bench-win — agent entry package.

Public surface:
    from agent import BenchmarkAgent, run_task
    from agent.loop import Trajectory, StepRecord
    from agent.local_engine_client import LocalEngineClient
    from agent.evaluator import BaseEvaluator, EvaluationResult, StubEvaluator

The Python-only API + FastAPI server both live in `agent.api`.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

# Make the legacy `useit_ai_run` package importable. The original code base
# kept it under AI_Run/, which is not on sys.path by default when this repo
# is consumed as-is (i.e. without `pip install -e .`). Inserting the AI_Run/
# directory lets `from useit_ai_run.* import ...` continue to work.
_AI_RUN_DIR = _Path(__file__).resolve().parent.parent / "AI_Run"
if _AI_RUN_DIR.is_dir() and str(_AI_RUN_DIR) not in _sys.path:
    _sys.path.insert(0, str(_AI_RUN_DIR))

# Auto-load `.env` at the repo root so `import agent` is enough to pick
# up keys. Safe to call eagerly — it never overrides already-set env vars
# and degrades to a no-op when python-dotenv is not installed.
from .config import load_env_files as _load_env_files, get_settings, Settings  # noqa: E402

_load_env_files()

from .api import BenchmarkAgent, run_task  # noqa: E402
from .loop import Trajectory, StepRecord, benchmark_loop  # noqa: E402
from .local_engine_client import LocalEngineClient  # noqa: E402
from .evaluator import BaseEvaluator, EvaluationResult, StubEvaluator  # noqa: E402
from .vm_manager import (  # noqa: E402
    VMSpec,
    VMManager,
    VMManagerError,
    VMManagerUnsupportedHostError,
    prepare_vm,
)

__all__ = [
    "BenchmarkAgent",
    "run_task",
    "Trajectory",
    "StepRecord",
    "benchmark_loop",
    "LocalEngineClient",
    "BaseEvaluator",
    "EvaluationResult",
    "StubEvaluator",
    "VMSpec",
    "VMManager",
    "VMManagerError",
    "VMManagerUnsupportedHostError",
    "prepare_vm",
    "Settings",
    "get_settings",
]

__version__ = "0.1.0"
