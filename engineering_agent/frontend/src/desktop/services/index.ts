/**
 * Desktop 专用服务
 * 
 * 这些服务只在 Electron 桌面端可用，依赖：
 * - Local Engine
 * - Electron IPC
 * - 本地文件系统
 */

export { remoteTaskPoller } from './remoteTaskPoller';

// 重导出现有的桌面端服务（保持向后兼容）
export { getLocalEngineUrl, getLocalEngineUrlFresh } from '../../services/computerRouter';
