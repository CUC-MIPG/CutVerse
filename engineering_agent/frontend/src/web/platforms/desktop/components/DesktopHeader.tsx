/**
 * DesktopHeader - Web 桌面端 Header 组件
 * 
 * 特性：
 * - 32px 紧凑高度，与 Electron 端风格一致
 * - Logo + 标题 + 右侧操作区
 * - 鼠标悬停效果
 */

import React from 'react';

export interface DesktopHeaderProps {
  /** 左侧内容（默认显示 Logo） */
  left?: React.ReactNode;
  /** 中间内容 */
  center?: React.ReactNode;
  /** 右侧操作区 */
  right?: React.ReactNode;
  /** 额外的 className */
  className?: string;
}

/**
 * 桌面端 Header 按钮
 */
export const DesktopHeaderBtn: React.FC<{
  onClick?: () => void;
  icon: React.ReactNode;
  label?: string;
  title?: string;
  active?: boolean;
  className?: string;
}> = ({ onClick, icon, label, title, active = false, className = '' }) => (
  <button
    onClick={onClick}
    className={`
      web-hover-target
      flex items-center gap-1.5
      h-[var(--web-button-height)] px-2
      text-[var(--web-font-size-sm)] text-black/50
      rounded-md transition-colors
      ${active ? 'bg-black/10 text-black/80' : 'hover:text-black/80'}
      ${className}
    `}
    title={title}
  >
    {icon}
    {label && <span>{label}</span>}
  </button>
);

/**
 * 桌面端 Header
 */
export const DesktopHeader: React.FC<DesktopHeaderProps> = ({
  left,
  center,
  right,
  className = '',
}) => {
  return (
    <header 
      className={`
        flex items-center justify-between
        h-[var(--web-header-height)] min-h-[var(--web-header-height)]
        px-[var(--web-gap-md)]
        border-b border-divider bg-canvas-sub
        flex-shrink-0
        ${className}
      `}
    >
      {/* 左侧区域 */}
      <div className="flex items-center gap-2">
        {left ?? (
          /* 默认 Logo */
          <div className="flex items-center gap-2 select-none">
            <img
              src="./useit-logo-no-text.svg"
              alt="UseIt"
              className="w-4 h-4"
            />
            <span className="text-[var(--web-font-size-sm)] font-bold text-black/80 tracking-tight">
              UseIt
            </span>
            <span className="text-[var(--web-font-size-sm)] text-black/40 ml-1">
              Remote
            </span>
          </div>
        )}
      </div>

      {/* 中间区域 */}
      {center && (
        <div className="flex-1 flex justify-center">
          {center}
        </div>
      )}

      {/* 右侧操作区 */}
      <div className="flex items-center gap-1">
        {right}
      </div>
    </header>
  );
};

export default DesktopHeader;
