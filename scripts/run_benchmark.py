#!/usr/bin/env python3
"""
CLI for running a single OSWorld-style task against a Windows VM.

Examples
--------

Run a single ad-hoc task against an already-running VM at a known IP:

    python scripts/run_benchmark.py \\
        --model claude-sonnet-4-5-20250929 \\
        --api-key $ANTHROPIC_API_KEY \\
        --base-url https://api.anthropic.com \\
        --task "Open Notepad and type Hello" \\
        --computer-url http://192.168.1.50:8324 \\
        --max-steps 30

Run a single task with automatic Hyper-V snapshot revert:

    python scripts/run_benchmark.py \\
        --model "claude-4.6-opus[benchmark]" \\
        --api-key $ANTHROPIC_API_KEY \\
        --task "Open Notepad and type Hello" \\
        --vm-name UseIt-Dev-VM \\
        --vm-snapshot clean-baseline

Run a YAML task suite (one task per file):

    python scripts/run_benchmark.py \\
        --model gpt-5.2 --api-key $OPENAI_API_KEY \\
        --suite tasks/ \\
        --output runs/2026-05-12/

Each task file follows this schema (all `vm.*` fields optional — if
`vm.name` is set, the runner reverts to `vm.snapshot` (if given), starts
the VM, waits for the in-VM Local Engine to become healthy, and then
runs the task. Otherwise it falls back to `--computer-url`.):

    instruction: "..."
    vm:
      name: UseIt-Dev-VM            # Hyper-V VM name (host-side)
      snapshot: clean-baseline      # revert before each run (optional)
      local_engine_port: 8324       # default
      wait_for_local_engine_seconds: 90
      auto_start: true              # default
    task_config: {...}              # optional, forwarded to the evaluator
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as _dt
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


# Make the repo's `agent` and `useit_ai_run` packages importable when the
# script is invoked directly (without `pip install -e .`).
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
_AI_RUN = _REPO_ROOT / "AI_Run"
if _AI_RUN.is_dir() and str(_AI_RUN) not in sys.path:
    sys.path.insert(0, str(_AI_RUN))


from agent import BenchmarkAgent, Settings, VMSpec  # noqa: E402


def _parse_args(settings: Settings) -> argparse.Namespace:
    """Build the CLI parser, using `Settings` for defaults.

    Concretely: when the user has set e.g. `BENCH_MODEL` in `.env`, they
    can call `python scripts/run_benchmark.py --task "..."` without
    needing `--model` on the command line.
    """
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--model",
        default=settings.model,
        required=settings.model is None,
        help="Benchmark model name (see /models). Falls back to BENCH_MODEL.",
    )
    p.add_argument("--api-key", default=settings.api_key)
    p.add_argument("--base-url", default=settings.base_url)
    p.add_argument(
        "--computer-url",
        default=settings.computer_url,
        help="Local Engine URL inside the Windows VM. Ignored when --vm-name is set "
        f"(default: {settings.computer_url})",
    )
    p.add_argument("--max-steps", type=int, default=settings.max_steps)
    p.add_argument("--os-name", default="Windows")

    # VM control (Hyper-V; Windows hosts only)
    p.add_argument(
        "--vm-name",
        default=settings.vm_name,
        help="Hyper-V VM name. When set, the runner will revert / start the "
        "VM and auto-discover its Local Engine URL before each task.",
    )
    p.add_argument(
        "--vm-snapshot",
        default=settings.vm_snapshot,
        help="Hyper-V snapshot/checkpoint name to revert to before each task.",
    )
    p.add_argument("--vm-engine-port", type=int, default=settings.vm_engine_port)
    p.add_argument(
        "--vm-wait-seconds",
        type=int,
        default=settings.vm_wait_seconds,
        help="Max seconds to wait for the in-VM Local Engine /health to respond.",
    )
    p.add_argument(
        "--vm-no-autostart",
        action="store_true",
        default=not settings.vm_auto_start,
        help="Fail (instead of starting the VM) if the VM is not already running.",
    )

    src = p.add_mutually_exclusive_group()  # required-ness validated after parse
    src.add_argument("--task", help="Inline task instruction (single run)")
    src.add_argument(
        "--suite",
        type=Path,
        help="Directory containing one *.yaml/*.json task file per case",
    )

    default_output = settings.runs_dir / _dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    p.add_argument(
        "--output",
        type=Path,
        default=default_output,
        help="Where to write per-task trajectories and a summary JSON",
    )
    p.add_argument("--log-dir", type=Path, default=None)
    p.add_argument(
        "--evaluator",
        default="stub",
        choices=("stub", "vlm"),
        help="Which evaluator to use; 'vlm' is a placeholder until the user wires it in",
    )
    p.add_argument(
        "--show-env",
        action="store_true",
        help="Print the resolved Settings (redacted) and exit. Useful for debugging.",
    )
    return p.parse_args()


def _vm_spec_from_task(args: argparse.Namespace, task_cfg: Dict[str, Any]) -> Optional[VMSpec]:
    """
    Build a VMSpec for this task.

    Precedence: CLI `--vm-name` wins if set; otherwise the per-task `vm:`
    block is used; if neither defines a VM, returns None (and the runner
    falls back to `--computer-url`).
    """
    cli_name = args.vm_name
    task_vm = task_cfg.get("vm") or {}

    name = cli_name or task_vm.get("name")
    if not name:
        return None

    snapshot = args.vm_snapshot if cli_name else task_vm.get("snapshot")
    if snapshot is None and not cli_name:
        snapshot = task_vm.get("snapshot")

    return VMSpec(
        name=name,
        snapshot=snapshot,
        local_engine_port=int(task_vm.get("local_engine_port", args.vm_engine_port)),
        wait_for_local_engine_seconds=int(
            task_vm.get("wait_for_local_engine_seconds", args.vm_wait_seconds)
        ),
        auto_start=bool(task_vm.get("auto_start", not args.vm_no_autostart)),
    )


def _load_task_file(path: Path) -> Dict[str, Any]:
    if path.suffix.lower() in (".yaml", ".yml"):
        import yaml

        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return json.loads(path.read_text(encoding="utf-8"))


def _iter_suite_tasks(suite_dir: Path) -> Iterable[tuple[str, Dict[str, Any]]]:
    files: List[Path] = sorted(
        [p for p in suite_dir.glob("*") if p.suffix.lower() in (".yaml", ".yml", ".json")]
    )
    for f in files:
        cfg = _load_task_file(f)
        if not cfg.get("instruction"):
            print(f"[skip] {f.name}: missing 'instruction'", file=sys.stderr)
            continue
        yield f.stem, cfg


def _build_evaluator(kind: str):
    if kind == "stub":
        from agent.evaluator.stub_evaluator import StubEvaluator
        return StubEvaluator()
    if kind == "vlm":
        from agent.evaluator.vlm_evaluator import VLMEvaluator
        return VLMEvaluator()
    raise ValueError(f"unknown evaluator: {kind}")


async def _run_single(
    args: argparse.Namespace,
    case_id: str,
    task_cfg: Dict[str, Any],
    out_dir: Path,
    log_dir: Optional[Path],
    evaluator: Any,
) -> Dict[str, Any]:
    instruction = task_cfg["instruction"]
    print(f"\n=== [{case_id}] {instruction[:80]} ===")

    case_log = (log_dir / case_id) if log_dir else None
    if case_log is not None:
        case_log.mkdir(parents=True, exist_ok=True)

    vm_spec = _vm_spec_from_task(args, task_cfg)
    if vm_spec:
        print(
            f"  vm: name={vm_spec.name!r} snapshot={vm_spec.snapshot!r} "
            f"wait={vm_spec.wait_for_local_engine_seconds}s"
        )

    # One agent per task so the VM-prepare logic runs each iteration.
    agent = BenchmarkAgent(
        model=args.model,
        api_key=args.api_key,
        base_url=args.base_url,
        computer_url=args.computer_url,
        max_steps=args.max_steps,
        os_name=args.os_name,
        artifacts_dir=str(out_dir / "screenshots" / case_id),
        evaluator=evaluator,
        vm_spec=vm_spec,
    )

    def _on_event(event: Dict[str, Any]) -> None:
        et = event.get("type")
        if et == "vm_preparing":
            print(f"  vm[{event.get('step')}] {event.get('message')}")

    traj = await agent.run_task(
        instruction,
        task_config=task_cfg.get("task_config"),
        log_dir=str(case_log) if case_log else None,
        event_callback=_on_event,
    )

    out_path = out_dir / f"{case_id}.json"
    out_path.write_text(
        json.dumps(traj.to_dict(), ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    ev = traj.evaluation
    verdict = (
        "PASS" if (ev and ev.success is True)
        else "FAIL" if (ev and ev.success is False)
        else "?"
    )
    print(
        f"  → {verdict}  steps={len(traj.steps)}  halted={traj.halted_reason}  "
        f"completed_self={traj.agent_completed}  written={out_path}"
    )
    return {
        "case_id": case_id,
        "instruction": instruction,
        "verdict": verdict,
        "halted_reason": traj.halted_reason,
        "steps": len(traj.steps),
        "output_file": str(out_path),
    }


async def _main_async(args: argparse.Namespace) -> int:
    args.output.mkdir(parents=True, exist_ok=True)
    if args.log_dir:
        args.log_dir.mkdir(parents=True, exist_ok=True)

    evaluator = _build_evaluator(args.evaluator)

    summary: List[Dict[str, Any]] = []

    if args.task:
        summary.append(
            await _run_single(
                args,
                case_id="adhoc",
                task_cfg={"instruction": args.task},
                out_dir=args.output,
                log_dir=args.log_dir,
                evaluator=evaluator,
            )
        )
    else:
        for case_id, task_cfg in _iter_suite_tasks(args.suite):
            summary.append(
                await _run_single(
                    args, case_id, task_cfg, args.output, args.log_dir, evaluator
                )
            )

    (args.output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSummary written to {args.output / 'summary.json'} ({len(summary)} cases)")
    return 0


def main() -> int:
    settings = Settings.from_env()
    args = _parse_args(settings)

    if args.show_env:
        import json as _json

        print("Resolved settings (api keys redacted):")
        print(_json.dumps(settings.describe(), default=str, indent=2, ensure_ascii=False))
        if settings.loaded_env_files:
            print(f"\nLoaded from: {[str(p) for p in settings.loaded_env_files]}")
        return 0

    if not args.task and not args.suite:
        print(
            "error: one of --task / --suite is required (or use --show-env to inspect config).",
            file=sys.stderr,
        )
        return 2

    try:
        return asyncio.run(_main_async(args))
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
