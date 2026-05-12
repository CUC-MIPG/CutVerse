#!/usr/bin/env python3
"""
CLI for running a single OSWorld-style task against a Windows VM.

Examples
--------

Run a single ad-hoc task:

    python scripts/run_benchmark.py \\
        --model claude-sonnet-4-5-20250929 \\
        --api-key $ANTHROPIC_API_KEY \\
        --base-url https://api.anthropic.com \\
        --task "Open Notepad and type Hello" \\
        --computer-url http://192.168.1.50:8324 \\
        --max-steps 30

Run a YAML task suite (one task per file):

    python scripts/run_benchmark.py \\
        --model gpt-5.2 --api-key $OPENAI_API_KEY \\
        --suite tasks/ \\
        --output runs/2026-05-12/

Each task file is the minimal schema:

    instruction: "..."
    vm_snapshot: "fresh"     # optional, restored before run (TODO)
    initial_files: []        # optional (TODO)
    task_config: {...}       # optional, forwarded to the evaluator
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


from agent import BenchmarkAgent  # noqa: E402


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True, help="Benchmark model name (see /models)")
    p.add_argument("--api-key", default=os.getenv("BENCH_API_KEY"))
    p.add_argument("--base-url", default=os.getenv("BENCH_BASE_URL"))
    p.add_argument(
        "--computer-url",
        default=os.getenv("LOCAL_ENGINE_URL", "http://localhost:8324"),
        help="Local Engine URL inside the Windows VM (default: http://localhost:8324)",
    )
    p.add_argument("--max-steps", type=int, default=30)
    p.add_argument("--os-name", default="Windows")

    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--task", help="Inline task instruction (single run)")
    src.add_argument(
        "--suite",
        type=Path,
        help="Directory containing one *.yaml/*.json task file per case",
    )

    p.add_argument(
        "--output",
        type=Path,
        default=Path("runs") / _dt.datetime.now().strftime("%Y%m%dT%H%M%S"),
        help="Where to write per-task trajectories and a summary JSON",
    )
    p.add_argument("--log-dir", type=Path, default=None)
    p.add_argument(
        "--evaluator",
        default="stub",
        choices=("stub", "vlm"),
        help="Which evaluator to use; 'vlm' is a placeholder until the user wires it in",
    )
    return p.parse_args()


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
    agent: BenchmarkAgent,
    case_id: str,
    task_cfg: Dict[str, Any],
    out_dir: Path,
    log_dir: Optional[Path],
) -> Dict[str, Any]:
    instruction = task_cfg["instruction"]
    print(f"\n=== [{case_id}] {instruction[:80]} ===")

    case_log = (log_dir / case_id) if log_dir else None
    if case_log is not None:
        case_log.mkdir(parents=True, exist_ok=True)

    traj = await agent.run_task(
        instruction,
        task_config=task_cfg.get("task_config"),
        log_dir=str(case_log) if case_log else None,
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
    agent_obj = BenchmarkAgent(
        model=args.model,
        api_key=args.api_key,
        base_url=args.base_url,
        computer_url=args.computer_url,
        max_steps=args.max_steps,
        os_name=args.os_name,
        artifacts_dir=str(args.output / "screenshots"),
        evaluator=evaluator,
    )

    summary: List[Dict[str, Any]] = []

    if args.task:
        summary.append(
            await _run_single(
                agent_obj,
                case_id="adhoc",
                task_cfg={"instruction": args.task},
                out_dir=args.output,
                log_dir=args.log_dir,
            )
        )
    else:
        for case_id, task_cfg in _iter_suite_tasks(args.suite):
            summary.append(
                await _run_single(agent_obj, case_id, task_cfg, args.output, args.log_dir)
            )

    (args.output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSummary written to {args.output / 'summary.json'} ({len(summary)} cases)")
    return 0


def main() -> int:
    args = _parse_args()
    try:
        return asyncio.run(_main_async(args))
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
