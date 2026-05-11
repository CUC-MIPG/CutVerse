import { app } from 'electron';
import { spawn, execFile } from 'child_process';
import * as fs from 'fs';
import * as http from 'http';
import * as path from 'path';

type StartResult =
  | { ok: true; started: true; pid: number; exePath: string }
  | { ok: true; started: false; alreadyRunning: true; exePath?: string }
  | { ok: false; error: string; exePath?: string };

let childPid: number | null = null;
let stopping = false;

const DEFAULT_PORT = 8324;

function getPort(): number {
  // 端口约定：8324。允许通过环境变量覆盖，但若你不需要覆盖请不要设置该环境变量。
  const raw = process.env.LOCAL_ENGINE_PORT || '';
  const n = Number(raw);
  return Number.isFinite(n) && n > 0 ? n : DEFAULT_PORT;
}

function httpGet(url: string, timeoutMs: number): Promise<{ statusCode?: number; body: string }> {
  return new Promise((resolve, reject) => {
    const req = http.get(url, (res) => {
      const chunks: Buffer[] = [];
      res.on('data', (d) => chunks.push(Buffer.isBuffer(d) ? d : Buffer.from(String(d))));
      res.on('end', () => resolve({ statusCode: res.statusCode, body: Buffer.concat(chunks).toString('utf8') }));
    });
    req.on('error', reject);
    req.setTimeout(timeoutMs, () => {
      req.destroy(new Error(`timeout after ${timeoutMs}ms`));
    });
  });
}

async function isHealthy(port: number): Promise<boolean> {
  try {
    const res = await httpGet(`http://127.0.0.1:${port}/health`, 800);
    return (res.statusCode || 0) >= 200 && (res.statusCode || 0) < 300;
  } catch {
    return false;
  }
}

function getLogDir(): string {
  const dir = path.join(app.getPath('userData'), 'logs');
  try {
    fs.mkdirSync(dir, { recursive: true });
  } catch {
    // ignore
  }
  return dir;
}

function createLogStream(filename: string): fs.WriteStream | null {
  try {
    const logPath = path.join(getLogDir(), filename);
    return fs.createWriteStream(logPath, { flags: 'a' });
  } catch {
    return null;
  }
}

function pickExistingFile(pathsToTry: string[]): string | null {
  for (const p of pathsToTry) {
    try {
      if (fs.existsSync(p)) return p;
    } catch {
      // ignore
    }
  }
  return null;
}

export function resolveLocalEngineExePath(): string | null {
  // 约定：打包后会把 frontend/resources/services -> <install>/resources/services
  // exe 位于子目录 local_engine/ 下，与其依赖 DLL/pyd 在同一目录
  const exeName = 'local_engine.exe';
  const serviceDir = 'local_engine';
  const isDev = process.env.NODE_ENV === 'development' || !app.isPackaged;

  const candidates: string[] = [];

  if (isDev) {
    const appPath = app.getAppPath();
    candidates.push(
      // 新结构：services/local_engine/local_engine.exe
      path.join(appPath, 'resources', 'services', serviceDir, exeName),
      path.join(appPath, 'frontend', 'resources', 'services', serviceDir, exeName),
      path.join(__dirname, '../../resources/services', serviceDir, exeName),
      path.join(__dirname, '../../../resources/services', serviceDir, exeName),
      // 旧结构兼容：services/local_engine.exe
      path.join(appPath, 'resources', 'services', exeName),
      path.join(appPath, 'frontend', 'resources', 'services', exeName),
      path.join(__dirname, '../../resources/services', exeName),
      path.join(__dirname, '../../../resources/services', exeName)
    );
  } else {
    // 生产环境
    candidates.push(
      // 新结构：services/local_engine/local_engine.exe
      path.join(process.resourcesPath, 'services', serviceDir, exeName),
      path.join(process.resourcesPath, 'resources', 'services', serviceDir, exeName),
      // 旧结构兼容
      path.join(process.resourcesPath, 'services', exeName),
      path.join(process.resourcesPath, 'resources', 'services', exeName),
      path.join(process.resourcesPath, 'bin', exeName),
      path.join(process.resourcesPath, 'resources', 'bin', exeName)
    );
  }

  return pickExistingFile(candidates);
}

