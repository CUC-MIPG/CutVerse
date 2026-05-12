# scripts/

Windows-only `.bat` launchers for the OSWorld-Win benchmark build.

| Script | Purpose |
|---|---|
| `build_all.bat`            | Build artifacts (electron frontend, local_engine.exe via PyInstaller). |
| `start_all.bat`            | Start the host-side agent FastAPI (`agent.api:app` on port 8326) and the Electron frontend. |
| `start_local_engine.bat`   | Start `local_engine` **inside the Windows VM** on port 8324 (the agent loop talks to it via HTTP). |

The Demo Parser / Cloud Backend / Supabase / Linux launchers that lived
here have been removed — they are not part of the benchmark scope.

See the top-level [`README.md`](../../README.md) and
[`osworld_benchmark_精简方案.md`](../../osworld_benchmark_精简方案.md) for the
full architecture.
