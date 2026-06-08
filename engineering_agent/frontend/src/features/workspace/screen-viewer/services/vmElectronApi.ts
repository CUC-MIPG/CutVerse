// Thin wrapper around window.electron VM-related APIs

export interface VmSpecs {
  cpuCores: number;
  cpuUsage: number;
  memoryMB: number;
  memoryAssignedMB: number;
  memoryDemandMB: number;
  isDynamicMemory: boolean;
  state: string;
  uptime: string;
  diskSizeGB: number;
  diskUsedGB: number;
}

export interface VmExistsResult {
  exists: boolean;
  vmName: string | null;
}

export interface EnsureVmVncResult {
  vmName: string;
  installed: boolean;
  alreadyInstalled: boolean;
}

export interface VmSnapshotRecord {
  Id: string;
  Name: string;
  ParentCheckpointId?: string;
  CreationTime?: string;
  CheckpointType?: string;
}

// VM 安装相关类型
export interface VmInstallProgress {
  step: string;
  stepIndex: number;
  totalSteps: number;
  percent: number;
  message: string;
  error?: string;
}

export interface EnvironmentCheckResult {
  hyperVEnabled: boolean;
  hyperVInstalled: boolean;
  isAdmin: boolean;
  windowsVersion: string;
  isProOrEnterprise: boolean;
  freeSpaceGB: number;
  hasSufficientSpace: boolean;
  errors: string[];
}

export interface VmInstallConfig {
  vmName?: string;
  isoPath: string;
  installDir?: string;  // 安装目录
  memorySizeGB?: number;
  cpuCount?: number;
  diskSizeGB?: number;
}

// NOTE: The global `Window['electron']` surface lives in
// `frontend/types/electron.d.ts` (single source of truth). This file used
// to redeclare a duplicate, narrower shape which silently won the
// declaration-merge race; removed in P4 so vm-share / service-deploy / etc.
// methods are typed correctly here.

const ensureElectron = () => {
  if (!window.electron) {
    throw new Error('This feature requires the desktop app');
  }
};

// 环境检查 API
export async function checkHyperVEnabled(): Promise<boolean> {
  ensureElectron();
  if (!window.electron?.checkHyperVEnabled) {
    throw new Error('checkHyperVEnabled not available');
  }
  return window.electron.checkHyperVEnabled();
}

export async function checkVmExists(vmNamePattern: string): Promise<VmExistsResult> {
  ensureElectron();
  if (!window.electron?.checkVmExists) {
    throw new Error('checkVmExists not available');
  }
  return window.electron.checkVmExists(vmNamePattern);
}

// VM 管理 API
export async function getVmStatus(vmName: string): Promise<string> {
  ensureElectron();
  if (!window.electron?.getVmStatus) {
    throw new Error('getVmStatus not available');
  }
  const response = await window.electron.getVmStatus(vmName);
  const payload = response as any;
  if (payload && typeof payload === 'object' && 'success' in payload) {
    if (!payload.success) {
      throw new Error(payload.error || 'getVmStatus failed');
    }
    return String(payload.state || '');
  }
  return String(payload || '');
}

export async function startVm(vmName: string): Promise<void> {
  ensureElectron();
  if (!window.electron?.startVm) {
    throw new Error('startVm not available');
  }
  const response = await window.electron.startVm(vmName);
  const payload = response as any;
  if (payload && typeof payload === 'object' && 'success' in payload && !payload.success) {
    throw new Error(payload.error || 'startVm failed');
  }
}

export async function getVmIp(vmName: string): Promise<string> {
  ensureElectron();
  if (!window.electron?.getVmIp) {
    throw new Error('getVmIp not available');
  }
  const response = await window.electron.getVmIp(vmName);
  const payload = response as any;
  if (payload && typeof payload === 'object' && 'success' in payload) {
    if (!payload.success) {
      throw new Error(payload.error || 'getVmIp failed');
    }
    return String(payload.ip || '');
  }
  return String(payload || '');
}

export async function stopVm(vmName: string): Promise<void> {
  ensureElectron();
  if (!window.electron?.stopVm) {
    throw new Error('stopVm not available');
  }
  const response = await window.electron.stopVm(vmName);
  const payload = response as any;
  if (payload && typeof payload === 'object' && 'success' in payload && !payload.success) {
    throw new Error(payload.error || 'stopVm failed');
  }
}

