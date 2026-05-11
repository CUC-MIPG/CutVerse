/**
 * OfflineWarning - PC 离线警告条
 * 
 * 当用户的 PC 离线时显示警告提示
 */

import React from 'react';
import { AlertTriangle } from 'lucide-react';

export interface OfflineWarningProps {
  /** 是否显示 */
  show: boolean;
  /** 自定义消息 */
  message?: string;
  /** 额外的 className */
  className?: string;
}

/**
 * 离线警告条
 */
export const OfflineWarning: React.FC<OfflineWarningProps> = ({
  show,
  message = '你的 PC 当前离线，请确保电脑上的 UseIt Studio 正在运行',
  className = '',
}) => {
  if (!show) return null;

  return (
    <div 
      className={`
        flex-shrink-0 
        flex items-center justify-center gap-2
        px-4 py-2
        bg-yellow-50 border-b border-yellow-200
        ${className}
      `}
    >
      <AlertTriangle className="w-4 h-4 text-yellow-600 flex-shrink-0" />
      <p className="text-[var(--web-font-size-sm)] text-yellow-800 text-center">
        {message}
      </p>
    </div>
  );
};

export default OfflineWarning;
