/**
 * DesktopLayout - Web 桌面端布局容器
 * 
 * 提供桌面端标准布局结构：
 * - 紧凑 Header（与 Electron 端风格一致）
 * - 可选工具栏
 * - 可选侧边栏
 * - 内容区居中限宽
 */

import React from 'react';
import { DesktopHeader, type DesktopHeaderProps } from '../components/DesktopHeader';
import { DesktopToolbar, type DesktopToolbarProps } from '../components/DesktopToolbar';

export interface DesktopLayoutProps {
  /** 页面内容 */
  children: React.ReactNode;
  /** Header 左侧内容 */
  headerLeft?: React.ReactNode;
  /** Header 右侧内容 */
  headerRight?: React.ReactNode;
  /** 是否显示工具栏 */
  showToolbar?: boolean;
  /** 工具栏属性 */
  toolbarProps?: DesktopToolbarProps;
  /** 侧边栏内容 */
  sidebar?: React.ReactNode;
  /** 是否显示侧边栏 */
  showSidebar?: boolean;
  /** 内容区是否居中限宽 */
  centerContent?: boolean;
  /** 警告/提示栏 */
  alert?: React.ReactNode;
}

/**
 * 桌面端布局
 * 
 * @example
 * ```tsx
 * <DesktopLayout
 *   headerRight={<PCStatusIndicator />}
 *   showToolbar
 *   toolbarProps={{ onNew: handleNew }}
 *   alert={<OfflineWarning />}
 * >
 *   <ChatPanel />
 * </DesktopLayout>
 * ```
 */
export const DesktopLayout: React.FC<DesktopLayoutProps> = ({
  children,
  headerLeft,
  headerRight,
  showToolbar = false,
  toolbarProps,
  sidebar,
  showSidebar = false,
  centerContent = false,
  alert,
}) => {
  return (
    <div className="web-layout">
      {/* Header */}
      <DesktopHeader
        left={headerLeft}
        right={headerRight}
      />

      {/* 工具栏 */}
      {showToolbar && (
        <DesktopToolbar {...toolbarProps} />
      )}

      {/* 警告/提示栏 */}
      {alert}

      {/* Body：侧边栏 + 内容区 */}
      <div className="flex-1 flex min-h-0">
        {/* 侧边栏 */}
        {showSidebar && sidebar && (
          <aside 
            className="
              w-[var(--web-sidebar-width)] flex-shrink-0
              border-r border-divider bg-canvas-sub
              overflow-y-auto
            "
          >
            {sidebar}
          </aside>
        )}

        {/* 内容区 */}
        <main className="flex-1 min-w-0 overflow-hidden">
          {centerContent ? (
            <div className="h-full max-w-[var(--web-content-max-width)] mx-auto">
              {children}
            </div>
          ) : (
            children
          )}
        </main>
      </div>
    </div>
  );
};

export default DesktopLayout;
