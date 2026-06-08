import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import fs from "node:fs";
import net from "node:net";
import path from "node:path";
import process from "node:process";

const isWin = process.platform === "win32";
const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const cwd = path.resolve(scriptDir, "..");
const entryFile = path.join(cwd, "dist", "main", "electron", "main.js");
const electronDistDir = path.dirname(entryFile);
const VITE_HOST = "127.0.0.1";

let isShuttingDown = false;
let isRestartingElectron = false;
let restartTimer = null;
let electronWatcher = null;
let devPort = 3000;

const children = new Set();
let electronProc = null;

function spawnProc(command, args, options = {}) {
  const child = spawn(command, args, {
    cwd,
    stdio: "inherit",
    shell: isWin,
    ...options,
  });
  children.add(child);
  child.on("exit", () => children.delete(child));
  return child;
}

function runOneShot(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawnProc(command, args, options);
    child.on("exit", (code) => {
      if (code === 0) {
        resolve();
      } else {
        reject(new Error(`${command} ${args.join(" ")} exited with code ${code ?? "unknown"}`));
      }
    });
  });
}

function stopProc(child) {
  if (!child || child.killed) return;
  try {
    child.kill();
  } catch {
    // ignore
  }
}

function shutdown(code = 0) {
  if (isShuttingDown) return;
  isShuttingDown = true;

  if (restartTimer) {
    clearTimeout(restartTimer);
    restartTimer = null;
  }
  if (electronWatcher) {
    try {
      electronWatcher.close();
    } catch {
      // ignore
    }
  }
  for (const child of children) {
    stopProc(child);
  }
  setTimeout(() => process.exit(code), 200);
}

function waitForElectronBuild(timeoutMs = 120000) {
  const started = Date.now();
  return new Promise((resolve, reject) => {
    const timer = setInterval(() => {
      if (fs.existsSync(entryFile)) {
        clearInterval(timer);
        resolve();
        return;
      }
      if (Date.now() - started > timeoutMs) {
        clearInterval(timer);
        reject(new Error(`Timed out waiting for ${entryFile}`));
      }
    }, 300);
  });
}

function isPortFree(port) {
  return new Promise((resolve) => {
    const server = net.createServer();
    server.once("error", () => resolve(false));
    server.listen(port, VITE_HOST, () => {
      server.close(() => resolve(true));
    });
  });
}

function waitForPortListening(host, port, timeoutMs = 120000) {
  const started = Date.now();
  return new Promise((resolve, reject) => {
    const probe = () => {
      const socket = net.createConnection({ host, port });
      socket.once("connect", () => {
        socket.destroy();
        resolve();
      });
      socket.once("error", () => {
        socket.destroy();
        if (Date.now() - started > timeoutMs) {
          reject(new Error(`Timed out waiting for Vite at http://${host}:${port}`));
          return;
        }
        setTimeout(probe, 250);
      });
    };
    probe();
  });
}

async function resolveDevPort() {
  for (let port = 3000; port <= 3100; port += 1) {
    if (await isPortFree(port)) return port;
  }
  throw new Error("No available Vite dev port in range 3000-3100.");
}

function startElectron() {
  if (isShuttingDown) return;
  electronProc = spawnProc("pnpm", ["exec", "electron", "."], {
    env: {
      ...process.env,
      NODE_ENV: "development",
      ELECTRON_RENDERER_URL: `http://${VITE_HOST}:${devPort}`,
    },
  });
  electronProc.on("exit", (code) => {
    if (isShuttingDown || isRestartingElectron) return;
    shutdown(typeof code === "number" ? code : 0);
  });
}

function restartElectron() {
  if (isShuttingDown || !electronProc) return;
  isRestartingElectron = true;
  const oldProc = electronProc;
  oldProc.once("exit", () => {
    if (!isShuttingDown) {
      isRestartingElectron = false;
      startElectron();
    }
  });
  stopProc(oldProc);
}

function attachElectronWatcher() {
  if (!fs.existsSync(electronDistDir)) return;
  electronWatcher = fs.watch(electronDistDir, { recursive: true }, (_event, filename) => {
    if (!filename || !filename.endsWith(".js")) return;
    if (restartTimer) clearTimeout(restartTimer);
    restartTimer = setTimeout(() => restartElectron(), 250);
  });
}

async function run() {
  devPort = await resolveDevPort();
  console.log(`[dev] renderer port: ${devPort}`);
  fs.writeFileSync(path.join(cwd, ".dev-renderer-port"), String(devPort), "utf8");

  // Ensure Electron main/preload are up-to-date before first launch.
  await runOneShot("pnpm", ["exec", "tsc", "-p", "electron/tsconfig.json"]);

  const viteProc = spawnProc("pnpm", [
    "exec",
    "vite",
    "--host",
    VITE_HOST,
    "--port",
    String(devPort),
    "--strictPort",
  ]);
  viteProc.on("exit", (code) => {
    if (!isShuttingDown) {
      shutdown(typeof code === "number" ? code : 1);
    }
  });

  const tscProc = spawnProc("pnpm", [
    "exec",
    "tsc",
    "-p",
    "electron/tsconfig.json",
    "--watch",
    "--preserveWatchOutput",
  ]);
  tscProc.on("exit", (code) => {
    if (!isShuttingDown) {
      shutdown(typeof code === "number" ? code : 1);
    }
  });

  await waitForElectronBuild();
  await waitForPortListening(VITE_HOST, devPort);
  attachElectronWatcher();
  startElectron();
}

run().catch((err) => {
  console.error(String(err?.message || err));
  shutdown(1);
});

process.on("SIGINT", () => shutdown(0));
process.on("SIGTERM", () => shutdown(0));
