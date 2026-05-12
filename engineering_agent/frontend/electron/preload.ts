/**
 * Preload script for the osworld-bench-win Electron app.
 *
 * Exposes a deliberately narrow IPC surface to the renderer via
 * `window.electron`. Anything that used to talk to Supabase, project
 * management, the workflow editor, the recorder, S3 presigned URLs, or
 * OAuth was removed in P1/P4 — only window controls, VM lifecycle,
 * Local Engine deployment, VM file-share, and the (read-only) computer
 * pool remain.
 */

import { contextBridge, ipcRenderer } from 'electron';

// ==================== Shared types ====================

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

export interface ServiceDeployProgress {
  step: string;
  stepIndex: number;
  totalSteps: number;
  percent: number;
  message: string;
  error?: string;
}

// ==================== Bridge ====================

contextBridge.exposeInMainWorld('electron', {
  // ----- window controls -----
  minimize: () => ipcRenderer.send('window-minimize'),
  maximize: () => ipcRenderer.send('window-maximize'),
  toggleMaximize: () => ipcRenderer.send('window-toggle-maximize'),
  close: () => ipcRenderer.send('window-close'),
  expandWindow: () => ipcRenderer.send('window-expand'),
  shrinkWindow: () => ipcRenderer.send('window-shrink'),

  // ----- minimal app config -----
  getAppConfig: async (key?: string) => ipcRenderer.invoke('get-app-config', key),
  setAppConfig: async (newConfig: any) => ipcRenderer.invoke('set-app-config', newConfig),
  getPath: async (name: string) => ipcRenderer.invoke('get-path', name),

  // ----- Hyper-V / VM environment -----
  checkHyperVEnabled: async () => ipcRenderer.invoke('check-hyperv-enabled'),
  checkVmExists: async (vmNamePattern: string) =>
    ipcRenderer.invoke('check-vm-exists', vmNamePattern),
  fixHyperVPermission: async () => ipcRenderer.invoke('fix-hyperv-permission'),
  vmCheckEnvironment: async (installDir?: string) =>
    ipcRenderer.invoke('vm-check-environment', installDir),
  vmEnableHyperV: async () => ipcRenderer.invoke('vm-enable-hyperv'),

  // ----- VM lifecycle -----
  getVmIp: async (vmName: string) => ipcRenderer.invoke('get-vm-ip', vmName),
  getVmStatus: async (vmName: string) => ipcRenderer.invoke('get-vm-status', vmName),
  startVm: async (vmName: string) => ipcRenderer.invoke('start-vm', vmName),
  stopVm: async (vmName: string) => ipcRenderer.invoke('stop-vm', vmName),
  deleteVm: async (vmName: string) => ipcRenderer.invoke('delete-vm', vmName),
  ensureVmVnc: async (args: { vmName: string; tightVncMsi?: string }) =>
    ipcRenderer.invoke('vm-ensure-vnc', args),

  // ----- VM specs / snapshots / dirs -----
  getVmSpecs: async (vmName: string) => ipcRenderer.invoke('get-vm-specs', vmName),
  setVmSpecs: async (config: { vmName: string; cpuCores?: number; memoryGB?: number; isDynamicMemory?: boolean }) =>
    ipcRenderer.invoke('set-vm-specs', config),
  listVmSnapshots: async (vmName: string) => ipcRenderer.invoke('list-vm-snapshots', vmName),
  createVmSnapshot: async (args: { vmName: string; snapshotName?: string }) =>
    ipcRenderer.invoke('create-vm-snapshot', args),
  restoreVmSnapshot: async (args: { vmName: string; snapshotName: string }) =>
    ipcRenderer.invoke('restore-vm-snapshot', args),
  vmSelectExportDir: async () => ipcRenderer.invoke('vm-select-export-dir'),
  vmExportToFolder: async (config: { vmName: string; exportDir: string }) =>
    ipcRenderer.invoke('vm-export-to-folder', config),

  // ----- VM install wizard -----
  vmSelectIso: async () => ipcRenderer.invoke('vm-select-iso'),
  vmSelectInstallDir: async () => ipcRenderer.invoke('vm-select-install-dir'),
  vmSelectRestoreDir: async () => ipcRenderer.invoke('vm-select-restore-dir'),
  vmValidateIso: async (isoPath: string) => ipcRenderer.invoke('vm-validate-iso', isoPath),
  vmInstall: async (config: any) => ipcRenderer.invoke('vm-install', config),
  vmInstallCancel: async () => ipcRenderer.invoke('vm-install-cancel'),
  vmRestoreFromFolder: async (config: any) =>
    ipcRenderer.invoke('vm-restore-from-folder', config),

  onVmInstallProgress: (handler: (event: any, progress: VmInstallProgress) => void) => {
    ipcRenderer.on('vm-install-progress', handler);
    return () => ipcRenderer.removeListener('vm-install-progress', handler);
  },

  // ----- service deployment (local_engine.exe inside the VM) -----
  serviceHasFiles: async () => ipcRenderer.invoke('service-has-files'),
  serviceGetLocalVersion: async () => ipcRenderer.invoke('service-get-local-version'),
  serviceDeploy: async (config: any) => ipcRenderer.invoke('service-deploy', config),
  serviceCheckStatus: async (config: any) => ipcRenderer.invoke('service-check-status', config),
  serviceStop: async (config: any) => ipcRenderer.invoke('service-stop', config),
  serviceRestart: async (config: any) => ipcRenderer.invoke('service-restart', config),
  onServiceDeployProgress: (handler: (event: any, progress: ServiceDeployProgress) => void) => {
    ipcRenderer.on('service-deploy-progress', handler);
    return () => ipcRenderer.removeListener('service-deploy-progress', handler);
  },

  // ----- VM SMB share (host folder → VM Z: drive) -----
  vmShareEnsure: async (config: { vmName: string; username: string; password: string; projectsRootPath: string }) =>
    ipcRenderer.invoke('vm-share-ensure', config),
  vmShareHealth: async (config: { vmName: string; username: string; password: string }) =>
    ipcRenderer.invoke('vm-share-health', config),
  vmShareTeardown: async (config: { vmName: string; username: string; password: string }) =>
    ipcRenderer.invoke('vm-share-teardown', config),
  vmShareGetVmPath: async (projectName: string) =>
    ipcRenderer.invoke('vm-share-get-vm-path', { projectName }),

  // ----- computer pool (read-only; session binding / queueing removed) -----
  computerPoolGet: async () => ipcRenderer.invoke('computer-pool-get'),
  computerPoolGetComputer: async (name: string) =>
    ipcRenderer.invoke('computer-pool-get-computer', name),
  computerPoolCheckStatus: async (name: string) =>
    ipcRenderer.invoke('computer-pool-check-status', name),
  computerPoolGetLocalEngineUrl: async (name: string) =>
    ipcRenderer.invoke('computer-pool-get-local-engine-url', name),
  computerPoolGetLastUsed: async () => ipcRenderer.invoke('computer-pool-get-last-used'),
  computerPoolSetLastUsed: async (name: string) =>
    ipcRenderer.invoke('computer-pool-set-last-used', name),
  computerPoolOpenConfig: async () => ipcRenderer.invoke('computer-pool-open-config'),
  computerPoolReloadConfig: async () => ipcRenderer.invoke('computer-pool-reload-config'),
  onComputerStatusChanged: (handler: (event: any, payload: any) => void) => {
    ipcRenderer.on('computer-status-changed', handler);
    return () => ipcRenderer.removeListener('computer-status-changed', handler);
  },
});

// The renderer-visible typing for `Window.electron` is the single source of
// truth in `frontend/types/electron.d.ts`. We deliberately do NOT redeclare
// it here to avoid declaration-merge collisions.
