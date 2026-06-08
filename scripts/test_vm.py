#!/usr/bin/env python3
"""
osworld-bench-test-vm — exercise every piece of the Windows VM pipeline.

This is the **v1 acceptance test for a freshly set-up VM**. It walks
the same code paths the benchmark loop will use:

    1. Hyper-V is available on this host                      (PowerShell)
    2. The named VM exists                                    (Get-VM)
    3. (optional) The configured snapshot exists              (Get-VMCheckpoint)
    4. The VM can be restored to that snapshot                (Restore-VMCheckpoint)
    5. The VM starts and the integration services hand out an IPv4   (Start-VM, IPAddresses)
    6. The in-VM Local Engine answers GET /health                    (httpx)
    7. GET /api/v1/computer/screen returns sensible dimensions       (LocalEngineClient)
    8. POST /api/v1/computer/screenshot returns a non-trivial PNG    (LocalEngineClient)
    9. POST /api/v1/computer/step accepts a no-op action             (LocalEngineClient)

Any failure prints a precise reason + the next thing to try. The
smoke artifacts (screenshot, step response) land in `--output`
so you can sanity-check by eye.

Run before the FIRST benchmark task; rerun after every meaningful VM
change (driver update, new fixtures baked into the baseline snapshot,
local_engine.exe rebuild, etc.).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Optional


_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from agent import Settings  # noqa: E402


# --- pretty printing -------------------------------------------------------


def _ansi(code: str) -> str:
    return code if sys.stdout.isatty() else ""


_OK = _ansi("\033[32m") + "OK" + _ansi("\033[0m")
_FAIL = _ansi("\033[31m") + "FAIL" + _ansi("\033[0m")
_SKIP = _ansi("\033[90m") + "SKIP" + _ansi("\033[0m")
_GREY = _ansi("\033[90m")
_RESET = _ansi("\033[0m")


class StageResult:
    __slots__ = ("name", "ok", "message", "elapsed_ms", "data")

    def __init__(self, name: str, ok: bool, message: str, elapsed_ms: float, data: dict | None = None):
        self.name = name
        self.ok = ok
        self.message = message
        self.elapsed_ms = elapsed_ms
        self.data: dict = data or {}

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "ok": self.ok,
            "message": self.message,
            "elapsed_ms": round(self.elapsed_ms, 1),
            "data": self.data,
        }


class Runner:
    def __init__(self, stop_on_first_fail: bool = True) -> None:
        self.results: list[StageResult] = []
        self.stop_on_first_fail = stop_on_first_fail

    async def stage(self, name: str, coro_factory) -> StageResult:
        """Run a stage; if any previous stage failed and stop_on_first_fail
        is True, downstream stages are skipped (marked as such)."""
        if self.stop_on_first_fail and any(not r.ok and r.message != "skipped" for r in self.results):
            res = StageResult(name, ok=True, message="skipped", elapsed_ms=0.0)
            self.results.append(res)
            print(f"  [{_SKIP}] {name}: skipped (previous stage failed)")
            return res

        t0 = time.monotonic()
        try:
            ok, message, data = await coro_factory()
        except Exception as exc:  # pragma: no cover - defensive
            ok = False
            message = f"unhandled {type(exc).__name__}: {exc}"
            data = {}
        elapsed = (time.monotonic() - t0) * 1000.0

        res = StageResult(name, ok=ok, message=message, elapsed_ms=elapsed, data=data or {})
        self.results.append(res)

        badge = _OK if ok else _FAIL
        print(f"  [{badge}] {name}: {message} {_GREY}({elapsed:.0f} ms){_RESET}")
        return res

    @property
    def all_ok(self) -> bool:
        return all(r.ok for r in self.results)


# --- individual stages -----------------------------------------------------


async def _stage_hyperv_available():
    from agent.vm_manager import _run_powershell, VMManagerUnsupportedHostError

    try:
        result = await _run_powershell(
            "if (Get-Command Get-VM -ErrorAction SilentlyContinue) { 'yes' } else { 'no' }"
        )
    except VMManagerUnsupportedHostError as exc:
        return False, str(exc), {}
    if not result.ok or result.stdout.strip() != "yes":
        return False, "Hyper-V cmdlets not found. Enable Hyper-V (Win 10/11 Pro/Ent).", {}
    return True, "Hyper-V PowerShell module is loaded", {}


async def _stage_vm_exists(vm_name: str):
    from agent.vm_manager import VMManager, VMManagerError

    try:
        mgr = VMManager(vm_name)
        if not await mgr.exists():
            return False, f"VM {vm_name!r} not found. Get-VM | Select Name to list.", {}
        state = await mgr.get_state()
        return True, f"VM exists (state={state})", {"state": state}
    except VMManagerError as exc:
        return False, str(exc), {}


async def _stage_snapshot_exists(vm_name: str, snapshot: Optional[str]):
    if not snapshot:
        return True, "no snapshot configured; skipping (will not revert)", {"snapshot": None}
    from agent.vm_manager import VMManager, VMManagerError

    try:
        snaps = await VMManager(vm_name).list_snapshots()
    except VMManagerError as exc:
        return False, str(exc), {}
    names = [s.name for s in snaps]
    if snapshot not in names:
        return (
            False,
            f"snapshot {snapshot!r} not found. Available: {names or '(none)'}",
            {"available": names},
        )
    return True, f"snapshot {snapshot!r} ready (of {len(names)} checkpoints)", {"available": names}


async def _stage_prepare(vm_name: str, snapshot: Optional[str], wait_seconds: int, port: int):
    """Revert (if snapshot given) + start + wait for /health → return base URL."""
    from agent.vm_manager import VMManager, VMSpec, VMManagerError

    spec = VMSpec(
        name=vm_name,
        snapshot=snapshot,
        local_engine_port=port,
        wait_for_local_engine_seconds=wait_seconds,
    )

    async def progress(ev):  # piped into stdout for live feedback
        print(f"      {_GREY}vm[{ev['step']}] {ev['message']}{_RESET}")

    try:
        base_url = await VMManager.from_spec(spec).prepare(spec, progress=progress)
    except VMManagerError as exc:
        return False, str(exc), {}
    return True, f"VM ready, Local Engine at {base_url}", {"computer_url": base_url}


async def _stage_screen_info(base_url: str):
    from agent.local_engine_client import LocalEngineClient, LocalEngineError

    async with LocalEngineClient(base_url=base_url) as client:
        try:
            info = await client.screen_info()
        except LocalEngineError as exc:
            return False, str(exc), {}
        if info.width <= 0 or info.height <= 0:
            return False, f"bad screen size {info.width}x{info.height}", {}
        return (
            True,
            f"{info.width}×{info.height} ({info.coordinate_system}, scale={info.scale})",
            {
                "width": info.width,
                "height": info.height,
                "scale": info.scale,
                "physical_width": info.physical_width,
                "physical_height": info.physical_height,
            },
        )


async def _stage_screenshot(base_url: str, out_dir: Path):
    from agent.local_engine_client import LocalEngineClient

    async with LocalEngineClient(base_url=base_url, artifacts_dir=out_dir) as client:
        path = await client.screenshot(resize=True)
    p = Path(path)
    if not p.exists():
        return False, f"screenshot path not on disk: {path}", {}
    size = p.stat().st_size
    if size < 1024:  # < 1 KB is almost certainly an error PNG
        return False, f"screenshot suspiciously small ({size} bytes): {path}", {"path": path, "bytes": size}
    return True, f"saved {size:,} bytes → {p.relative_to(out_dir.parent) if out_dir.parent in p.parents else p}", {"path": str(p), "bytes": size}


async def _stage_step_noop(base_url: str):
    """Send the safest possible action: a 100 ms wait."""
    from agent.local_engine_client import LocalEngineClient

    async with LocalEngineClient(base_url=base_url) as client:
        try:
            result = await client.execute([{"type": "wait", "seconds": 0.1}])
        except Exception as exc:
            return False, f"/step failed: {type(exc).__name__}: {exc}", {}
    action_results = result.get("action_results") if isinstance(result, dict) else None
    if not action_results:
        return False, f"/step returned no action_results: {result!r}", {"raw": result}
    first = action_results[0]
    if not first.get("ok"):
        return False, f"/step action[0] not ok: {first}", {"raw": result}
    return True, f"wait(100ms) acknowledged ({len(action_results)} result(s))", {"raw": result}


# --- driver ---------------------------------------------------------------


def _parse_args(settings: Settings) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--vm-name", default=settings.vm_name, help="Hyper-V VM name")
    p.add_argument("--vm-snapshot", default=settings.vm_snapshot, help="Snapshot to revert to (optional)")
    p.add_argument("--vm-engine-port", type=int, default=settings.vm_engine_port)
    p.add_argument(
        "--vm-wait-seconds",
        type=int,
        default=settings.vm_wait_seconds,
        help="Max seconds to wait for Local Engine /health",
    )
    p.add_argument(
        "--computer-url",
        default=None,
        help="If set, skip VM start/revert and probe THIS URL directly "
        "(handy when the VM is already running and you just want a Local Engine smoke).",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=settings.runs_dir / "vm-smoke",
        help="Where to drop the test screenshot + JSON report",
    )
    p.add_argument(
        "--keep-running",
        action="store_true",
        help="Don't try to stop the VM after the test (default: leave it running anyway)",
    )
    p.add_argument(
        "--continue-on-fail",
        action="store_true",
        help="Run every stage even if an earlier one fails (default: stop at first FAIL).",
    )
    p.add_argument("--json", action="store_true", help="Print the JSON report on stdout (in addition to writing it).")
    return p.parse_args()


async def _main_async(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    out_dir = args.output
    out_dir.mkdir(parents=True, exist_ok=True)

    direct_probe_mode = bool(args.computer_url)
    vm_display = (
        args.vm_name
        if args.vm_name
        else "(none — direct probe mode)" if direct_probe_mode else "(none)"
    )

    print(f"{_GREY}=== VM setup smoke test ==={_RESET}")
    print(f"  vm:        {vm_display}")
    print(f"  snapshot:  {args.vm_snapshot or '(none — will not revert)'}")
    print(f"  computer_url: {args.computer_url or '(none)'}")
    print(f"  port:      {args.vm_engine_port}")
    print(f"  wait:      {args.vm_wait_seconds}s")
    print(f"  output:    {out_dir}")
    print()

    runner = Runner(stop_on_first_fail=not args.continue_on_fail)
    base_url: Optional[str] = args.computer_url

    if args.computer_url:
        # Skip Hyper-V stages; just probe the given URL.
        print(f"{_GREY}--- Direct probe of {args.computer_url} ---{_RESET}")
    else:
        if not args.vm_name:
            print(
                "error: missing target. Provide either:\n"
                "  1) --vm-name <Hyper-V VM name>  (or BENCH_VM_NAME in .env), or\n"
                "  2) --computer-url http://<vm-ip>:8324",
                file=sys.stderr,
            )
            return 2

        print(f"{_GREY}--- Hyper-V & VM ---{_RESET}")
        await runner.stage("Hyper-V available", _stage_hyperv_available)
        await runner.stage("VM exists", lambda: _stage_vm_exists(args.vm_name))
        await runner.stage(
            "Snapshot exists",
            lambda: _stage_snapshot_exists(args.vm_name, args.vm_snapshot),
        )

        print(f"\n{_GREY}--- Boot pipeline (revert → start → wait) ---{_RESET}")
        res = await runner.stage(
            "Prepare VM",
            lambda: _stage_prepare(
                args.vm_name, args.vm_snapshot, args.vm_wait_seconds, args.vm_engine_port
            ),
        )
        if res.ok:
            base_url = res.data.get("computer_url")

    if base_url is None:
        print()
        print(f"{_GREY}=== SUMMARY ==={_RESET}")
        print(f"  {_FAIL} early failure; cannot proceed to Local Engine probes.")
        _write_report(out_dir, runner.results)
        return 1

    print(f"\n{_GREY}--- In-VM Local Engine ({base_url}) ---{_RESET}")
    await runner.stage("GET /screen", lambda: _stage_screen_info(base_url))
    await runner.stage("POST /screenshot", lambda: _stage_screenshot(base_url, out_dir))
    await runner.stage("POST /step (wait 100ms)", lambda: _stage_step_noop(base_url))

    print()
    print(f"{_GREY}=== SUMMARY ==={_RESET}")
    ok_count = sum(1 for r in runner.results if r.ok and r.message != "skipped")
    fail_count = sum(1 for r in runner.results if not r.ok)
    skip_count = sum(1 for r in runner.results if r.ok and r.message == "skipped")
    badge = _OK if runner.all_ok else _FAIL
    print(f"  {badge}  passed={ok_count}  failed={fail_count}  skipped={skip_count}")

    report_path = _write_report(out_dir, runner.results)
    print(f"  report: {report_path}")

    if args.json:
        print()
        print(json.dumps([r.to_dict() for r in runner.results], indent=2, default=str))

    return 0 if runner.all_ok else 1


def _write_report(out_dir: Path, results: list[StageResult]) -> Path:
    path = out_dir / "vm-smoke-report.json"
    path.write_text(
        json.dumps([r.to_dict() for r in results], indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return path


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