function resolveResourcesBinDir(): string | null {
  const isDev = process.env.NODE_ENV === 'development' || !app.isPackaged;
  const candidates: string[] = [];

  if (isDev) {
    const appPath = app.getAppPath();
    candidates.push(
      path.join(appPath, 'resources', 'bin'),
      path.join(appPath, 'frontend', 'resources', 'bin'),
      path.join(__dirname, '../../resources/bin'),
      path.join(__dirname, '../../../resources/bin')
    );
  } else {
    candidates.push(
      path.join(process.resourcesPath, 'bin'),
      path.join(process.resourcesPath, 'resources', 'bin')
    );
  }

  for (const p of candidates) {
    try {
      if (fs.existsSync(p)) return p;
    } catch {
      // ignore
    }
  }
  return null;
}

function prependToPath(env: NodeJS.ProcessEnv, dir: string): NodeJS.ProcessEnv {
  // Windows env is case-insensitive, but Node may preserve casing.
  // Set both Path and PATH to be safe.
  const current = env.Path || env.PATH || '';
  const sep = path.delimiter;
  const next = `${dir}${sep}${current}`;
  return { ...env, Path: next, PATH: next };
}

export async function ensureLocalEngineRunning(): Promise<StartResult> {
  const port = getPort();

  if (await isHealthy(port)) {
    return { ok: true, started: false, alreadyRunning: true };
  }

  const exePath = resolveLocalEngineExePath();
  if (!exePath) {
    return {
      ok: false,
      error:
        'local_engine.exe not found. Ensure it is packaged into resources/services (electron-builder extraResources).',
    };
  }

  // 再次确认：避免竞争条件（刚好被别人启动了）
  if (await isHealthy(port)) {
    return { ok: true, started: false, alreadyRunning: true, exePath };
  }

  const logStream = createLogStream('local_engine.log');
  const logPath = path.join(getLogDir(), 'local_engine.log');
  if (logStream) {
    logStream.write(`\n\n[${new Date().toISOString()}] starting local_engine\n`);
    logStream.write(`exePath=${exePath}\n`);
    logStream.write(`LOCAL_ENGINE_HOST=127.0.0.1\n`);
    logStream.write(`LOCAL_ENGINE_PORT=${port}\n`);
  }

  const binDir = resolveResourcesBinDir();
  if (logStream) {
    logStream.write(`resourcesBinDir=${binDir || ''}\n`);
    const p = process.env.Path || process.env.PATH || '';
    logStream.write(`parentPathPrefix=${p.slice(0, 260)}\n`);
  }

  const child = spawn(exePath, [], {
    windowsHide: true,
    cwd: path.dirname(exePath),
    stdio: ['ignore', 'pipe', 'pipe'],
    detached: false, // 需要随 Electron 生命周期关掉
    env: {
      ...(binDir ? prependToPath(process.env, binDir) : process.env),
      LOCAL_ENGINE_HOST: process.env.LOCAL_ENGINE_HOST || '127.0.0.1',
      LOCAL_ENGINE_PORT: String(port),
    },
  });

  childPid = child.pid ?? null;

  // Pipe child output to log file (cannot pass WriteStream directly in stdio)
  if (logStream) {
    try {
      child.stdout?.pipe(logStream, { end: false });
      child.stderr?.pipe(logStream, { end: false });
    } catch {
      // ignore
    }
  }

  child.once('exit', (code, signal) => {
    if (logStream) {
      logStream.write(`[${new Date().toISOString()}] local_engine exit code=${code} signal=${signal}\n`);
      logStream.end();
    }
  });

  // 等待服务就绪（health），最多 ~10s；失败则提示查看日志
  const deadline = Date.now() + 10_000;
  while (Date.now() < deadline) {
    if (await isHealthy(port)) {
      return { ok: true, started: true, pid: childPid ?? -1, exePath };
    }
    await new Promise((r) => setTimeout(r, 300));
  }

  return {
    ok: false,
    exePath,
    error: `local_engine started but health check failed (http://127.0.0.1:${port}/health). See log: ${logPath}`,
  };
}

export async function stopLocalEngine(): Promise<void> {
  if (stopping) return;
  stopping = true;
  try {
    if (!childPid || childPid <= 0) return;

    await new Promise<void>((resolve) => {
      // /T: kill child tree, /F: force
      execFile('taskkill', ['/PID', String(childPid), '/T', '/F'], { windowsHide: true }, () => resolve());
    });
  } finally {
    childPid = null;
    stopping = false;
  }
}


