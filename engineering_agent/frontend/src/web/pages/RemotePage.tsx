/**
 * RemotePage - Web 端远程控制页面
 * 
 * 根据设备类型自动选择合适的布局：
 * - 移动端 (< 768px): MobileLayout - 简洁风格
 * - 桌面端 (>= 1024px): DesktopLayout - 与 Electron 端风格一致
 * 
 * 复用 Desktop 端的聊天组件，通过 Remote API 提交任务到 PC 执行
 */

import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../../contexts/AuthContext';
import { getApiUrl } from '../../config/runtimeEnv';
import { LogOut } from 'lucide-react';

// 平台检测
import { usePlatform } from '../shared/hooks/usePlatform';

// 共享组件
import { PCStatusIndicator, OfflineWarning, type PCStatus } from '../shared/components';

// 平台布局
import { MobileLayout } from '../platforms/mobile';
import { DesktopLayout, DesktopHeaderBtn } from '../platforms/desktop';

// 聊天面板
import { RemoteChatPanel } from '../components/RemoteChatPanel';

// 电脑选择器（移动端使用专用组件）
import { MobileComputerSelector } from '../platforms/mobile/components/MobileComputerSelector';

// ==================== 主页面 ====================

export default function RemotePage() {
  const { t } = useTranslation();
  const { signOut, session } = useAuth();
  const { isMobile } = usePlatform();
  
  const [pcStatus, setPCStatus] = useState<PCStatus | null>(null);
  const [showHistory, setShowHistory] = useState(false);
  const [selectedComputer, setSelectedComputer] = useState<string>('This PC');
  
  const userId = session?.user?.id || '';

  // 定期获取 PC 状态
  useEffect(() => {
    if (!userId) return;

    const fetchPCStatus = async () => {
      try {
        const response = await fetch(`${getApiUrl()}/api/v1/remote/pc-status/${userId}`);
        if (response.ok) {
          const data = await response.json();
          setPCStatus(data);
        }
      } catch (e) {
        // 静默处理
      }
    };

    fetchPCStatus();
    const interval = setInterval(fetchPCStatus, 5000);
    return () => clearInterval(interval);
  }, [userId]);

  // 处理函数
  const handleNewChat = () => {
    // TODO: 实现新对话
  };

  const handleToggleHistory = () => {
    setShowHistory(!showHistory);
  };

  const handleSignOut = () => {
    signOut();
  };

  // PC 是否离线
  const isOffline = pcStatus && !pcStatus.is_online;

  // ==================== 移动端布局 ====================
  if (isMobile) {
    return (
      <MobileLayout
        // 中间：电脑选择器（Agent Environment）- 移动端专用，包含手动测试连接功能
        center={
          <MobileComputerSelector
            value={selectedComputer}
            onChange={setSelectedComputer}
          />
        }
        // 右侧：只有退出按钮（状态测试移到选择器内部）
        right={
          <button
            onClick={handleSignOut}
            className="
              flex items-center justify-center
              w-11 h-11 -mr-2
              text-black/50 active:bg-black/5
              transition-colors
            "
            aria-label={t('mobile.header.logout')}
          >
            <LogOut className="w-5 h-5" />
          </button>
        }
        scrollable={false}
      >
        {/* 聊天面板 - 传入选中的电脑 */}
        <RemoteChatPanel 
          selectedComputer={selectedComputer}
          onComputerChange={setSelectedComputer}
        />
      </MobileLayout>
    );
  }

  // ==================== 桌面端布局 ====================
  return (
    <DesktopLayout
      headerRight={
        <div className="flex items-center gap-1">
          <PCStatusIndicator status={pcStatus} />
          <div className="w-px h-3 bg-black/10 mx-1" />
          <DesktopHeaderBtn
            onClick={handleSignOut}
            icon={<LogOut className="w-[var(--web-icon-sm)] h-[var(--web-icon-sm)]" />}
            label="退出"
            title="退出登录"
          />
        </div>
      }
      showToolbar
      toolbarProps={{
        onNew: handleNewChat,
        onHistory: handleToggleHistory,
        historyOpen: showHistory,
      }}
      alert={<OfflineWarning show={!!isOffline} />}
    >
      {/* 聊天面板 */}
      <RemoteChatPanel />
    </DesktopLayout>
  );
}
