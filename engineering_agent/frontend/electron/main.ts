import { app, BrowserWindow, shell, screen, ipcMain, dialog, protocol, clipboard } from 'electron';
import * as path from 'path';
import * as fs from 'fs';
import { exec, execSync } from 'child_process';
import { promisify } from 'util';
import { randomUUID } from 'crypto';
import { URL } from 'url';
import { vncProxy } from './vncProxy';
import { vmInstaller } from './services/vmInstaller';
import { serviceDeployer } from './services/serviceDeployer';
import { vmShareManager } from './services/vmShareManager';
import { ensureLocalEngineRunning, stopLocalEngine } from './services/localEngineManager';
import { getComputerPoolManager } from './services/computerPoolManager';

const execAsync = promisify(exec);
const TIGHT_VNC_INSTALLER_FILENAME = 'tightvnc-2.8.85-gpl-setup-64bit.msi';
const DEFAULT_VNC_PROXY_PORT = 16080;
let vncProxyInitialized = false;

function ensureVncProxyRunning() {
  if (vncProxyInitialized) return;
  vncProxyInitialized = true;

  vncProxy.on('listening', ({ port }) => {
    console.log(`[VNC proxy] listening on ws://127.0.0.1:${port}`);
  });
  vncProxy.on('error', (err: Error) => {
    console.error('[VNC proxy] error:', err.message);
  });

  vncProxy.start({ listenPort: DEFAULT_VNC_PROXY_PORT });
}

// ==================== 全局异常安全网 ====================
// 捕获未处理的异常和 Promise 拒绝，避免弹出错误对话框导致应用看似崩溃
// 常见场景：文件被 Office COM 锁定时的 EPERM 错误
process.on('uncaughtException', (error) => {
  console.error('[Main] Uncaught Exception:', error);
  // 对于文件锁定类错误，仅记录日志不弹框
  if (error && ('code' in error) && ['EPERM', 'EBUSY', 'EACCES'].includes((error as any).code)) {
    console.warn('[Main] File access error (likely locked by another process), suppressed dialog.');
    return;
  }
  // 其他未知异常仍显示对话框，但不中断进程
  console.error('[Main] Unexpected uncaught exception, process continues.');
});

process.on('unhandledRejection', (reason) => {
  console.error('[Main] Unhandled Rejection:', reason);
});

// 配置文件路径
const getConfigPath = () => path.join(app.getPath('userData'), 'app-config.json');

// 获取项目根目录路径
const loadConfig = () => {
  try {
    const configPath = getConfigPath();
    if (fs.existsSync(configPath)) {
      const data = fs.readFileSync(configPath, 'utf-8');
      return JSON.parse(data);
    }
  } catch (e) {
    console.error('Failed to load config:', e);
  }
  return {};
};

// 保存配置
const saveConfig = (newConfig: any) => {
  try {
    const configPath = getConfigPath();
    const currentConfig = loadConfig();
    fs.writeFileSync(configPath, JSON.stringify({ ...currentConfig, ...newConfig }, null, 2));
  } catch (e) {
    console.error('Failed to save config:', e);
  }
};

