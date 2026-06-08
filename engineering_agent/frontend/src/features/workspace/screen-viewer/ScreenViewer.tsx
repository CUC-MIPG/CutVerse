'use client';

import React, { useEffect, useRef, useState } from 'react';
import { ConnectionTopBar } from './components/ConnectionTopBar';
import { EmptyStatePanel } from './components/EmptyStatePanel';
import { ShutdownModal } from './components/ShutdownModal';
import { useVncConnection } from './hooks/useVncConnection';
import { useLocalVmAutoConnect } from './hooks/useLocalVmAutoConnect';
import { useRemoteConnection } from './hooks/useRemoteConnection';
import { useVmShutdown } from './hooks/useVmShutdown';
import { useVmEnvironment } from './hooks/useVmEnvironment';
import { useAgentStatus } from '../hooks/useAgentStatus';
import { DEFAULT_SCREEN_CONFIG, DEFAULT_VM_NAME } from './constants';
import type { ConnectionType, ScreenConfig } from './types';

interface ScreenViewerProps {
  streamUrl?: string;
  initialVmName?: string;
  initialEnvId?: string;
  isFullscreen?: boolean;
  onToggleFullscreen?: () => void;
  /**
   * Optional path to the host folder to expose as `Z:\` inside the VM.
   * In the old multi-project product this came from `useProject()`; for
   * the benchmark build, the caller (BenchmarkRunner) supplies it
   * explicitly — leave undefined to skip SMB mount.
   */
  projectsRootPath?: string;
}

