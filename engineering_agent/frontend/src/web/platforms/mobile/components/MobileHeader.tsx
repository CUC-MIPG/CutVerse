/**
 * MobileHeader - 移动端 Header 组件
 * 
 * 特性：
 * - 48px 高度，适合触摸操作
 * - Logo + 中间选择器区域 + 右侧操作区
 * - 无分割线，统一底色
 */

import React from 'react';
import { ArrowLeft } from 'lucide-react';

export interface MobileHeaderProps {
  /** 页面标题 */
  title?: React.ReactNode;
  /** 左侧内容（默认显示返回按钮或 Logo） */
  left?: React.ReactNode;
  /** 中间内容（用于放置选择器等） */
  center?: React.ReactNode;
  /** 右侧操作区 */
  right?: React.ReactNode;
  /** 是否显示返回按钮 */
  showBack?: boolean;
  /** 返回回调 */
  onBack?: () => void;
  /** 额外的 className */
  className?: string;
}

/**
 * 移动端 Header
 */
export const MobileHeader: React.FC<MobileHeaderProps> = ({
  title,
  left,
  center,
  right,
  showBack = false,
  onBack,
  className = '',
}) => {
  const handleBack = () => {
    if (onBack) {
      onBack();
    } else {
      window.history.back();
    }
  };

  return (
    <header 
      className={`
        flex items-center justify-between
        h-12 min-h-[48px]
        px-3
        bg-canvas
        flex-shrink-0
        ${className}
      `}
    >
      {/* 左侧区域 */}
      <div className="flex items-center gap-2 min-w-[48px]">
        {left ? (
          left
        ) : showBack ? (
          <button
            onClick={handleBack}
            className="
              flex items-center justify-center
              w-11 h-11 -ml-2
              text-black/60 active:bg-black/5
              transition-colors
            "
            aria-label="返回"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>
        ) : (
          /* 默认显示 Logo */
          <div className="flex items-center gap-2 select-none">
            <img
              src="./useit-logo-no-text.svg"
              alt="UseIt"
              className="w-5 h-5"
            />
            <span className="text-base font-bold text-black/80 tracking-tight">
              UseIt
            </span>
          </div>
        )}
      </div>

      {/* 中间区域（选择器等） */}
      {center && (
        <div className="flex-1 flex justify-center px-2">
          {center}
        </div>
      )}

      {/* 中间标题（与 center 互斥） */}
      {!center && title && (
        <div className="flex-1 text-center px-2">
          <h1 className="text-base font-semibold text-black/90 truncate">
            {title}
          </h1>
        </div>
      )}

      {/* 右侧操作区 */}
      <div className="flex items-center gap-1 min-w-[48px] justify-end">
        {right}
      </div>
    </header>
  );
};

export default MobileHeader;