function createWindow() {
  ensureVncProxyRunning();
  // 获取主屏幕尺寸
  const primaryDisplay = screen.getPrimaryDisplay();
  
  // 16:9 比例，增大尺寸至 1440x810
  const windowWidth = 1440;
  const windowHeight = 810;

  const win = new BrowserWindow({
    width: windowWidth,
    height: windowHeight,
    center: true, // 居中显示
    minWidth: 360, // 允许更窄的宽度，支持侧边栏模式
    minHeight: 400,
    frame: false, // 无边框模式
    titleBarStyle: 'hidden',
    transparent: false, // 关闭透明以恢复 Windows Aero Snap
    backgroundColor: '#ffffff', // 设置不透明背景
    hasShadow: true,
    thickFrame: true, 
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js'),
    },
  });

  const isDev = !app.isPackaged;
  // 仅在开发环境下打开 DevTools，生产环境不打开
  const isDebugMode = isDev;
  
  // 打包后 __dirname = app.asar/dist/main/electron
  // 需要往上 2 级到 dist，再进入 renderer
  const devRendererUrl = process.env.ELECTRON_RENDERER_URL || 'http://127.0.0.1:3000';
  const url = isDev
    ? devRendererUrl
    : `file://${path.join(__dirname, '../../renderer/index.html')}`; // dist/main/electron -> dist/renderer

  console.log(`[Main] Loading URL: ${url}`);
  console.log(`[Main] Debug mode: ${isDebugMode}, isDev: ${isDev}, isPackaged: ${app.isPackaged}`);
  console.log(`[Main] __dirname: ${__dirname}`);
  console.log(`[Main] process.resourcesPath: ${process.resourcesPath}`);

  // 加载失败重试 + 打开 DevTools 便于定位渲染层报错
  win.webContents.on('did-fail-load', (_e, errorCode, errorDescription, validatedURL) => {
    console.error('[Renderer] did-fail-load:', { errorCode, errorDescription, validatedURL });
    // 无论开发还是生产，都尝试重试一次
    setTimeout(() => {
      console.log('[Renderer] Retrying to load URL...');
      win.loadURL(url).catch((err) => console.error('[Renderer] reload failed:', err));
    }, 500);
  });

  win.loadURL(url).catch((err) => {
    console.error('[Renderer] loadURL failed:', err);
  });

  // 调试模式下自动打开 DevTools
  if (isDebugMode) {
    win.webContents.once('did-finish-load', () => {
      try {
        console.log('[Main] Opening DevTools...');
        win.webContents.openDevTools({ mode: 'detach' });
      } catch (e) {
        console.error('Failed to open DevTools:', e);
      }
    });
  }
  
  // 捕获渲染进程的控制台输出到主进程日志
  win.webContents.on('console-message', (_event, level, message, line, sourceId) => {
    const levelStr = ['verbose', 'info', 'warning', 'error'][level] || 'log';
    console.log(`[Renderer ${levelStr}] ${message} (${sourceId}:${line})`);
  });

  // Open external links in default browser
  win.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });

  // Handle window controls via IPC
  // 注意：每次创建窗口都要绑定，但要注意避免重复绑定导致内存泄漏
  // 简单做法是先移除再添加，或者在这里直接处理
  ipcMain.removeAllListeners('window-minimize');
  ipcMain.on('window-minimize', () => win.minimize());
  
  ipcMain.removeAllListeners('window-toggle-maximize');
  ipcMain.on('window-toggle-maximize', () => {
    // 若处于全屏，先退出全屏再切换最大化
    if (win.isFullScreen()) win.setFullScreen(false);
    if (win.isMaximized()) {
      win.unmaximize();
    } else {
      win.maximize();
    }
  });

  // 直接最大化窗口（用于进入 workspace 时自动全屏）
  ipcMain.removeAllListeners('window-maximize');
  ipcMain.on('window-maximize', () => {
    if (win.isFullScreen()) win.setFullScreen(false);
    if (!win.isMaximized()) {
      win.maximize();
    }
  });

  ipcMain.removeAllListeners('window-close');
  ipcMain.on('window-close', () => win.close());

  // 展开窗口到全屏工作区模式
  ipcMain.removeAllListeners('window-expand');
  ipcMain.on('window-expand', () => {
    const primaryDisplay = screen.getPrimaryDisplay();
    const { width, height } = primaryDisplay.workAreaSize;
    win.setAlwaysOnTop(false); // 取消置顶
    win.setBounds({ x: 0, y: 0, width, height });
  });

  // 收缩窗口回侧边栏模式
  ipcMain.removeAllListeners('window-shrink');
  ipcMain.on('window-shrink', () => {
    const primaryDisplay = screen.getPrimaryDisplay();
    const { width, height } = primaryDisplay.workAreaSize;
    const windowWidth = 400;
    
    // 强制退出全屏/最大化状态
    if (win.isFullScreen()) win.setFullScreen(false);
    if (win.isMaximized()) win.unmaximize();

    // 先设置大小和位置
    win.setBounds({ x: width - windowWidth, y: 0, width: windowWidth, height });
    
    // 最后设置置顶，避免干扰布局
    win.setAlwaysOnTop(true);
  });

  // 获取应用配置
  ipcMain.removeAllListeners('get-app-config');
  ipcMain.handle('get-app-config', async (_event, key?: string) => {
    const config = loadConfig();
    if (key) {
      return { success: true, value: config[key] };
    }
    return { success: true, config };
  });

  // 保存应用配置
  ipcMain.removeAllListeners('set-app-config');
  ipcMain.handle('set-app-config', async (_event, newConfig: any) => {
    saveConfig(newConfig);
    return { success: true };
  });

  // 获取系统路径
  ipcMain.removeAllListeners('get-path');
  ipcMain.handle('get-path', async (_event, name: string) => {
    try {
      return { success: true, path: app.getPath(name as any) };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // ==================== 项目管理 API ====================

  // 创建新项目
  ipcMain.removeAllListeners('check-hyperv-enabled');
  ipcMain.handle('check-hyperv-enabled', async () => {
    try {
      // 1. 检查本地缓存，但做一次轻量命令可用性校验，避免缓存误判
      const config = loadConfig();
      if (config.hyperVVerified) {
        const cmdCheck = `powershell -NoProfile -Command "if (Get-Command Get-VM -ErrorAction SilentlyContinue) { 'available' } else { 'missing' }"`;
        const { stdout: cmdStdout } = await execAsync(cmdCheck).catch(() => ({ stdout: 'missing' }));
        const cmdAvailable = cmdStdout.trim().toLowerCase() === 'available';

        if (cmdAvailable) {
          console.log('[Hyper-V Check] Cache hit + command available');
          return { success: true, enabled: true };
        }

        console.warn('[Hyper-V Check] Cache invalidated: Get-VM command missing');
        saveConfig({ hyperVVerified: undefined });
      }

      // 2. 检查 Hyper-V 服务是否存在且可用
      const psCommand = `powershell -NoProfile -Command "try { if (-not (Get-Command Get-VM -ErrorAction SilentlyContinue)) { 'disabled' } else { Get-VM -ErrorAction Stop | Out-Null; 'enabled' } } catch { $m = $_.Exception.Message; if ($m -match 'not recognized|CommandNotFoundException|Hyper-V') { 'disabled' } else { 'enabled' } }"`;
      const { stdout } = await execAsync(psCommand);
      const result = stdout.trim().toLowerCase();
      const isEnabled = result === 'enabled';

      // 3. 如果检查通过，保存到本地配置
      if (isEnabled) {
        saveConfig({ hyperVVerified: true });
      }

      return { success: true, enabled: isEnabled };
    } catch (error: any) {
      // 如果命令失败，可能是 Hyper-V 未安装
      const msg = error.message?.toLowerCase() || '';
      if (msg.includes('hyper-v') || msg.includes('not recognized') || msg.includes('cmdlet')) {
        return { success: true, enabled: false };
      }
      return { success: false, error: error.message };
    }
  });

  // 检查指定名称的 VM 是否存在
  ipcMain.removeAllListeners('check-vm-exists');
  ipcMain.handle('check-vm-exists', async (_event, vmNamePattern: string) => {
    try {
      const normalizedPattern = normalizeVmNameInput(vmNamePattern);
      if (!normalizedPattern) {
        return { success: true, exists: false, vmName: null };
      }

      // 1. 优先检查本地配置缓存，但需要二次验证
      const config = loadConfig();
      const cacheKey = `verifiedVm_${normalizedPattern}`;
      if (config[cacheKey]) {
        try {
          const escapedCached = escapePsSingleQuoted(config[cacheKey]);
          const verifyCmd = `powershell -NoProfile -Command "try { (Get-VM -Name '${escapedCached}' -ErrorAction Stop).Name } catch { '' }"`;
          const { stdout: verifyStdout } = await execAsync(verifyCmd);
          if (verifyStdout.trim()) {
            return { success: true, exists: true, vmName: config[cacheKey] };
          }
        } catch { /* verification failed */ }
        saveConfig({ [cacheKey]: undefined });
      }

      // 2. PowerShell 检查
      // 查找名称包含指定模式的 VM
      const escapedPattern = escapePsSingleQuoted(normalizedPattern);
      const psCommand = `powershell -NoProfile -Command "Get-VM | Where-Object { $_.Name -like '*${escapedPattern}*' } | Select-Object -First 1 -ExpandProperty Name"`;
      const { stdout } = await execAsync(psCommand);
      const vmName = stdout.trim() || null;
      
      // 3. 如果找到，更新本地配置缓存
      if (vmName) {
        saveConfig({ [cacheKey]: vmName });
      }
      
      return { success: true, exists: !!vmName, vmName };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 获取 Hyper-V VM 的 IP 地址
  ipcMain.removeAllListeners('get-vm-ip');
  ipcMain.handle('get-vm-ip', async (_event, vmName: string) => {
    try {
      const resolvedVmName = await resolveVmName(vmName);
      if (!resolvedVmName) {
        clearVmCache(vmName);
        return { success: false, error: `Virtual machine "${normalizeVmNameInput(vmName)}" not found.` };
      }

      const escapedVmName = escapePsSingleQuoted(resolvedVmName);
      const psCommand = `powershell -Command "(Get-VMNetworkAdapter -VMName '${escapedVmName}').IPAddresses | Where-Object { $_ -match '^\\d+\\.\\d+\\.\\d+\\.\\d+$' } | Select-Object -First 1"`;
      const { stdout, stderr } = await execAsync(psCommand);
      
      if (stderr && !stdout.trim()) {
        return { success: false, error: stderr };
      }
      
      const ip = stdout.trim();
      if (ip && /^\d+\.\d+\.\d+\.\d+$/.test(ip)) {
        return { success: true, ip };
      } else {
        return { success: false, error: 'No valid IPv4 address found' };
      }
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 辅助函数：如果遇到 VM 不存在的错误，清除缓存
  const handleVmError = (vmName: string, error: any) => {
    const msg = (error.message || '').toLowerCase();
    if (msg.includes('find a virtual machine') || msg.includes('not found') || msg.includes('does not exist')) {
      console.log(`[VM Cache] Cleared cache for ${vmName} due to missing VM error`);
      clearVmCache(vmName);
    }
  };

  const clearVmCache = (vmName: string) => {
    const normalized = (vmName || '').trim();
    if (normalized) {
      saveConfig({ [`verifiedVm_${normalized}`]: undefined });
    }
  };

  const normalizeVmNameInput = (vmName: string) => (vmName || '').trim();

  const escapePsSingleQuoted = (value: string) => value.replace(/'/g, "''");

  const resolveVmName = async (vmName: string): Promise<string | null> => {
    const normalized = normalizeVmNameInput(vmName);
    if (!normalized) return null;

    const escapedExact = escapePsSingleQuoted(normalized);
    const exactCommand = `powershell -NoProfile -Command "try { (Get-VM -Name '${escapedExact}' -ErrorAction Stop | Select-Object -First 1 -ExpandProperty Name) } catch { '' }"`;
    const { stdout: exactStdout } = await execAsync(exactCommand).catch(() => ({ stdout: '' }));
    const exactMatch = exactStdout.trim();
    if (exactMatch) return exactMatch;

    const escapedLike = escapePsSingleQuoted(normalized);
    const fuzzyCommand = `powershell -NoProfile -Command "Get-VM | Where-Object { $_.Name -like '*${escapedLike}*' } | Select-Object -First 1 -ExpandProperty Name"`;
    const { stdout: fuzzyStdout } = await execAsync(fuzzyCommand).catch(() => ({ stdout: '' }));
    const fuzzyMatch = fuzzyStdout.trim();
    return fuzzyMatch || null;
  };

  const getTightVncInstallerPath = (): string | null => {
    const appPath = app.getAppPath();
    const candidates = [
      path.join(appPath, 'resources', 'bin', TIGHT_VNC_INSTALLER_FILENAME),
      path.join(appPath, 'frontend', 'resources', 'bin', TIGHT_VNC_INSTALLER_FILENAME),
      path.join(__dirname, '../../resources/bin', TIGHT_VNC_INSTALLER_FILENAME),
      path.join(__dirname, '../../../resources/bin', TIGHT_VNC_INSTALLER_FILENAME),
      path.join(process.resourcesPath, 'resources', 'bin', TIGHT_VNC_INSTALLER_FILENAME),
      path.join(process.resourcesPath, 'bin', TIGHT_VNC_INSTALLER_FILENAME),
    ];

    for (const candidate of candidates) {
      try {
        if (fs.existsSync(candidate)) return candidate;
      } catch {
        // ignore
      }
    }
    return null;
  };

  const ensureVmVncInstalled = async (
    vmName: string,
    username: string = 'useit',
    password: string = '12345678'
  ): Promise<{ vmName: string; installed: boolean; alreadyInstalled: boolean }> => {
    const resolvedVmName = await resolveVmName(vmName);
    if (!resolvedVmName) {
      clearVmCache(vmName);
      throw new Error(`Virtual machine "${normalizeVmNameInput(vmName)}" not found.`);
    }

    const escapedVmName = escapePsSingleQuoted(resolvedVmName);
    const escapedUsername = escapePsSingleQuoted(username || 'useit');
    const escapedPassword = escapePsSingleQuoted(password || '12345678');
    const installerPath = getTightVncInstallerPath();

    // Phase 1: if VNC service already exists in VM, just ensure it's running.
    const ensureExistingScript = [
      "$ErrorActionPreference = 'Stop'",
      `$vmName = '${escapedVmName}'`,
      `$username = '${escapedUsername}'`,
      `$password = '${escapedPassword}'`,
      "$secPassword = ConvertTo-SecureString $password -AsPlainText -Force",
      "$cred = New-Object System.Management.Automation.PSCredential ($username, $secPassword)",
      "$session = New-PSSession -VMName $vmName -Credential $cred -ErrorAction Stop",
      "try {",
      "  $serviceExists = Invoke-Command -Session $session -ScriptBlock {",
      "    $svc = Get-Service -Name 'tvnserver' -ErrorAction SilentlyContinue",
      "    if ($svc) {",
      "      Set-Service -Name 'tvnserver' -StartupType Automatic -ErrorAction SilentlyContinue",
      "      if ($svc.Status -ne 'Running') { Start-Service -Name 'tvnserver' -ErrorAction SilentlyContinue }",
      "      New-NetFirewallRule -DisplayName 'TightVNC Server' -Direction Inbound -LocalPort 5900 -Protocol TCP -Action Allow -ErrorAction SilentlyContinue | Out-Null",
      "      return $true",
      "    }",
      "    return $false",
      "  }",
      "  if ($serviceExists) {",
      "    Write-Output 'vnc_status:already_installed'",
      "    return",
      "  }",
      "  Write-Output 'vnc_status:missing_service'",
      "} finally {",
      "  if ($session) { Remove-PSSession -Session $session -ErrorAction SilentlyContinue }",
      "}",
    ].join('\n');

    let encoded = Buffer.from(ensureExistingScript, 'utf16le').toString('base64');
    let { stdout, stderr } = await execAsync(`powershell -NoProfile -EncodedCommand ${encoded}`);
    if (stderr && !stdout.trim()) {
      throw new Error(stderr.trim());
    }

    const output = stdout.trim().toLowerCase();
    const alreadyInstalled = output.includes('vnc_status:already_installed');
    if (alreadyInstalled) {
      return { vmName: resolvedVmName, installed: false, alreadyInstalled: true };
    }

    // Phase 2: VNC not installed in VM -> require installer and perform install.
    if (!installerPath) {
      throw new Error(
        `TightVNC not installed in VM "${resolvedVmName}" and installer not found (${TIGHT_VNC_INSTALLER_FILENAME}). ` +
          `Please restore installer in frontend/resources/bin.`
      );
    }

    const escapedInstallerPath = escapePsSingleQuoted(installerPath);
    const installScript = [
      "$ErrorActionPreference = 'Stop'",
      `$vmName = '${escapedVmName}'`,
      `$username = '${escapedUsername}'`,
      `$password = '${escapedPassword}'`,
      `$installerPath = '${escapedInstallerPath}'`,
      "if (-not (Test-Path $installerPath)) { throw 'TightVNC installer missing on host: ' + $installerPath }",
      "$secPassword = ConvertTo-SecureString $password -AsPlainText -Force",
      "$cred = New-Object System.Management.Automation.PSCredential ($username, $secPassword)",
      "$session = New-PSSession -VMName $vmName -Credential $cred -ErrorAction Stop",
      "try {",
      "  Invoke-Command -Session $session -ScriptBlock {",
      "    New-Item -Path 'C:\\UseIt\\setup' -ItemType Directory -Force | Out-Null",
      "  }",
      "  Copy-Item -Path $installerPath -Destination 'C:\\UseIt\\setup\\tightvnc.msi' -ToSession $session -Force",
      "  Invoke-Command -Session $session -ScriptBlock {",
      "    $msi = 'C:\\UseIt\\setup\\tightvnc.msi'",
      "    if (-not (Test-Path $msi)) { throw 'Installer copy failed inside VM' }",
      "    $args = '/i \"' + $msi + '\" /quiet /norestart ADDLOCAL=Server SET_USEVNCAUTHENTICATION=1 VALUE_OF_USEVNCAUTHENTICATION=1 SET_PASSWORD=1 VALUE_OF_PASSWORD=12345678 SET_USECONTROLAUTHENTICATION=1 VALUE_OF_USECONTROLAUTHENTICATION=1 SET_CONTROLPASSWORD=1 VALUE_OF_CONTROLPASSWORD=12345678'",
      "    Start-Process 'msiexec.exe' -ArgumentList $args -Wait -NoNewWindow",
      "    Start-Sleep -Seconds 3",
      "    $svc = Get-Service -Name 'tvnserver' -ErrorAction SilentlyContinue",
      "    if (-not $svc) { throw 'TightVNC service not found after installation' }",
      "    Set-Service -Name 'tvnserver' -StartupType Automatic -ErrorAction SilentlyContinue",
      "    if ($svc.Status -ne 'Running') { Start-Service -Name 'tvnserver' -ErrorAction SilentlyContinue }",
      "    New-NetFirewallRule -DisplayName 'TightVNC Server' -Direction Inbound -LocalPort 5900 -Protocol TCP -Action Allow -ErrorAction SilentlyContinue | Out-Null",
      "    Write-Output 'vnc_status:installed'",
      "  }",
      "} finally {",
      "  if ($session) { Remove-PSSession -Session $session -ErrorAction SilentlyContinue }",
      "}",
    ].join('\n');

    encoded = Buffer.from(installScript, 'utf16le').toString('base64');
    ({ stdout, stderr } = await execAsync(`powershell -NoProfile -EncodedCommand ${encoded}`));
    if (stderr && !stdout.trim()) {
      throw new Error(stderr.trim());
    }

    const installOutput = stdout.trim().toLowerCase();
    if (!installOutput.includes('vnc_status:installed')) {
      throw new Error(`Failed to install TightVNC in VM "${resolvedVmName}"`);
    }

    return { vmName: resolvedVmName, installed: true, alreadyInstalled: false };
  };

  // 获取 VM 状态
  ipcMain.removeAllListeners('get-vm-status');
  ipcMain.handle('get-vm-status', async (_event, vmName: string) => {
    try {
      const resolvedVmName = await resolveVmName(vmName);
      if (!resolvedVmName) {
        clearVmCache(vmName);
        return { success: false, error: `Virtual machine "${normalizeVmNameInput(vmName)}" not found.` };
      }

      const escapedVmName = escapePsSingleQuoted(resolvedVmName);
      const psCommand = `powershell -Command "(Get-VM -Name '${escapedVmName}').State"`;
      const { stdout, stderr } = await execAsync(psCommand);
      
      if (stderr && !stdout.trim()) {
        throw new Error(stderr);
      }
      
      const state = stdout.trim();
      return { success: true, state };
    } catch (error: any) {
      handleVmError(normalizeVmNameInput(vmName), error);
      return { success: false, error: error.message };
    }
  });

  // 启动 VM
  ipcMain.removeAllListeners('start-vm');
  ipcMain.handle('start-vm', async (_event, vmName: string) => {
    try {
      const resolvedVmName = await resolveVmName(vmName);
      if (!resolvedVmName) {
        clearVmCache(vmName);
        return { success: false, error: `Virtual machine "${normalizeVmNameInput(vmName)}" not found.` };
      }

      const escapedVmName = escapePsSingleQuoted(resolvedVmName);
      const psCommand = `powershell -Command "Start-VM -Name '${escapedVmName}'"`;
      const { stderr } = await execAsync(psCommand);
      
      if (stderr) {
        throw new Error(stderr);
      }
      
      return { success: true };
    } catch (error: any) {
      handleVmError(normalizeVmNameInput(vmName), error);
      return { success: false, error: error.message };
    }
  });

  // 关闭 / 关机 VM
  ipcMain.removeAllListeners('stop-vm');
  ipcMain.handle('stop-vm', async (_event, vmName: string) => {
    try {
      const resolvedVmName = await resolveVmName(vmName);
      if (!resolvedVmName) {
        clearVmCache(vmName);
        return { success: false, error: `Virtual machine "${normalizeVmNameInput(vmName)}" not found.` };
      }

      const escapedVmName = escapePsSingleQuoted(resolvedVmName);
      // 优先尝试正常关闭，其次强制关闭
      const psCommand = `powershell -Command "Stop-VM -Name '${escapedVmName}' -TurnOff"`;
      const { stderr } = await execAsync(psCommand);
      
      if (stderr) {
        throw new Error(stderr);
      }
      
      return { success: true };
    } catch (error: any) {
      handleVmError(normalizeVmNameInput(vmName), error);
      return { success: false, error: error.message };
    }
  });

  // 删除 VM（包含 Hyper-V 实体和关联硬件文件）
  ipcMain.removeAllListeners('delete-vm');
  ipcMain.handle('delete-vm', async (_event, vmName: string) => {
    try {
      const resolvedVmName = await resolveVmName(vmName);
      if (!resolvedVmName) {
        clearVmCache(vmName);
        return { success: false, error: `Virtual machine "${normalizeVmNameInput(vmName)}" not found.` };
      }

      const escapedVmName = escapePsSingleQuoted(resolvedVmName);
      const psScript = `
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$vmName = '${escapedVmName}'
$vm = Get-VM -Name $vmName -ErrorAction Stop
$vhdPaths = @(
  Get-VMHardDiskDrive -VMName $vmName -ErrorAction SilentlyContinue |
  Select-Object -ExpandProperty Path
)
$configPath = $vm.ConfigurationLocation
$snapshotPath = $vm.SnapshotFileLocation
$smartPagingPath = $vm.SmartPagingFilePath
if ($vm.State -ne 'Off') {
  Stop-VM -Name $vmName -TurnOff -Force -ErrorAction SilentlyContinue | Out-Null
  Start-Sleep -Milliseconds 500
}
Remove-VM -Name $vmName -Force -ErrorAction Stop
foreach ($path in $vhdPaths) {
  if ($path -and (Test-Path $path)) {
    try { Remove-Item -Path $path -Force -ErrorAction SilentlyContinue } catch {}
  }
}
$dirPaths = @($configPath, $snapshotPath, $smartPagingPath) | Where-Object { $_ } | Select-Object -Unique
foreach ($dirPath in $dirPaths) {
  if (Test-Path $dirPath) {
    try { Remove-Item -Path $dirPath -Recurse -Force -ErrorAction SilentlyContinue } catch {}
  }
}
`;
      const encodedCommand = Buffer.from(psScript, 'utf16le').toString('base64');
      await execAsync(`powershell -NoProfile -EncodedCommand ${encodedCommand}`);

      saveConfig({
        [`verifiedVm_${normalizeVmNameInput(vmName)}`]: undefined,
        [`verifiedVm_${resolvedVmName}`]: undefined,
      });
      return { success: true, vmName: resolvedVmName };
    } catch (error: any) {
      handleVmError(normalizeVmNameInput(vmName), error);
      return { success: false, error: error.message };
    }
  });

  // 检测并安装 VM 内 TightVNC（如未安装）
  ipcMain.removeAllListeners('vm-ensure-vnc');
  ipcMain.handle(
    'vm-ensure-vnc',
    async (_event, args: { vmName: string; username?: string; password?: string }) => {
      try {
        if (!args?.vmName) {
          return { success: false, error: 'vmName is required' };
        }
        const result = await ensureVmVncInstalled(args.vmName, args.username, args.password);
        return { success: true, ...result };
      } catch (error: any) {
        handleVmError(normalizeVmNameInput(args?.vmName || ''), error);
        return { success: false, error: error.message || String(error) };
      }
    }
  );

  // 获取 VM 硬件规格
  ipcMain.removeAllListeners('get-vm-specs');
  ipcMain.handle('get-vm-specs', async (_event, vmName: string) => {
    try {
      // 分步获取 VM 信息，避免复杂的 PowerShell 脚本
      const psScript = `
$ErrorActionPreference = 'Stop'
$vm = Get-VM -Name '${vmName}'
$vhd = Get-VMHardDiskDrive -VMName '${vmName}' | Select-Object -First 1 | ForEach-Object { Get-VHD -Path $_.Path -ErrorAction SilentlyContinue }
$result = @{
  ProcessorCount = $vm.ProcessorCount
  MemoryStartup = $vm.MemoryStartup
  MemoryAssigned = if ($vm.MemoryAssigned) { $vm.MemoryAssigned } else { $vm.MemoryStartup }
  MemoryDemand = $vm.MemoryDemand
  DynamicMemoryEnabled = $vm.DynamicMemoryEnabled
  CPUUsage = $vm.CPUUsage
  State = $vm.State.ToString()
  Uptime = if ($vm.Uptime) { $vm.Uptime.ToString() } else { '00:00:00' }
  DiskSizeGB = 0
  DiskUsedGB = 0
}

if ($vhd) {
    $currentVhd = $vhd
    $result.DiskSizeGB = [math]::Round($currentVhd.Size / 1GB, 0)
    
    # Calculate total file size of the VHD chain (handling snapshots)
    $totalFileSize = $currentVhd.FileSize
    $parentPath = $currentVhd.ParentPath
    
    while ($parentPath) {
        try {
            $parentDisk = Get-VHD -Path $parentPath -ErrorAction Stop
            $totalFileSize += $parentDisk.FileSize
            $parentPath = $parentDisk.ParentPath
        } catch {
            $parentPath = $null
        }
    }
    
    $result.DiskUsedGB = [math]::Round($totalFileSize / 1GB, 1)
}

$result | ConvertTo-Json -Compress
`;
      // 将脚本编码为 Base64 以避免引号和换行问题
      const encodedCommand = Buffer.from(psScript, 'utf16le').toString('base64');
      const { stdout, stderr } = await execAsync(`powershell -EncodedCommand ${encodedCommand}`);
      
      if (stderr && !stdout.trim()) {
        return { success: false, error: stderr.trim() };
      }
      
      const output = stdout.trim();
      if (!output) {
        return { success: false, error: 'Empty response from PowerShell' };
      }

      const specs = JSON.parse(output);
      return { 
        success: true, 
        specs: {
          cpuCores: specs.ProcessorCount || 0,
          cpuUsage: specs.CPUUsage || 0,
          memoryMB: Math.round((specs.MemoryStartup || 0) / (1024 * 1024)),
          memoryAssignedMB: Math.round((specs.MemoryAssigned || specs.MemoryStartup || 0) / (1024 * 1024)),
          memoryDemandMB: Math.round((specs.MemoryDemand || 0) / (1024 * 1024)),
          isDynamicMemory: !!specs.DynamicMemoryEnabled,
          state: specs.State || 'Unknown',
          uptime: specs.Uptime || '00:00:00',
          diskSizeGB: specs.DiskSizeGB || 0,
          diskUsedGB: specs.DiskUsedGB || 0,
        }
      };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 设置 VM 硬件规格
  ipcMain.removeAllListeners('set-vm-specs');
  ipcMain.handle('set-vm-specs', async (_event, { vmName, cpuCores, memoryGB, isDynamicMemory }) => {
    try {
      const memoryBytes = memoryGB * 1024 * 1024 * 1024;
      // 动态内存设置：最小 2GB，最大 8GB (或者稍微大于 Startup 以避免错误)
      const minBytes = 2 * 1024 * 1024 * 1024; 
      const maxBytes = 8 * 1024 * 1024 * 1024; 

      const psScript = `
        $ErrorActionPreference = 'Stop'
        $vm = Get-VM -Name '${vmName}'
        
        if ($vm.State -ne 'Off') {
          throw "VM must be stopped to change hardware settings."
        }

        # 设置 CPU
        Set-VMProcessor -VMName '${vmName}' -Count ${cpuCores}

        # 设置内存
        if ('${isDynamicMemory}' -eq 'true') {
           # 启用动态内存
           # 注意：StartupBytes 必须 >= MinimumBytes
           Set-VMMemory -VMName '${vmName}' -DynamicMemoryEnabled $true -StartupBytes ${memoryBytes} -MinimumBytes ${minBytes} -MaximumBytes ${maxBytes} -Priority 50
        } else {
           # 禁用动态内存 (静态)
           Set-VMMemory -VMName '${vmName}' -DynamicMemoryEnabled $false -StartupBytes ${memoryBytes}
        }
      `;
      
      const encodedCommand = Buffer.from(psScript, 'utf16le').toString('base64');
      const { stderr } = await execAsync(`powershell -EncodedCommand ${encodedCommand}`);

      if (stderr) {
        return { success: false, error: stderr };
      }
      return { success: true };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 获取 VM 快照列表（扁平结构，前端负责组装树）
  ipcMain.removeAllListeners('list-vm-snapshots');
  ipcMain.handle('list-vm-snapshots', async (_event, vmName: string) => {
    try {
      const resolvedVmName = await resolveVmName(vmName);
      if (!resolvedVmName) {
        clearVmCache(vmName);
        return { success: false, error: `Virtual machine "${normalizeVmNameInput(vmName)}" not found.` };
      }

      const escapedVmName = escapePsSingleQuoted(resolvedVmName);
      const psScript = `
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$items = Get-VMCheckpoint -VMName '${escapedVmName}' -ErrorAction SilentlyContinue
if (-not $items) {
  '[]'
  return
}
$items |
  Select-Object Id, Name, ParentCheckpointId, CreationTime, CheckpointType |
  ConvertTo-Json -Depth 4 -Compress
`;

      const encodedCommand = Buffer.from(psScript, 'utf16le').toString('base64');
      const { stdout, stderr } = await execAsync(`powershell -NoProfile -EncodedCommand ${encodedCommand}`);
      if (stderr && !stdout.trim()) {
        throw new Error(stderr.trim());
      }

      const raw = stdout.trim();
      const parsed = raw ? JSON.parse(raw) : [];
      const snapshots = Array.isArray(parsed) ? parsed : [parsed];
      return { success: true, snapshots };
    } catch (error: any) {
      handleVmError(normalizeVmNameInput(vmName), error);
      return { success: false, error: error.message };
    }
  });

  // 创建 VM 快照
  ipcMain.removeAllListeners('create-vm-snapshot');
  ipcMain.handle(
    'create-vm-snapshot',
    async (_event, args: { vmName: string; snapshotName: string; saveState: boolean }) => {
      try {
        const resolvedVmName = await resolveVmName(args?.vmName || '');
        if (!resolvedVmName) {
          clearVmCache(args?.vmName || '');
          return { success: false, error: `Virtual machine "${normalizeVmNameInput(args?.vmName || '')}" not found.` };
        }

        const snapshotName = String(args?.snapshotName || '').trim();
        if (!snapshotName) {
          return { success: false, error: 'Snapshot name is required' };
        }

        const escapedVmName = escapePsSingleQuoted(resolvedVmName);
        const escapedSnapshotName = escapePsSingleQuoted(snapshotName);
        const checkpointType = args?.saveState ? 'Standard' : 'Production';

        // Compatibility:
        // 1) Some Hyper-V builds don't support Checkpoint-VM -CheckpointType.
        // 2) Some running VMs can fail Standard checkpoints (pause/resume device errors).
        // Strategy: switch VM checkpoint type via Set-VM, try requested mode first,
        // and if Standard fails, fallback to Production.
        const psScript = `
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$vmName = '${escapedVmName}'
$snapshotName = '${escapedSnapshotName}'
$targetType = '${checkpointType}'
$originalType = (Get-VM -Name $vmName -ErrorAction Stop).CheckpointType
$attemptTypes = @($targetType)
if ($targetType -eq 'Standard') { $attemptTypes += 'Production' }
$lastError = $null
$created = $false
try {
  foreach ($attemptType in $attemptTypes) {
    try {
      Set-VM -Name $vmName -CheckpointType $attemptType -ErrorAction Stop | Out-Null
      Checkpoint-VM -VMName $vmName -SnapshotName $snapshotName -ErrorAction Stop | Out-Null
      $created = $true
      break
    } catch {
      $lastError = $_
      continue
    }
  }
  if (-not $created) {
    throw $lastError
  }
} finally {
  if ($originalType) {
    try {
      Set-VM -Name $vmName -CheckpointType $originalType -ErrorAction Stop | Out-Null
    } catch {
      # ignore restore failures
    }
  }
}
`;
        const encodedCommand = Buffer.from(psScript, 'utf16le').toString('base64');
        const psCommand = `powershell -NoProfile -EncodedCommand ${encodedCommand}`;
        await execAsync(psCommand);

        return { success: true };
      } catch (error: any) {
        handleVmError(normalizeVmNameInput(args?.vmName || ''), error);
        return { success: false, error: error.message };
      }
    }
  );

  // 恢复 VM 到指定快照
  ipcMain.removeAllListeners('restore-vm-snapshot');
  ipcMain.handle(
    'restore-vm-snapshot',
    async (_event, args: { vmName: string; snapshotId: string }) => {
      try {
        const resolvedVmName = await resolveVmName(args?.vmName || '');
        if (!resolvedVmName) {
          clearVmCache(args?.vmName || '');
          return { success: false, error: `Virtual machine "${normalizeVmNameInput(args?.vmName || '')}" not found.` };
        }

        const snapshotId = String(args?.snapshotId || '').trim();
        if (!snapshotId) {
          return { success: false, error: 'Snapshot id is required' };
        }

        const escapedVmName = escapePsSingleQuoted(resolvedVmName);
        const escapedSnapshotId = escapePsSingleQuoted(snapshotId);
        const psScript = `
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$vmName = '${escapedVmName}'
$snapshotId = '${escapedSnapshotId}'
$checkpoint = $null
try {
  $guid = [Guid]$snapshotId
  $checkpoint = Get-VMCheckpoint -VMName $vmName -ErrorAction Stop | Where-Object { $_.Id -eq $guid } | Select-Object -First 1
} catch {
  # snapshotId may not parse as Guid on some environments
}
if (-not $checkpoint) {
  $checkpoint = Get-VMCheckpoint -VMName $vmName -ErrorAction Stop | Where-Object {
    ($_.Id -as [string]) -eq $snapshotId -or $_.Name -eq $snapshotId
  } | Select-Object -First 1
}
if (-not $checkpoint) {
  throw "Snapshot not found: $snapshotId"
}
Restore-VMCheckpoint -VMCheckpoint $checkpoint -Confirm:$false -ErrorAction Stop | Out-Null
`;
        const encodedCommand = Buffer.from(psScript, 'utf16le').toString('base64');
        await execAsync(`powershell -NoProfile -EncodedCommand ${encodedCommand}`);

        return { success: true };
      } catch (error: any) {
        handleVmError(normalizeVmNameInput(args?.vmName || ''), error);
        return { success: false, error: error.message };
      }
    }
  );

  // 修复 Hyper-V 权限 - 将当前用户添加到 Hyper-V Administrators 组
  ipcMain.removeAllListeners('fix-hyperv-permission');
  ipcMain.handle('fix-hyperv-permission', async () => {
    try {
      // 使用 runas 以管理员权限执行，会弹出 UAC 提示
      const psScript = `
        $group = 'Hyper-V Administrators'
        $user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
        Add-LocalGroupMember -Group $group -Member $user -ErrorAction Stop
      `;
      // 将脚本编码为 Base64 以避免引号问题
      const encodedCommand = Buffer.from(psScript, 'utf16le').toString('base64');
      
      const { spawn } = require('child_process');
      
      return new Promise((resolve) => {
        // 使用 Start-Process 以管理员权限运行
        const proc = spawn('powershell', [
          '-Command',
          `Start-Process powershell -Verb RunAs -Wait -ArgumentList '-EncodedCommand','${encodedCommand}'`
        ], { shell: true });
        
        proc.on('close', (code: number) => {
          if (code === 0) {
            resolve({ success: true });
          } else {
            resolve({ success: false, error: 'User cancelled or operation failed' });
          }
        });
        
        proc.on('error', (err: Error) => {
          resolve({ success: false, error: err.message });
        });
      });
    } catch (error: any) {
      console.error('Failed to fix permission:', error);
      return { success: false, error: error.message };
    }
  });

  // ==================== VM 安装相关 IPC ====================
  
  // 设置 vmInstaller 的窗口引用
  vmInstaller.setWindow(win);

  // 环境检查
  ipcMain.removeAllListeners('vm-check-environment');
  ipcMain.handle('vm-check-environment', async (_event, installDir?: string) => {
    try {
      const result = await vmInstaller.checkEnvironment(installDir);
      return { success: true, data: result };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 启用 Hyper-V
  ipcMain.removeAllListeners('vm-enable-hyperv');
  ipcMain.handle('vm-enable-hyperv', async () => {
    try {
      const result = await vmInstaller.enableHyperV();
      return { success: result.success, needsReboot: result.needsReboot, error: result.error };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 选择 ISO 文件
  ipcMain.removeAllListeners('vm-select-iso');
  ipcMain.handle('vm-select-iso', async () => {
    try {
      const result = await dialog.showOpenDialog(win, {
        title: '选择 Windows ISO 文件',
        filters: [
          { name: 'ISO Files', extensions: ['iso'] },
          { name: 'All Files', extensions: ['*'] },
        ],
        properties: ['openFile'],
      });

      if (result.canceled || result.filePaths.length === 0) {
        return { success: false, canceled: true };
      }

      return { success: true, path: result.filePaths[0] };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 选择 VM 安装目录
  ipcMain.removeAllListeners('vm-select-install-dir');
  ipcMain.handle('vm-select-install-dir', async () => {
    try {
      const result = await dialog.showOpenDialog(win, {
        title: '选择虚拟机安装目录',
        properties: ['openDirectory', 'createDirectory'],
        defaultPath: 'C:\\VMs',
      });

      if (result.canceled || result.filePaths.length === 0) {
        return { success: false, canceled: true };
      }

      return { success: true, path: result.filePaths[0] };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 选择要恢复的 VM 根目录
  ipcMain.removeAllListeners('vm-select-restore-dir');
  ipcMain.handle('vm-select-restore-dir', async () => {
    try {
      const result = await dialog.showOpenDialog(win, {
        title: '选择要恢复的 VM 文件夹',
        properties: ['openDirectory'],
        defaultPath: 'C:\\VMs',
      });

      if (result.canceled || result.filePaths.length === 0) {
        return { success: false, canceled: true };
      }

      return { success: true, path: result.filePaths[0] };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 选择 VM 导出目录
  ipcMain.removeAllListeners('vm-select-export-dir');
  ipcMain.handle('vm-select-export-dir', async () => {
    try {
      const result = await dialog.showOpenDialog(win, {
        title: '选择 VM 导出目录',
        properties: ['openDirectory', 'createDirectory'],
        defaultPath: 'C:\\VMs',
      });

      if (result.canceled || result.filePaths.length === 0) {
        return { success: false, canceled: true };
      }

      return { success: true, path: result.filePaths[0] };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 选择要复制到工作区的文件（多选）
  ipcMain.removeAllListeners('vm-validate-iso');
  ipcMain.handle('vm-validate-iso', async (_event, isoPath: string) => {
    try {
      const result = await vmInstaller.validateIso(isoPath);
      return { success: result.valid, error: result.error };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 开始安装 VM
  ipcMain.removeAllListeners('vm-install');
  ipcMain.handle('vm-install', async (_event, config: {
    vmName?: string;
    isoPath: string;
    installDir?: string;
    memorySizeGB?: number;
    cpuCount?: number;
    diskSizeGB?: number;
  }) => {
    try {
      const result = await vmInstaller.install(config);
      
      // 安装成功后，自动更新本地配置缓存，避免再次检查
      if (result.success && config.vmName) {
        const cacheKey = `verifiedVm_${config.vmName}`;
        saveConfig({ [cacheKey]: config.vmName });
      }
      
      return result;
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 从已有 VM 文件夹恢复（导入）
  ipcMain.removeAllListeners('vm-restore-from-folder');
  ipcMain.handle('vm-restore-from-folder', async (_event, config: {
    vmName?: string;
    folderPath: string;
  }) => {
    try {
      const folderPath = String(config?.folderPath || '').trim();
      if (!folderPath) {
        return { success: false, error: 'VM folder path is required' };
      }
      if (!fs.existsSync(folderPath) || !fs.statSync(folderPath).isDirectory()) {
        return { success: false, error: 'Selected VM folder does not exist' };
      }

      const requestedVmName = String(config?.vmName || '').trim();
      const escapedFolderPath = escapePsSingleQuoted(folderPath);
      const escapedRequestedVmName = escapePsSingleQuoted(requestedVmName);
      const psScript = `
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$folderPath = '${escapedFolderPath}'
$requestedVmName = '${escapedRequestedVmName}'
$vmName = $null
$restoreMode = 'unknown'
$targetVmName = if ($requestedVmName) { $requestedVmName } else { (Split-Path -Leaf $folderPath) }
if (-not $targetVmName) { $targetVmName = 'UseIt-Dev-VM-14' }
if ($requestedVmName) {
  $existing = Get-VM -Name $requestedVmName -ErrorAction SilentlyContinue
  if ($existing) {
    $vmName = $existing.Name
  }
}
if (-not $vmName) {
  $vmcx = Get-ChildItem -Path $folderPath -Filter *.vmcx -File -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($vmcx) {
    try {
      $imported = Import-VM -Path $vmcx.FullName -Register -ErrorAction Stop
    } catch {
      $importErr = $_.Exception.Message
      if ($importErr -match 'Access is denied|0x80070005') {
        # Fallback for exported folders with restricted ACL:
        # import by copy into an internal managed location.
        $safeName = ($targetVmName -replace '[^a-zA-Z0-9-_]','_')
        if (-not $safeName) { $safeName = 'UseIt_Imported_VM' }
        $importRoot = Join-Path $env:ProgramData ('UseIt\\ImportedVMs\\' + $safeName)
        $vmPath = Join-Path $importRoot 'Virtual Machines'
        $vhdPath = Join-Path $importRoot 'Virtual Hard Disks'
        $snapPath = Join-Path $importRoot 'Snapshots'
        New-Item -Path $vmPath -ItemType Directory -Force | Out-Null
        New-Item -Path $vhdPath -ItemType Directory -Force | Out-Null
        New-Item -Path $snapPath -ItemType Directory -Force | Out-Null
        $imported = Import-VM -Path $vmcx.FullName -Copy -GenerateNewId -VirtualMachinePath $vmPath -VhdDestinationPath $vhdPath -SnapshotFilePath $snapPath -ErrorAction Stop
      } else {
        throw
      }
    }
    $vmName = $imported.Name
    $restoreMode = 'import'
    if ($requestedVmName -and $requestedVmName -ne $vmName) {
      Rename-VM -Name $vmName -NewName $requestedVmName -ErrorAction Stop
      $vmName = $requestedVmName
    }
  } else {
    # fallback: restore from plain VM folder by attaching existing disk chain leaf
    $allDisks = Get-ChildItem -Path $folderPath -File -Recurse -ErrorAction SilentlyContinue |
      Where-Object { $_.Extension.ToLower() -in '.avhdx', '.vhdx', '.vhd' }
    $disk = $null
    if ($allDisks) {
      $parentPathSet = @{}
      foreach ($candidate in $allDisks) {
        try {
          $vhdInfo = Get-VHD -Path $candidate.FullName -ErrorAction Stop
          if ($vhdInfo.ParentPath) {
            $parentPathSet[$vhdInfo.ParentPath.ToLower()] = $true
          }
        } catch {
          # ignore unreadable disk metadata and continue
        }
      }
      $leafCandidates = $allDisks | Where-Object { -not $parentPathSet.ContainsKey($_.FullName.ToLower()) }
      if ($leafCandidates -and $leafCandidates.Count -gt 0) {
        $disk = $leafCandidates | Sort-Object LastWriteTime -Descending | Select-Object -First 1
      } else {
        $disk = $allDisks | Sort-Object LastWriteTime -Descending | Select-Object -First 1
      }
    }
    if (-not $disk) {
      throw 'No VM config (.vmcx) or disk (.avhdx/.vhdx/.vhd) found in selected folder.'
    }
    $existingTarget = Get-VM -Name $targetVmName -ErrorAction SilentlyContinue
    if ($existingTarget) {
      $vmName = $existingTarget.Name
      $restoreMode = 'disk_fallback'
    } else {
      New-VM -Name $targetVmName -Generation 2 -MemoryStartupBytes 4GB -NoVHD -ErrorAction Stop | Out-Null
      Add-VMHardDiskDrive -VMName $targetVmName -Path $disk.FullName -ErrorAction Stop | Out-Null
      $hdd = Get-VMHardDiskDrive -VMName $targetVmName | Select-Object -First 1
      if ($hdd) {
        Set-VMFirmware -VMName $targetVmName -FirstBootDevice $hdd -EnableSecureBoot Off -ErrorAction SilentlyContinue | Out-Null
      }
      Set-VM -Name $targetVmName -CheckpointType Standard -ErrorAction SilentlyContinue | Out-Null
      $switch = Get-VMSwitch | Where-Object { $_.SwitchType -eq 'External' } | Select-Object -First 1
      if (-not $switch) {
        $switch = Get-VMSwitch | Where-Object { $_.Name -eq 'Default Switch' } | Select-Object -First 1
      }
      if (-not $switch) {
        $switch = Get-VMSwitch | Select-Object -First 1
      }
      if ($switch) {
        Connect-VMNetworkAdapter -VMName $targetVmName -SwitchName $switch.Name -ErrorAction SilentlyContinue | Out-Null
      }
      $vmName = $targetVmName
      $restoreMode = 'disk_fallback'
    }
  }
}
$checkpointCount = 0
try {
  $checkpointCount = (Get-VMCheckpoint -VMName $vmName -ErrorAction SilentlyContinue | Measure-Object).Count
} catch {
  $checkpointCount = 0
}
[PSCustomObject]@{
  vmName = $vmName
  checkpointCount = [int]$checkpointCount
  restoreMode = $restoreMode
} | ConvertTo-Json -Compress
`;
      const os = require('os');
      const tempScriptPath = path.join(os.tmpdir(), `useit_vm_restore_${Date.now()}.ps1`);
      let stdout = '';
      try {
        fs.writeFileSync(tempScriptPath, psScript, 'utf8');
        const execResult = await execAsync(
          `powershell -NoProfile -ExecutionPolicy Bypass -File "${tempScriptPath}"`
        );
        stdout = String(execResult?.stdout || '');
      } finally {
        try {
          if (fs.existsSync(tempScriptPath)) fs.unlinkSync(tempScriptPath);
        } catch {
          // ignore cleanup failure
        }
      }
      const payloadRaw = String(stdout || '').trim();
      const parsed = payloadRaw ? JSON.parse(payloadRaw) : {};
      const importedVmName = String(parsed?.vmName || requestedVmName || '').trim();
      const checkpointCount = Number(parsed?.checkpointCount || 0);
      const restoreMode = String(parsed?.restoreMode || 'unknown');
      if (!importedVmName) {
        return { success: false, error: 'Failed to resolve restored VM name' };
      }

      const cacheKey = `verifiedVm_${importedVmName}`;
      saveConfig({ [cacheKey]: importedVmName });
      return { success: true, vmName: importedVmName, checkpointCount, restoreMode };
    } catch (error: any) {
      const raw = String(error?.stderr || error?.message || '');
      const psErrors = Array.from(raw.matchAll(/<S S="Error">([^<]+)<\/S>/g)).map((m) =>
        m[1].replace(/_x000D__x000A_/g, '\n').trim()
      );
      const readable = psErrors.find(
        (line) =>
          line &&
          !/^At line:/i.test(line) &&
          !/^\+ /.test(line) &&
          !/^CategoryInfo/i.test(line) &&
          !/^FullyQualifiedErrorId/i.test(line)
      );
      return { success: false, error: readable || raw || 'Failed to restore VM from folder' };
    }
  });

  // 导出 VM 到指定目录（Hyper-V export，包含 vmcx 元数据）
  ipcMain.removeAllListeners('vm-export-to-folder');
  ipcMain.handle('vm-export-to-folder', async (_event, config: { vmName: string; exportDir: string }) => {
    try {
      const resolvedVmName = await resolveVmName(String(config?.vmName || ''));
      if (!resolvedVmName) {
        clearVmCache(config?.vmName || '');
        return { success: false, error: `Virtual machine "${normalizeVmNameInput(config?.vmName || '')}" not found.` };
      }
      const exportDir = String(config?.exportDir || '').trim();
      if (!exportDir) {
        return { success: false, error: 'Export directory is required' };
      }

      const escapedVmName = escapePsSingleQuoted(resolvedVmName);
      const escapedExportDir = escapePsSingleQuoted(exportDir);
      const psScript = `
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$vmName = '${escapedVmName}'
$exportDir = '${escapedExportDir}'
if (-not (Test-Path $exportDir)) {
  New-Item -Path $exportDir -ItemType Directory -Force | Out-Null
}
$vm = Get-VM -Name $vmName -ErrorAction Stop
$wasRunning = $vm.State -eq 'Running'
$stoppedByUs = $false
$exported = $false
$lastError = $null
try {
  try {
    Export-VM -Name $vmName -Path $exportDir -ErrorAction Stop | Out-Null
    $exported = $true
  } catch {
    $lastError = $_
    # Some hosts fail export due to live checkpoint/resume device issues.
    # Fallback: stop VM and retry export.
    if ($wasRunning) {
      Stop-VM -Name $vmName -TurnOff -Force -ErrorAction SilentlyContinue | Out-Null
      $stoppedByUs = $true
      Start-Sleep -Milliseconds 800
      Export-VM -Name $vmName -Path $exportDir -ErrorAction Stop | Out-Null
      $exported = $true
    } else {
      throw
    }
  }
  if (-not $exported -and $lastError) {
    throw $lastError
  }
} finally {
  if ($wasRunning -and $stoppedByUs) {
    try {
      Start-VM -Name $vmName -ErrorAction SilentlyContinue | Out-Null
    } catch {
      # ignore restart failure after export
    }
  }
}
[PSCustomObject]@{
  vmName = $vmName
  exportPath = $exportDir
} | ConvertTo-Json -Compress
`;
      const encodedCommand = Buffer.from(psScript, 'utf16le').toString('base64');
      const { stdout } = await execAsync(`powershell -NoProfile -EncodedCommand ${encodedCommand}`);
      const payloadRaw = String(stdout || '').trim();
      const parsed = payloadRaw ? JSON.parse(payloadRaw) : {};
      return {
        success: true,
        vmName: String(parsed?.vmName || resolvedVmName),
        exportPath: String(parsed?.exportPath || exportDir),
      };
    } catch (error: any) {
      const raw = String(error?.stderr || error?.message || '');
      const psErrors = Array.from(raw.matchAll(/<S S="Error">([^<]+)<\/S>/g)).map((m) =>
        m[1].replace(/_x000D__x000A_/g, '\n').trim()
      );
      const readable = psErrors.find(
        (line) =>
          line &&
          !/^At line:/i.test(line) &&
          !/^\+ /.test(line) &&
          !/^CategoryInfo/i.test(line) &&
          !/^FullyQualifiedErrorId/i.test(line)
      );
      return { success: false, error: readable || raw || 'Failed to export VM' };
    }
  });

  // 取消安装
  ipcMain.removeAllListeners('vm-install-cancel');
  ipcMain.handle('vm-install-cancel', async () => {
    vmInstaller.cancel();
    return { success: true };
  });

  // ==================== 服务部署 API ====================
  
  // 设置 serviceDeployer 的窗口引用
  serviceDeployer.setWindow(win);

  // 检查服务文件是否存在
  ipcMain.removeAllListeners('service-has-files');
  ipcMain.handle('service-has-files', async () => {
    return { success: true, hasFiles: serviceDeployer.hasServiceFiles() };
  });

  // 获取本地服务版本
  ipcMain.removeAllListeners('service-get-local-version');
  ipcMain.handle('service-get-local-version', async () => {
    return { success: true, version: serviceDeployer.getLocalVersion() };
  });

  // 部署服务到 VM
  ipcMain.removeAllListeners('service-deploy');
  ipcMain.handle('service-deploy', async (_event, { vmName, username, password }: {
    vmName: string;
    username?: string;
    password?: string;
  }) => {
    try {
      const result = await serviceDeployer.deploy(vmName, username, password);
      return result;
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 检查服务状态
  ipcMain.removeAllListeners('service-check-status');
  ipcMain.handle('service-check-status', async (_event, { vmName, serviceKey, username, password }: {
    vmName: string;
    serviceKey: string;
    username?: string;
    password?: string;
  }) => {
    try {
      const status = await serviceDeployer.checkServiceStatus(
        vmName,
        username || 'useit',
        password || '12345678',
        serviceKey
      );
      return { success: true, status };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 停止服务
  ipcMain.removeAllListeners('service-stop');
  ipcMain.handle('service-stop', async (_event, { vmName, username, password }: {
    vmName: string;
    username?: string;
    password?: string;
  }) => {
    try {
      const result = await serviceDeployer.stopServices(vmName, username, password);
      return result;
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 重启服务
  ipcMain.removeAllListeners('service-restart');
  ipcMain.handle('service-restart', async (_event, { vmName, username, password }: {
    vmName: string;
    username?: string;
    password?: string;
  }) => {
    try {
      const result = await serviceDeployer.restartServices(vmName, username, password);
      return result;
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // ==================== VM 共享文件夹 API ====================
  // 挂载 projects 父目录到 VM 的 Z: 盘（一次挂载，切换 project 零延迟）

  ipcMain.removeAllListeners('vm-share-ensure');
  ipcMain.handle('vm-share-ensure', async (_event, config: {
    vmName: string;
    username?: string;
    password?: string;
    projectsRootPath: string;
  }) => {
    try {
      return await vmShareManager.ensureShared({
        vmName: config.vmName,
        username: config.username || 'useit',
        password: config.password || '12345678',
        projectsRootPath: config.projectsRootPath,
      });
    } catch (error: any) {
      return { success: false, driveLetter: 'Z', error: error.message };
    }
  });

  ipcMain.removeAllListeners('vm-share-health');
  ipcMain.handle('vm-share-health', async (_event, config: {
    vmName: string;
    username?: string;
    password?: string;
  }) => {
    try {
      const status = await vmShareManager.checkHealth({
        vmName: config.vmName,
        username: config.username || 'useit',
        password: config.password || '12345678',
      });
      return { success: true, ...status };
    } catch (error: any) {
      return { success: false, healthy: false, error: error.message };
    }
  });

  ipcMain.removeAllListeners('vm-share-teardown');
  ipcMain.handle('vm-share-teardown', async (_event, config: {
    vmName: string;
    username?: string;
    password?: string;
  }) => {
    try {
      await vmShareManager.teardown({
        vmName: config.vmName,
        username: config.username || 'useit',
        password: config.password || '12345678',
      });
      return { success: true };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  ipcMain.removeAllListeners('vm-share-get-vm-path');
  ipcMain.handle('vm-share-get-vm-path', async (_event, config: {
    projectName: string;
  }) => {
    return { success: true, vmPath: vmShareManager.getVmProjectPath(config.projectName) };
  });

  // ==================== 文件系统 API ====================
  
  // Computer pool singleton — read-only API exposed to the renderer.
  // (Session-binding / queueing IPC was removed in P4.)
  const computerPoolManager = getComputerPoolManager();

  ipcMain.removeAllListeners('computer-pool-get');
  ipcMain.handle('computer-pool-get', async () => {
    try {
      console.log('[IPC] computer-pool-get called');
      const pool = await computerPoolManager.getComputerPool();
      console.log('[IPC] computer-pool-get result:', {
        computersCount: pool?.computers?.length,
        state: pool?.state
      });
      return { success: true, pool };
    } catch (error: any) {
      console.error('[IPC] computer-pool-get error:', error);
      return { success: false, error: error.message };
    }
  });

  // 获取单个电脑配置
  ipcMain.removeAllListeners('computer-pool-get-computer');
  ipcMain.handle('computer-pool-get-computer', async (_event, name: string) => {
    try {
      const computer = computerPoolManager.getComputer(name);
      return { success: true, computer };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 检查电脑状态
  ipcMain.removeAllListeners('computer-pool-check-status');
  ipcMain.handle('computer-pool-check-status', async (_event, name: string) => {
    try {
      const { status, resolvedHost } = await computerPoolManager.checkComputerStatus(name);
      return { success: true, status, resolvedHost };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 获取电脑的 Local Engine URL
  ipcMain.removeAllListeners('computer-pool-get-local-engine-url');
  ipcMain.handle('computer-pool-get-local-engine-url', async (_event, name: string) => {
    try {
      const url = await computerPoolManager.getLocalEngineUrl(name);
      return { success: true, url };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 获取上次使用的电脑
  ipcMain.removeAllListeners('computer-pool-get-last-used');
  ipcMain.handle('computer-pool-get-last-used', async () => {
    try {
      const computer = computerPoolManager.getLastUsedComputer();
      return { success: true, computer };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 设置上次使用的电脑
  ipcMain.removeAllListeners('computer-pool-set-last-used');
  ipcMain.handle('computer-pool-set-last-used', async (_event, name: string) => {
    try {
      computerPoolManager.setLastUsedComputer(name);
      return { success: true };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 绑定 Session 到电脑
  ipcMain.removeAllListeners('computer-pool-open-config');
  ipcMain.handle('computer-pool-open-config', async () => {
    try {
      computerPoolManager.openConfigFile();
      return { success: true };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });

  // 重新加载配置
  ipcMain.removeAllListeners('computer-pool-reload-config');
  ipcMain.handle('computer-pool-reload-config', async () => {
    try {
      computerPoolManager.reloadConfig();
      return { success: true };
    } catch (error: any) {
      return { success: false, error: error.message };
    }
  });



}
// ^^^ closes function createWindow() — IPC handlers above are registered
// inside createWindow() because the original code put them there.

// ==================== 启动主窗口 + 应用生命周期 ====================

app.whenReady().then(() => {
  createWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

// 单实例锁（Windows / Linux）— 简化版，没有 OAuth 协议处理
const gotTheLock = app.requestSingleInstanceLock();
if (!gotTheLock) {
  app.quit();
  process.exit(0);
}
app.on('second-instance', () => {
  const windows = BrowserWindow.getAllWindows();
  if (windows.length > 0) {
    if (windows[0].isMinimized()) windows[0].restore();
    windows[0].focus();
  }
});

// 确保退出前停掉本地服务
let __stoppingServices = false;
app.on('before-quit', (e) => {
  if (__stoppingServices) return;
  __stoppingServices = true;
  e.preventDefault();
  Promise.allSettled([
    stopLocalEngine(),
    Promise.resolve().then(() => vncProxy.stop()),
  ])
    .then((results) => {
      const rejected = results.filter(
        (r): r is PromiseRejectedResult => r.status === 'rejected',
      );
      for (const r of rejected) {
        console.warn('[Services] stop failed:', r.reason);
      }
    })
    .finally(() => app.quit());
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