export default function ScreenViewer({
  initialVmName,
  initialEnvId,
  isFullscreen,
  onToggleFullscreen,
  projectsRootPath,
}: ScreenViewerProps) {
  // 当前版本仅支持 Local VM；保留 connectionType 相关代码以便未来恢复 remote
  const [connectionType, setConnectionType] = useState<ConnectionType>('local');
  const [showAdvanced, setShowAdvanced] = useState(false);
  const bootstrappingVmNameRef = useRef(false);
  const [config, setConfig] = useState<ScreenConfig>(() => ({
    ...DEFAULT_SCREEN_CONFIG,
    vmName: initialVmName || DEFAULT_VM_NAME,
  }));

  // 当外部 Tab 切换传入不同 vmName 时，同步到本地 config
  useEffect(() => {
    if (!initialVmName) return;
    setConfig(prev => (prev.vmName === initialVmName ? prev : { ...prev, vmName: initialVmName }));
  }, [initialVmName]);

  // If caller did not provide vmName, bootstrap it from ~/.useit/computers:
  // 1) prefer last-used computer's vmName
  // 2) fallback to first VM entry in computer pool
  useEffect(() => {
    if (initialVmName || !window.electron) return;
    if (bootstrappingVmNameRef.current) return;

    let cancelled = false;
    bootstrappingVmNameRef.current = true;

    const unwrapSuccess = <T,>(value: any): T | null => {
      if (!value) return null;
      if (typeof value === 'object' && 'success' in value) {
        if ((value as any).success === false) return null;
      }
      return value as T;
    };

    const pickVmNameFromComputer = (computer: any): string | null => {
      if (!computer || computer.type !== 'vm') return null;
      const vm = String(computer.vmName || '').trim();
      return vm || null;
    };

    const pickVmNameFromPool = (poolLike: any): string | null => {
      if (!poolLike) return null;
      const computers = Array.isArray(poolLike?.computers)
        ? poolLike.computers
        : Array.isArray(poolLike)
        ? poolLike
        : [];
      for (const c of computers) {
        const vmName = pickVmNameFromComputer(c);
        if (vmName) return vmName;
      }
      return null;
    };

    const bootstrapVmName = async () => {
      try {
        let resolvedVmName: string | null = null;

        const lastUsedRaw = window.electron?.computerPoolGetLastUsed
          ? await window.electron.computerPoolGetLastUsed()
          : null;
        const lastUsedPayload = unwrapSuccess<any>(lastUsedRaw);
        const lastUsedComputerName =
          typeof lastUsedPayload === 'string'
            ? lastUsedPayload
            : String(lastUsedPayload?.computer || '').trim();

        if (lastUsedComputerName && window.electron?.computerPoolGetComputer) {
          const computerRaw = await window.electron.computerPoolGetComputer(lastUsedComputerName);
          const computerPayload = unwrapSuccess<any>(computerRaw);
          const computer = computerPayload?.computer ?? computerPayload;
          resolvedVmName = pickVmNameFromComputer(computer);
        }

        if (!resolvedVmName && window.electron?.computerPoolGet) {
          const poolRaw = await window.electron.computerPoolGet();
          const poolPayload = unwrapSuccess<any>(poolRaw);
          const pool = poolPayload?.pool ?? poolPayload;
          resolvedVmName = pickVmNameFromPool(pool);
        }

        if (!resolvedVmName || cancelled) return;

        setConfig((prev) => {
          // Do not override explicit user/caller choice.
          if (prev.vmName && prev.vmName !== DEFAULT_VM_NAME) return prev;
          return prev.vmName === resolvedVmName ? prev : { ...prev, vmName: resolvedVmName };
        });
      } catch {
        // keep fallback default
      }
    };

    void bootstrapVmName();

    return () => {
      cancelled = true;
    };
  }, [initialVmName]);

  // 检查 Hyper-V 和 VM 环境
  const vmEnv = useVmEnvironment(config.vmName);
  
  // 检查 Agent 状态
  const agentStatus = useAgentStatus();

  // 当 VM 状态变为 ready 时，自动检查 Agent 状态
  useEffect(() => {
    if (vmEnv.status === 'ready') {
      agentStatus.checkStatus(config.vmName);
    }
  }, [vmEnv.status, config.vmName]);

  const vnc = useVncConnection({ config });

  const local = useLocalVmAutoConnect({
    config,
    setConfig,
    connect: vnc.connect,
    rfbRef: vnc.rfbRef,
    onVmMissing: () => {
      vnc.disconnect();
      vmEnv.recheckEnvironment();
    },
    projectsRootPath,
  });

  const remote = useRemoteConnection({
    config,
    connect: vnc.connect,
  });

  const shutdown = useVmShutdown({
    vmName: config.vmName,
    onDisconnected: () => {
      // 断开 VNC 连接
      vnc.disconnect();
      // 重置本地 / 远程连接状态和错误信息
      local.resetAutoConnectState();
      remote.resetRemoteState();
    },
  });

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    if (name === 'wsPort' || name === 'vncPort' || name === 'width' || name === 'height') {
      setConfig(prev => ({ ...prev, [name]: Number(value) }));
    } else {
      setConfig(prev => ({ ...prev, [name]: value }));
    }
  };

  const handleConnectionTypeChange = (type: ConnectionType) => {
    // NOTE: 目前不开放 Remote 模式，保留代码但屏蔽切换
    if (type !== 'local') return;
    setConnectionType('local');
    local.resetAutoConnectState();
    // remote.resetRemoteState(); // kept for future
  };

  const activeAutoConnectStep =
    connectionType === 'local' ? local.autoConnectStep : remote.autoConnectStep;
  const activeErrorMessage = connectionType === 'local' ? local.errorMessage : remote.errorMessage;
  const resetLocalAutoConnectState = local.resetAutoConnectState;
  const recheckVmEnvironment = vmEnv.recheckEnvironment;
  const disconnectVnc = vnc.disconnect;

  useEffect(() => {
    const message = String(activeErrorMessage || '').toLowerCase();
    if (!message) return;
    if (/virtual machine .* not found|unable to find a virtual machine/.test(message)) {
      disconnectVnc();
      resetLocalAutoConnectState();
      recheckVmEnvironment();
    }
  }, [activeErrorMessage, disconnectVnc, recheckVmEnvironment, resetLocalAutoConnectState]);

  return (
    <div className="h-full flex flex-col">
      <ConnectionTopBar
        isConnected={vnc.isConnected}
        connectionType={connectionType}
        config={config}
        isFullscreen={isFullscreen}
        onToggleFullscreen={onToggleFullscreen}
        onOpenShutdown={connectionType === 'local' ? shutdown.openShutdownModal : undefined}
      />

      {/* Screen area */}
      <div className="flex-1 relative bg-canvas overflow-hidden group">
        {/* decorative background */}
        <div
          className="absolute inset-0 opacity-[0.03] pointer-events-none"
          style={{
            backgroundImage: `radial-gradient(#000 1px, transparent 1px)`,
            backgroundSize: '24px 24px',
          }}
        />

        {/* VNC canvas container */}
        <div
          ref={vnc.vncContainerRef}
          className="absolute inset-0 flex items-center justify-center bg-canvas [&>canvas]:max-w-full [&>canvas]:max-h-full"
          style={{
            display: vnc.isConnected ? 'flex' : 'none',
          }}
        />

        {/* 登录过程遮罩：阻止用户操作，展示加载特效 */}
        {vnc.isConnected && connectionType === 'local' && local.isOsLoginInProgress && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-black/40 backdrop-blur-[2px] pointer-events-auto">
            <div className="relative flex flex-col items-center justify-center px-6 py-4 bg-black/70 text-white rounded-xl shadow-2xl border border-white/10">
              <div className="relative w-10 h-10 mb-3">
                <div className="absolute inset-0 rounded-full border-2 border-white/10" />
                <div className="absolute inset-0 rounded-full border-2 border-t-orange-400 border-r-orange-300 animate-spin" />
              </div>
              <div className="text-xs font-medium">Signing into desktop...</div>
              <div className="mt-1 text-[10px] text-white/60">
                Please do not use keyboard or mouse during this step.
              </div>
            </div>
          </div>
        )}

        {/* Empty state / connection settings */}
        {!vnc.isConnected && (
          <EmptyStatePanel
            mode={connectionType}
            connectionType={connectionType}
            autoConnectStep={activeAutoConnectStep}
            errorMessage={activeErrorMessage}
            showAdvanced={showAdvanced}
            onToggleAdvanced={() => setShowAdvanced(prev => !prev)}
            onConnectionTypeChange={handleConnectionTypeChange}
            onInputChange={handleInputChange}
            envId={initialEnvId}
            // local
            needPermissionFix={local.needPermissionFix}
            config={config}
            onAutoConnect={local.handleAutoConnect}
            onFixPermission={local.handleFixPermission}
            // remote
            onManualConnect={remote.handleManualConnect}
            // environment check
            vmEnvStatus={vmEnv.status}
            vmEnvError={vmEnv.error}
            onRecheckEnvironment={vmEnv.recheckEnvironment}
            agentStatus={agentStatus}
          />
        )}

        {/* Shutdown modal */}
        <ShutdownModal
          open={shutdown.showShutdownModal}
          vmName={config.vmName}
          isShuttingDown={shutdown.isShuttingDown}
          error={shutdown.shutdownError}
          onCancel={shutdown.closeShutdownModal}
          onConfirm={shutdown.confirmShutdown}
        />
      </div>
    </div>
  );
}