export async function deleteVm(vmName: string): Promise<void> {
  ensureElectron();
  if (!window.electron?.deleteVm) {
    throw new Error('deleteVm not available');
  }
  const response = await window.electron.deleteVm(vmName);
  const payload = response as any;
  if (payload && typeof payload === 'object' && 'success' in payload && !payload.success) {
    throw new Error(payload.error || 'deleteVm failed');
  }
}

export async function vmSelectExportDir(): Promise<{ path: string | null; canceled: boolean }> {
  ensureElectron();
  if (!window.electron?.vmSelectExportDir) {
    throw new Error('vmSelectExportDir not available');
  }
  return window.electron.vmSelectExportDir();
}

export async function vmExportToFolder(config: { vmName: string; exportDir: string }): Promise<{
  success: boolean;
  error?: string;
  vmName?: string;
  exportPath?: string;
}> {
  ensureElectron();
  if (!window.electron?.vmExportToFolder) {
    throw new Error('vmExportToFolder not available');
  }
  return window.electron.vmExportToFolder(config);
}

export async function ensureVmVnc(args: {
  vmName: string;
  username?: string;
  password?: string;
}): Promise<EnsureVmVncResult> {
  ensureElectron();
  if (!window.electron?.ensureVmVnc) {
    throw new Error('ensureVmVnc not available');
  }
  const response = await window.electron.ensureVmVnc(args);
  const payload = response as any;
  if (payload && typeof payload === 'object' && 'success' in payload) {
    if (!payload.success) {
      throw new Error(payload.error || 'ensureVmVnc failed');
    }
    return {
      vmName: String(payload.vmName || args.vmName),
      installed: !!payload.installed,
      alreadyInstalled: !!payload.alreadyInstalled,
    };
  }
  return payload as EnsureVmVncResult;
}

export async function fixHyperVPermission(): Promise<void> {
  ensureElectron();
  if (!window.electron?.fixHyperVPermission) {
    throw new Error('fixHyperVPermission not available');
  }
  return window.electron.fixHyperVPermission();
}

export async function getVmSpecs(vmName: string): Promise<VmSpecs> {
  ensureElectron();
  if (!window.electron?.getVmSpecs) {
    throw new Error('getVmSpecs not available');
  }
  return window.electron.getVmSpecs(vmName);
}

export async function setVmSpecs(config: { vmName: string; cpuCores: number; memoryGB: number; isDynamicMemory: boolean }): Promise<void> {
  ensureElectron();
  if (!window.electron?.setVmSpecs) {
    throw new Error('setVmSpecs not available');
  }
  return window.electron.setVmSpecs(config);
}

export async function listVmSnapshots(vmName: string): Promise<VmSnapshotRecord[]> {
  ensureElectron();
  if (!window.electron?.listVmSnapshots) {
    throw new Error('listVmSnapshots not available');
  }
  return window.electron.listVmSnapshots(vmName);
}

export async function createVmSnapshot(args: { vmName: string; snapshotName: string; saveState: boolean }): Promise<void> {
  ensureElectron();
  if (!window.electron?.createVmSnapshot) {
    throw new Error('createVmSnapshot not available');
  }
  return window.electron.createVmSnapshot(args);
}

export async function restoreVmSnapshot(args: { vmName: string; snapshotId: string }): Promise<void> {
  ensureElectron();
  if (!window.electron?.restoreVmSnapshot) {
    throw new Error('restoreVmSnapshot not available');
  }
  return window.electron.restoreVmSnapshot(args);
}

// ==================== VM 安装 API ====================

export async function vmCheckEnvironment(installDir?: string): Promise<EnvironmentCheckResult> {
  ensureElectron();
  if (!window.electron?.vmCheckEnvironment) {
    throw new Error('vmCheckEnvironment not available');
  }
  const response = await window.electron.vmCheckEnvironment(installDir);
  if (response && typeof response === 'object' && 'success' in response) {
    if (!response.success) {
      throw new Error(response.error || 'vmCheckEnvironment failed');
    }
    if (response.data) {
      return response.data as EnvironmentCheckResult;
    }
  }
  return response as EnvironmentCheckResult;
}

