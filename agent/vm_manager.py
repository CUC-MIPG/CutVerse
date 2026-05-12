"""
agent.vm_manager — Hyper-V VM lifecycle helpers for the OSWorld-Win
benchmark harness.

Hyper-V is controlled exclusively via PowerShell cmdlets (it has no HTTP
or REST API). All commands are dispatched through the host's
`powershell.exe`, which obviously means **this module only works on
Windows hosts**. On other platforms every public method raises
`VMManagerUnsupportedHostError` so the benchmark loop can fail loudly
instead of silently doing nothing.

Used by:
    * `scripts/run_benchmark.py`   — per-task `Restore-VMCheckpoint` +
                                     `Start-VM` + wait-for-Local-Engine
                                     health before each benchmark task.
    * `agent.BenchmarkAgent`       — same helpers, in-process, for code
                                     that drives a single task directly.

The Electron frontend has its own duplicated PowerShell paths inside
`engineering_agent/frontend/electron/main.ts` (IPC handlers like
`restore-vm-snapshot`, `start-vm`, `get-vm-ip`). We deliberately keep
them separate: the frontend version surfaces progress events to the UI;
this Python version is for headless / CLI usage. They target the same
underlying cmdlets so behaviour stays in sync.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import httpx


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class VMManagerError(RuntimeError):
    """Base class for VMManager failures."""


class VMManagerUnsupportedHostError(VMManagerError):
    """Raised when the current host is not a Windows machine with Hyper-V."""


class VMNotFoundError(VMManagerError):
    """Raised when the requested VM does not exist on this host."""


class VMSnapshotNotFoundError(VMManagerError):
    """Raised when the requested snapshot does not exist on the VM."""


class VMTimeoutError(VMManagerError):
    """Raised when waiting for VM IP / Local Engine health times out."""


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class VMSpec:
    """
    Configuration for a single benchmark VM target.

    Construct one per task; pass it to `BenchmarkAgent` or
    `VMManager.from_spec(...)`. Fields are deliberately small so they
    map 1:1 onto a task YAML's `vm:` block.
    """

    name: str
    snapshot: Optional[str] = None
    """Snapshot/checkpoint to revert to before the task runs. If `None`,
    the VM is left in its current state (must already be Running)."""

    local_engine_port: int = 8324
    """Port the Local Engine listens on inside the VM."""

    wait_for_local_engine_seconds: int = 90
    """Upper bound for `wait_for_local_engine`. VM cold boot + Scheduled
    Task startup typically completes in 30–60s; 90s is a safe default."""

    auto_start: bool = True
    """If `True` (default) and the VM is not Running after revert/lookup,
    `prepare()` will issue `Start-VM`."""

    extra_powershell_env: Dict[str, str] = field(default_factory=dict)
    """Reserved for future custom PowerShell environment overrides."""


@dataclass
class VMSnapshot:
    name: str
    creation_time: Optional[str] = None
    parent_snapshot_name: Optional[str] = None
    snapshot_type: Optional[str] = None


# ---------------------------------------------------------------------------
# PowerShell plumbing
# ---------------------------------------------------------------------------


def _is_windows() -> bool:
    return sys.platform.startswith("win")


def _powershell_path() -> str:
    """Resolve the PowerShell executable. Prefer pwsh (cross-platform 7+),
    fall back to legacy Windows PowerShell."""
    for candidate in ("pwsh", "powershell"):
        path = shutil.which(candidate)
        if path:
            return path
    return "powershell"


@dataclass
class _PSResult:
    stdout: str
    stderr: str
    returncode: int

    @property
    def ok(self) -> bool:
        return self.returncode == 0


async def _run_powershell(
    script: str, *, timeout: float = 60.0, json_output: bool = False
) -> _PSResult:
    """
    Execute a PowerShell snippet on the host and return its captured I/O.

    `json_output=True` appends `| ConvertTo-Json -Compress -Depth 6` to
    the script so the caller can `json.loads(result.stdout)`.
    """
    if not _is_windows():
        raise VMManagerUnsupportedHostError(
            "Hyper-V VM control requires a Windows host (got "
            f"sys.platform={sys.platform!r}). Run the benchmark CLI on "
            "the Windows machine that hosts the VM."
        )

    if json_output:
        script = f"({script}) | ConvertTo-Json -Compress -Depth 6"

    cmd = [
        _powershell_path(),
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        script,
    ]
    logger.debug("[vm_manager] powershell: %s", script)

    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError as exc:
        proc.kill()
        await proc.wait()
        raise VMManagerError(f"PowerShell timeout after {timeout}s: {script[:120]!r}") from exc

    stdout = stdout_b.decode("utf-8", errors="replace").strip()
    stderr = stderr_b.decode("utf-8", errors="replace").strip()
    return _PSResult(stdout=stdout, stderr=stderr, returncode=proc.returncode or 0)


# ---------------------------------------------------------------------------
# VMManager
# ---------------------------------------------------------------------------


_VM_NAME_RE = re.compile(r"^[A-Za-z0-9][\w \-.]{0,63}$")


def _validate_vm_name(name: str) -> str:
    if not name or not _VM_NAME_RE.match(name):
        raise VMManagerError(
            f"Refusing unsafe VM name {name!r}. Hyper-V names should be "
            "alphanumeric / dash / dot / underscore / space."
        )
    return name


def _ps_quote(value: str) -> str:
    """Quote a string for embedding inside a single-quoted PowerShell literal."""
    return value.replace("'", "''")


class VMManager:
    """
    Thin async wrapper around the `Hyper-V` PowerShell module.

    Public methods all return JSON-deserialised results where applicable
    and raise `VMManagerError` subclasses on failure. They are safe to
    call from inside an asyncio event loop.
    """

    def __init__(self, vm_name: str, *, local_engine_port: int = 8324) -> None:
        self.vm_name = _validate_vm_name(vm_name)
        self.local_engine_port = local_engine_port

    # ----- constructors -----------------------------------------------

    @classmethod
    def from_spec(cls, spec: VMSpec) -> "VMManager":
        return cls(spec.name, local_engine_port=spec.local_engine_port)

    # ----- state queries ----------------------------------------------

    async def exists(self) -> bool:
        result = await _run_powershell(
            f"if (Get-VM -Name '{_ps_quote(self.vm_name)}' -ErrorAction SilentlyContinue) "
            "{ 'yes' } else { 'no' }"
        )
        return result.ok and result.stdout.strip() == "yes"

    async def get_state(self) -> str:
        """Return the Hyper-V VM state string (`Running` / `Off` / `Saved` / …)."""
        result = await _run_powershell(
            f"(Get-VM -Name '{_ps_quote(self.vm_name)}' -ErrorAction Stop).State"
        )
        if not result.ok:
            if "Hyper-V was unable to find a virtual machine" in result.stderr:
                raise VMNotFoundError(f"VM not found: {self.vm_name}")
            raise VMManagerError(f"get_state failed: {result.stderr or result.stdout}")
        return result.stdout.strip()

    async def get_ip(self, *, retries: int = 5, retry_delay: float = 2.0) -> str:
        """
        Return the first non-link-local IPv4 address reported by the VM's
        integration services. Hyper-V may take a few seconds to publish
        the address after a cold boot, so we retry a handful of times.
        """
        script = (
            "(Get-VMNetworkAdapter -VMName '"
            + _ps_quote(self.vm_name)
            + "' -ErrorAction Stop | Select-Object -ExpandProperty IPAddresses) "
            "| Where-Object { $_ -match '^\\d{1,3}(\\.\\d{1,3}){3}$' "
            "-and $_ -notmatch '^169\\.254\\.' "
            "-and $_ -ne '127.0.0.1' }"
        )
        last_err = ""
        for attempt in range(retries):
            result = await _run_powershell(script)
            if result.ok:
                ips = [line.strip() for line in result.stdout.splitlines() if line.strip()]
                if ips:
                    return ips[0]
            else:
                last_err = result.stderr or result.stdout
            await asyncio.sleep(retry_delay)
        raise VMTimeoutError(
            f"Could not obtain IPv4 for VM {self.vm_name!r} after "
            f"{retries} retries. Last PowerShell error: {last_err or '(none)'}"
        )

    # ----- lifecycle --------------------------------------------------

    async def start(self) -> None:
        result = await _run_powershell(
            f"Start-VM -Name '{_ps_quote(self.vm_name)}' -ErrorAction Stop "
            "| Out-Null; 'ok'",
            timeout=120.0,
        )
        if not result.ok and "already in the specified state" not in result.stderr:
            raise VMManagerError(f"Start-VM failed: {result.stderr or result.stdout}")

    async def stop(self, *, turn_off: bool = False) -> None:
        flag = "-TurnOff" if turn_off else "-Force"
        result = await _run_powershell(
            f"Stop-VM -Name '{_ps_quote(self.vm_name)}' {flag} -ErrorAction Stop "
            "| Out-Null; 'ok'",
            timeout=120.0,
        )
        if not result.ok and "already in the specified state" not in result.stderr:
            raise VMManagerError(f"Stop-VM failed: {result.stderr or result.stdout}")

    # ----- snapshots --------------------------------------------------

    async def list_snapshots(self) -> List[VMSnapshot]:
        result = await _run_powershell(
            f"Get-VMCheckpoint -VMName '{_ps_quote(self.vm_name)}' -ErrorAction Stop "
            "| Select-Object Name, CreationTime, ParentSnapshotName, SnapshotType",
            json_output=True,
        )
        if not result.ok:
            if "Hyper-V was unable to find a virtual machine" in result.stderr:
                raise VMNotFoundError(f"VM not found: {self.vm_name}")
            raise VMManagerError(f"list_snapshots failed: {result.stderr or result.stdout}")
        if not result.stdout or result.stdout in ("null", "[]"):
            return []
        data = json.loads(result.stdout)
        if isinstance(data, dict):
            data = [data]
        return [
            VMSnapshot(
                name=str(item.get("Name", "")),
                creation_time=str(item.get("CreationTime") or "") or None,
                parent_snapshot_name=str(item.get("ParentSnapshotName") or "") or None,
                snapshot_type=str(item.get("SnapshotType") or "") or None,
            )
            for item in data
        ]

    async def create_snapshot(self, snapshot_name: str) -> None:
        snap = _ps_quote(snapshot_name)
        result = await _run_powershell(
            f"Checkpoint-VM -Name '{_ps_quote(self.vm_name)}' "
            f"-SnapshotName '{snap}' -ErrorAction Stop | Out-Null; 'ok'",
            timeout=300.0,
        )
        if not result.ok:
            raise VMManagerError(f"Checkpoint-VM failed: {result.stderr or result.stdout}")

    async def restore_snapshot(self, snapshot_name: str) -> None:
        """
        Revert the VM to `snapshot_name`. The VM may end up in either
        `Off` or `Saved` state depending on the snapshot type; callers
        should typically follow with `start()` + `wait_for_local_engine()`.
        """
        snap = _ps_quote(snapshot_name)
        # Restore-VMCheckpoint succeeds on Saved/Off VMs; pre-stop turned-on VMs
        # so the revert doesn't fail with "VM is in an invalid state".
        script = f"""
