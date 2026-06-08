"""
agent.config — single source of truth for environment-driven configuration.

Every CLI / FastAPI / Python entry should resolve defaults through
`Settings.from_env()` rather than `os.getenv(...)` ad-hoc. CLI flags
remain the final authority — they overlay Settings rather than replace it.

Layered precedence (lowest → highest):
    1.  hard-coded `Settings` field defaults
    2.  values loaded from `.env` at the repo root (when python-dotenv is
        installed; the package is a core dependency)
    3.  values already present in `os.environ`
    4.  values explicitly passed to `BenchmarkAgent(...)` /
        `run_benchmark.py --flag ...`

`.env` parsing is opt-in only at module load (we never silently mutate
`os.environ`); call `load_env_files()` once, or just instantiate
`Settings.from_env()` (which does it for you).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Dict, List, Optional


logger = logging.getLogger(__name__)

#: Repo root — the directory that contains this `agent/` package.
REPO_ROOT: Path = Path(__file__).resolve().parent.parent

#: Set to True after the first successful `.env` load to make repeat
#: calls cheap and idempotent.
_DOTENV_LOADED: bool = False

#: Files actually loaded by the most recent call; cached so subsequent
#: `Settings.from_env()` callers can show diagnostics without re-loading.
_LAST_LOADED_FILES: List[Path] = []


# ---------------------------------------------------------------------------
# .env loader (optional dependency)
# ---------------------------------------------------------------------------


def _try_import_dotenv():  # pragma: no cover - trivial
    try:
        from dotenv import load_dotenv  # type: ignore[import-not-found]
        return load_dotenv
    except Exception:
        return None


def load_env_files(
    *,
    paths: Optional[List[Path]] = None,
    override: bool = False,
    force: bool = False,
) -> List[Path]:
    """
    Load `.env` files from disk into `os.environ`.

    Parameters
    ----------
    paths
        Explicit files to attempt. If omitted, tries `REPO_ROOT/.env`.
    override
        Whether to overwrite already-set environment variables. Default
        `False` — existing OS env wins, which matches the behaviour
        people expect from CI / Docker.
    force
        Reload even if `load_env_files()` was previously called.

    Returns
    -------
    list[Path]
        The files that were actually loaded.
    """
    global _DOTENV_LOADED, _LAST_LOADED_FILES
    if _DOTENV_LOADED and not force:
        return list(_LAST_LOADED_FILES)

    load_dotenv = _try_import_dotenv()
    if load_dotenv is None:
        logger.debug(
            "python-dotenv is not installed; skipping .env load. "
            "`pip install python-dotenv` to enable."
        )
        _DOTENV_LOADED = True
        _LAST_LOADED_FILES = []
        return []

    candidates = list(paths) if paths else [REPO_ROOT / ".env"]
    loaded: List[Path] = []
    for path in candidates:
        if path.exists():
            if load_dotenv(path, override=override):
                loaded.append(path)
                logger.debug("Loaded env from %s (override=%s)", path, override)
    _DOTENV_LOADED = True
    _LAST_LOADED_FILES = list(loaded)
    return loaded


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _env_str(name: str, default: Optional[str] = None) -> Optional[str]:
    val = os.getenv(name)
    if val is None:
        return default
    val = val.strip()
    return val if val else default


def _env_int(name: str, default: int) -> int:
    val = os.getenv(name)
    if val is None or not val.strip():
        return default
    try:
        return int(val)
    except ValueError:
        logger.warning("Invalid integer for %s=%r, falling back to %s", name, val, default)
        return default


def _env_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() not in ("0", "false", "no", "off", "")


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


@dataclass
class Settings:
    """Resolved benchmark configuration.

    All fields are optional or have sensible defaults so partial setups
    (e.g. only Claude key + no VM) still work. Use `.resolved_api_key_for(...)`
    to get the right per-vendor key after picking a model.
    """

    # --- model defaults ----------------------------------------------------
    model: Optional[str] = None
    """Default model alias for `--model` / `BenchmarkAgent(model=...)`."""

    api_key: Optional[str] = None
    """Per-run override (BENCH_API_KEY). Wins over vendor-specific keys."""

    base_url: Optional[str] = None
    """Optional API base URL override (BENCH_BASE_URL)."""

    max_steps: int = 30

    # --- per-vendor API keys ---------------------------------------------
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    dashscope_api_key: Optional[str] = None
    doubao_api_key: Optional[str] = None

    # --- Local Engine / VM ------------------------------------------------
    computer_url: str = "http://localhost:8324"
    """Used when `vm_name` is unset (i.e. drive an already-running VM directly)."""

    vm_name: Optional[str] = None
    vm_snapshot: Optional[str] = None
    vm_engine_port: int = 8324
    vm_wait_seconds: int = 90
    vm_auto_start: bool = True

    # --- Agent FastAPI ----------------------------------------------------
    agent_host: str = "127.0.0.1"
    agent_port: int = 8326

    # --- Output / logging -------------------------------------------------
    runs_dir: Path = field(default_factory=lambda: REPO_ROOT / "runs")
    log_level: str = "INFO"

    # --- Loaded files (for diagnostics) ----------------------------------
    loaded_env_files: List[Path] = field(default_factory=list)

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    @classmethod
    def from_env(cls, *, load_files: bool = True) -> "Settings":
        """Build a `Settings` instance from `os.environ` (+ optional `.env`)."""
        loaded_files: List[Path] = []
        if load_files:
            loaded_files = load_env_files()

        runs_dir = _env_str("BENCH_RUNS_DIR")
        return cls(
            model=_env_str("BENCH_MODEL"),
            api_key=_env_str("BENCH_API_KEY"),
            base_url=_env_str("BENCH_BASE_URL"),
            max_steps=_env_int("BENCH_MAX_STEPS", 30),

            anthropic_api_key=_env_str("ANTHROPIC_API_KEY"),
            openai_api_key=_env_str("OPENAI_API_KEY"),
            google_api_key=_env_str("GOOGLE_API_KEY") or _env_str("GEMINI_API_KEY"),
            dashscope_api_key=_env_str("DASHSCOPE_API_KEY"),
            doubao_api_key=_env_str("DOUBAO_API_KEY"),

            computer_url=_env_str("LOCAL_ENGINE_URL", "http://localhost:8324") or "http://localhost:8324",
            vm_name=_env_str("BENCH_VM_NAME"),
            vm_snapshot=_env_str("BENCH_VM_SNAPSHOT"),
            vm_engine_port=_env_int("BENCH_VM_ENGINE_PORT", 8324),
            vm_wait_seconds=_env_int("BENCH_VM_WAIT_SECONDS", 90),
            vm_auto_start=_env_bool("BENCH_VM_AUTO_START", True),

            agent_host=_env_str("AGENT_HOST", "127.0.0.1") or "127.0.0.1",
            agent_port=_env_int("AGENT_PORT", 8326),

            runs_dir=Path(runs_dir) if runs_dir else REPO_ROOT / "runs",
            log_level=_env_str("BENCH_LOG_LEVEL", "INFO") or "INFO",

            loaded_env_files=loaded_files,
        )

    # ------------------------------------------------------------------
    # API-key resolution
    # ------------------------------------------------------------------

    #: Map mm_agent `prompt_family` → vendor-key attribute on Settings.
    _PROMPT_FAMILY_TO_KEY: Dict[str, str] = field(
        default_factory=lambda: {
            "openai": "openai_api_key",
            "claude": "anthropic_api_key",
            "gemini": "google_api_key",
            "uitars15": "doubao_api_key",
        },
        repr=False,
    )

    def resolved_api_key_for(self, prompt_family: str) -> Optional[str]:
        """Return the most specific API key for a model's prompt family.

        Precedence: explicit `BENCH_API_KEY` → matching vendor key →
        `OPENAI_API_KEY` (fallback for OpenAI-compatible UITars / EvoCUA / Qwen3-VL
        endpoints).
        """
        if self.api_key:
            return self.api_key
        # Vendor-specific
        family_attr = self._PROMPT_FAMILY_TO_KEY.get(prompt_family)
        if family_attr:
            v = getattr(self, family_attr, None)
            if v:
                return v
        # UITars / EvoCUA / Qwen3-VL all also accept OpenAI-compat endpoints,
        # so OPENAI_API_KEY is a sensible last-resort fallback for them.
        if prompt_family in ("uitars15", "qwen3vl"):
            return self.openai_api_key or self.dashscope_api_key
        return None

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def describe(self, *, redact: bool = True) -> Dict[str, object]:
        """Human-readable dump of the resolved settings.

        `redact=True` (default) masks API keys to `sk-***…tail` so it is
        safe to print in logs.
        """
        def _redact(val: Optional[str]) -> Optional[str]:
            if not val:
                return val
            if len(val) <= 8:
                return "***"
            return f"{val[:3]}***{val[-3:]}"

        out: Dict[str, object] = {}
        for f in fields(self):
            if f.name.startswith("_"):
                continue
            v = getattr(self, f.name)
            if redact and f.name.endswith("api_key") and isinstance(v, str):
                v = _redact(v)
            out[f.name] = v
        return out

    def configured_vendor_keys(self) -> List[str]:
        """Names of vendor key fields that have a value (for diagnostics)."""
        out: List[str] = []
        for name in (
            "anthropic_api_key",
            "openai_api_key",
            "google_api_key",
            "dashscope_api_key",
            "doubao_api_key",
        ):
            if getattr(self, name, None):
                out.append(name)
        return out


# ---------------------------------------------------------------------------
# Singleton helpers
# ---------------------------------------------------------------------------


_singleton: Optional[Settings] = None


def get_settings(*, reload: bool = False) -> Settings:
    """Cached `Settings.from_env()` accessor.

    Pass `reload=True` to force a re-read after env vars change.
    """
    global _singleton
    if _singleton is None or reload:
        _singleton = Settings.from_env()
    return _singleton


__all__ = [
    "REPO_ROOT",
    "Settings",
    "load_env_files",
    "get_settings",
]
