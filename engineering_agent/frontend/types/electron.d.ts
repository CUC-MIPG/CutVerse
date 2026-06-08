export {};

declare global {
  interface VmExistsResult {
    exists: boolean;
    vmName: string | null;
  }

  interface VmInstallProgress {
    step: string;
    stepIndex: number;
    totalSteps: number;
    percent: number;
    message: string;
    error?: string;
  }

  interface ServiceDeployProgress {
    step: string;
    stepIndex: number;
    totalSteps: number;
    percent: number;
    message: string;
    error?: string;
  }

  interface ServiceDeployConfig {
    vmName: string;
    username: string;
    password: string;
  }

  interface ServiceStatusConfig {
    vmName: string;
    serviceKey?: 'local_engine';
  }

  interface ServiceControlConfig {
    vmName: string;
    serviceKey?: 'local_engine';
  }

  /**
   * Surface exposed by `electron/preload.ts` via contextBridge.
   *
   * Everything is optional so renderer code can fall back when running in
   * a non-Electron browser (currently we ship Electron-only, but keeping
   * fields optional avoids needing to wrap every call).
   */
  interface Window {
    electron?: {
      // ----- window controls -----
      minimize: () => void;
      maximize?: () => void;
      toggleMaximize?: () => void;
      close: () => void;
      expandWindow?: () => void;
      shrinkWindow?: () => void;

      // ----- app config -----
      getAppConfig?: (key?: string) => Promise<any>;
      setAppConfig?: (newConfig: any) => Promise<boolean>;
      getPath?: (name: string) => Promise<string>;

      // ----- Hyper-V / VM environment -----
      checkHyperVEnabled?: () => Promise<boolean>;
      checkVmExists?: (vmNamePattern: string) => Promise<VmExistsResult>;
      fixHyperVPermission?: () => Promise<any>;
      vmCheckEnvironment?: (installDir?: string) => Promise<any>;
      vmEnableHyperV?: () => Promise<any>;

      // ----- VM lifecycle -----
      getVmIp?: (vmName: string) => Promise<string>;
      getVmStatus?: (vmName: string) => Promise<string>;
      startVm?: (vmName: string) => Promise<any>;
      stopVm?: (vmName: string) => Promise<any>;
      deleteVm?: (vmName: string) => Promise<any>;
      ensureVmVnc?: (args: {
        vmName: string;
        tightVncMsi?: string;
        username?: string;
        password?: string;
      }) => Promise<any>;

      // ----- VM specs / snapshots / dirs -----
      getVmSpecs?: (vmName: string) => Promise<any>;
      setVmSpecs?: (config: {
        vmName: string;
        cpuCores?: number;
        memoryGB?: number;
        isDynamicMemory?: boolean;
      }) => Promise<any>;
      listVmSnapshots?: (vmName: string) => Promise<any[]>;
      createVmSnapshot?: (args: {
        vmName: string;
        snapshotName?: string;
        saveState?: boolean;
      }) => Promise<any>;
      restoreVmSnapshot?: (args: {
        vmName: string;
        snapshotName?: string;
        snapshotId?: string;
      }) => Promise<any>;
      vmSelectExportDir?: () => Promise<{ path: string | null; canceled: boolean }>;
      vmExportToFolder?: (config: { vmName: string; exportDir: string }) => Promise<any>;

      // ----- VM install wizard -----
      vmSelectIso?: () => Promise<{ path: string | null; canceled: boolean }>;
      vmSelectInstallDir?: () => Promise<{ path: string | null; canceled: boolean }>;
      vmSelectRestoreDir?: () => Promise<{ path: string | null; canceled: boolean }>;
      vmValidateIso?: (isoPath: string) => Promise<any>;
      vmInstall?: (config: any) => Promise<{ success: boolean; error?: string }>;
      vmInstallCancel?: () => Promise<void>;
      vmRestoreFromFolder?: (config: any) => Promise<any>;
      onVmInstallProgress?: (
        handler: (event: any, progress: VmInstallProgress) => void,
      ) => () => void;

      // ----- service deployment -----
      serviceHasFiles?: () => Promise<{ hasFiles: boolean }>;
      serviceGetLocalVersion?: () => Promise<{ version: string | null }>;
      serviceDeploy?: (config: any) => Promise<any>;
      serviceCheckStatus?: (config: ServiceStatusConfig) => Promise<any>;
      serviceStop?: (config: ServiceControlConfig) => Promise<any>;
      serviceRestart?: (config: ServiceControlConfig) => Promise<any>;
      onServiceDeployProgress?: (
        handler: (event: any, progress: ServiceDeployProgress) => void,
      ) => () => void;

      // ----- VM SMB share -----
      vmShareEnsure?: (config: {
        vmName: string;
        username?: string;
        password?: string;
        projectsRootPath: string;
      }) => Promise<any>;
      vmShareHealth?: (config: {
        vmName: string;
        username?: string;
        password?: string;
      }) => Promise<any>;
      vmShareTeardown?: (config: {
        vmName: string;
        username?: string;
        password?: string;
      }) => Promise<any>;
      vmShareGetVmPath?: (projectName: string) => Promise<string>;

      // ----- computer pool (read-only) -----
      computerPoolGet?: () => Promise<any[]>;
      computerPoolGetComputer?: (name: string) => Promise<any>;
      computerPoolCheckStatus?: (name: string) => Promise<any>;
      computerPoolGetLocalEngineUrl?: (name: string) => Promise<string | null>;
      computerPoolGetLastUsed?: () => Promise<string | null>;
      computerPoolSetLastUsed?: (name: string) => Promise<boolean>;
      computerPoolOpenConfig?: () => Promise<boolean>;
      computerPoolReloadConfig?: () => Promise<any>;
      onComputerStatusChanged?: (handler: (event: any, payload: any) => void) => () => void;
    };
  }
}