$ErrorActionPreference = 'Stop'
$vm = Get-VM -Name '{_ps_quote(self.vm_name)}'
if ($vm.State -eq 'Running') {{
    Stop-VM -Name '{_ps_quote(self.vm_name)}' -TurnOff -Force | Out-Null
}}
$cp = Get-VMCheckpoint -VMName '{_ps_quote(self.vm_name)}' -Name '{snap}' -ErrorAction SilentlyContinue
if (-not $cp) {{ throw "Snapshot not found: {snap}" }}
Restore-VMCheckpoint -VMName '{_ps_quote(self.vm_name)}' -Name '{snap}' -Confirm:$false | Out-Null
'ok'
""".strip()
        result = await _run_powershell(script, timeout=180.0)
        if not result.ok:
            stderr = result.stderr or result.stdout
            if "Snapshot not found" in stderr:
                raise VMSnapshotNotFoundError(f"Snapshot {snapshot_name!r} not found on {self.vm_name}")
            if "Hyper-V was unable to find a virtual machine" in stderr:
                raise VMNotFoundError(f"VM not found: {self.vm_name}")
            raise VMManagerError(f"Restore-VMCheckpoint failed: {stderr}")

    # ----- health ----------------------------------------------------

    async def wait_for_local_engine(
        self,
        *,
        host: Optional[str] = None,
        timeout: float = 90.0,
        poll_interval: float = 2.0,
    ) -> str:
        """
        Block until `http://<host>:<port>/health` answers 2xx. Returns
        the Local Engine base URL (`http://<host>:<port>`). If `host` is
        not provided, the VM's IP is auto-discovered.
        """
        if host is None:
            host = await self.get_ip()
        base_url = f"http://{host}:{self.local_engine_port}"
        health_url = f"{base_url}/health"

        deadline = time.monotonic() + timeout
        last_err = ""
        async with httpx.AsyncClient(timeout=5.0) as client:
            while time.monotonic() < deadline:
                try:
                    r = await client.get(health_url)
                    if 200 <= r.status_code < 300:
                        logger.info(
                            "[vm_manager] Local Engine ready at %s after wait",
                            base_url,
                        )
                        return base_url
                    last_err = f"HTTP {r.status_code}"
                except httpx.HTTPError as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
                await asyncio.sleep(poll_interval)
        raise VMTimeoutError(
            f"Local Engine at {health_url} did not become healthy within "
            f"{timeout:.0f}s. Last error: {last_err or '(none)'}"
        )

    # ----- composite -------------------------------------------------

    async def prepare(
        self,
        spec: VMSpec,
        *,
        progress: Optional[Any] = None,
    ) -> str:
        """
        End-to-end "make this VM ready to run a task":

            1. (optional) revert to the configured snapshot
            2. start the VM if it's not already Running
            3. discover its IP
            4. wait for the Local Engine `/health` to respond
            5. return the resulting Local Engine base URL

        `progress`, if provided, must be a callable taking a single
        dict `{"step": str, "message": str}` — useful for piping status
        updates to a UI / SSE stream.
        """

        def emit(step: str, message: str) -> None:
            if progress is None:
                return
            try:
                res = progress({"step": step, "message": message})
                if hasattr(res, "__await__"):
                    asyncio.ensure_future(res)  # type: ignore[arg-type]
            except Exception:  # pragma: no cover — never let progress break flow
                logger.exception("progress callback raised")

        if not await self.exists():
            raise VMNotFoundError(f"VM not found: {self.vm_name}")

        if spec.snapshot:
            emit("restore", f"Restoring snapshot {spec.snapshot!r}…")
            await self.restore_snapshot(spec.snapshot)

        state = await self.get_state()
        if state != "Running":
            if not spec.auto_start:
                raise VMManagerError(
                    f"VM {self.vm_name} is in state {state!r} and auto_start=False"
                )
            emit("start", f"Starting VM (was {state!r})…")
            await self.start()

        emit("wait_ip", "Waiting for VM IPv4…")
        host = await self.get_ip()
        emit("wait_engine", f"Waiting for Local Engine at http://{host}:{self.local_engine_port}/health…")
        base_url = await self.wait_for_local_engine(
            host=host, timeout=spec.wait_for_local_engine_seconds
        )
        emit("ready", f"VM ready at {base_url}")
        return base_url


# ---------------------------------------------------------------------------
# Convenience entry point
# ---------------------------------------------------------------------------


async def prepare_vm(spec: VMSpec, *, progress: Optional[Any] = None) -> str:
    """One-shot helper used by `scripts/run_benchmark.py`. Equivalent to:

        mgr = VMManager.from_spec(spec)
        return await mgr.prepare(spec, progress=progress)
    """
    mgr = VMManager.from_spec(spec)
    return await mgr.prepare(spec, progress=progress)


__all__ = [
    "VMSpec",
    "VMSnapshot",
    "VMManager",
    "VMManagerError",
    "VMManagerUnsupportedHostError",
    "VMNotFoundError",
    "VMSnapshotNotFoundError",
    "VMTimeoutError",
    "prepare_vm",
]
