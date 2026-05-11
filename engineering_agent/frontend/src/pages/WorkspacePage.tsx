import React, { useCallback, useEffect, useRef, useState, useMemo } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useProject } from '@/contexts/ProjectContext';
import {
  Folder,
  Box,
  GitBranch,
  History,
  Minus,
  Monitor,
  Plus,
  X,
  HelpCircle,
  FileText,
  Square,
  Copy,
  LayoutDashboard,
  PanelRight,
  PanelRightClose,
  PanelRightOpen,
  ChevronLeft,
  ChevronDown,
  ChevronRight,
  ArrowRightToLine,
  Upload,
  Download,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react';
import { useOnboarding } from '@/features/onboarding/useOnboarding';
import { WelcomeModal } from '@/features/onboarding/WelcomeModal';
import { PanelHint } from '@/features/onboarding/PanelHint';
import FileExplorer from '@/features/workspace/file-explorer/FileExplorer';
import { SkillsExplorer, type SkillsExplorerRef } from '@/features/workspace/SkillsExplorer';
import { subscribeSkillsNavigation } from '@/features/workspace/skillsNavigationEvent';
import { useSkillsRootPath } from '@/features/workspace/useSkillsRootPath';
import { useAuth } from '@/contexts/AuthContext';
import {
  collectSkillsFilesWithMetadata,
  batchPresignSkillsUpload,
  uploadSkillFileToS3,
  deleteSkillFileFromS3,
  batchSyncSkillsPresign,
  downloadSkillFileFromS3,
} from '@/features/workspace/skills/skillsStorageService';
import type { SkillsPresignResponse, SkillsDeletedFileInfo } from '@/features/workspace/skills/skillsStorageService';
import ScreenViewer from '@/features/workspace/screen-viewer/ScreenViewer';
import { WorkflowEditor, useWorkflow, WorkflowList } from '@/features/workflow';
import type { WorkflowNode, WorkflowListItem } from '@/features/workflow';
import ChatPanel, { type ChatPanelRef } from '@/features/workspace/ChatPanel';
import type { SyncProgressInfo } from '@/features/chat/components/SyncStatusCard';
import { ChatHistory } from '@/features/chat/components/ChatHistory';
import ControlPanel, { type ControlPanelRef, type ControlPanelMode } from '@/features/workspace/control-panel/ControlPanel';
import { FileViewer } from '@/features/workspace/file-explorer/components/FileViewer';
import { ActivityBar, type ActivityId } from '@/features/workspace/sidebar/ActivityBar';
import { SearchPanel } from '@/features/workspace/sidebar/SearchPanel';
import { ApiPanel } from '@/features/workspace/api-panel';
import { RemoteControlPanel } from '@/features/workspace/sidebar/RemoteControlPanel';
import type { ControlTab } from '@/features/workspace/control-panel/types';
import { supabase } from '@/lib/supabase';
import { EmptyWorkspaceGuide } from '@/features/workspace/components/EmptyWorkspaceGuide';
import type { FileNode } from '@/features/workspace/file-explorer/types';
import {
  batchPresignUpload,
  uploadFileToS3,
  collectFilesFromTree,
  guessContentType,
  deleteFileFromS3,
} from '@/features/workspace/file-explorer/services/uploadService';
import { UploadProgressDialog } from '@/features/workspace/file-explorer/components/UploadProgressDialog';
import { WorkspaceDropZone } from '@/features/workspace/file-explorer/components/WorkspaceDropZone';
import {
  batchSyncPresign,
  downloadFileFromS3,
  collectFilesWithMetadata,
} from '@/features/workspace/file-explorer/services/syncService';
import { SyncProgressDialog } from '@/features/workspace/file-explorer/components/SyncProgressDialog';
import { DeleteConfirmationDialog } from '@/features/workspace/file-explorer/components/DeleteConfirmationDialog';
import { ContextMenu } from '@/features/workspace/file-explorer/components/ContextMenu';
import type { DeletedFileInfo, BatchPresignResponse } from '@/features/workspace/file-explorer/services/uploadService';
import { listVmSnapshots, restoreVmSnapshot, deleteVm, vmSelectExportDir, vmExportToFolder } from '@/features/workspace/screen-viewer/services/vmElectronApi';

interface WorkTab {
  id: string;
  title: string;
  type: 'vm' | 'workflow' | 'file';
  data?: {
    vmId?: string;
    vmName?: string;
    filePath?: string;
    fileName?: string;
    workflowId?: string;  // 工作流 ID（用于从 Supabase 加载）
  };
}

type PersistedWorkTab = Pick<WorkTab, 'id' | 'title' | 'type' | 'data'>;

interface WorkspacePersistedStateV1 {
  version: 1;
  updatedAt: number;
  workTabs: PersistedWorkTab[];
  activeTabId: string;
}

type EnvironmentConfig = {
  id: string;
  type: 'local' | 'vm';
  name: string;
  vmName?: string;
};

type SidebarEnvironmentItem = {
  id: string;
  type: 'local' | 'vm';
  name: string;
  vmName?: string;
  available: boolean;
  status: 'running' | 'off' | 'unknown';
};

type SidebarSnapshotItem = {
  id: string;
  name: string;
  parentId: string | null;
  createdAt: string;
  checkpointType: string;
};

type SidebarSnapshotNode = SidebarSnapshotItem & {
  children: SidebarSnapshotNode[];
};

export default function WorkspacePage() {
  const navigate = useNavigate();
  const { projectId } = useParams();
  const { currentProject, closeProject } = useProject();
  const { t } = useTranslation();
  const [leftPanelCollapsed, setLeftPanelCollapsed] = useState(false);
  const [isCompactWindow, setIsCompactWindow] = useState(false);
  const [isMaximized, setIsMaximized] = useState(false);
  const [isSidebarMode, setIsSidebarMode] = useState(false);
  const { startTour, showWelcome, skipWelcome } = useOnboarding(isSidebarMode || isCompactWindow);
  const [isChatPanelCollapsed, setIsChatPanelCollapsed] = useState(false);
  
  // 侧边栏活动状态
  const [activeActivity, setActiveActivity] = useState<ActivityId | null>('explorer');
  const { rootPath: skillsRootPath } = useSkillsRootPath();
  const [fileTree, setFileTree] = useState<FileNode[]>([]);
  
  // 上传状态
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadMessage, setUploadMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [currentUploadFile, setCurrentUploadFile] = useState<string>('');
  const [uploadedFileCount, setUploadedFileCount] = useState(0);
  const [totalFileCount, setTotalFileCount] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // 删除确认弹窗状态
  const [deleteConfirmDialogOpen, setDeleteConfirmDialogOpen] = useState(false);
  const [pendingDeletedFiles, setPendingDeletedFiles] = useState<DeletedFileInfo[]>([]);
  // 使用 ref 保存待上传数据，避免状态更新时序问题
  const pendingPresignResponseRef = useRef<BatchPresignResponse | null>(null);
  const pendingFilesRef = useRef<Array<{ path: string; name: string; relativePath: string }>>([]);
  // 发送前上传流程：用于在聊天发送前等待上传完成
  const uploadBeforeSendResolveRef = useRef<((shouldContinue: boolean) => void) | null>(null);
  const isUploadBeforeSendRef = useRef(false);

  /** 若当前是「发送前上传」流程，则 resolve 并清空 ref，便于聊天发送继续 */
  const resolveAndClearUploadBeforeSend = useCallback((shouldContinue: boolean = true) => {
    if (isUploadBeforeSendRef.current && uploadBeforeSendResolveRef.current) {
      isUploadBeforeSendRef.current = false;
      uploadBeforeSendResolveRef.current(shouldContinue);
      uploadBeforeSendResolveRef.current = null;
    }
  }, []);

  const markFileExplorerSynced = useCallback(() => {
    try {
      const key = currentProject?.id
        ? `workspace_fileExplorer_lastSyncAt_${currentProject.id}`
        : 'workspace_fileExplorer_lastSyncAt_default';
      localStorage.setItem(key, String(Date.now()));
      const refreshFn = (window as any).__fileExplorerRefresh;
      if (refreshFn && typeof refreshFn === 'function') {
        setTimeout(() => refreshFn(), 0);
      }
    } catch {
      // ignore localStorage failures
    }
  }, [currentProject?.id]);

  // 同步状态
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncProgress, setSyncProgress] = useState(0);
  const [syncMessage, setSyncMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [syncDialogOpen, setSyncDialogOpen] = useState(false);
  const [currentSyncFile, setCurrentSyncFile] = useState<string>('');
  const [downloadedFileCount, setDownloadedFileCount] = useState(0);
  const [totalSyncFileCount, setTotalSyncFileCount] = useState(0);
  const [syncError, setSyncError] = useState<string | null>(null);
  const silentSyncInProgressRef = useRef(false);
  const silentSyncPendingRef = useRef(false);

  // Skills 上传/同步状态
  const { user } = useAuth();
  const [skillsFileTree, setSkillsFileTree] = useState<FileNode[]>([]);
  const [isUploadingSkills, setIsUploadingSkills] = useState(false);
  const [skillsUploadProgress, setSkillsUploadProgress] = useState(0);
  const [skillsUploadMessage, setSkillsUploadMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [skillsUploadDialogOpen, setSkillsUploadDialogOpen] = useState(false);
  const [currentSkillsUploadFile, setCurrentSkillsUploadFile] = useState('');
  const [uploadedSkillsFileCount, setUploadedSkillsFileCount] = useState(0);
  const [totalSkillsFileCount, setTotalSkillsFileCount] = useState(0);
  const [skillsUploadError, setSkillsUploadError] = useState<string | null>(null);
  // Skills 删除确认
  const [skillsDeleteConfirmOpen, setSkillsDeleteConfirmOpen] = useState(false);
  const [pendingSkillsDeletedFiles, setPendingSkillsDeletedFiles] = useState<SkillsDeletedFileInfo[]>([]);
  const pendingSkillsPresignRef = useRef<SkillsPresignResponse | null>(null);
  const pendingSkillsRawFilesRef = useRef<Array<{ absolutePath: string; relativePath: string; name: string }>>([]);
  // Skills 同步（下载）
  const [isSyncingSkills, setIsSyncingSkills] = useState(false);
  const [skillsSyncProgress, setSkillsSyncProgress] = useState(0);
  const [skillsSyncMessage, setSkillsSyncMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [skillsSyncDialogOpen, setSkillsSyncDialogOpen] = useState(false);
  const [currentSkillsSyncFile, setCurrentSkillsSyncFile] = useState('');
  const [downloadedSkillsFileCount, setDownloadedSkillsFileCount] = useState(0);
  const [totalSkillsSyncFileCount, setTotalSkillsSyncFileCount] = useState(0);
  const [skillsSyncError, setSkillsSyncError] = useState<string | null>(null);
  // Skills 发送前上传
  const skillsUploadBeforeSendResolveRef = useRef<((shouldContinue: boolean) => void) | null>(null);
  const isSkillsUploadBeforeSendRef = useRef(false);

  const resolveAndClearSkillsUploadBeforeSend = useCallback((shouldContinue: boolean = true) => {
    if (isSkillsUploadBeforeSendRef.current && skillsUploadBeforeSendResolveRef.current) {
      isSkillsUploadBeforeSendRef.current = false;
      skillsUploadBeforeSendResolveRef.current(shouldContinue);
      skillsUploadBeforeSendResolveRef.current = null;
    }
  }, []);

  // Skills Explorer ref（用于导航到特定 skill 文件夹）
  const skillsExplorerRef = useRef<SkillsExplorerRef>(null);

  // 监听 skills 导航事件（点击 skill chip 时切换到 Skills 页面并展开对应文件夹）
  useEffect(() => {
    const unsubscribe = subscribeSkillsNavigation((payload) => {
      // 1. 切换到 skills activity
      setActiveActivity('skills');
      // 2. 展开对应的 skill 文件夹（延迟执行，确保页面已切换）
      setTimeout(() => {
        skillsExplorerRef.current?.expandFolder(payload.skillName);
      }, 100);
    });
    return unsubscribe;
  }, []);

  // 底部资源面板状态
  const [resourceTab, setResourceTab] = useState<ControlTab>('workflow');
  
  // Control Panel resize and mode state
  const [controlPanelHeight, setControlPanelHeight] = useState(240);
  const [controlPanelMode, setControlPanelMode] = useState<ControlPanelMode>('normal');
  const controlPanelResizing = useRef(false);
  const controlPanelStartY = useRef(0);
  const controlPanelStartHeight = useRef(0);
  const CONTROL_PANEL_MIN_HEIGHT = 120;
  const CONTROL_PANEL_HEADER_HEIGHT = 30;

  // 顶部工作区 Tabs 状态
  const [workTabs, setWorkTabs] = useState<WorkTab[]>([]);
  const [activeTabId, setActiveTabId] = useState<string>('');
  // Workflow Editor 中选中的节点（用于 ControlPanel 显示 node settings）
  const [selectedWorkflowNode, setSelectedWorkflowNode] = useState<WorkflowNode | null>(null);
  // 来自当前激活的 WorkflowEditor 的 API（用于写回图）
  const workflowNodeApiRef = useRef<{ updateNodeData: (nodeId: string, patch: Record<string, any>) => void } | null>(null);
  // Viewer 全屏状态（仅中间 VM 视图）
  const [viewerFullscreen, setViewerFullscreen] = useState(false);
  
  // ControlPanel 中选中的 workflow ID（用于同步 workflow 列表选中状态）
  const [controlPanelSelectedWorkflowId, setControlPanelSelectedWorkflowId] = useState<string | null>(null);

  // 左右 panel 默认宽度相等
  const [leftWidth, setLeftWidth] = useState(300);
  const [rightWidth, setRightWidth] = useState(368);
  const [showHistory, setShowHistory] = useState(false);
  const [currentEnvName, setCurrentEnvName] = useState('Local Machine (This PC)');
  const [sidebarEnvItems, setSidebarEnvItems] = useState<SidebarEnvironmentItem[]>([
    { id: 'local', type: 'local', name: 'This PC', available: true, status: 'running' },
  ]);
  const [selectedSidebarEnvId, setSelectedSidebarEnvId] = useState<string | null>(null);
  const [expandedSidebarVmId, setExpandedSidebarVmId] = useState<string | null>(null);
  const [sidebarSnapshotTree, setSidebarSnapshotTree] = useState<SidebarSnapshotNode[]>([]);
  const [sidebarSnapshotExpanded, setSidebarSnapshotExpanded] = useState<Record<string, boolean>>({});
  const [sidebarSnapshotLoading, setSidebarSnapshotLoading] = useState(false);
  const [sidebarSnapshotRestoringId, setSidebarSnapshotRestoringId] = useState<string | null>(null);
  const [sidebarSnapshotCurrentId, setSidebarSnapshotCurrentId] = useState<string | null>(null);
  const [sidebarSnapshotError, setSidebarSnapshotError] = useState<string | null>(null);
  const [environmentContextMenu, setEnvironmentContextMenu] = useState<{
    x: number;
    y: number;
    item: SidebarEnvironmentItem;
  } | null>(null);
  const [pendingEnvironmentDelete, setPendingEnvironmentDelete] = useState<SidebarEnvironmentItem | null>(null);
  const [environmentDeleting, setEnvironmentDeleting] = useState(false);
  const [environmentDeleteError, setEnvironmentDeleteError] = useState<string | null>(null);
  const [pendingEnvironmentExport, setPendingEnvironmentExport] = useState<SidebarEnvironmentItem | null>(null);
  const [environmentExportPath, setEnvironmentExportPath] = useState('');
  const [environmentExporting, setEnvironmentExporting] = useState(false);
  const [environmentExportError, setEnvironmentExportError] = useState<string | null>(null);
  const [environmentExportSuccess, setEnvironmentExportSuccess] = useState<string | null>(null);

  // 进入 workspace 页面时自动最大化窗口
  useEffect(() => {
    // 调用 Electron API 最大化窗口
    (window.electron as any)?.maximize?.();
  }, []);

  // Load current environment name
  useEffect(() => {
    const loadEnv = async () => {
      if (!window.electron?.getAppConfig) return;
      try {
        const activeId = await window.electron.getAppConfig('activeTargetId');
        const envs = (await window.electron.getAppConfig('environments')) || [];
        if (activeId && Array.isArray(envs)) {
           const target = envs.find((e: any) => e.id === activeId);
           if (target) {
             let name = target.name || target.id;
             if (target.id === 'local' && name === 'local') name = 'Local Machine (This PC)';
             setCurrentEnvName(name);
           }
        }
      } catch {}
    };
    loadEnv();
  }, []);

  const loadSidebarEnvironmentItems = useCallback(async () => {
    try {
      if (!window.electron?.getAppConfig) return;

      let loaded: EnvironmentConfig[] = [];
      const fullConfig = await window.electron.getAppConfig();
      loaded = (fullConfig?.environments as EnvironmentConfig[]) || [];

      const hasLocal = loaded.some((e) => e.id === 'local' || e.type === 'local');
      if (!hasLocal) {
        loaded = [{ id: 'local', type: 'local', name: 'This PC' }, ...loaded];
      } else {
        loaded = loaded.map((e) =>
          e.id === 'local' || e.type === 'local'
            ? { ...e, id: 'local', type: 'local', name: 'This PC' }
            : e
        );
      }

      const nextItems: SidebarEnvironmentItem[] = loaded.map((e) => {
        if (e.type === 'local') {
          return { id: 'local', type: 'local', name: 'This PC', available: true, status: 'running' };
        }
        return { id: e.id, type: 'vm', name: e.name, vmName: e.vmName || e.name, available: false, status: 'unknown' };
      });

      if (window.electron?.checkVmExists && window.electron?.getVmStatus) {
        for (const env of loaded) {
          if (env.type !== 'vm') continue;
          try {
            const pattern = env.vmName || env.name;
            const existsRes = await window.electron.checkVmExists(pattern);
            const idx = nextItems.findIndex((item) => item.id === env.id);
            if (idx < 0) continue;
            if (!existsRes?.exists || !existsRes.vmName) {
              nextItems[idx] = { ...nextItems[idx], available: false, status: 'unknown' };
              continue;
            }
            let status: 'running' | 'off' | 'unknown' = 'unknown';
            try {
              const vmStatus = await window.electron.getVmStatus(existsRes.vmName);
              status = vmStatus === 'Running' ? 'running' : vmStatus === 'Off' ? 'off' : 'unknown';
            } catch {
              // ignore
            }
            nextItems[idx] = { ...nextItems[idx], vmName: existsRes.vmName, available: true, status };
          } catch {
            // ignore one target and continue
          }
        }
      }

      setSidebarEnvItems(nextItems);
    } catch {
      setSidebarEnvItems([{ id: 'local', type: 'local', name: 'This PC', available: true, status: 'running' }]);
    }
  }, []);

  useEffect(() => {
    void loadSidebarEnvironmentItems();

    const handleUpdated = () => {
      void loadSidebarEnvironmentItems();
    };
    const handleShutdown = () => {
      setTimeout(() => {
        void loadSidebarEnvironmentItems();
      }, 1200);
    };

    window.addEventListener('environments-updated', handleUpdated as EventListener);
    window.addEventListener('vm-connected', handleUpdated as EventListener);
    window.addEventListener('request-vm-shutdown', handleShutdown as EventListener);

    const timer = window.setInterval(() => {
      void loadSidebarEnvironmentItems();
    }, 15000);

    return () => {
      window.removeEventListener('environments-updated', handleUpdated as EventListener);
      window.removeEventListener('vm-connected', handleUpdated as EventListener);
      window.removeEventListener('request-vm-shutdown', handleShutdown as EventListener);
      window.clearInterval(timer);
    };
  }, [loadSidebarEnvironmentItems]);

  const selectedSidebarVm = useMemo(
    () => sidebarEnvItems.find((item) => item.id === expandedSidebarVmId && item.type === 'vm') || null,
    [sidebarEnvItems, expandedSidebarVmId]
  );

  const buildSidebarSnapshotTree = useCallback((items: SidebarSnapshotItem[]): SidebarSnapshotNode[] => {
    const nodeMap = new Map<string, SidebarSnapshotNode>();
    items.forEach((item) => {
      nodeMap.set(item.id, { ...item, children: [] });
    });

    const roots: SidebarSnapshotNode[] = [];
    items.forEach((item) => {
      const current = nodeMap.get(item.id);
      if (!current) return;
      if (item.parentId && nodeMap.has(item.parentId)) {
        nodeMap.get(item.parentId)?.children.push(current);
      } else {
        roots.push(current);
      }
    });

    const sortNodes = (nodes: SidebarSnapshotNode[]) => {
      nodes.sort((a, b) => new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime());
      nodes.forEach((n) => sortNodes(n.children));
    };
    sortNodes(roots);
    return roots;
  }, []);

  const loadSidebarSnapshots = useCallback(async () => {
    if (!selectedSidebarVm) {
      setSidebarSnapshotTree([]);
      setSidebarSnapshotError(null);
      return;
    }

    setSidebarSnapshotLoading(true);
    setSidebarSnapshotError(null);
    try {
      const records = await listVmSnapshots(selectedSidebarVm.vmName || selectedSidebarVm.name);
      const normalized: SidebarSnapshotItem[] = (records || []).map((record) => ({
        id: String(record.Id),
        name: String(record.Name || ''),
        parentId: record.ParentCheckpointId ? String(record.ParentCheckpointId) : null,
        createdAt: String(record.CreationTime || ''),
        checkpointType: String(record.CheckpointType || ''),
      }));
      setSidebarSnapshotTree(buildSidebarSnapshotTree(normalized));
    } catch (error: any) {
      const message = String(error?.message || '');
      if (/listVmSnapshots not available|createVmSnapshot not available|restoreVmSnapshot not available/i.test(message)) {
        setSidebarSnapshotError(t('workspace.snapshots.errors.apiNotAvailable'));
      } else {
        setSidebarSnapshotError(message || t('workspace.snapshots.errors.loadFailed'));
      }
      setSidebarSnapshotTree([]);
    } finally {
      setSidebarSnapshotLoading(false);
    }
  }, [selectedSidebarVm, buildSidebarSnapshotTree, t]);

  useEffect(() => {
    void loadSidebarSnapshots();
  }, [loadSidebarSnapshots]);

  const toggleSidebarSnapshotExpand = useCallback((id: string) => {
    setSidebarSnapshotExpanded((prev) => ({ ...prev, [id]: !prev[id] }));
  }, []);

  const collectSidebarSnapshotBranchIds = useCallback((nodes: SidebarSnapshotNode[], targetId: string | null): Set<string> => {
    if (!targetId) return new Set<string>();
    const path: string[] = [];
    const dfs = (items: SidebarSnapshotNode[]): boolean => {
      for (const item of items) {
        path.push(item.id);
        if (item.id === targetId) return true;
        if (dfs(item.children)) return true;
        path.pop();
      }
      return false;
    };
    if (!dfs(nodes)) return new Set<string>();
    return new Set<string>(path);
  }, []);

  const handleSidebarRestoreSnapshot = useCallback(async (snapshotId: string, snapshotName: string) => {
    if (!selectedSidebarVm) return;
    const confirmed = window.confirm(
      t('workspace.snapshots.actions.restoreConfirm', {
        name: snapshotName || snapshotId,
      })
    );
    if (!confirmed) return;

    setSidebarSnapshotRestoringId(snapshotId);
    setSidebarSnapshotError(null);
    try {
      await restoreVmSnapshot({
        vmName: selectedSidebarVm.vmName || selectedSidebarVm.name,
        snapshotId,
      });
      setSidebarSnapshotCurrentId(snapshotId);
      window.dispatchEvent(
        new CustomEvent('vm-snapshot-restored', {
          detail: {
            vmName: selectedSidebarVm.vmName || selectedSidebarVm.name,
            snapshotId,
          },
        })
      );
      await loadSidebarSnapshots();
    } catch (error: any) {
      const message = String(error?.message || '');
      if (/listVmSnapshots not available|createVmSnapshot not available|restoreVmSnapshot not available/i.test(message)) {
        setSidebarSnapshotError(t('workspace.snapshots.errors.apiNotAvailable'));
      } else {
        setSidebarSnapshotError(message || t('workspace.snapshots.errors.restoreFailed'));
      }
    } finally {
      setSidebarSnapshotRestoringId(null);
    }
  }, [loadSidebarSnapshots, selectedSidebarVm, t]);

  useEffect(() => {
    const handler = (event: Event) => {
      const customEvent = event as CustomEvent<{ vmName?: string; snapshotId?: string }>;
      const restoredVmName = String(customEvent.detail?.vmName || '').trim();
      const restoredSnapshotId = String(customEvent.detail?.snapshotId || '').trim();
      const currentVmName = String(selectedSidebarVm?.vmName || selectedSidebarVm?.name || '').trim();
      if (!restoredVmName || !restoredSnapshotId || !currentVmName) return;
      if (restoredVmName === currentVmName) {
        setSidebarSnapshotCurrentId(restoredSnapshotId);
      }
    };
    window.addEventListener('vm-snapshot-restored', handler as EventListener);
    return () => {
      window.removeEventListener('vm-snapshot-restored', handler as EventListener);
    };
  }, [selectedSidebarVm]);

  useEffect(() => {
    if (!sidebarSnapshotCurrentId) return;
    const branchIds = collectSidebarSnapshotBranchIds(sidebarSnapshotTree, sidebarSnapshotCurrentId);
    if (!branchIds.size) {
      setSidebarSnapshotCurrentId(null);
    }
  }, [collectSidebarSnapshotBranchIds, sidebarSnapshotCurrentId, sidebarSnapshotTree]);

  const renderSidebarSnapshotNodes = useCallback((nodes: SidebarSnapshotNode[], depth = 0): React.ReactNode => {
    const activeBranchIds = collectSidebarSnapshotBranchIds(sidebarSnapshotTree, sidebarSnapshotCurrentId);
    return nodes.map((node) => {
      const hasChildren = node.children.length > 0;
      const expanded = sidebarSnapshotExpanded[node.id] ?? true;
      const isCurrent = sidebarSnapshotCurrentId === node.id;
      const inActiveBranch = activeBranchIds.has(node.id);
      return (
        <div key={node.id}>
          <div
            className={`w-full h-[26px] px-2 flex items-center gap-1 ${isCurrent ? 'bg-blue-100/70' : inActiveBranch ? 'bg-blue-50/45' : ''}`}
            style={{ paddingLeft: `${8 + depth * 14}px` }}
          >
            <button
              type="button"
              onClick={() => hasChildren && toggleSidebarSnapshotExpand(node.id)}
              className="min-w-0 flex-1 h-full flex items-center gap-1.5 text-left text-[10px] text-black/70 hover:bg-black/5 transition-colors rounded-sm px-1"
              title={node.name}
            >
              {hasChildren ? (
                expanded ? <ChevronDown className="w-3 h-3 text-black/40" /> : <ChevronRight className="w-3 h-3 text-black/40" />
              ) : (
                <span className="w-3 h-3 inline-block" />
              )}
              <span className="truncate flex-1">{node.name}</span>
              <span className="text-[9px] text-black/30">
                {node.checkpointType.toLowerCase() === 'standard'
                  ? t('workspace.snapshots.node.state')
                  : t('workspace.snapshots.node.noState')}
              </span>
              {isCurrent ? (
                <span className="text-[8px] px-1 py-0.5 rounded-sm bg-blue-600/10 text-blue-700">
                  {t('workspace.snapshots.node.current')}
                </span>
              ) : null}
            </button>
            <button
              type="button"
              onClick={() => void handleSidebarRestoreSnapshot(node.id, node.name)}
              disabled={sidebarSnapshotRestoringId === node.id}
              className="h-[20px] px-1.5 text-[9px] rounded-sm border border-black/10 text-black/60 hover:text-black/80 hover:bg-black/5 disabled:opacity-50"
              title={t('workspace.snapshots.actions.restore')}
            >
              {sidebarSnapshotRestoringId === node.id
                ? t('workspace.snapshots.actions.restoring')
                : t('workspace.snapshots.actions.restore')}
            </button>
          </div>
          {hasChildren && expanded ? <div>{renderSidebarSnapshotNodes(node.children, depth + 1)}</div> : null}
        </div>
      );
    });
  }, [collectSidebarSnapshotBranchIds, handleSidebarRestoreSnapshot, sidebarSnapshotCurrentId, sidebarSnapshotExpanded, sidebarSnapshotRestoringId, sidebarSnapshotTree, toggleSidebarSnapshotExpand, t]);

  const handleOpenEnvironmentFromSidebar = useCallback((envId: string, type: 'local' | 'vm') => {
    setSelectedSidebarEnvId(envId);
    if (type === 'vm') {
      setExpandedSidebarVmId((prev) => (prev === envId ? null : envId));
    } else {
      setExpandedSidebarVmId(null);
    }
    setResourceTab('vm');
    controlPanelRef.current?.selectTarget(envId);
  }, []);

  const removeEnvironmentFromConfig = useCallback(async (envId: string) => {
    if (!window.electron?.getAppConfig || !window.electron?.setAppConfig) {
      throw new Error('Desktop config API is not available');
    }
    const envs = (await window.electron.getAppConfig('environments')) || [];
    const next = Array.isArray(envs) ? envs.filter((e: any) => e?.id !== envId) : [];
    await window.electron.setAppConfig({ environments: next });
    if (selectedSidebarEnvId === envId) {
      setSelectedSidebarEnvId('local');
      controlPanelRef.current?.selectTarget('local');
    }
    if (expandedSidebarVmId === envId) {
      setExpandedSidebarVmId(null);
    }
    window.dispatchEvent(new CustomEvent('environments-updated'));
  }, [expandedSidebarVmId, selectedSidebarEnvId]);

  const handleDeleteEnvironmentFromSidebar = useCallback(async (mode: 'hardware' | 'software') => {
    if (!pendingEnvironmentDelete || pendingEnvironmentDelete.type !== 'vm') return;
    setEnvironmentDeleteError(null);
    setEnvironmentDeleting(true);
    try {
      if (mode === 'hardware') {
        try {
          await deleteVm(pendingEnvironmentDelete.vmName || pendingEnvironmentDelete.name);
        } catch (hwError: any) {
          console.warn('Hardware delete failed, continuing with config cleanup:', hwError.message);
        }
      }
      await removeEnvironmentFromConfig(pendingEnvironmentDelete.id);
      setPendingEnvironmentDelete(null);
    } catch (error: any) {
      setEnvironmentDeleteError(String(error?.message || t('workspace.environment.errors.deleteFailed')));
    } finally {
      setEnvironmentDeleting(false);
    }
  }, [pendingEnvironmentDelete, removeEnvironmentFromConfig, t]);

  const handleExportEnvironmentFromSidebar = useCallback((item: SidebarEnvironmentItem) => {
    if (item.type !== 'vm') return;
    setPendingEnvironmentExport(item);
    setEnvironmentExportPath(`C:\\VMs\\Exports\\${item.vmName || item.name}`);
    setEnvironmentExportError(null);
    setEnvironmentExportSuccess(null);
  }, []);

  const handleBrowseExportPath = useCallback(async () => {
    try {
      const selected = await vmSelectExportDir();
      if (selected.canceled || !selected.path) return;
      setEnvironmentExportPath(selected.path);
    } catch (error: any) {
      setEnvironmentExportError(String(error?.message || t('workspace.environment.errors.exportFailed')));
    }
  }, [t]);

  const handleConfirmExportEnvironment = useCallback(async () => {
    if (!pendingEnvironmentExport || pendingEnvironmentExport.type !== 'vm') return;
    const exportPath = environmentExportPath.trim();
    if (!exportPath) {
      setEnvironmentExportError(t('workspace.environment.errors.exportPathRequired'));
      return;
    }
    setEnvironmentExporting(true);
    setEnvironmentExportError(null);
    setEnvironmentExportSuccess(null);
    try {
      const result = await vmExportToFolder({
        vmName: pendingEnvironmentExport.vmName || pendingEnvironmentExport.name,
        exportDir: exportPath,
      });
      if (!result.success) {
        throw new Error(result.error || t('workspace.environment.errors.exportFailed'));
      }
      setEnvironmentExportSuccess(
        t('workspace.environment.notices.exportSuccess', {
          path: result.exportPath || exportPath,
        })
      );
    } catch (error: any) {
      setEnvironmentExportError(String(error?.message || t('workspace.environment.errors.exportFailed')));
    } finally {
      setEnvironmentExporting(false);
    }
  }, [environmentExportPath, pendingEnvironmentExport, t]);

  // Chat Tabs 状态
  interface ChatTab {
    id: string;           // 唯一标识（新建时用临时 ID，保存后用 chatId）
    chatId: string | null; // Supabase chat ID（新建时为 null）
    title: string;
  }
  const [chatTabs, setChatTabs] = useState<ChatTab[]>([
    { id: 'new-chat-1', chatId: null, title: 'New Chat' }
  ]);
  const [activeChatTabId, setActiveChatTabId] = useState<string>('new-chat-1');

  // Chat Panel ref (用于调用 switchToChat 等方法)
  const chatPanelRef = useRef<ChatPanelRef>(null);
  const controlPanelRef = useRef<ControlPanelRef>(null);
  // Chat Tabs 滚动容器 ref
  const chatTabsScrollRef = useRef<HTMLDivElement>(null);

  // 滚动 Chat Tabs 到最右边
  const scrollChatTabsToEnd = useCallback(() => {
    setTimeout(() => {
      if (chatTabsScrollRef.current) {
        chatTabsScrollRef.current.scrollLeft = chatTabsScrollRef.current.scrollWidth;
      }
    }, 50); // 等待 DOM 更新
  }, []);

  // 当 ChatPanel 的 chatId 变化时，更新当前 tab 的 chatId 和 title
  const updateCurrentTabChatId = useCallback((newChatId: string | null, newTitle?: string) => {
    setChatTabs(prev => prev.map(tab => 
      tab.id === activeChatTabId 
        ? { 
            ...tab, 
            chatId: newChatId,
            title: newTitle || tab.title
          } 
        : tab
    ));
  }, [activeChatTabId]);

  // 添加新的 Chat Tab
  const addNewChatTab = useCallback(() => {
    const newTabId = `new-chat-${Date.now()}`;
    const newTab: ChatTab = {
      id: newTabId,
      chatId: null,
      title: 'New Chat'
    };
    setChatTabs(prev => [...prev, newTab]);
    setActiveChatTabId(newTabId);
    // 通知 ChatPanel 开始新对话
    chatPanelRef.current?.startNewChat();
    setShowHistory(false);
    // 滚动到新 Tab
    scrollChatTabsToEnd();
  }, [scrollChatTabsToEnd]);

  // 从历史记录打开 Chat Tab
  const openChatFromHistory = useCallback((chatId: string, title: string) => {
    // 检查是否已经有这个 chat 的 tab
    const existingTab = chatTabs.find(tab => tab.chatId === chatId);
    if (existingTab) {
      // 已存在，直接切换
      setActiveChatTabId(existingTab.id);
      chatPanelRef.current?.switchToChat(chatId);
    } else {
      // 不存在，创建新 tab
      const newTabId = `chat-${chatId}`;
      const newTab: ChatTab = {
        id: newTabId,
        chatId: chatId,
        title: title || 'Chat'
      };
      setChatTabs(prev => [...prev, newTab]);
      setActiveChatTabId(newTabId);
      chatPanelRef.current?.switchToChat(chatId);
      // 滚动到新 Tab
      scrollChatTabsToEnd();
    }
    setShowHistory(false);
  }, [chatTabs, scrollChatTabsToEnd]);

  // 关闭 Chat Tab
  const closeChatTab = useCallback((tabId: string) => {
    setChatTabs(prev => {
      const newTabs = prev.filter(tab => tab.id !== tabId);
      // 如果关闭的是当前 tab，切换到最后一个
      if (tabId === activeChatTabId && newTabs.length > 0) {
        const lastTab = newTabs[newTabs.length - 1];
        setActiveChatTabId(lastTab.id);
        if (lastTab.chatId) {
          chatPanelRef.current?.switchToChat(lastTab.chatId);
        } else {
          chatPanelRef.current?.startNewChat();
        }
      }
      // 如果没有 tab 了，创建一个新的
      if (newTabs.length === 0) {
        const newTab: ChatTab = {
          id: `new-chat-${Date.now()}`,
          chatId: null,
          title: 'New Chat'
        };
        setActiveChatTabId(newTab.id);
        chatPanelRef.current?.startNewChat();
        return [newTab];
      }
      return newTabs;
    });
  }, [activeChatTabId]);

  // 切换 Chat Tab
  const switchChatTab = useCallback((tabId: string) => {
    const tab = chatTabs.find(t => t.id === tabId);
    if (tab) {
      setActiveChatTabId(tabId);
      if (tab.chatId) {
        chatPanelRef.current?.switchToChat(tab.chatId);
      } else {
        chatPanelRef.current?.startNewChat();
      }
    }
  }, [chatTabs]);

  const isDraggingLeft = useRef(false);
  const isDraggingRight = useRef(false);
  
  // Work Tabs 滚动容器 ref
  const workTabsScrollRef = useRef<HTMLDivElement>(null);

  // 滚动 Work Tabs 到最右边
  const scrollWorkTabsToEnd = useCallback(() => {
    setTimeout(() => {
      if (workTabsScrollRef.current) {
        workTabsScrollRef.current.scrollLeft = workTabsScrollRef.current.scrollWidth;
      }
    }, 50); // 等待 DOM 更新
  }, []);

  const didHydrateTabsRef = useRef(false);
  const persistTimerRef = useRef<number | null>(null);

  // Restore tabs for existing project; new project will have no saved state => no tabs.
  useEffect(() => {
    const pid = projectId || currentProject?.id;
    if (!pid) return;

    didHydrateTabsRef.current = false;

    const restore = async () => {
      try {
        if (!window.electron?.getAppConfig) {
          didHydrateTabsRef.current = true;
          return;
        }
        const map = (await window.electron.getAppConfig('workspaceStateByProjectId')) as
          | Record<string, WorkspacePersistedStateV1 | undefined>
          | undefined;
        const saved = map?.[pid];

        const restoredTabs: WorkTab[] = Array.isArray(saved?.workTabs) ? (saved!.workTabs as WorkTab[]) : [];
        const restoredActive = typeof saved?.activeTabId === 'string' ? saved!.activeTabId : '';

        setWorkTabs(restoredTabs);
        setActiveTabId((prev) => {
          // Prefer saved activeTabId if it exists in restored tabs, else last tab, else empty.
          if (restoredTabs.some((t) => t.id === restoredActive)) return restoredActive;
          return restoredTabs.length ? restoredTabs[restoredTabs.length - 1].id : '';
        });
      } catch (e) {
        console.warn('[Workspace] Failed to restore tabs:', e);
        setWorkTabs([]);
        setActiveTabId('');
      } finally {
        didHydrateTabsRef.current = true;
      }
    };

    restore();

    // cleanup pending persist timers on project switch
    return () => {
      if (persistTimerRef.current) {
        window.clearTimeout(persistTimerRef.current);
        persistTimerRef.current = null;
      }
    };
  }, [projectId, currentProject?.id]);

  const persistWorkspaceTabs = useCallback(
    async (pid: string, tabs: PersistedWorkTab[], active: string) => {
      if (!window.electron?.getAppConfig || !window.electron?.setAppConfig) return;

      try {
        const existing =
          ((await window.electron.getAppConfig('workspaceStateByProjectId')) as
            | Record<string, WorkspacePersistedStateV1 | undefined>
            | undefined) || {};

        const next: Record<string, WorkspacePersistedStateV1 | undefined> = {
          ...existing,
          [pid]: {
            version: 1,
            updatedAt: Date.now(),
            workTabs: tabs,
            activeTabId: active,
          },
        };

        await window.electron.setAppConfig({ workspaceStateByProjectId: next });
      } catch (e) {
        console.warn('[Workspace] Failed to persist tabs:', e);
      }
    },
    []
  );

  // Persist tabs whenever they change (after hydration), per-project.
  useEffect(() => {
    const pid = projectId || currentProject?.id;
    if (!pid) return;
    if (!didHydrateTabsRef.current) return;

    if (persistTimerRef.current) {
      window.clearTimeout(persistTimerRef.current);
      persistTimerRef.current = null;
    }

    // debounce to avoid spamming disk on rapid interactions
    persistTimerRef.current = window.setTimeout(() => {
      const safeTabs: PersistedWorkTab[] = workTabs.map((t) => ({
        id: t.id,
        title: t.title,
        type: t.type,
        data: t.data,
      }));
      persistWorkspaceTabs(pid, safeTabs, activeTabId);
    }, 250);
  }, [workTabs, activeTabId, projectId, currentProject?.id, persistWorkspaceTabs]);

  // 打开 VM Tab
  const handleOpenVm = (vmId: string, title: string, vmName?: string) => {
    setSelectedWorkflowNode(null);
    const existingTab = workTabs.find((t) => t.type === 'vm' && t.data?.vmId === vmId);
    if (existingTab) {
      setActiveTabId(existingTab.id);
    } else {
      const newTab: WorkTab = {
        id: `vm-${vmId}`,
        title,
        type: 'vm',
        data: { vmId, vmName: vmName || title },
      };
      setWorkTabs([...workTabs, newTab]);
      setActiveTabId(newTab.id);
      // 滚动到新 Tab
      scrollWorkTabsToEnd();
    }
  };

  // 切换中间 Viewer 的全屏布局（仅保留顶部应用栏）
  const handleToggleViewerFullscreen = () => {
    setViewerFullscreen((prev) => !prev);
  };

  // 打开 Workflow Tab
  const handleOpenWorkflow = (workflowId?: string, title?: string) => {
    setSelectedWorkflowNode(null);
    // If workflowId not provided, open an unsaved workflow editor (uses example graph as a starting point).
    const tabId = workflowId ? `workflow-${workflowId}` : `workflow-unsaved-${Date.now()}`;
    const tabTitle = title || 'Workflow';
    
    const existingTab = workTabs.find((t) => t.id === tabId);

    if (existingTab) {
      setActiveTabId(existingTab.id);
    } else {
      const newTab: WorkTab = {
        id: tabId,
        title: tabTitle,
        type: 'workflow',
        data: workflowId ? { workflowId } : undefined,
      };
      setWorkTabs([...workTabs, newTab]);
      setActiveTabId(newTab.id);
      // 滚动到新 Tab
      scrollWorkTabsToEnd();
    }
  };

  // 打开文件 Tab
  const handleOpenFile = (filePath: string, fileName: string) => {
    setSelectedWorkflowNode(null);
    const fileTabId = `file-${filePath}`;
    const existingTab = workTabs.find((t) => t.id === fileTabId);
    
    if (existingTab) {
      setActiveTabId(existingTab.id);
    } else {
      const newTab: WorkTab = {
        id: fileTabId,
        title: fileName,
        type: 'file',
        data: { filePath, fileName },
      };
      setWorkTabs([...workTabs, newTab]);
      setActiveTabId(newTab.id);
      // 滚动到新 Tab
      scrollWorkTabsToEnd();
    }
  };

  // 继续上传（在用户确认删除后）
  const continueUploadAfterConfirm = useCallback(async (shouldDeleteCloudFiles: boolean = true) => {
    const presignResponse = pendingPresignResponseRef.current;
    const files = pendingFilesRef.current;

    if (!presignResponse || !files.length) {
      console.error('[Upload] 无法继续上传：缺少必要的数据');
      setIsUploading(false);
      setUploadDialogOpen(false);
      setDeleteConfirmDialogOpen(false);
      pendingPresignResponseRef.current = null;
      pendingFilesRef.current = [];
      setPendingDeletedFiles([]);
      resolveAndClearUploadBeforeSend();
      return;
    }

    // 关闭确认弹窗
    setDeleteConfirmDialogOpen(false);

    try {
      // 1. 删除云端多余的文件（如果存在且用户选择覆盖上传）
      if (shouldDeleteCloudFiles && presignResponse.deleted_files && presignResponse.deleted_files.length > 0) {
        console.log('[Upload] 需要删除的文件数量:', presignResponse.deleted_files.length);
        console.log('[Upload] 需要删除的文件列表:', presignResponse.deleted_files.map(f => ({
          s3_key: f.s3_key,
          filename: f.filename,
          delete_url: f.delete_url.substring(0, 100) + '...', // 只显示前100个字符
        })));
        setCurrentUploadFile('正在删除云端多余文件...');
        
        let deletedCount = 0;
        let failedCount = 0;
        
        for (const deletedFile of presignResponse.deleted_files) {
          try {
            console.log(`[Upload] 正在删除: ${deletedFile.s3_key}`);
            await deleteFileFromS3(deletedFile.delete_url);
            deletedCount++;
            console.log(`[Upload] ✅ 已删除云端文件: ${deletedFile.s3_key}`);
          } catch (error: any) {
            failedCount++;
            console.error(`[Upload] ❌ 删除文件失败 ${deletedFile.s3_key}:`, error);
            console.error(`[Upload] 错误详情:`, {
              message: error?.message,
              stack: error?.stack,
              delete_url: deletedFile.delete_url,
            });
            // 删除失败不影响上传流程，只记录错误
          }
        }
        
        console.log(`[Upload] 删除完成: 成功 ${deletedCount} 个，失败 ${failedCount} 个`);
      } else if (!shouldDeleteCloudFiles) {
        console.log('[Upload] 增量上传模式：跳过删除云端文件');
      } else {
        console.log('[Upload] 没有需要删除的文件 (deleted_files 为空或长度为 0)');
      }

      // 2. 上传每个文件
      const electronUpload = window.electron as any;
      if (!electronUpload?.uploadPresignedPut) {
        throw new Error('Electron 上传 API 不可用');
      }

      let uploadedCount = 0;
      const totalFiles = presignResponse.files.length;
      setTotalFileCount(totalFiles);

      // 若后端根据 etag 跳过了所有文件（无需上传），直接视为成功
      if (totalFiles === 0) {
        setIsUploading(false);
        setUploadDialogOpen(false);
        setCurrentUploadFile('');
        setUploadError(null);
        setUploadProgress(100);
        setUploadedFileCount(0);
        setTotalFileCount(0);
        pendingPresignResponseRef.current = null;
        pendingFilesRef.current = [];
        setPendingDeletedFiles([]);
        setUploadMessage({ type: 'success', text: t('workspace.upload.alreadyUpToDate') });
        setTimeout(() => setUploadMessage(null), 5000);
        markFileExplorerSynced();
        resolveAndClearUploadBeforeSend();
        return;
      }

      for (const presignFile of presignResponse.files) {
        // 找到对应的文件路径
        const fileInfo = files.find(
          (f) => f.name === presignFile.filename && f.relativePath === presignFile.path
        );
        if (!fileInfo) {
          console.warn(`File not found: ${presignFile.filename}`);
          continue;
        }

        try {
          // 更新当前上传的文件名
          setCurrentUploadFile(fileInfo.name);
          
          const requestId = `upload-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
          await electronUpload.uploadPresignedPut({
            requestId,
            filePath: fileInfo.path,
            uploadUrl: presignFile.upload_url,
            headers: presignFile.headers,
          });

          uploadedCount++;
          setUploadedFileCount(uploadedCount);
          setUploadProgress(Math.round((uploadedCount / totalFiles) * 100));
        } catch (error: any) {
          console.error(`Failed to upload ${presignFile.filename}:`, error);
          // 继续上传其他文件
        }
      }

      if (uploadedCount === 0) {
        throw new Error('所有文件上传失败');
      }

      // 3. 上传完成，关闭弹窗并显示成功提示
      setIsUploading(false);
      setUploadDialogOpen(false);
      setCurrentUploadFile('');
      setUploadError(null);
      setUploadProgress(0);
      setUploadedFileCount(0);
      setTotalFileCount(0);
      pendingPresignResponseRef.current = null;
      pendingFilesRef.current = [];
      setPendingDeletedFiles([]);
      setUploadMessage({
        type: 'success',
        text: t('workspace.upload.successMessage', { uploaded: uploadedCount, total: totalFiles }),
      });
      setTimeout(() => setUploadMessage(null), 5000);
      if (uploadedCount === totalFiles) {
        markFileExplorerSynced();
      }
      resolveAndClearUploadBeforeSend();
    } catch (error: any) {
      console.error('Upload failed:', error);
      // 发生错误时，在弹窗中显示错误信息，不立即关闭弹窗
      const errorMessage = error.message || '上传失败，请重试';
      setUploadError(errorMessage);
      setCurrentUploadFile('');
      setIsUploading(false);
      pendingPresignResponseRef.current = null;
      pendingFilesRef.current = [];
      setPendingDeletedFiles([]);
      resolveAndClearUploadBeforeSend();
      // 不关闭弹窗，让用户看到错误信息
    }
  }, [resolveAndClearUploadBeforeSend, t, markFileExplorerSynced]);

  // 上传文件到 S3
  const handleUploadFiles = useCallback(async () => {
    if (!currentProject || !fileTree.length) {
      setUploadMessage({ type: 'error', text: '没有可上传的文件' });
      setTimeout(() => setUploadMessage(null), 3000);
      return;
    }

    setIsUploading(true);
    setUploadProgress(0);
    setUploadMessage(null);
    setUploadDialogOpen(true);
    setUploadedFileCount(0);
    setCurrentUploadFile('');
    setUploadError(null);

    try {
      // 1. 获取项目根路径（用于计算相对路径）
      const electron = window.electron as any;
      let basePath = '';
      if (electron?.fsGetProjectRoot) {
        try {
          basePath = await electron.fsGetProjectRoot(currentProject.id);
        } catch (err) {
          console.warn('Failed to get project root path:', err);
        }
      }

      // 2. 收集所有文件（使用 basePath 计算相对路径）
      const files = collectFilesFromTree(fileTree, basePath);
      console.log('[Upload] 收集到的文件列表:', files);
      console.log('[Upload] 文件总数:', files.length);
      if (files.length === 0) {
        throw new Error('文件树中没有文件');
      }

      // 3. 为每个文件获取 etag（通过 Electron getFileMetadata），后端将据此判断是否需要生成预签名
      const filesWithEtag = await Promise.all(
        files.map(async (file) => {
          let etag: string | undefined;
          try {
            if (electron?.getFileMetadata) {
              const metadata = (await electron.getFileMetadata(file.path)) as
                | { size?: number; lastModified?: number; etag?: string }
                | null;
              if (metadata?.etag) etag = metadata.etag;
            }
          } catch (_) {
            // 获取 etag 失败时仍继续上传，仅不传 etag
          }
          return {
            filename: file.name,
            path: file.relativePath || file.name,
            content_type: guessContentType(file.name),
            etag,
          };
        })
      );

      // 4. 准备批量预签名请求
      const presignRequest = {
        project_id: currentProject.id,
        files: filesWithEtag,
      };

      // 5. 获取预签名 URL
      setCurrentUploadFile('正在准备上传...');
      const presignResponse = await batchPresignUpload(presignRequest);

      // 调试：打印响应内容
      console.log('[Upload] 预签名响应:', {
        project_id: presignResponse.project_id,
        files_count: presignResponse.files?.length || 0,
        deleted_files_count: presignResponse.deleted_files?.length || 0,
        deleted_files: presignResponse.deleted_files,
      });

      // 6. 保存数据以便后续使用
      pendingPresignResponseRef.current = presignResponse;
      pendingFilesRef.current = files;

      // 7. 检查是否有需要删除的文件，如果有则显示确认弹窗
      if (presignResponse.deleted_files && presignResponse.deleted_files.length > 0) {
        console.log('[Upload] 检测到需要删除的文件，显示确认弹窗');
        // 保存待删除文件列表用于显示
        setPendingDeletedFiles(presignResponse.deleted_files);
        // 关闭上传进度弹窗，显示确认弹窗
        setUploadDialogOpen(false);
        setDeleteConfirmDialogOpen(true);
        setIsUploading(false);
        return;
      }

      // 8. 如果没有需要删除的文件，直接继续上传
      await continueUploadAfterConfirm();
      resolveAndClearUploadBeforeSend();
    } catch (error: any) {
      console.error('Upload failed:', error);
      // 发送前上传流程中若因「文件树没有文件」报错，不弹窗提示，直接放行让消息发送
      if (isUploadBeforeSendRef.current && error?.message === '文件树中没有文件') {
        setUploadDialogOpen(false);
        setUploadError(null);
        setCurrentUploadFile('');
        setIsUploading(false);
        pendingPresignResponseRef.current = null;
        pendingFilesRef.current = [];
        setPendingDeletedFiles([]);
        resolveAndClearUploadBeforeSend();
        return;
      }
      // 发生错误时，在弹窗中显示错误信息，不立即关闭弹窗
      const errorMessage = error.message || '上传失败，请重试';
      setUploadError(errorMessage);
      setCurrentUploadFile('');
      setIsUploading(false);
      pendingPresignResponseRef.current = null;
      pendingFilesRef.current = [];
      setPendingDeletedFiles([]);
      resolveAndClearUploadBeforeSend();
      // 不关闭弹窗，让用户看到错误信息
    }
  }, [currentProject, fileTree, continueUploadAfterConfirm, resolveAndClearUploadBeforeSend]);

  // 取消上传
  const handleCancelUpload = useCallback(() => {
    // 注意：目前 Electron API 不支持取消，这里只是关闭弹窗
    // 文件可能仍在后台上传
    setIsUploading(false);
    setUploadDialogOpen(false);
    setUploadError(null);
    setUploadProgress(0);
    setUploadedFileCount(0);
    setTotalFileCount(0);
    setCurrentUploadFile('');
    pendingPresignResponseRef.current = null;
    pendingFilesRef.current = [];
    setPendingDeletedFiles([]);
    resolveAndClearUploadBeforeSend();
  }, [resolveAndClearUploadBeforeSend]);

  // 取消删除确认（关闭确认弹窗并取消上传）
  const handleCancelDeleteConfirm = useCallback(() => {
    setDeleteConfirmDialogOpen(false);
    setIsUploading(false);
    setUploadDialogOpen(false);
    setUploadError(null);
    setUploadProgress(0);
    setUploadedFileCount(0);
    setTotalFileCount(0);
    setCurrentUploadFile('');
    pendingPresignResponseRef.current = null;
    pendingFilesRef.current = [];
    setPendingDeletedFiles([]);
    resolveAndClearUploadBeforeSend();
  }, [resolveAndClearUploadBeforeSend]);

  // 确认删除并继续上传
  const handleConfirmDeleteAndUpload = useCallback((shouldDelete: boolean) => {
    // 重新打开上传进度弹窗
    setUploadDialogOpen(true);
    setIsUploading(true);
    // 继续上传流程，传递是否删除云端文件的参数
    continueUploadAfterConfirm(shouldDelete);
  }, [continueUploadAfterConfirm]);

  // 关闭上传弹窗（用于错误时关闭）
  const handleCloseUploadDialog = useCallback(() => {
    setIsUploading(false);
    setUploadDialogOpen(false);
    setUploadError(null);
    setUploadProgress(0);
    setUploadedFileCount(0);
    setTotalFileCount(0);
    setCurrentUploadFile('');
    pendingPresignResponseRef.current = null;
    pendingFilesRef.current = [];
    setPendingDeletedFiles([]);
    resolveAndClearUploadBeforeSend();
  }, [resolveAndClearUploadBeforeSend]);

  /** 发送聊天前先触发左侧文件资源管理器的上传，上传完成（或取消/无文件）后再 resolve */
  const runUploadBeforeSend = useCallback((): Promise<boolean> => {
    if (!currentProject || !fileTree.length) {
      // 发送触发时无文件不弹错误提示，直接放行让消息发送
      return Promise.resolve(true);
    }
    return new Promise<boolean>((resolve) => {
      uploadBeforeSendResolveRef.current = resolve;
      isUploadBeforeSendRef.current = true;
      handleUploadFiles();
    });
  }, [currentProject, fileTree.length, handleUploadFiles]);

  // 从云端同步文件到本地
  // silent: true 时不弹进度框，用于节点完成时后台静默同步
  const handleSyncFiles = useCallback(async (silent = false) => {
    if (!currentProject) {
      if (!silent) {
        setSyncMessage({ type: 'error', text: '请先选择项目' });
        setTimeout(() => setSyncMessage(null), 3000);
      }
      return;
    }

    if (silent && silentSyncInProgressRef.current) {
      // 标记为待执行，当前 sync 完成后自动重跑
      silentSyncPendingRef.current = true;
      console.log('[Sync] Silent sync already in progress, queued for retry');
      return;
    }
    if (silent) {
      silentSyncInProgressRef.current = true;
      silentSyncPendingRef.current = false;
    } else {
      setIsSyncing(true);
      setSyncProgress(0);
      setSyncMessage(null);
      setSyncDialogOpen(true);
      setDownloadedFileCount(0);
      setCurrentSyncFile('');
      setSyncError(null);
    }

    try {
      // 1. 获取项目根路径（用于计算相对路径）
      const electron = window.electron as any;
      let basePath = '';
      if (electron?.fsGetProjectRoot) {
        try {
          const rootPath = await electron.fsGetProjectRoot(currentProject.id);
          if (rootPath) {
            basePath = rootPath;
          }
        } catch (error) {
          console.warn('Failed to get project root path:', error);
        }
      }

      // 2. 收集所有本地文件信息（包含元数据）
      if (!silent) setCurrentSyncFile('正在收集本地文件信息...');
      const localFiles = await collectFilesWithMetadata(fileTree, basePath);
      console.log('[Sync] 收集到的本地文件列表:', localFiles);
      console.log('[Sync] 文件总数:', localFiles.length);

      // 3. 调用同步接口，获取需要同步的文件列表
      if (!silent) setCurrentSyncFile('正在检查云端文件...');
      const syncRequest = {
        project_id: currentProject.id,
        local_files: localFiles,
      };

      const syncResponse = await batchSyncPresign(syncRequest);
      console.log('[Sync] 需要同步的文件:', syncResponse.files_to_sync);
      console.log('[Sync] 需要同步的文件数:', syncResponse.total_count);

      if (syncResponse.files_to_sync.length === 0) {
        markFileExplorerSynced();
        // 没有需要同步的文件
        if (silent) {
          silentSyncInProgressRef.current = false;
          const refreshFn = (window as any).__fileExplorerRefresh;
          if (refreshFn && typeof refreshFn === 'function') refreshFn();
          // 如果有待执行的 sync，延迟后重试
          if (silentSyncPendingRef.current) {
            silentSyncPendingRef.current = false;
            setTimeout(() => handleSyncFiles(true), 1000);
          }
        } else {
          setIsSyncing(false);
          setSyncDialogOpen(false);
          setSyncMessage({
            type: 'success',
            text: '所有文件已是最新版本',
          });
          setTimeout(() => setSyncMessage(null), 5000);
        }
        return;
      }

      // 4. 下载每个需要同步的文件
      const electronDownload = window.electron as any;
      if (!electronDownload?.downloadPresignedGet) {
        throw new Error('Electron 下载 API 不可用');
      }

      let downloadedCount = 0;
      const totalFiles = syncResponse.files_to_sync.length;
      if (!silent) setTotalSyncFileCount(totalFiles);

      for (const syncFile of syncResponse.files_to_sync) {
        // 构建本地文件路径（在 try 块外定义，以便在 catch 中使用）
        // syncFile.path 是从 S3 key 提取的相对路径，直接相对于项目根目录
        // 例如：如果 S3 key 是 "projects/xxx/subdir/file.txt"，path 就是 "subdir/file.txt"
        // 如果 S3 key 是 "projects/xxx/file.txt"，path 就是 "file.txt"
        let relativePath = syncFile.path || syncFile.filename;
        
        // 验证 basePath 是否存在
        if (!basePath || !basePath.trim()) {
          console.error('[Sync] basePath 为空，无法下载文件');
          if (!silent) setSyncError(`项目根路径未设置，无法同步文件: ${syncFile.filename}`);
          continue;
        }
        
        // 确定路径分隔符（Windows 使用 \，Unix 使用 /）
        const pathSeparator = basePath.includes('\\') ? '\\' : '/';
        const normalizedBasePath = basePath.replace(/[/\\]+$/, ''); // 移除末尾的分隔符
        const normalizedRelativePath = relativePath.replace(/^[/\\]+/, ''); // 移除开头的分隔符
        
        // 构建完整路径：basePath/relativePath（直接在项目根目录下）
        // 统一使用系统路径分隔符
        const finalPath = normalizedRelativePath
          ? `${normalizedBasePath}${pathSeparator}${normalizedRelativePath.replace(/\//g, pathSeparator).replace(/\\/g, pathSeparator)}`
          : `${normalizedBasePath}${pathSeparator}${syncFile.filename}`;

        try {
          console.log('[Sync] 开始下载文件:', {
            filename: syncFile.filename,
            syncFilePath: syncFile.path,
            relativePath,
            basePath,
            localFilePath: finalPath,
            downloadUrl: syncFile.download_url,
          });

          // 更新当前下载的文件名
          if (!silent) setCurrentSyncFile(syncFile.filename);
          
          // 确保目录存在（通过 Electron API）
          const electron = window.electron as any;
          if (electron?.ensureDirectoryExists) {
            const dirPath = finalPath.substring(0, finalPath.lastIndexOf(pathSeparator));
            if (dirPath && dirPath !== normalizedBasePath) {
              try {
                await electron.ensureDirectoryExists(dirPath);
              } catch (dirError: any) {
                console.warn(`[Sync] 创建目录失败，但继续尝试下载: ${dirError.message || dirError}`);
              }
            }
          }
          
          const requestId = `download-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
          // 注意：S3 预签名 GET URL 的签名不包含请求头
          // 添加额外的请求头（如 Content-Type）会导致签名验证失败（403 错误）
          // 因此我们不传递任何 headers
          const downloadResult = await electronDownload.downloadPresignedGet({
            requestId,
            filePath: finalPath,
            downloadUrl: syncFile.download_url,
            headers: {}, // 不传递任何 headers，避免签名验证失败
          });

          // 检查下载结果
          if (!downloadResult.success) {
            const errorMsg = downloadResult.error || `下载失败: ${syncFile.filename}`;
            throw new Error(errorMsg);
          }

          // 验证文件是否真的下载成功（检查文件是否存在）
          if (electron?.getFileMetadata) {
            try {
              const metadata = await electron.getFileMetadata(finalPath);
              if (!metadata) {
                throw new Error(`文件下载后不存在: ${finalPath}`);
              }
              console.log('[Sync] 文件下载成功并验证:', {
                filename: syncFile.filename,
                localFilePath: finalPath,
                size: metadata.size,
              });
            } catch (verifyError: any) {
              console.warn(`[Sync] 文件验证失败，但下载可能已成功: ${verifyError.message || verifyError}`);
              // 不抛出错误，因为下载可能已经成功，只是验证失败
            }
          } else {
            console.log('[Sync] 文件下载完成（无法验证）:', {
              filename: syncFile.filename,
              localFilePath: finalPath,
            });
          }

          downloadedCount++;
          if (!silent) {
            setDownloadedFileCount(downloadedCount);
            setSyncProgress(Math.round((downloadedCount / totalFiles) * 100));
          }
        } catch (error: any) {
          console.error(`[Sync] 下载失败 ${syncFile.filename}:`, error);
          console.error('[Sync] 错误详情:', {
            filename: syncFile.filename,
            syncFilePath: syncFile.path,
            relativePath,
            basePath,
            localFilePath: finalPath,
            downloadUrl: syncFile.download_url,
            error: error.message || error,
            errorStack: error.stack,
          });
          
          // 如果这是第一个错误，设置错误消息（但不中断同步）
          if (!silent && downloadedCount === 0) {
            setSyncError(`下载失败: ${syncFile.filename} - ${error.message || error}`);
          }
          // 继续下载其他文件，但记录错误
        }
      }

      // 5. 同步完成，处理结果
      if (downloadedCount === totalFiles) {
        markFileExplorerSynced();
      }
      if (silent) {
        silentSyncInProgressRef.current = false;
        setTimeout(() => {
          const refreshFn = (window as any).__fileExplorerRefresh;
          if (refreshFn && typeof refreshFn === 'function') refreshFn();
        }, 500);
        // 如果有待执行的 sync，延迟后重试
        if (silentSyncPendingRef.current) {
          silentSyncPendingRef.current = false;
          setTimeout(() => handleSyncFiles(true), 1000);
        }
      } else {
        if (downloadedCount === 0) {
          // 所有文件都下载失败
          setSyncError(`所有文件下载失败（共 ${totalFiles} 个文件）`);
          setIsSyncing(false);
        } else if (downloadedCount < totalFiles) {
          // 部分文件下载失败
          const failedCount = totalFiles - downloadedCount;
          setIsSyncing(false);
          setSyncDialogOpen(false);
          setCurrentSyncFile('');
          setSyncProgress(0);
          setDownloadedFileCount(0);
          setTotalSyncFileCount(0);
          setSyncMessage({
            type: 'success',
            text: `成功同步 ${downloadedCount}/${totalFiles} 个文件（${failedCount} 个失败）`,
          });
          setTimeout(() => setSyncMessage(null), 5000);
        } else {
          // 所有文件都成功
          setIsSyncing(false);
          setSyncDialogOpen(false);
          setCurrentSyncFile('');
          setSyncError(null);
          setSyncProgress(0);
          setDownloadedFileCount(0);
          setTotalSyncFileCount(0);
          setSyncMessage({
            type: 'success',
            text: `成功同步 ${downloadedCount}/${totalFiles} 个文件`,
          });
          setTimeout(() => setSyncMessage(null), 5000);
        }
        // 6. 刷新文件树以显示新下载的文件
        setTimeout(() => {
          const refreshFn = (window as any).__fileExplorerRefresh;
          if (refreshFn && typeof refreshFn === 'function') {
            console.log('[Sync] 手动刷新文件树');
            refreshFn();
          }
        }, 1000);
      }
    } catch (error: any) {
      console.error('Sync failed:', error);
      if (silent) {
        silentSyncInProgressRef.current = false;
        const refreshFn = (window as any).__fileExplorerRefresh;
        if (refreshFn && typeof refreshFn === 'function') refreshFn();
        // 如果有待执行的 sync，延迟后重试
        if (silentSyncPendingRef.current) {
          silentSyncPendingRef.current = false;
          setTimeout(() => handleSyncFiles(true), 1000);
        }
      } else {
        const errorMessage = error.message || '同步失败，请重试';
        setSyncError(errorMessage);
        setCurrentSyncFile('');
        setIsSyncing(false);
      }
    }
  }, [currentProject, fileTree, markFileExplorerSynced]);

  // 取消同步
  const handleCancelSync = useCallback(() => {
    // 注意：目前 Electron API 不支持取消，这里只是关闭弹窗
    // 文件可能仍在后台下载
    setIsSyncing(false);
    setSyncDialogOpen(false);
    setSyncError(null);
    setSyncProgress(0);
    setDownloadedFileCount(0);
    setTotalSyncFileCount(0);
    setCurrentSyncFile('');
  }, []);

  // 关闭同步弹窗（用于错误时关闭）
  const handleCloseSyncDialog = useCallback(() => {
    setIsSyncing(false);
    setSyncDialogOpen(false);
    setSyncError(null);
    setSyncProgress(0);
    setDownloadedFileCount(0);
    setTotalSyncFileCount(0);
    setCurrentSyncFile('');
  }, []);

  // ==================== Skills Upload/Sync ====================

  // 继续 skills 上传（确认删除后）
  const continueSkillsUploadAfterConfirm = useCallback(async (shouldDeleteCloudFiles: boolean = true) => {
    const presignResponse = pendingSkillsPresignRef.current;
    const rawFiles = pendingSkillsRawFilesRef.current;
    if (!presignResponse || !rawFiles.length) {
      setIsUploadingSkills(false);
      setSkillsUploadDialogOpen(false);
      resolveAndClearSkillsUploadBeforeSend();
      return;
    }

    try {
      // 如果需要删除云端多余文件
      if (shouldDeleteCloudFiles && presignResponse.deleted_files?.length) {
        setCurrentSkillsUploadFile('正在清理云端文件...');
        for (const df of presignResponse.deleted_files) {
          try {
            await deleteSkillFileFromS3(df.delete_url);
          } catch (e: any) {
            console.warn('[SkillsUpload] 删除云端文件失败:', e.message);
          }
        }
      }

      // 上传文件
      const filesToUpload = presignResponse.files.filter((f) => f.upload_url);
      setTotalSkillsFileCount(filesToUpload.length);

      if (filesToUpload.length === 0) {
        setIsUploadingSkills(false);
        setSkillsUploadDialogOpen(false);
        setSkillsUploadMessage({ type: 'success', text: '所有文件已是最新' });
        setTimeout(() => setSkillsUploadMessage(null), 5000);
        resolveAndClearSkillsUploadBeforeSend();
        return;
      }

      let uploadedCount = 0;
      for (const fileInfo of filesToUpload) {
        const matchedRaw = rawFiles.find(
          (r) => r.name === fileInfo.filename && r.relativePath === fileInfo.path
        );
        if (!matchedRaw) continue;

        setCurrentSkillsUploadFile(fileInfo.filename);
        await uploadSkillFileToS3(matchedRaw.absolutePath, fileInfo.upload_url, fileInfo.headers);
        uploadedCount++;
        setUploadedSkillsFileCount(uploadedCount);
        setSkillsUploadProgress(Math.round((uploadedCount / filesToUpload.length) * 100));
      }

      setIsUploadingSkills(false);
      setSkillsUploadDialogOpen(false);
      setSkillsUploadError(null);
      setSkillsUploadMessage({ type: 'success', text: `成功上传 ${uploadedCount} 个文件` });
      setTimeout(() => setSkillsUploadMessage(null), 5000);
    } catch (error: any) {
      console.error('[SkillsUpload] 上传失败:', error);
      setSkillsUploadError(error.message || '上传失败');
      setCurrentSkillsUploadFile('');
      setIsUploadingSkills(false);
    } finally {
      pendingSkillsPresignRef.current = null;
      pendingSkillsRawFilesRef.current = [];
      setPendingSkillsDeletedFiles([]);
      resolveAndClearSkillsUploadBeforeSend();
    }
  }, [resolveAndClearSkillsUploadBeforeSend]);

  // Skills 上传入口
  const handleUploadSkills = useCallback(async () => {
    if (!skillsRootPath || !user?.id) {
      setSkillsUploadMessage({ type: 'error', text: 'Skills 文件夹不可用' });
      setTimeout(() => setSkillsUploadMessage(null), 3000);
      resolveAndClearSkillsUploadBeforeSend();
      return;
    }

    setIsUploadingSkills(true);
    setSkillsUploadProgress(0);
    setSkillsUploadMessage(null);
    setSkillsUploadDialogOpen(true);
    setUploadedSkillsFileCount(0);
    setCurrentSkillsUploadFile('');
    setSkillsUploadError(null);

    try {
      setCurrentSkillsUploadFile('正在收集文件...');
      const { files, rawFiles } = await collectSkillsFilesWithMetadata(skillsRootPath);
      if (files.length === 0) {
        throw new Error('Skills 文件夹中没有文件');
      }

      setCurrentSkillsUploadFile('正在准备上传...');
      const presignResponse = await batchPresignSkillsUpload(files);

      pendingSkillsPresignRef.current = presignResponse;
      pendingSkillsRawFilesRef.current = rawFiles;

      // 检查是否有需要删除的文件
      if (presignResponse.deleted_files && presignResponse.deleted_files.length > 0) {
        setPendingSkillsDeletedFiles(presignResponse.deleted_files);
        setSkillsUploadDialogOpen(false);
        setSkillsDeleteConfirmOpen(true);
        setIsUploadingSkills(false);
        return;
      }

      await continueSkillsUploadAfterConfirm();
    } catch (error: any) {
      console.error('[SkillsUpload] 失败:', error);
      if (isSkillsUploadBeforeSendRef.current && error?.message === 'Skills 文件夹中没有文件') {
        setSkillsUploadDialogOpen(false);
        setIsUploadingSkills(false);
        resolveAndClearSkillsUploadBeforeSend();
        return;
      }
      setSkillsUploadError(error.message || '上传失败');
      setCurrentSkillsUploadFile('');
      setIsUploadingSkills(false);
      pendingSkillsPresignRef.current = null;
      pendingSkillsRawFilesRef.current = [];
      resolveAndClearSkillsUploadBeforeSend();
    }
  }, [skillsRootPath, user?.id, continueSkillsUploadAfterConfirm, resolveAndClearSkillsUploadBeforeSend]);

  // Skills 删除确认回调
  const handleSkillsConfirmDeleteAndUpload = useCallback((shouldDelete: boolean) => {
    setSkillsDeleteConfirmOpen(false);
    setSkillsUploadDialogOpen(true);
    setIsUploadingSkills(true);
    continueSkillsUploadAfterConfirm(shouldDelete);
  }, [continueSkillsUploadAfterConfirm]);

  const handleSkillsCancelDeleteConfirm = useCallback(() => {
    setSkillsDeleteConfirmOpen(false);
    setIsUploadingSkills(false);
    setSkillsUploadDialogOpen(false);
    pendingSkillsPresignRef.current = null;
    pendingSkillsRawFilesRef.current = [];
    setPendingSkillsDeletedFiles([]);
    resolveAndClearSkillsUploadBeforeSend();
  }, [resolveAndClearSkillsUploadBeforeSend]);

  const handleCancelSkillsUpload = useCallback(() => {
    setIsUploadingSkills(false);
    setSkillsUploadDialogOpen(false);
    setSkillsUploadError(null);
    setSkillsUploadProgress(0);
    setUploadedSkillsFileCount(0);
    setTotalSkillsFileCount(0);
    setCurrentSkillsUploadFile('');
    pendingSkillsPresignRef.current = null;
    pendingSkillsRawFilesRef.current = [];
    resolveAndClearSkillsUploadBeforeSend();
  }, [resolveAndClearSkillsUploadBeforeSend]);

  const handleCloseSkillsUploadDialog = useCallback(() => {
    setIsUploadingSkills(false);
    setSkillsUploadDialogOpen(false);
    setSkillsUploadError(null);
    setSkillsUploadProgress(0);
    setUploadedSkillsFileCount(0);
    setTotalSkillsFileCount(0);
    setCurrentSkillsUploadFile('');
    pendingSkillsPresignRef.current = null;
    pendingSkillsRawFilesRef.current = [];
    resolveAndClearSkillsUploadBeforeSend();
  }, [resolveAndClearSkillsUploadBeforeSend]);

  // Skills 同步（从云端下载）
  const handleSyncSkills = useCallback(async () => {
    if (!skillsRootPath || !user?.id) {
      setSkillsSyncMessage({ type: 'error', text: 'Skills 文件夹不可用' });
      setTimeout(() => setSkillsSyncMessage(null), 3000);
      return;
    }

    setIsSyncingSkills(true);
    setSkillsSyncProgress(0);
    setSkillsSyncMessage(null);
    setSkillsSyncDialogOpen(true);
    setDownloadedSkillsFileCount(0);
    setCurrentSkillsSyncFile('');
    setSkillsSyncError(null);

    try {
      setCurrentSkillsSyncFile('正在收集本地文件信息...');
      const { files: localFiles } = await collectSkillsFilesWithMetadata(skillsRootPath);

      setCurrentSkillsSyncFile('正在检查云端文件...');
      const syncResponse = await batchSyncSkillsPresign(localFiles);

      if (syncResponse.files_to_sync.length === 0) {
        setIsSyncingSkills(false);
        setSkillsSyncDialogOpen(false);
        setSkillsSyncMessage({ type: 'success', text: '所有文件已是最新版本' });
        setTimeout(() => setSkillsSyncMessage(null), 5000);
        return;
      }

      const totalFiles = syncResponse.files_to_sync.length;
      setTotalSkillsSyncFileCount(totalFiles);
      let downloadedCount = 0;
      const pathSep = skillsRootPath.includes('\\') ? '\\' : '/';
      const basePath = skillsRootPath.replace(/[/\\]+$/, '');

      for (const syncFile of syncResponse.files_to_sync) {
        const relativePath = syncFile.path || syncFile.filename;
        const normalizedRelPath = relativePath.replace(/^[/\\]+/, '').replace(/\//g, pathSep).replace(/\\/g, pathSep);
        const finalPath = normalizedRelPath
          ? `${basePath}${pathSep}${normalizedRelPath}`
          : `${basePath}${pathSep}${syncFile.filename}`;

        try {
          setCurrentSkillsSyncFile(syncFile.filename);

          // 确保目录存在
          const electron = window.electron as any;
          if (electron?.ensureDirectoryExists) {
            const dirPath = finalPath.substring(0, finalPath.lastIndexOf(pathSep));
            if (dirPath && dirPath !== basePath) {
              await electron.ensureDirectoryExists(dirPath).catch(() => {});
            }
          }

          await downloadSkillFileFromS3(finalPath, syncFile.download_url);
          downloadedCount++;
          setDownloadedSkillsFileCount(downloadedCount);
          setSkillsSyncProgress(Math.round((downloadedCount / totalFiles) * 100));
        } catch (error: any) {
          console.error(`[SkillsSync] 下载失败 ${syncFile.filename}:`, error);
          if (downloadedCount === 0) {
            setSkillsSyncError(`下载失败: ${syncFile.filename} - ${error.message}`);
          }
        }
      }

      setIsSyncingSkills(false);
      setSkillsSyncDialogOpen(false);
      setSkillsSyncError(null);
      setSkillsSyncMessage({ type: 'success', text: `成功同步 ${downloadedCount}/${totalFiles} 个文件` });
      setTimeout(() => setSkillsSyncMessage(null), 5000);

      // 显式刷新 Skills 文件树，避免 fs.watch 在 Windows 上对新建子目录检测不可靠
      setTimeout(() => {
        const refreshFn = (window as any).__skillsExplorerRefresh;
        if (refreshFn && typeof refreshFn === 'function') refreshFn();
      }, 500);
    } catch (error: any) {
      console.error('[SkillsSync] 失败:', error);
      setSkillsSyncError(error.message || '同步失败');
      setCurrentSkillsSyncFile('');
      setIsSyncingSkills(false);
    }
  }, [skillsRootPath, user?.id]);

  const handleCancelSkillsSync = useCallback(() => {
    setIsSyncingSkills(false);
    setSkillsSyncDialogOpen(false);
    setSkillsSyncError(null);
    setSkillsSyncProgress(0);
    setDownloadedSkillsFileCount(0);
    setTotalSkillsSyncFileCount(0);
    setCurrentSkillsSyncFile('');
  }, []);

  const handleCloseSkillsSyncDialog = useCallback(() => {
    setIsSyncingSkills(false);
    setSkillsSyncDialogOpen(false);
    setSkillsSyncError(null);
    setSkillsSyncProgress(0);
    setDownloadedSkillsFileCount(0);
    setTotalSkillsSyncFileCount(0);
    setCurrentSkillsSyncFile('');
  }, []);

  /** 发送前检查 skills 是否需要上传 */
  const runSkillsUploadBeforeSend = useCallback((): Promise<boolean> => {
    if (!skillsRootPath || !user?.id) {
      return Promise.resolve(true);
    }
    return new Promise<boolean>((resolve) => {
      skillsUploadBeforeSendResolveRef.current = resolve;
      isSkillsUploadBeforeSendRef.current = true;
      handleUploadSkills();
    });
  }, [skillsRootPath, user?.id, handleUploadSkills]);

  // ==================== 计算 ChatPanel 需要的同步状态 ====================
  // 将上传/同步状态统一为一个 SyncProgressInfo 对象传给 ChatPanel
  const chatSyncProgress = useMemo((): SyncProgressInfo | null => {
    // 优先显示上传进度（发送前上传触发的）
    if (isUploadBeforeSendRef.current && (isUploading || uploadDialogOpen)) {
      return {
        type: 'upload',
        currentFileName: currentUploadFile,
        completedCount: uploadedFileCount,
        totalCount: totalFileCount,
        progress: uploadProgress,
        error: uploadError || undefined,
      };
    }
    // Skills 上传进度
    if (isSkillsUploadBeforeSendRef.current && (isUploadingSkills || skillsUploadDialogOpen)) {
      return {
        type: 'upload',
        currentFileName: currentSkillsUploadFile,
        completedCount: uploadedSkillsFileCount,
        totalCount: totalSkillsFileCount,
        progress: skillsUploadProgress,
        error: skillsUploadError || undefined,
      };
    }
    // 同步进度（下载）— 不在 Chat 中显示（保留 Dialog）
    // if (isSyncing && syncDialogOpen) { ... }
    // Skills 同步进度 — 不在 Chat 中显示（保留 Dialog）
    // if (isSyncingSkills && skillsSyncDialogOpen) { ... }
    return null;
  }, [
    isUploading, uploadDialogOpen, currentUploadFile, uploadedFileCount, totalFileCount, uploadProgress, uploadError,
    isUploadingSkills, skillsUploadDialogOpen, currentSkillsUploadFile, uploadedSkillsFileCount, totalSkillsFileCount, skillsUploadProgress, skillsUploadError,
  ]);

  // 计算删除确认状态（仅在发送前上传时在 Chat 中显示）
  const chatDeleteConfirmation = useMemo(() => {
    // 普通文件的删除确认（发送前上传）
    if (isUploadBeforeSendRef.current && deleteConfirmDialogOpen && pendingDeletedFiles.length > 0) {
      return {
        deletedFiles: pendingDeletedFiles as DeletedFileInfo[],
      };
    }
    // Skills 删除确认（发送前上传）
    if (isSkillsUploadBeforeSendRef.current && skillsDeleteConfirmOpen && pendingSkillsDeletedFiles.length > 0) {
      return {
        deletedFiles: pendingSkillsDeletedFiles as DeletedFileInfo[],
      };
    }
    return null;
  }, [deleteConfirmDialogOpen, pendingDeletedFiles, skillsDeleteConfirmOpen, pendingSkillsDeletedFiles]);

  // 取消同步的统一处理
  const handleChatCancelSync = useCallback(() => {
    if (isUploadBeforeSendRef.current && (isUploading || uploadDialogOpen)) {
      handleCancelUpload();
      resolveAndClearUploadBeforeSend(false); // 取消上传，不继续发送
    } else if (isSkillsUploadBeforeSendRef.current && (isUploadingSkills || skillsUploadDialogOpen)) {
      handleCancelSkillsUpload();
      resolveAndClearSkillsUploadBeforeSend(false); // 取消上传，不继续发送
    }
  }, [isUploading, uploadDialogOpen, isUploadingSkills, skillsUploadDialogOpen, handleCancelUpload, handleCancelSkillsUpload, resolveAndClearUploadBeforeSend, resolveAndClearSkillsUploadBeforeSend]);

  // 确认删除的统一处理
  const handleChatConfirmDelete = useCallback((shouldDelete: boolean) => {
    if (isUploadBeforeSendRef.current && deleteConfirmDialogOpen) {
      handleConfirmDeleteAndUpload(shouldDelete);
    } else if (isSkillsUploadBeforeSendRef.current && skillsDeleteConfirmOpen) {
      handleSkillsConfirmDeleteAndUpload(shouldDelete);
    }
  }, [deleteConfirmDialogOpen, skillsDeleteConfirmOpen, handleConfirmDeleteAndUpload, handleSkillsConfirmDeleteAndUpload]);

  // 取消删除确认的统一处理
  const handleChatCancelDeleteConfirm = useCallback(() => {
    if (isUploadBeforeSendRef.current && deleteConfirmDialogOpen) {
      handleCancelDeleteConfirm();
      resolveAndClearUploadBeforeSend(false); // 取消确认，不继续发送
    } else if (isSkillsUploadBeforeSendRef.current && skillsDeleteConfirmOpen) {
      handleSkillsCancelDeleteConfirm();
      resolveAndClearSkillsUploadBeforeSend(false); // 取消确认，不继续发送
    }
  }, [deleteConfirmDialogOpen, skillsDeleteConfirmOpen, handleCancelDeleteConfirm, handleSkillsCancelDeleteConfirm, resolveAndClearUploadBeforeSend, resolveAndClearSkillsUploadBeforeSend]);

  /**
   * 关闭一个 Work Tab（可靠版）
   * - 如果关闭的是当前 active tab：自动切到“关闭后剩余 tabs 的最后一个”
   * - 如果都关完了：activeTabId 置空
   */
  const closeWorkTab = useCallback((tabId: string) => {
    setWorkTabs((prev) => {
      const next = prev.filter((t) => t.id !== tabId);
      setActiveTabId((prevActive) => {
        if (prevActive !== tabId) return prevActive;
        return next.length ? next[next.length - 1].id : '';
      });
      return next;
    });
  }, []);

  /**
   * 批量关闭 Work Tabs（用于删除 workflow / environment 后同步关 tab）
   */
  const closeWorkTabsWhere = useCallback((predicate: (t: WorkTab) => boolean) => {
    setWorkTabs((prev) => {
      const idsToRemove = new Set(prev.filter(predicate).map((t) => t.id));
      if (idsToRemove.size === 0) return prev;

      const next = prev.filter((t) => !idsToRemove.has(t.id));
      setActiveTabId((prevActive) => (idsToRemove.has(prevActive) ? (next.length ? next[next.length - 1].id : '') : prevActive));
      return next;
    });
  }, []);

  // 删除 workflow 后：关闭对应 workflow tab
  const handleDeleteWorkflow = useCallback(
    (workflowId: string) => {
      closeWorkTabsWhere((t) => t.type === 'workflow' && t.data?.workflowId === workflowId);
    },
    [closeWorkTabsWhere]
  );

  // 删除 environment 后：关闭对应 vm tab
  const handleDeleteEnvironment = useCallback(
    (envId: string) => {
      closeWorkTabsWhere((t) => t.type === 'vm' && t.data?.vmId === envId);
    },
    [closeWorkTabsWhere]
  );

  const handleCollapse = () => {
    // 切换到侧边栏模式
    setIsSidebarMode(true);
    // 窗口收缩到屏幕右侧
    (window.electron as any)?.shrinkWindow?.();
  };

  const handleExpand = () => {
    // 展开到完整工作区模式
    setIsSidebarMode(false);
    // 窗口恢复到工作区大小
    (window.electron as any)?.expandWindow?.();
  };

  const handleToggleMaximize = () => {
    (window.electron as any)?.toggleMaximize?.();
    setIsMaximized(prev => !prev);
  };

  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      if (isDraggingLeft.current) {
        // 减去 Activity Bar 的宽度 (48px)，使拖拽跟手
        const newWidth = Math.max(150, Math.min(500, e.clientX - 48));
        setLeftWidth(newWidth);
        document.body.style.cursor = 'col-resize';
        e.preventDefault();
      } else if (isDraggingRight.current) {
        const newWidth = Math.max(300, Math.min(800, window.innerWidth - e.clientX));
        setRightWidth(newWidth);
        document.body.style.cursor = 'col-resize';
        e.preventDefault();
      } else if (controlPanelResizing.current) {
        // Control panel vertical resize - drag up to increase height
        const deltaY = controlPanelStartY.current - e.clientY;
        const newHeight = Math.max(CONTROL_PANEL_MIN_HEIGHT, Math.min(600, controlPanelStartHeight.current + deltaY));
        setControlPanelHeight(newHeight);
        document.body.style.cursor = 'row-resize';
        e.preventDefault();
      }
    };

    const handleMouseUp = () => {
      if (isDraggingLeft.current || isDraggingRight.current || controlPanelResizing.current) {
        isDraggingLeft.current = false;
        isDraggingRight.current = false;
        controlPanelResizing.current = false;
        document.body.style.cursor = 'default';
      }
    };

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);

    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, []);

  // Sidebar/compact window mode: Electron shrinkWindow typically makes the window very narrow.
  // In that case, we render a chat-only layout and remove inner split borders/resizers.
  useEffect(() => {
    const compute = () => {
      // Threshold chosen to match typical "right sidebar" width while keeping normal layouts unaffected.
      setIsCompactWindow(window.innerWidth <= 520);
    };
    compute();
    window.addEventListener('resize', compute);
    return () => window.removeEventListener('resize', compute);
  }, []);

  // 切换工作区 tab 时：如果不是 workflow tab，清除选中节点
  useEffect(() => {
    const active = workTabs.find(t => t.id === activeTabId);
    if (active?.type !== 'workflow') {
      setSelectedWorkflowNode(null);
    }
  }, [activeTabId, workTabs]);

  // Keep activeTabId valid: if current active tab disappears, fallback to last tab or empty.
  useEffect(() => {
    if (!activeTabId) return;
    if (workTabs.some((t) => t.id === activeTabId)) return;
    setActiveTabId(workTabs.length ? workTabs[workTabs.length - 1].id : '');
  }, [activeTabId, workTabs]);

  const handleUpdateWorkflowNode = useCallback((nodeId: string, patch: Record<string, any>) => {
    workflowNodeApiRef.current?.updateNodeData(nodeId, patch);
    // 同步当前选中 node 的本地快照（让左侧表单立即反映最新值）
    setSelectedWorkflowNode(prev =>
      prev && prev.id === nodeId ? ({ ...prev, data: { ...(prev.data as any), ...patch } } as any) : prev
    );
  }, []);

  return (
    <>
      {/* 删除确认弹窗 - 仅在非发送前上传时显示（发送前上传时在 ChatPanel 中显示卡片） */}
      <DeleteConfirmationDialog
        open={deleteConfirmDialogOpen && !isUploadBeforeSendRef.current}
        deletedFiles={pendingDeletedFiles}
        onConfirm={handleConfirmDeleteAndUpload}
        onCancel={handleCancelDeleteConfirm}
      />
      
      {/* 上传进度弹窗 - 仅在非发送前上传时显示 */}
      <UploadProgressDialog
        open={uploadDialogOpen && !isUploadBeforeSendRef.current}
        currentFileName={currentUploadFile}
        uploadedCount={uploadedFileCount}
        totalCount={totalFileCount}
        progress={uploadProgress}
        error={uploadError || undefined}
        onCancel={handleCancelUpload}
        onClose={handleCloseUploadDialog}
      />
      
      {/* 同步进度弹窗 - 保留（用于手动点击同步按钮） */}
      <SyncProgressDialog
        open={syncDialogOpen}
        currentFileName={currentSyncFile}
        downloadedCount={downloadedFileCount}
        totalCount={totalSyncFileCount}
        progress={syncProgress}
        error={syncError || undefined}
        onCancel={handleCancelSync}
        onClose={handleCloseSyncDialog}
      />

      {/* Skills 上传进度弹窗 - 仅在非发送前上传时显示 */}
      <UploadProgressDialog
        open={skillsUploadDialogOpen && !isSkillsUploadBeforeSendRef.current}
        currentFileName={currentSkillsUploadFile}
        uploadedCount={uploadedSkillsFileCount}
        totalCount={totalSkillsFileCount}
        progress={skillsUploadProgress}
        error={skillsUploadError || undefined}
        onCancel={handleCancelSkillsUpload}
        onClose={handleCloseSkillsUploadDialog}
      />

      {/* Skills 同步进度弹窗 */}
      <SyncProgressDialog
        open={skillsSyncDialogOpen}
        currentFileName={currentSkillsSyncFile}
        downloadedCount={downloadedSkillsFileCount}
        totalCount={totalSkillsSyncFileCount}
        progress={skillsSyncProgress}
        error={skillsSyncError || undefined}
        onCancel={handleCancelSkillsSync}
        onClose={handleCloseSkillsSyncDialog}
      />

      {/* Skills 删除确认弹窗 - 仅在非发送前上传时显示 */}
      <DeleteConfirmationDialog
        open={skillsDeleteConfirmOpen && !isSkillsUploadBeforeSendRef.current}
        deletedFiles={pendingSkillsDeletedFiles}
        onConfirm={handleSkillsConfirmDeleteAndUpload}
        onCancel={handleSkillsCancelDeleteConfirm}
      />
      
      <div className="flex flex-col h-screen bg-canvas text-[#111] overflow-hidden font-sans selection:bg-orange-500/20 relative">
      {/* ===== 全局统一顶栏 (Global Header) ===== */}
      <header className="draggable flex items-center justify-between px-3 h-[32px] bg-[#F2F1EE] border-b border-divider flex-shrink-0 z-50">
        {/* Left: Brand/Logo + Switch Project Button - Allow drag；侧边栏模式仅保留 Logo，不显示 Home/Switch Project */}
        <div className="flex items-center gap-1.5 select-none min-w-0">
          <img src="./useit-logo-no-text.svg" alt="Logo" className="w-6 h-6 opacity-80 no-drag mr-1.5" />
          {!isSidebarMode && (
            <>
              {/* Home Button - 返回 Quick Start */}
              <button
                onClick={() => {
                  // 清空所有 workTabs，显示 Quick Start 页面
                  setWorkTabs([]);
                  setActiveTabId('');
                }}
                className="no-drag flex items-center rounded-sm text-black/60 hover:bg-black/5 transition-colors text-xs font-medium px-1 py-1"
                title={t('workspace.header.home')}
              >
                <span>{t('workspace.header.home')}</span>
              </button>
              {/* Switch Project Button */}
              <button
                onClick={() => {
                  // 关闭当前项目，ProjectRoute 会自动重定向到项目选择页
                  closeProject();
                }}
                className="no-drag flex items-center rounded-sm text-black/60 hover:bg-black/5 transition-colors text-xs font-medium px-1 py-1"
                title={t('workspace.header.switchProject')}
              >
                <span>{t('workspace.header.switchProject')}</span>
              </button>
            </>
          )}
        </div>

        {/* Center: Project Name - Allow drag */}
        {!isCompactWindow && (
          <div className="flex items-center justify-center gap-2 text-[11px] font-medium text-black/60 select-none flex-1 min-w-0">
            <Folder className="w-3 h-3 text-black/40" />
            <span className="truncate">{currentProject?.name || t('workspace.header.untitledProject')}</span>
          </div>
        )}

        {/* Right: Window Controls - No drag for buttons */}
        <div className="flex items-center justify-end gap-1 no-drag flex-shrink-0">
          {/* 侧边栏模式：显示展开按钮带文字（优化蓝色） */}
          {isSidebarMode ? (
            <button
              onClick={handleExpand}
              className="no-drag flex items-center gap-1.5 px-1.5 py-0.5 bg-blue-100/50 hover:bg-blue-100 text-blue-700 hover:text-blue-900 transition-all duration-200 text-xs font-medium tracking-wide rounded-sm"
              title={t('workspace.header.expandTooltip')}
            >
              <LayoutDashboard className="w-3.5 h-3.5 stroke-[2]" />
              <span>{t('workspace.header.expandToWorkspace')}</span>
            </button>
          ) : (
            <WindowControlBtn
              onClick={handleCollapse}
              icon={<PanelRight className="w-3.5 h-3.5" />}
              title={t('workspace.header.collapseToSidebar')}
              hoverColor="hover:bg-orange-50 hover:text-orange-600"
            />
          )}
          
          <WindowControlBtn
            onClick={startTour}
            icon={<HelpCircle className="w-3.5 h-3.5" />}
            title={t('workspace.header.guideTour')}
          />
          
          <div className="w-px h-3 bg-black/10 mx-1.5" />
          <WindowControlBtn onClick={() => (window.electron as any)?.minimize?.()} icon={<Minus className="w-3.5 h-3.5" />} title={t('workspace.header.minimize')} />
          <WindowControlBtn 
            onClick={handleToggleMaximize} 
            icon={isMaximized ? <Copy className="w-3.5 h-3.5" /> : <Square className="w-3.5 h-3.5" />} 
            title={isMaximized ? t('workspace.header.restore') : t('workspace.header.maximize')}
          />
          <WindowControlBtn
            onClick={() => (window.electron as any)?.close?.()}
            icon={<X className="w-3.5 h-3.5" />}
            hoverColor="hover:bg-red-600 hover:text-white"
            title={t('workspace.header.close')}
          />
        </div>
      </header>

      {/* ===== 主要内容区域 (Main Content) ===== */}
      <div className="flex flex-1 min-h-0 relative flex-row overflow-hidden">
        {/* ===== 左侧：Activity Bar + 侧边栏 ===== */}
        {!viewerFullscreen && !isCompactWindow && !isSidebarMode && (
          <div data-tour="left-panel" className="flex flex-shrink-0 h-full">
            {/* Activity Bar */}
            <ActivityBar activeActivity={activeActivity} onActivityChange={setActiveActivity} />
            
            {/* 侧边栏内容区域 */}
            {activeActivity && (
              <div
                className={`flex-shrink-0 flex flex-col min-h-0 bg-canvas transition-all duration-200 border-r border-divider`}
                style={{ width: leftWidth }}
              >
                {activeActivity === 'explorer' && (
                  <div data-tour="explorer" className="flex flex-col h-full">
                    {/* Explorer Header */}
                    <header className="flex items-center justify-between px-3 h-[32px] bg-[#F2F1EE] border-b border-divider flex-shrink-0">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-black/40 select-none">
                        {t('workspace.fileExplorer.title')}
                      </span>
                      <div className="flex items-center gap-2 flex-nowrap">
                        {(uploadMessage || syncMessage) && (
                          <div
                            className={`flex items-center gap-1 px-2 py-0.5 text-[10px] rounded whitespace-nowrap min-w-0 ${
                              (uploadMessage || syncMessage)?.type === 'success'
                                ? 'text-green-700 bg-green-100'
                                : 'text-red-700 bg-red-100'
                            }`}
                            title={(uploadMessage || syncMessage)?.text}
                          >
                            {(uploadMessage || syncMessage)?.type === 'success' ? (
                              <CheckCircle2 className="w-3 h-3 flex-shrink-0" />
                            ) : (
                              <AlertCircle className="w-3 h-3 flex-shrink-0" />
                            )}
                            <span className="truncate max-w-[120px]">
                              {(uploadMessage || syncMessage)?.text}
                            </span>
                          </div>
                        )}
                        <button
                          onClick={() => handleSyncFiles()}
                          disabled={isSyncing || !currentProject}
                          className="flex items-center justify-center p-1.5 text-black/60 hover:text-black/80 hover:bg-black/5 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex-shrink-0"
                          title={isSyncing ? '同步中...' : '从云端同步文件到本地'}
                        >
                          <Download className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={handleUploadFiles}
                          disabled={isUploading || !currentProject}
                          className="flex items-center justify-center p-1.5 text-black/60 hover:text-black/80 hover:bg-black/5 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex-shrink-0"
                          title={isUploading ? '上传中...' : '上传文件到云端'}
                        >
                          <Upload className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </header>
                    <div className="flex-1 min-h-0 flex flex-col min-w-0">
                      <div className="flex-1 min-h-0 min-w-0">
                        <FileExplorer 
                          projectId={projectId || currentProject?.id}
                          onFileOpen={handleOpenFile}
                          onFileTreeChange={setFileTree}
                          onAddToChat={(filePath, fileName, type) => {
                            chatPanelRef.current?.addFile?.(filePath, fileName, type);
                          }}
                        />
                      </div>
                      <WorkspaceDropZone
                        workspacePath={currentProject?.path ? `${currentProject.path.replace(/[/\\]+$/, '')}/workspace` : ''}
                        onFilesAdded={() => (window as any).__fileExplorerRefresh?.()}
                        disabled={!currentProject?.path}
                      />
                    </div>
                  </div>
                )}

                {activeActivity === 'environment' && (
                  <div className="flex flex-col h-full">
                    <header className="flex items-center justify-between px-3 h-[32px] bg-[#F2F1EE] border-b border-divider flex-shrink-0">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-black/40 select-none">
                        {t('workspace.environment.title')}
                      </span>
                      <span className="text-[9px] font-mono text-black/30 bg-black/5 px-1 rounded-sm">
                        {sidebarEnvItems.filter((item) => item.available).length}
                      </span>
                    </header>
                    <div className="flex-1 min-h-0 flex flex-col bg-canvas-sub/20">
                      <div className="flex-1 min-h-0 overflow-y-auto">
                        {sidebarEnvItems.map((item) => {
                          const isSelected = selectedSidebarEnvId === item.id;
                          const canSelect = item.type === 'vm' ? true : item.available;
                          const showSnapshotsInline = expandedSidebarVmId === item.id && item.type === 'vm';
                          const dotColor =
                            item.status === 'running'
                              ? 'bg-emerald-500'
                              : item.status === 'off'
                                ? 'bg-neutral-400'
                                : item.available
                                  ? 'bg-blue-500'
                                  : 'bg-neutral-300';
                          return (
                            <div
                              key={item.id}
                              className="border-b border-divider/50"
                              onContextMenu={(e) => {
                                if (item.type !== 'vm') return;
                                e.preventDefault();
                                e.stopPropagation();
                                setEnvironmentContextMenu({
                                  x: e.clientX,
                                  y: e.clientY,
                                  item,
                                });
                              }}
                            >
                              <div
                                className={`w-full h-[32px] px-2 flex items-center gap-1 transition-colors ${
                                  isSelected ? 'bg-white text-black' : 'text-black/60 hover:bg-black/5 hover:text-black/90'
                                } ${!canSelect ? 'opacity-40' : ''}`}
                              >
                                <button
                                  type="button"
                                  disabled={!canSelect}
                                  onClick={() => handleOpenEnvironmentFromSidebar(item.id, item.type)}
                                  className={`min-w-0 flex-1 h-full px-1 flex items-center gap-2 text-left ${
                                    !canSelect ? 'cursor-not-allowed' : ''
                                  }`}
                                >
                                  <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${dotColor}`} />
                                  {item.type === 'vm' ? (
                                    <Box className="w-3.5 h-3.5 flex-shrink-0 text-black/45" />
                                  ) : (
                                    <Monitor className="w-3.5 h-3.5 flex-shrink-0 text-black/45" />
                                  )}
                                  <span className="text-[11px] font-medium truncate flex-1">{item.name}</span>
                                </button>
                                {item.type === 'vm' ? (
                                  <>
                                    <button
                                      type="button"
                                      className="p-1 rounded text-black/45 hover:bg-black/5 hover:text-black/75 transition-colors"
                                      title={t('workspace.snapshots.actions.refresh')}
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        if (expandedSidebarVmId !== item.id) {
                                          setSelectedSidebarEnvId(item.id);
                                          setExpandedSidebarVmId(item.id);
                                          return;
                                        }
                                        void loadSidebarSnapshots();
                                      }}
                                      disabled={sidebarSnapshotLoading && expandedSidebarVmId === item.id}
                                    >
                                      <RefreshCw className={`w-3 h-3 ${sidebarSnapshotLoading && expandedSidebarVmId === item.id ? 'animate-spin' : ''}`} />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleOpenEnvironmentFromSidebar(item.id, item.type)}
                                      className="p-1 rounded text-black/45 hover:bg-black/5 hover:text-black/75 transition-colors"
                                      title={showSnapshotsInline ? 'Collapse' : 'Expand'}
                                    >
                                      {showSnapshotsInline ? (
                                        <ChevronDown className="w-3 h-3 text-black/40" />
                                      ) : (
                                        <ChevronRight className="w-3 h-3 text-black/40" />
                                      )}
                                    </button>
                                  </>
                                ) : null}
                              </div>

                              {showSnapshotsInline && (
                                <div className="bg-white/70 border-t border-divider/40">
                                  {sidebarSnapshotError ? (
                                    <div className="px-3 pb-2 text-[10px] text-red-600 truncate" title={sidebarSnapshotError}>
                                      {sidebarSnapshotError}
                                    </div>
                                  ) : null}

                                  <div className="max-h-[180px] overflow-y-auto">
                                    {sidebarSnapshotTree.length > 0 ? (
                                      <div className="py-1">
                                        {renderSidebarSnapshotNodes(sidebarSnapshotTree)}
                                      </div>
                                    ) : (
                                      <div className="px-3 py-2 text-[10px] text-black/35">
                                        {sidebarSnapshotLoading ? t('workspace.snapshots.loading') : t('workspace.snapshots.empty')}
                                      </div>
                                    )}
                                  </div>
                                </div>
                              )}
                            </div>
                          );
                        })}
                        <div className="px-2 py-1.5">
                          <button
                            type="button"
                            onClick={() => {
                              setResourceTab('vm');
                              controlPanelRef.current?.createVm();
                            }}
                            className="w-full h-[26px] px-2 inline-flex items-center justify-center gap-1.5 text-[10px] font-semibold rounded-sm border border-dashed border-black/15 text-black/50 hover:text-black/85 hover:bg-black/5 hover:border-black/25 transition-colors"
                            title={t('workspace.environment.actions.addVm')}
                          >
                            <Plus className="w-3 h-3" />
                            <span>{t('workspace.environment.actions.addVm')}</span>
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
                
                {activeActivity === 'search' && (
                  <>
                    {/* Search Header */}
                    <header className="flex items-center px-3 h-[32px] bg-[#F2F1EE] border-b border-divider flex-shrink-0">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-black/40 select-none">
                        {t('workspace.search.title')}
                      </span>
                    </header>
                    <div className="flex-1 min-h-0">
                      <SearchPanel 
                        fileTree={fileTree}
                        onFileOpen={handleOpenFile}
                      />
                    </div>
                  </>
                )}

                {activeActivity === 'skills' && (
                  <>
                    <header className="flex items-center justify-between px-3 h-[32px] bg-[#F2F1EE] border-b border-divider flex-shrink-0">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-black/40 select-none">
                        Skills
                      </span>
                      <div className="flex items-center gap-2 flex-nowrap">
                        {(skillsUploadMessage || skillsSyncMessage) && (
                          <div
                            className={`flex items-center gap-1 px-2 py-0.5 text-[10px] rounded whitespace-nowrap min-w-0 ${
                              (skillsUploadMessage || skillsSyncMessage)?.type === 'success'
                                ? 'text-green-700 bg-green-100'
                                : 'text-red-700 bg-red-100'
                            }`}
                            title={(skillsUploadMessage || skillsSyncMessage)?.text}
                          >
                            {(skillsUploadMessage || skillsSyncMessage)?.type === 'success' ? (
                              <CheckCircle2 className="w-3 h-3 flex-shrink-0" />
                            ) : (
                              <AlertCircle className="w-3 h-3 flex-shrink-0" />
                            )}
                            <span className="truncate max-w-[120px]">
                              {(skillsUploadMessage || skillsSyncMessage)?.text}
                            </span>
                          </div>
                        )}
                        <button
                          onClick={handleSyncSkills}
                          disabled={isSyncingSkills}
                          className="flex items-center justify-center p-1.5 text-black/60 hover:text-black/80 hover:bg-black/5 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex-shrink-0"
                          title={isSyncingSkills ? '同步中...' : '从云端同步 Skills 到本地'}
                        >
                          <Download className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={handleUploadSkills}
                          disabled={isUploadingSkills}
                          className="flex items-center justify-center p-1.5 text-black/60 hover:text-black/80 hover:bg-black/5 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex-shrink-0"
                          title={isUploadingSkills ? '上传中...' : '上传 Skills 到云端'}
                        >
                          <Upload className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </header>
                    <div className="flex-1 min-h-0 flex flex-col">
                      <div className="flex-1 min-h-0">
                        <SkillsExplorer ref={skillsExplorerRef} rootPath={skillsRootPath} onFileOpen={handleOpenFile} onFileTreeChange={setSkillsFileTree} />
                      </div>
                      <div className="mx-2 mt-2 mb-3 min-w-0 py-2 px-2 text-[11px] text-black/50 text-center select-none">
                        {t('workspace.fileExplorer.skillsDragHint')}
                      </div>
                    </div>
                  </>
                )}

                {activeActivity === 'workflow' && (
                  <WorkflowList
                    selectedId={controlPanelSelectedWorkflowId}
                    onSelect={(workflow: WorkflowListItem) => {
                      setControlPanelSelectedWorkflowId(workflow.id);
                      setResourceTab('workflow');
                      handleOpenWorkflow(workflow.id, workflow.name);
                      chatPanelRef.current?.selectAgent?.(`workflow:${workflow.id}`);
                    }}
                    onCreate={(workflow) => {
                      setControlPanelSelectedWorkflowId(workflow.id);
                      handleOpenWorkflow(workflow.id, workflow.name);
                    }}
                    onDelete={(workflowId) => {
                      if (controlPanelSelectedWorkflowId === workflowId) {
                        setControlPanelSelectedWorkflowId(null);
                      }
                      handleDeleteWorkflow(workflowId);
                    }}
                  />
                )}

                {activeActivity === 'api' && (
                  <ApiPanel />
                )}

                {activeActivity === 'remote' && (
                  <RemoteControlPanel />
                )}
                <PanelHint
                  panelId={activeActivity}
                  message={t(`workspace.${activeActivity === 'explorer' ? 'fileExplorer' : activeActivity}.panelHint`)}
                />
              </div>
            )}
          </div>
        )}

        {/* ===== 中间：工作区 (Workspace) ===== */}
        {!isCompactWindow && !isSidebarMode && (
          <div className="flex-1 flex flex-col min-w-0 bg-canvas overflow-hidden">
          {/* 第二层：Work Tabs (现在是中间列的顶层) */}
          {!viewerFullscreen && workTabs.length > 0 && (
            <header data-tour="work-tabs" className="flex items-end px-0 h-[32px] bg-[#F2F1EE] border-b border-divider flex-shrink-0 relative z-20">
              <div 
                ref={workTabsScrollRef}
                className="flex h-full items-end flex-1 min-w-0 scrollbar-thin-horizontal"
                onWheel={(e) => {
                  // 将垂直滚轮转换为横向滚动
                  if (e.deltaY !== 0) {
                    e.currentTarget.scrollLeft += e.deltaY;
                    e.preventDefault();
                  }
                }}
              >
                {workTabs.map((tab) => {
                  const isActive = tab.id === activeTabId;
                  return (
                    <div
                      key={tab.id}
                      onClick={() => setActiveTabId(tab.id)}
                      className={`
                          group flex items-center gap-2 px-3 h-full min-w-[120px] max-w-[200px] text-xs font-medium select-none cursor-pointer border-r border-divider relative flex-shrink-0
                          ${isActive ? 'bg-[#F8F9FA] text-black/90' : 'bg-transparent text-black/50 hover:bg-black/5 hover:text-black/80'}
                        `}
                      style={isActive ? { marginBottom: '-1px', height: '33px', borderBottom: '1px solid #F8F9FA', zIndex: 10 } : {}}
                    >
                      {isActive && <div className="absolute top-0 left-0 right-0 h-[2px] bg-orange-500" />}
                      {tab.type === 'vm' ? (
                        <Monitor className="w-3.5 h-3.5 flex-shrink-0" />
                      ) : tab.type === 'file' ? (
                        <FileText className="w-3.5 h-3.5 flex-shrink-0" />
                      ) : (
                        <GitBranch className="w-3.5 h-3.5 flex-shrink-0" />
                      )}
                      <span className="truncate flex-1">{tab.title}</span>

                      {/* Close Button */}
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          closeWorkTab(tab.id);
                        }}
                        className={`
                            p-0.5 rounded-sm hover:bg-black/10 hover:text-red-500 transition-colors
                            ${isActive ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'}
                          `}
                      >
                        <X className="w-3 h-3" />
                      </button>
                    </div>
                  );
                })}
              </div>
            </header>
          )}

          {/* 主视图区域 */}
          <div data-tour="main-viewer" className="flex-1 min-h-0 relative bg-[#F8F9FA] z-10">
            {workTabs.length === 0 ? (
              <EmptyWorkspaceGuide 
                onSetEnvironment={() => setResourceTab('vm')}
                onSelectLocal={async () => {
                  setResourceTab('vm'); // Ensure tab is visible
                  if (window.electron?.setAppConfig) {
                    await window.electron.setAppConfig({ activeTargetId: 'local' });
                    setCurrentEnvName('Local Machine (This PC)');
                  }
                  // Trigger ControlPanel to select 'local'
                  controlPanelRef.current?.selectTarget('local');
                }}
                onCreateVm={() => {
                  setResourceTab('vm');
                  // Trigger ControlPanel to start creation flow
                  controlPanelRef.current?.createVm();
                }}
                onCreateWorkflow={(templateName) => handleOpenWorkflow(undefined, templateName)}
                onForkWorkflow={(workflowId) => handleOpenWorkflow(workflowId)}
                onSelectAgent={(agentId) => chatPanelRef.current?.selectAgent?.(agentId)}
                onCollapse={handleCollapse}
                projectId={projectId || currentProject?.id}
                currentEnvName={currentEnvName}
              />
            ) : (
              workTabs.map((tab) => {
                const isActive = tab.id === activeTabId;
                // 使用 visibility 而非 display:none，避免 noVNC canvas 黑屏
                const wrapperStyle: React.CSSProperties = {
                  position: 'absolute',
                  inset: 0,
                  width: '100%',
                  height: '100%',
                  visibility: isActive ? 'visible' : 'hidden',
                  pointerEvents: isActive ? 'auto' : 'none',
                };

                if (tab.type === 'vm') {
                  return (
                    <div key={tab.id} style={wrapperStyle}>
                      <ScreenViewer
                        isFullscreen={viewerFullscreen}
                        onToggleFullscreen={handleToggleViewerFullscreen}
                        initialVmName={tab.data?.vmName}
                        initialEnvId={tab.data?.vmId}
                      />
                    </div>
                  );
                }

                if (tab.type === 'file') {
                  return (
                    <div key={tab.id} style={wrapperStyle}>
                      <FileViewer
                        filePath={tab.data?.filePath ?? ''}
                        fileName={tab.data?.fileName || tab.title}
                        onClose={() => closeWorkTab(tab.id)}
                        onFileOpen={handleOpenFile}
                      />
                    </div>
                  );
                }

                // Workflow tabs: 只渲染当前活动的，避免多个 React Flow 实例互相干扰
                if (!isActive) {
                  return null;
                }

                return (
                  <div key={tab.id} style={wrapperStyle}>
                    <WorkflowEditor
                      key={tab.data?.workflowId || tab.id}
                      workflowId={tab.data?.workflowId}
                      onNodeApiReady={(api) => {
                        workflowNodeApiRef.current = api;
                      }}
                      onNodeSelect={(node) => {
                        setSelectedWorkflowNode(node as any);
                        // 点击 node 时：如果用户当前不在看 Agent Environment，才自动切到 workflow 面板
                        // 这样用户手动切回 Agent Environment 后，不会被强行抢回 workflow
                        if (node && resourceTab !== 'vm') setResourceTab('workflow');
                      }}
                    />
                  </div>
                );
              })
            )}
          </div>

          {/* 控制面板 (下半部分) - 全屏时高度压缩为 0，但保持挂载以保留状态 */}
          <div
            data-tour="control-panel"
            className={`flex-shrink-0 z-10 bg-canvas transition-[height] duration-200 overflow-visible relative ${
              viewerFullscreen ? 'pointer-events-none' : ''
            }`}
            style={{ 
              height: viewerFullscreen 
                ? 0 
                : controlPanelMode === 'collapsed' 
                  ? CONTROL_PANEL_HEADER_HEIGHT 
                  : controlPanelMode === 'maximized'
                    ? '100%'
                    : controlPanelHeight 
            }}
          >
            <ControlPanel
              ref={controlPanelRef}
              activeTab={resourceTab}
              onTabChange={setResourceTab}
              onOpenVm={handleOpenVm}
              onOpenWorkflow={handleOpenWorkflow}
              selectedWorkflowNode={selectedWorkflowNode}
              onUpdateWorkflowNode={handleUpdateWorkflowNode}
              onDeleteWorkflow={handleDeleteWorkflow}
              onDeleteEnvironment={handleDeleteEnvironment}
              activeWorkflowId={controlPanelSelectedWorkflowId}
              panelMode={controlPanelMode}
              onPanelModeChange={setControlPanelMode}
              onResizeStart={(e) => {
                controlPanelResizing.current = true;
                controlPanelStartY.current = e.clientY;
                controlPanelStartHeight.current = controlPanelHeight;
                e.preventDefault();
              }}
              onWorkflowSelect={setControlPanelSelectedWorkflowId}
            />
          </div>
          </div>
        )}

        {/* ===== ChatPanel 收起时的展开按钮 ===== */}
        {!isSidebarMode && isChatPanelCollapsed && !viewerFullscreen && (
          <div className="absolute top-1/2 right-0 -translate-y-1/2 z-50 no-drag">
            <button
              onClick={() => setIsChatPanelCollapsed(false)}
              className="group flex items-center justify-center w-4 h-12 bg-canvas border border-divider border-r-0 hover:w-6 hover:bg-black/5 dark:hover:bg-white/10 transition-all duration-200 shadow-sm"
              title={t('workspace.chat.expandPanel')}
            >
              <ChevronLeft className="w-3 h-3 text-black/30 dark:text-white/30 group-hover:text-black/60 dark:group-hover:text-white/60 transition-colors" />
            </button>
          </div>
        )}

        {/* ===== 右侧：助手区 (Assistant) ===== */}
        <div
          data-tour="chat-panel"
          className={`flex flex-col bg-canvas z-10 h-full transition-all duration-200 border-l border-divider ${
            viewerFullscreen || (!isSidebarMode && isChatPanelCollapsed) ? 'pointer-events-none border-l-0' : ''
          }`}
          style={{ 
            width: viewerFullscreen ? 0 : (!isSidebarMode && isChatPanelCollapsed) ? 0 : (isCompactWindow || isSidebarMode) ? '100%' : rightWidth,
            overflow: 'hidden'
          }}
        >
          {/* 第二层：聊天工具栏 (Chat Toolbar / Tab Bar) - 现在是右侧列的顶层，与工作区Tabs对齐 */}
          <div className={`flex items-end justify-between h-[32px] border-b border-divider bg-[#F2F1EE] flex-shrink-0 pl-0 pr-2 ${!isCompactWindow ? 'border-l border-divider' : ''}`}>
            {/* 左侧：Chat Tabs - 可横向滚动，隐藏滚动条，支持滚轮横向滚动 */}
            <div 
              ref={chatTabsScrollRef}
              className="flex items-end h-full gap-0 flex-1 min-w-0 scrollbar-thin-horizontal"
              onWheel={(e) => {
                // 将垂直滚轮转换为横向滚动
                if (e.deltaY !== 0) {
                  e.currentTarget.scrollLeft += e.deltaY;
                  e.preventDefault();
                }
              }}
            >
              {chatTabs.map((tab) => {
                const isActive = tab.id === activeChatTabId;
                return (
                  <div
                    key={tab.id}
                    className={`group flex items-center gap-1.5 px-3 h-full text-xs font-medium select-none cursor-pointer relative transition-colors ${
                      isActive
                        ? 'bg-canvas text-black/90 border-r border-divider'
                        : 'text-black/50 hover:text-black/70 hover:bg-black/5'
                    } ${isActive ? 'top-[1px]' : ''}`}
                    onClick={() => switchChatTab(tab.id)}
                  >
                    {/* 顶部橙色高亮条（仅活动 tab） */}
                    {isActive && (
                      <div className="absolute top-0 left-0 right-0 h-[2px] bg-orange-500" />
                    )}
                    <span className="truncate max-w-[120px]">{tab.title}</span>
                    {/* 关闭按钮 */}
                    {chatTabs.length > 1 && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          closeChatTab(tab.id);
                        }}
                        className={`p-0.5 rounded hover:bg-black/10 ${
                          isActive ? 'opacity-60 hover:opacity-100' : 'opacity-0 group-hover:opacity-60 hover:!opacity-100'
                        }`}
                      >
                        <X className="w-3 h-3" />
                      </button>
                    )}
                  </div>
                );
              })}
            </div>

            {/* 右侧：聊天功能按钮 */}
            <div className="flex items-center gap-1 h-full flex-shrink-0">
              <WindowControlBtn 
                icon={<Plus className="w-3.5 h-3.5" />} 
                title={t('workspace.header.newChat')} 
                onClick={addNewChatTab}
              />
              <WindowControlBtn
                icon={<History className="w-3.5 h-3.5" />}
                title={t('workspace.header.history')}
                onClick={() => setShowHistory(!showHistory)}
                hoverColor={showHistory ? 'bg-black/10 text-black' : undefined}
              />
              {/* 只在工作区模式下显示收起按钮，侧边栏模式不需要 */}
              {!isSidebarMode && (
                <WindowControlBtn 
                  icon={isChatPanelCollapsed ? <PanelRightOpen className="w-3.5 h-3.5" /> : <ArrowRightToLine className="w-3.5 h-3.5" />} 
                  title={isChatPanelCollapsed ? t('workspace.chat.expandPanel') : t('workspace.chat.collapsePanel')}
                  onClick={() => setIsChatPanelCollapsed(!isChatPanelCollapsed)}
                  hoverColor={isChatPanelCollapsed ? 'hover:bg-green-50 hover:text-green-600' : 'hover:bg-orange-50 hover:text-orange-600'}
                />
              )}
            </div>
          </div>

          <div className="flex-1 min-h-0 relative overflow-hidden">
            <ChatPanel 
              ref={chatPanelRef} 
              onChatIdChange={updateCurrentTabChatId}
              onBeforeSend={async () => {
                // 先上传 Explorer 文件，再上传 Skills
                // 返回 false 表示用户取消，不继续发送
                const explorerOk = await runUploadBeforeSend();
                if (!explorerOk) return false;
                const skillsOk = await runSkillsUploadBeforeSend();
                if (!skillsOk) return false;
                return true;
              }}
              onNodeEnd={() => {
                // 每完成一个节点后自动静默同步（不弹进度框）
                handleSyncFiles(true);
              }}
              syncProgress={chatSyncProgress}
              onCancelSync={handleChatCancelSync}
              deleteConfirmation={chatDeleteConfirmation}
              onConfirmDelete={handleChatConfirmDelete}
              onCancelDeleteConfirm={handleChatCancelDeleteConfirm}
            />
            {showHistory && (
              <div className="absolute inset-0 bg-canvas z-20 overflow-hidden animate-in fade-in zoom-in-95 duration-100">
                <ChatHistory
                  onSelectChat={(selectedChatId, title) => {
                    console.log('[WorkspacePage] Selecting chat from history:', selectedChatId, title);
                    openChatFromHistory(selectedChatId, title || 'Chat');
                  }}
                  onClose={() => setShowHistory(false)}
                  currentChatId={chatPanelRef.current?.chatId}
                />
              </div>
            )}
          </div>
        </div>

        {environmentContextMenu && (
          <ContextMenu
            x={environmentContextMenu.x}
            y={environmentContextMenu.y}
            actions={[
              {
                id: 'export-environment',
                label: t('workspace.environment.actions.exportVm'),
                onClick: () => {
                  handleExportEnvironmentFromSidebar(environmentContextMenu.item);
                },
              },
              {
                id: 'sep-environment-actions',
                separator: true,
              },
              {
                id: 'delete-environment',
                label: t('workspace.environment.actions.deleteVm'),
                onClick: () => {
                  setPendingEnvironmentDelete(environmentContextMenu.item);
                  setEnvironmentDeleteError(null);
                },
              },
            ]}
            onClose={() => setEnvironmentContextMenu(null)}
          />
        )}

        {pendingEnvironmentDelete && (
          <div className="fixed inset-0 z-[70] bg-black/35 flex items-center justify-center">
            <div className="w-[420px] bg-white border border-black/10 shadow-xl p-5">
              <h3 className="text-sm font-bold text-black/85">
                {t('workspace.environment.deleteDialog.title', { name: pendingEnvironmentDelete.name })}
              </h3>
              <p className="mt-2 text-xs text-black/55">
                {t('workspace.environment.deleteDialog.description')}
              </p>
              {environmentDeleteError ? (
                <p className="mt-2 text-xs text-red-600">{environmentDeleteError}</p>
              ) : null}
              <div className="mt-4 grid grid-cols-2 gap-2">
                <button
                  type="button"
                  disabled={environmentDeleting}
                  onClick={() => void handleDeleteEnvironmentFromSidebar('hardware')}
                  className="h-[32px] px-3 text-xs font-semibold rounded-sm bg-red-600 text-white hover:bg-red-700 disabled:opacity-50"
                >
                  {t('workspace.environment.actions.deleteFromHardware')}
                </button>
                <button
                  type="button"
                  disabled={environmentDeleting}
                  onClick={() => void handleDeleteEnvironmentFromSidebar('software')}
                  className="h-[32px] px-3 text-xs font-semibold rounded-sm border border-black/15 text-black/75 hover:bg-black/5 disabled:opacity-50"
                >
                  {t('workspace.environment.actions.deleteFromSoftware')}
                </button>
              </div>
              <button
                type="button"
                disabled={environmentDeleting}
                onClick={() => {
                  setPendingEnvironmentDelete(null);
                  setEnvironmentDeleteError(null);
                }}
                className="mt-3 h-[30px] px-3 text-xs text-black/50 hover:text-black/75 disabled:opacity-50"
              >
                {t('workspace.environment.actions.cancel')}
              </button>
            </div>
          </div>
        )}

        {pendingEnvironmentExport && (
          <div className="fixed inset-0 z-[71] bg-black/25 flex items-center justify-center">
            <div className="w-[500px] bg-white border border-black/10 shadow-xl p-4">
              <h3 className="text-sm font-bold text-black/85">
                {t('workspace.environment.exportDialog.title', { name: pendingEnvironmentExport.name })}
              </h3>
              <p className="mt-1.5 text-xs text-black/55">
                {t('workspace.environment.exportDialog.description')}
              </p>
              <div className="mt-2.5 flex items-center gap-2">
                <input
                  type="text"
                  value={environmentExportPath}
                  onChange={(e) => setEnvironmentExportPath(e.target.value)}
                  disabled={environmentExporting}
                  className="flex-1 h-[32px] px-2 text-xs font-mono rounded-sm border border-black/10 bg-white outline-none focus:border-black/25 disabled:opacity-60"
                />
                <button
                  type="button"
                  disabled={environmentExporting}
                  onClick={() => void handleBrowseExportPath()}
                  className="h-[32px] px-3 text-xs font-semibold rounded-sm border border-black/15 text-black/75 hover:bg-black/5 disabled:opacity-50"
                >
                  {t('workspace.environment.actions.browse')}
                </button>
              </div>
              <div className="mt-3 flex items-center gap-2 min-h-[30px]">
                <button
                  type="button"
                  disabled={environmentExporting}
                  onClick={() => {
                    setPendingEnvironmentExport(null);
                    setEnvironmentExportError(null);
                    setEnvironmentExportSuccess(null);
                  }}
                  className="h-[30px] px-3 text-xs font-semibold rounded-sm border border-black/15 text-black/75 hover:bg-black/5 disabled:opacity-50"
                >
                  {t('workspace.environment.actions.cancel')}
                </button>
                <button
                  type="button"
                  disabled={environmentExporting}
                  onClick={() => void handleConfirmExportEnvironment()}
                  className="h-[30px] px-3 text-xs font-semibold rounded-sm bg-black text-white hover:bg-black/85 disabled:opacity-50"
                >
                  {t('workspace.environment.actions.exportVm')}
                </button>
                <div className="h-[30px] min-w-0 flex-1 flex items-center justify-end">
                  {environmentExporting ? (
                    <div className="inline-flex items-center gap-2 text-xs text-black/60 whitespace-nowrap">
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>{t('workspace.environment.exportDialog.saving')}</span>
                    </div>
                  ) : environmentExportError ? (
                    <span className="text-xs text-red-600 truncate max-w-[210px]" title={environmentExportError}>
                      {environmentExportError}
                    </span>
                  ) : environmentExportSuccess ? (
                    <span className="text-xs text-emerald-700 truncate max-w-[240px]" title={environmentExportSuccess}>
                      {environmentExportSuccess}
                    </span>
                  ) : (
                    <span className="text-xs text-transparent select-none">status</span>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ===== 绝对定位的 Resizers ===== */}
        {!isCompactWindow && !leftPanelCollapsed && !viewerFullscreen && !isSidebarMode && activeActivity && (
          <div
            className="absolute top-0 bottom-0 w-[10px] cursor-col-resize z-50 flex justify-center group"
            style={{ left: 48 + leftWidth - 5 }}
            onMouseDown={(e) => {
              isDraggingLeft.current = true;
              e.preventDefault();
            }}
          >
            <div className="w-[3px] h-full bg-orange-300 opacity-0 group-hover:opacity-100 transition-opacity" />
          </div>
        )}

        {!isCompactWindow && !viewerFullscreen && !isSidebarMode && !isChatPanelCollapsed && (
          <div
            className="absolute top-0 bottom-0 w-[10px] cursor-col-resize z-50 flex justify-center group"
            style={{ right: rightWidth - 5 }}
            onMouseDown={(e) => {
              isDraggingRight.current = true;
              e.preventDefault();
            }}
          >
            <div className="w-[3px] h-full bg-orange-300 opacity-0 group-hover:opacity-100 transition-opacity" />
          </div>
        )}
      </div>
    </div>

    {/* Onboarding Welcome Modal */}
    <WelcomeModal
      open={showWelcome}
      onStartTour={startTour}
      onSkip={skipWelcome}
    />
    </>
  );
}

const WindowControlBtn = ({ icon, onClick, hoverColor = 'hover:bg-black/5 hover:text-black', title }: any) => (
  <button
    onClick={onClick}
    title={title}
    className={`w-7 h-[28px] flex items-center justify-center transition-colors rounded-sm text-black/40 ${hoverColor}`}
  >
    {icon}
  </button>
);


