/**
 * MobileLayout - 移动端布局容器
 * 
 * 提供移动端标准布局结构：
 * - 固定 Header（无分割线）
 * - 可滚动内容区
 * - 统一底色
 * - iOS 安全区域适配
 */

import React from 'react';
import { MobileHeader, type MobileHeaderProps } from '../components/MobileHeader';

export interface MobileLayoutProps extends MobileHeaderProps {
  /** 页面内容 */
  children: React.ReactNode;
  /** 底部固定内容（如输入框） */
  footer?: React.ReactNode;
  /** 内容区是否可滚动，默认 true */
  scrollable?: boolean;
  /** 内容区额外 className */
  contentClassName?: string;
}

/**
 * 移动端布局
 * 
 * @example
 * ```tsx
 * <MobileLayout
 *   center={<AgentSelector />}
 *   right={<PCStatusIndicator />}
 *   footer={<ChatInput />}
 * >
 *   <MessageList />
 * </MobileLayout>
 * ```
 */
export const MobileLayout: React.FC<MobileLayoutProps> = ({
  children,
  footer,
  scrollable = true,
  contentClassName = '',
  // Header props
  title,
  left,
  center,
  right,
  showBack,
  onBack,
}) => {
  return (
    <div className="mobile-layout flex flex-col h-screen h-[100dvh] bg-canvas overflow-hidden">
      {/* Header - 无边框 */}
      <MobileHeader
        title={title}
        left={left}
        center={center}
        right={right}
        showBack={showBack}
        onBack={onBack}
      />

      {/* 内容区 */}
      <main 
        className={`
          flex-1 min-h-0 flex flex-col
          ${scrollable ? 'overflow-y-auto web-scroll' : 'overflow-hidden'}
          ${contentClassName}
        `}
      >
        {children}
      </main>

      {/* 底部固定区域 - 无边框 */}
      {footer && (
        <div className="flex-shrink-0 bg-canvas">
          {footer}
        </div>
      )}
    </div>
  );
};

export default MobileLayout;
