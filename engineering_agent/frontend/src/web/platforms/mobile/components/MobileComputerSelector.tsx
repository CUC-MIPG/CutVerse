/**
 * MobileComputerSelector - 移动端电脑选择器
 * 
 * 设计特点：
 * - 点击后从底部弹出选择面板
 * - 大字体、大触摸区域
 * - 手动测试连接（不自动轮询，减少服务器负担）
 * - i18n 支持
 */

import React, { useState, useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { ChevronDown, Check, X, RefreshCw, Wifi, WifiOff } from 'lucide-react';
import { useComputerPool } from '../../../../hooks/useComputerPool';
import { useAuth } from '../../../../contexts/AuthContext';
import { getApiUrl } from '../../../../config/runtimeEnv';
import type { ComputerWithStatus, ComputerStatus } from '../../../../types/computer';

interface MobileComputerSelectorProps {
  value: string;
  onChange: (computerName: string) => void;
  disabled?: boolean;
}

// 连接状态类型
type ConnectionStatus = 'unknown' | 'testing' | 'online' | 'offline';

// 状态点组件
const StatusDot: React.FC<{ status: ComputerStatus | ConnectionStatus; size?: 'sm' | 'md' }> = ({ 
  status, 
  size = 'md' 
}) => {
  const colors: Record<string, string> = {
    online: 'bg-green-500',
    offline: 'bg-orange-400',
    busy: 'bg-red-500',
    unknown: 'bg-gray-300',
    testing: 'bg-blue-400 animate-pulse',
  };
  const sizeClass = size === 'sm' ? 'w-2 h-2' : 'w-2.5 h-2.5';
  return <span className={`${sizeClass} rounded-full ${colors[status] || 'bg-gray-400'}`} />;
};

export const MobileComputerSelector: React.FC<MobileComputerSelectorProps> = ({
  value,
  onChange,
  disabled = false,
}) => {
  const { t } = useTranslation();
  const { session } = useAuth();
  const [isOpen, setIsOpen] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>('unknown');
  const [lastTestedTime, setLastTestedTime] = useState<Date | null>(null);
  
  const { 
    computers, 
    loading,
  } = useComputerPool();

  const userId = session?.user?.id || '';

  // 获取状态文字
  const getStatusText = (status: ComputerStatus | ConnectionStatus) => {
    return t(`mobile.computerSelector.status.${status}`);
  };

  // 获取当前选中的电脑
  const currentComputer = computers.find((c) => c.name === value) || computers[0];
  const displayName = value || currentComputer?.name || 'This PC';

  // 测试连接
  const testConnection = useCallback(async () => {
    if (!userId) return;
    
    setConnectionStatus('testing');
    
    try {
      const response = await fetch(`${getApiUrl()}/api/v1/remote/pc-status/${userId}`);
      if (response.ok) {
        const data = await response.json();
        setConnectionStatus(data.is_online ? 'online' : 'offline');
      } else {
        setConnectionStatus('offline');
      }
    } catch (e) {
      setConnectionStatus('offline');
    }
    
    setLastTestedTime(new Date());
  }, [userId]);

  // 处理选择
  const handleSelect = (computer: ComputerWithStatus) => {
    if (disabled) return;
    onChange(computer.name);
    // 选择后重置连接状态
    setConnectionStatus('unknown');
    setLastTestedTime(null);
  };

  // 格式化时间
  const formatTime = (date: Date) => {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  // 显示的状态：只显示手动测试的结果，未测试时显示 unknown（灰色）
  const displayStatus = connectionStatus;

  // 加载中
  if (loading && computers.length === 0) {
    return (
      <div className="flex items-center gap-2 px-3 py-2 text-sm text-black/40">
        <span>{t('mobile.computerSelector.loading')}</span>
      </div>
    );
  }

  return (
    <>
      {/* 触发按钮 - 简洁风格 */}
      <button
        type="button"
        onClick={() => !disabled && setIsOpen(true)}
        disabled={disabled}
        className={`
          flex items-center gap-2 px-3 py-2 rounded-lg
          transition-colors active:bg-black/5
          ${disabled ? 'opacity-50' : ''}
        `}
      >
        <StatusDot status={displayStatus} size="sm" />
        <span className="text-sm font-medium text-black/80 max-w-[120px] truncate">
          {displayName}
        </span>
        <ChevronDown className="w-4 h-4 text-black/40" />
      </button>

      {/* 底部弹出面板 */}
      {isOpen && (
        <div className="fixed inset-0 z-50 flex flex-col justify-end">
          {/* 背景遮罩 */}
          <div 
            className="absolute inset-0 bg-black/30"
            onClick={() => setIsOpen(false)}
          />
          
          {/* 选择面板 */}
          <div 
            className="
              relative bg-white rounded-t-2xl
              pb-[env(safe-area-inset-bottom,0px)]
            "
            style={{
              animation: 'slideUp 0.25s ease-out',
            }}
          >
            {/* 拖动条 */}
            <div className="flex justify-center pt-3 pb-2">
              <div className="w-10 h-1 bg-black/10 rounded-full" />
            </div>

            {/* 标题栏 */}
            <div className="flex items-center justify-between px-5 py-3 border-b border-black/5">
              <h3 className="text-lg font-semibold text-black/90">
                {t('mobile.computerSelector.selectComputer')}
              </h3>
              <button
                onClick={() => setIsOpen(false)}
                className="p-2 -mr-2 text-black/40 active:text-black/60"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* 电脑列表 */}
            <div className="max-h-[40vh] overflow-y-auto">
              {computers.length === 0 ? (
                <div className="px-5 py-8 text-center text-black/40">
                  {t('mobile.computerSelector.noComputers')}
                </div>
              ) : (
                computers.map((computer) => {
                  const isSelected = value === computer.name;
                  // 选中的电脑显示测试结果状态，未测试显示 unknown
                  const itemStatus = isSelected ? connectionStatus : 'unknown';
                  
                  return (
                    <button
                      key={computer.name}
                      type="button"
                      onClick={() => handleSelect(computer)}
                      className={`
                        w-full flex items-center gap-4 px-5 py-4
                        transition-colors
                        ${isSelected 
                          ? 'bg-orange-50' 
                          : 'active:bg-black/5'
                        }
                      `}
                    >
                      {/* 状态点 */}
                      <StatusDot status={itemStatus} />
                      
                      {/* 电脑信息 */}
                      <div className="flex-1 text-left min-w-0">
                        <div className={`
                          text-base font-medium truncate
                          ${isSelected ? 'text-orange-900' : 'text-black/80'}
                        `}>
                          {computer.name}
                        </div>
                        <div className="text-sm text-black/40 mt-0.5 truncate">
                          {getStatusText(itemStatus)}
                        </div>
                      </div>
                      
                      {/* 选中标记 */}
                      {isSelected && (
                        <Check className="w-5 h-5 text-orange-600 flex-shrink-0" />
                      )}
                    </button>
                  );
                })
              )}
            </div>

            {/* 测试连接区域 */}
            <div className="border-t border-black/5 px-5 py-4">
              {/* 测试按钮 */}
              <button
                type="button"
                onClick={testConnection}
                disabled={connectionStatus === 'testing'}
                className={`
                  w-full flex items-center justify-center gap-3
                  py-3.5 rounded-xl
                  text-base font-medium
                  transition-colors
                  ${connectionStatus === 'testing'
                    ? 'bg-blue-50 text-blue-600'
                    : connectionStatus === 'online'
                      ? 'bg-green-50 text-green-700 active:bg-green-100'
                      : connectionStatus === 'offline'
                        ? 'bg-red-50 text-red-600 active:bg-red-100'
                        : 'bg-black/5 text-black/70 active:bg-black/10'
                  }
                `}
              >
                {connectionStatus === 'testing' ? (
                  <>
                    <RefreshCw className="w-5 h-5 animate-spin" />
                    <span>{t('mobile.computerSelector.testing')}</span>
                  </>
                ) : connectionStatus === 'online' ? (
                  <>
                    <Wifi className="w-5 h-5" />
                    <span>{t('mobile.computerSelector.testSuccess')}</span>
                  </>
                ) : connectionStatus === 'offline' ? (
                  <>
                    <WifiOff className="w-5 h-5" />
                    <span>{t('mobile.computerSelector.testFailed')}</span>
                  </>
                ) : (
                  <>
                    <RefreshCw className="w-5 h-5" />
                    <span>{t('mobile.computerSelector.testConnection')}</span>
                  </>
                )}
              </button>
              
              {/* 上次测试时间 */}
              <div className="mt-2 text-center text-xs text-black/30">
                {lastTestedTime 
                  ? `${t('mobile.computerSelector.lastTested')}: ${formatTime(lastTestedTime)}`
                  : t('mobile.computerSelector.notTested')
                }
              </div>
            </div>

          </div>
        </div>
      )}

      {/* 动画样式 */}
      <style>{`
        @keyframes slideUp {
          from {
            transform: translateY(100%);
          }
          to {
            transform: translateY(0);
          }
        }
      `}</style>
    </>
  );
};

export default MobileComputerSelector;