export async function vmEnableHyperV(): Promise<{ success: boolean; needsReboot: boolean }> {
  ensureElectron();
  if (!window.electron?.vmEnableHyperV) {
    throw new Error('vmEnableHyperV not available');
  }
  return window.electron.vmEnableHyperV();
}

export async function vmSelectIso(): Promise<{ path: string | null; canceled: boolean }> {
  ensureElectron();
  if (!window.electron?.vmSelectIso) {
    throw new Error('vmSelectIso not available');
  }
  return window.electron.vmSelectIso();
}

export async function vmSelectInstallDir(): Promise<{ path: string | null; canceled: boolean }> {
  ensureElectron();
  if (!window.electron?.vmSelectInstallDir) {
    throw new Error('vmSelectInstallDir not available');
  }
  return window.electron.vmSelectInstallDir();
}

export async function vmSelectRestoreDir(): Promise<{ path: string | null; canceled: boolean }> {
  ensureElectron();
  if (!window.electron?.vmSelectRestoreDir) {
    throw new Error('vmSelectRestoreDir not available');
  }
  return window.electron.vmSelectRestoreDir();
}

export async function vmValidateIso(isoPath: string): Promise<{ valid: boolean; error?: string }> {
  ensureElectron();
  if (!window.electron?.vmValidateIso) {
    throw new Error('vmValidateIso not available');
  }
  return window.electron.vmValidateIso(isoPath);
}

export async function vmInstall(config: VmInstallConfig): Promise<{ success: boolean; error?: string }> {
  ensureElectron();
  if (!window.electron?.vmInstall) {
    throw new Error('vmInstall not available');
  }
  return window.electron.vmInstall(config);
}

export async function vmRestoreFromFolder(config: { vmName?: string; folderPath: string }): Promise<{
  success: boolean;
  error?: string;
  vmName?: string;
  checkpointCount?: number;
  restoreMode?: string;
}> {
  ensureElectron();
  if (!window.electron?.vmRestoreFromFolder) {
    throw new Error('vmRestoreFromFolder not available');
  }
  return window.electron.vmRestoreFromFolder(config);
}

export async function vmInstallCancel(): Promise<void> {
  ensureElectron();
  if (!window.electron?.vmInstallCancel) {
    throw new Error('vmInstallCancel not available');
  }
  return window.electron.vmInstallCancel();
}

export function onVmInstallProgress(callback: (progress: VmInstallProgress) => void): () => void {
  if (!window.electron?.onVmInstallProgress) {
    console.warn('onVmInstallProgress not available');
    return () => {};
  }
  return window.electron.onVmInstallProgress(callback);
}

// ==================== VM 文件共享 API ====================

export async function vmShareEnsure(config: {
  vmName: string;
  username?: string;
  password?: string;
  projectsRootPath: string;
}): Promise<{ success: boolean; driveLetter: string; error?: string }> {
  ensureElectron();
  if (!window.electron?.vmShareEnsure) {
    throw new Error('vmShareEnsure not available');
  }
  return window.electron.vmShareEnsure(config);
}

export async function vmShareHealth(config: {
  vmName: string;
  username?: string;
  password?: string;
}): Promise<{ success: boolean; healthy: boolean; error?: string }> {
  ensureElectron();
  if (!window.electron?.vmShareHealth) {
    throw new Error('vmShareHealth not available');
  }
  return window.electron.vmShareHealth(config);
}

export async function vmShareTeardown(config: {
  vmName: string;
  username?: string;
  password?: string;
}): Promise<{ success: boolean; error?: string }> {
  ensureElectron();
  if (!window.electron?.vmShareTeardown) {
    throw new Error('vmShareTeardown not available');
  }
  return window.electron.vmShareTeardown(config);
}

export async function vmShareGetVmPath(projectName: string): Promise<string> {
  ensureElectron();
  if (!window.electron?.vmShareGetVmPath) {
    throw new Error('vmShareGetVmPath not available');
  }
  return window.electron.vmShareGetVmPath(projectName);
}
