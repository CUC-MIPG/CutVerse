/**
 * DesktopToolbar - Web 桌面端工具栏
 * 
 * 位于 Header 下方，包含：
 * - Tab 标签
 * - 功能按钮（新建、历史等）
 */

import React from 'react';
import { Plus, History, MoreHorizontal } from 'lucide-react';

export interface DesktopToolbarProps {
  /** 当前 Tab 标题 */
  tabTitle?: string;
  /** 新建回调 */
  onNew?: () => void;
  /** 历史回调 */
  onHistory?: () => void;
  /** 更多回调 */
  onMore?: () => void;
  /** 历史面板是否打开 */
  historyOpen?: boolean;
  /** 额外的 className */
  className?: string;
}

/**
 * 工具栏按钮
 */
const ToolbarBtn: React.FC<{
  onClick?: () => void;
  icon: React.ReactNode;
  title?: string;
  active?: boolean;
}> = ({ onClick, icon, title, active = false }) => (
  <button
    onClick={onClick}
    className={`
      web-hover-target
      p-1.5 rounded-md
      text-black/40 transition-colors
      ${active ? 'bg-black/10 text-black' : 'hover:bg-black/5 hover:text-black/80'}
    `}
    title={title}
  >
    {icon}
  </button>
);

/**
 * 桌面端工具栏
 */
export const DesktopToolbar: React.FC<DesktopToolbarProps> = ({
  tabTitle = 'New Chat',
  onNew,
  onHistory,
  onMore,
  historyOpen = false,
  className = '',
}) => {
  return (
    <div 
      className={`
        flex items-end justify-between
        h-[var(--web-toolbar-height)]
        border-b border-divider bg-canvas-sub
        flex-shrink-0 pl-0 pr-2
        ${className}
      `}
    >
      {/* 左侧：Tab */}
      <div className="flex items-end h-full gap-1">
        <div 
          className="
            flex items-center gap-2 px-4 h-full
            bg-canvas text-[var(--web-font-size-sm)] font-medium text-black/90
            select-none border-r border-divider
            relative top-[1px]
          "
        >
          {/* 顶部橙色高亮条 */}
          <div className="absolute top-0 left-0 right-0 h-[2px] bg-orange-500" />
          <span>{tabTitle}</span>
        </div>
      </div>

      {/* 右侧：功能按钮 */}
      <div className="flex items-center gap-1 h-full">
        <ToolbarBtn
          icon={<Plus className="w-[var(--web-icon-sm)] h-[var(--web-icon-sm)]" />}
          title="New Chat"
          onClick={onNew}
        />
        <ToolbarBtn
          icon={<History className="w-[var(--web-icon-sm)] h-[var(--web-icon-sm)]" />}
          title="History"
          onClick={onHistory}
          active={historyOpen}
        />
        <ToolbarBtn
          icon={<MoreHorizontal className="w-[var(--web-icon-sm)] h-[var(--web-icon-sm)]" />}
          title="Settings"
          onClick={onMore}
        />
      </div>
    </div>
  );
};

export default DesktopToolbar;
