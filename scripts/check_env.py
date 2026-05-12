#!/usr/bin/env python3
"""
Pre-flight environment check for osworld-bench-win.

Run this before P6 (real-VM end-to-end) to catch config issues early.
It validates:

    1. Python version
    2. Core / vendor SDKs installed (advisory only — driven by --model)
    3. `.env` discovery + at least one usable API key
    4. Agent FastAPI factory + benchmark planner construction
    5. (Windows only) Hyper-V availability + named VM existence
    6. (Windows only) Snapshot existence
    7. Local Engine /health reachability (when --probe-health is set)

Exit code is 0 on success, 1 if any required check failed (advisory
checks never fail the overall run — they just print a warning).

Usage examples:

    # Inspect resolved settings, no network / VM calls
    python scripts/check_env.py

    # Verify model + VM + snapshot are usable
    python scripts/check_env.py \
        --model "claude-4.6-opus[benchmark]" \
        --vm-name UseIt-Dev-VM \
        --vm-snapshot clean-baseline

    # Also probe the Local Engine /health endpoint (after running prepare)
    python scripts/check_env.py \
        --vm-name UseIt-Dev-VM --vm-snapshot clean-baseline \
        --probe-health
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import sys
from pathlib import Path
from typing import Awaitable, Callable, List, Optional, Tuple


_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from agent import Settings  # noqa: E402


# ANSI colours (best-effort — falls back gracefully if unsupported)
def _ansi(code: str) -> str:
    return code if sys.stdout.isatty() else ""


_OK = _ansi("\033[32m") + "OK" + _ansi("\033[0m")
_WARN = _ansi("\033[33m") + "WARN" + _ansi("\033[0m")
_FAIL = _ansi("\033[31m") + "FAIL" + _ansi("\033[0m")
_SKIP = _ansi("\033[90m") + "SKIP" + _ansi("\033[0m")
_GREY = _ansi("\033[90m")
_RESET = _ansi("\033[0m")


# ---------------------------------------------------------------------------
# Tiny test harness
# ---------------------------------------------------------------------------


CheckResult = Tuple[str, str]  # (status, message)


class CheckRunner:
    def __init__(self) -> None:
        self.passed = 0
        self.warned = 0
        self.failed = 0
        self.skipped = 0

    async def run(self, name: str, fn: Callable[[], Awaitable[CheckResult]]) -> None:
        try:
            status, msg = await fn()
        except Exception as exc:  # pragma: no cover - defensive
            status, msg = ("FAIL", f"unhandled {type(exc).__name__}: {exc}")

        if status == "OK":
            self.passed += 1
            badge = _OK
        elif status == "WARN":
            self.warned += 1
            badge = _WARN
        elif status == "SKIP":
            self.skipped += 1
            badge = _SKIP
        else:
            self.failed += 1
            badge = _FAIL
        print(f"  [{badge}] {name}: {msg}")


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------


def check_python_version() -> CheckResult:
    if sys.version_info < (3, 11):
        return (
            "FAIL",
            f"Python {sys.version_info.major}.{sys.version_info.minor} < 3.11 "
            "(see pyproject.toml requires-python).",
        )
    return ("OK", f"Python {sys.version.split()[0]}")


def check_core_deps() -> CheckResult:
    missing = []
    for mod in ("httpx", "fastapi", "pydantic", "uvicorn", "loguru", "PIL"):
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        return ("FAIL", "missing: " + ", ".join(missing) + " — run `uv sync`.")
    return ("OK", "core deps importable (httpx, fastapi, pydantic, uvicorn, loguru, PIL)")


def check_dotenv() -> CheckResult:
    try:
        importlib.import_module("dotenv")
    except ImportError:
        return (
            "WARN",
            "python-dotenv not installed — `.env` will be ignored. `pip install python-dotenv`.",
        )
    return ("OK", "python-dotenv ready")


def check_settings(settings: Settings) -> CheckResult:
    loaded = [str(p) for p in settings.loaded_env_files]
    if not loaded:
        return ("WARN", "no .env file found; falling back to OS env only.")
    return ("OK", f"loaded {len(loaded)} file(s): {loaded}")


def check_api_keys(settings: Settings) -> CheckResult:
    keys = settings.configured_vendor_keys()
    if not keys and not settings.api_key:
        return (
            "FAIL",
            "no API key configured. Set one of "
            "ANTHROPIC_API_KEY / OPENAI_API_KEY / GOOGLE_API_KEY / "
            "DASHSCOPE_API_KEY / DOUBAO_API_KEY (or BENCH_API_KEY).",
        )
    if settings.api_key and not keys:
        return ("OK", "BENCH_API_KEY set (no vendor-specific key)")
    return ("OK", "vendor keys set: " + ", ".join(k.replace("_api_key", "") for k in keys))


async def check_planner_construct(settings: Settings, model: Optional[str]) -> CheckResult:
    """Build the BenchmarkPlanner for `model` to surface SDK import errors early."""
    target_model = model or settings.model
    if not target_model:
        return ("SKIP", "no model specified (set BENCH_MODEL or pass --model)")

    try:
        from agent.api import BenchmarkAgent
        ba = BenchmarkAgent(model=target_model, api_key="check-env-noop")
        planner = ba._ensure_planner()
        return ("OK", f"BenchmarkPlanner({target_model!r}) — agent_type={planner.profile.agent_type}")
    except Exception as exc:
        return (
            "FAIL",
            f"could not build planner for {target_model!r}: "
            f"{type(exc).__name__}: {exc}",
        )


async def check_hyperv() -> CheckResult:
    if not sys.platform.startswith("win"):
        return ("SKIP", f"host platform is {sys.platform!r}, Hyper-V control unavailable")
    from agent.vm_manager import _run_powershell

    result = await _run_powershell(
        "if (Get-Command Get-VM -ErrorAction SilentlyContinue) { 'yes' } else { 'no' }"
    )
    if not result.ok or result.stdout.strip() != "yes":
        return ("FAIL", "Hyper-V PowerShell module not available. Enable Hyper-V on this host.")
    return ("OK", "Hyper-V cmdlets available")


async def check_vm(vm_name: Optional[str]) -> CheckResult:
    if not vm_name:
        return ("SKIP", "no VM name (set BENCH_VM_NAME or pass --vm-name)")
    if not sys.platform.startswith("win"):
        return ("SKIP", "non-Windows host")
    from agent.vm_manager import VMManager, VMManagerError

    try:
        mgr = VMManager(vm_name)
        if not await mgr.exists():
            return ("FAIL", f"VM {vm_name!r} not found on this host")
        state = await mgr.get_state()
        return ("OK", f"VM {vm_name!r} exists (state={state})")
    except VMManagerError as exc:
        return ("FAIL", str(exc))


async def check_snapshot(vm_name: Optional[str], snapshot: Optional[str]) -> CheckResult:
    if not vm_name or not snapshot:
        return ("SKIP", "no VM / snapshot specified")
    if not sys.platform.startswith("win"):
        return ("SKIP", "non-Windows host")
    from agent.vm_manager import VMManager, VMManagerError

    try:
        snaps = await VMManager(vm_name).list_snapshots()
    except VMManagerError as exc:
        return ("FAIL", str(exc))
    names = [s.name for s in snaps]
    if snapshot in names:
        return ("OK", f"snapshot {snapshot!r} present (of {len(names)} checkpoints)")
    return (
        "FAIL",
        f"snapshot {snapshot!r} not found. Available: {names or '(none)'}",
    )


async def check_health(vm_name: Optional[str], snapshot: Optional[str], port: int) -> CheckResult:
    """Run the VMManager prepare flow + actually hit /health."""
    if not vm_name:
        return ("SKIP", "no VM name; would just probe LOCAL_ENGINE_URL otherwise")
    if not sys.platform.startswith("win"):
        return ("SKIP", "non-Windows host")
    from agent.vm_manager import VMManager, VMSpec, VMManagerError

    spec = VMSpec(
        name=vm_name, snapshot=snapshot, local_engine_port=port, wait_for_local_engine_seconds=120
    )
    try:
        base_url = await VMManager.from_spec(spec).prepare(spec)
    except VMManagerError as exc:
        return ("FAIL", str(exc))
    return ("OK", f"Local Engine responding at {base_url}")


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def _parse_args(settings: Settings) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--model", default=settings.model, help="Probe planner build for this model")
    p.add_argument("--vm-name", default=settings.vm_name)
    p.add_argument("--vm-snapshot", default=settings.vm_snapshot)
    p.add_argument("--vm-engine-port", type=int, default=settings.vm_engine_port)
    p.add_argument(
        "--probe-health",
        action="store_true",
        help="Actually prepare the VM and probe Local Engine /health "
        "(SLOW — boots the VM; only run when you really want it).",
    )
    p.add_argument("--quiet", action="store_true")
    return p.parse_args()


async def _main_async(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    if not args.quiet:
        print(f"{_GREY}=== osworld-bench-win preflight ==={_RESET}")
        env_files = [str(p) for p in settings.loaded_env_files]
        print(f"  repo:   {_REPO_ROOT}")
        print(f"  env:    {env_files or '(none — using OS env only)'}")
        print()

    runner = CheckRunner()

    # --- Synchronous / fast checks
    print(f"{_GREY}--- Environment{_RESET}")
    for name, fn in [
        ("Python version", lambda: _wrap(check_python_version)),
        ("Core deps", lambda: _wrap(check_core_deps)),
        ("python-dotenv", lambda: _wrap(check_dotenv)),
        (".env discovery", lambda: _wrap(check_settings, settings)),
        ("API keys", lambda: _wrap(check_api_keys, settings)),
    ]:
        await runner.run(name, fn)

    # --- Async checks
    print(f"\n{_GREY}--- Agent / model{_RESET}")
    await runner.run("Planner construct", lambda: check_planner_construct(settings, args.model))

    print(f"\n{_GREY}--- Hyper-V{_RESET}")
    await runner.run("Hyper-V cmdlets", check_hyperv)
    await runner.run("VM exists", lambda: check_vm(args.vm_name))
    await runner.run("Snapshot exists", lambda: check_snapshot(args.vm_name, args.vm_snapshot))

    if args.probe_health:
        print(f"\n{_GREY}--- Local Engine{_RESET}")
        await runner.run(
            "Local Engine /health",
            lambda: check_health(args.vm_name, args.vm_snapshot, args.vm_engine_port),
        )

    print()
    print(
        f"Summary: {_OK} {runner.passed}  {_WARN} {runner.warned}  "
        f"{_FAIL} {runner.failed}  {_SKIP} {runner.skipped}"
    )
    return 1 if runner.failed else 0


async def _wrap(fn, *args, **kwargs) -> CheckResult:
    """Adapt a sync check function to the async-aware CheckRunner.run()."""
    return fn(*args, **kwargs)


def main() -> int:
    settings = Settings.from_env()
    args = _parse_args(settings)
    try:
        return asyncio.run(_main_async(args))
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
