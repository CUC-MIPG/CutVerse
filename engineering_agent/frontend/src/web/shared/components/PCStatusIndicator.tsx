/**
 * PCStatusIndicator - PC 状态指示器
 * 
 * 显示用户 PC 的在线状态：
 * - 检测中（加载动画）
 * - 在线（绿色）
 * - 执行中（黄色 + 动画）
 * - 离线（红色）
 * 
 * 自动适配移动端和桌面端样式
 */

import React from 'react';
import { Monitor, MonitorOff, Loader2 } from 'lucide-react';

/**
 * PC 状态数据结构
 */
export interface PCStatus {
  state: string;
  is_busy: boolean;
  is_online: boolean;
  is_available_for_remote: boolean;
  current_task_message?: string;
}

export interface PCStatusIndicatorProps {
  /** PC 状态，null 表示加载中 */
  status: PCStatus | null;
  /** 是否显示文字标签 */
  showLabel?: boolean;
  /** 额外的 className */
  className?: string;
}

/**
 * PC 状态指示器
 */
export const PCStatusIndicator: React.FC<PCStatusIndicatorProps> = ({
  status,
  showLabel = true,
  className = '',
}) => {
  // 加载中
  if (!status) {
    return (
      <div className={`flex items-center gap-1.5 px-2 py-1 ${className}`}>
        <Loader2 className="w-[var(--web-icon-xs)] h-[var(--web-icon-xs)] animate-spin text-black/50" />
        {showLabel && (
          <span className="text-[var(--web-font-size-xs)] text-black/50">
            检测中
          </span>
        )}
      </div>
    );
  }

  // 离线
  if (!status.is_online) {
    return (
      <div className={`flex items-center gap-1.5 px-2 py-1 ${className}`}>
        <MonitorOff className="w-[var(--web-icon-xs)] h-[var(--web-icon-xs)] text-red-600" />
        {showLabel && (
          <span className="text-[var(--web-font-size-xs)] text-red-600">
            PC 离线
          </span>
        )}
      </div>
    );
  }

  // 执行中
  if (status.is_busy) {
    return (
      <div className={`flex items-center gap-1.5 px-2 py-1 ${className}`}>
        <Loader2 className="w-[var(--web-icon-xs)] h-[var(--web-icon-xs)] animate-spin text-yellow-600" />
        {showLabel && (
          <span className="text-[var(--web-font-size-xs)] text-yellow-600">
            执行中
          </span>
        )}
      </div>
    );
  }

  // 在线空闲
  return (
    <div className={`flex items-center gap-1.5 px-2 py-1 ${className}`}>
      <Monitor className="w-[var(--web-icon-xs)] h-[var(--web-icon-xs)] text-green-600" />
      {showLabel && (
        <span className="text-[var(--web-font-size-xs)] text-green-600">
          PC 在线
        </span>
      )}
    </div>
  );
};

export default PCStatusIndicator;
