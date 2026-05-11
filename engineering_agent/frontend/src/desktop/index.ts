/**
 * Desktop 模块 - Electron 桌面端入口
 * 
 * 包含 Electron 桌面端专用的：
 * - 页面 (pages)
 * - 服务 (services) - Local Engine 调用等
 * - 组件 (components) - 桌面端专用组件
 * 
 * 未来迁移到 Monorepo 时，这个目录会变成 @useit/desktop 包
 */

export { DesktopApp } from './App';
