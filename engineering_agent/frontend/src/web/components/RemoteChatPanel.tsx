/**
 * RemoteChatPanel - Web 端聊天面板
 * 
 * 复用 Desktop 端的 UI 组件：
 * - MessageList - 消息列表
 * - ChatInput - 输入框（桌面端）
 * 
 * 移动端特殊处理：
 * - 使用 MobileChatInput 组件
 * - 布局：[Agent图标] [输入框] [发送按钮]
 */

import React, { useState, useCallback } from 'react';
import { useRemoteChat } from '../hooks/useRemoteChat';
import { usePlatform } from '../shared/hooks/usePlatform';
import { MessageList, ChatInput } from '../../features/chat/components';
import { MobileChatInput } from '../platforms/mobile/components/MobileChatInput';
import type { AttachedFile } from '../../features/chat/components/ChatInput';
import type { AgentId } from '../../features/chat/hooks/useChat';

interface RemoteChatPanelProps {
  /** 移动端：外部控制的 Agent ID（可选，如果不传则内部管理） */
  mobileAgentId?: AgentId;
  /** 移动端：Agent 变更回调 */
  onMobileAgentChange?: (agentId: AgentId) => void;
  /** 外部控制的选中电脑（可选） */
  selectedComputer?: string;
  /** 电脑变更回调 */
  onComputerChange?: (computer: string) => void;
}

/**
 * Web 端聊天面板
 */
export const RemoteChatPanel: React.FC<RemoteChatPanelProps> = ({
  mobileAgentId,
  onMobileAgentChange,
  selectedComputer: externalSelectedComputer,
  onComputerChange: externalOnComputerChange,
}) => {
  const { isMobile } = usePlatform();
  const [internalSelectedComputer, setInternalSelectedComputer] = useState<string>('This PC');
  const [attachedFiles, setAttachedFiles] = useState<AttachedFile[]>([]);

  // 支持外部控制或内部管理
  const selectedComputer = externalSelectedComputer ?? internalSelectedComputer;
  const setSelectedComputer = externalOnComputerChange ?? setInternalSelectedComputer;

  const {
    input,
    setInput,
    messages,
    isLoading,
    isStopping,
    selectedAgentId,
    setSelectedAgentId,
    sendMessage,
    handleStop,
    chatId,
  } = useRemoteChat();

  // 移动端可以使用外部传入的 agentId，也可以使用内部 agentId
  const currentAgentId = mobileAgentId ?? selectedAgentId;
  const handleAgentChange = onMobileAgentChange ?? setSelectedAgentId;

  // 包装 sendMessage，传入选择的电脑
  const handleSendMessage = useCallback((message: string) => {
    if (message.trim()) {
      sendMessage(message, selectedComputer);
    }
  }, [sendMessage, selectedComputer]);

  // 移除文件
  const handleRemoveFile = useCallback((fileId: string) => {
    setAttachedFiles((prev) => prev.filter((f) => f.id !== fileId));
  }, []);

  return (
    <div className="flex flex-col h-full bg-canvas overflow-hidden">
      {/* 消息区域 */}
      <div 
        className={`
          flex-1 min-h-0 overflow-y-auto web-scroll scrollbar-thin-overlay
          ${isMobile ? 'mobile-messages' : ''}
        `}
      >
        <div 
          className={`
            h-full
            ${isMobile 
              ? 'pt-4 pb-2' 
              : 'px-[var(--web-content-padding)] max-w-[var(--web-content-max-width)] mx-auto'
            }
          `}
        >
          <MessageList messages={messages} isLoading={isLoading} />
        </div>
      </div>

      {/* 输入区域 */}
      <div 
        className={`
          flex-shrink-0 
          ${isMobile 
            ? 'px-4 pb-3 pt-2' 
            : 'px-[var(--web-content-padding)] pb-[var(--web-gap-lg)] pt-[var(--web-gap-sm)]'
          }
        `}
        style={isMobile ? { paddingBottom: `calc(12px + env(safe-area-inset-bottom, 0px))` } : undefined}
      >
        <div className={isMobile ? '' : 'max-w-[var(--web-content-max-width)] mx-auto'}>
          {isMobile ? (
            // 移动端：使用简化的输入框
            <MobileChatInput
              input={input}
              setInput={setInput}
              isLoading={isLoading}
              isStopping={isStopping}
              selectedAgentId={currentAgentId}
              setSelectedAgentId={handleAgentChange}
              onSend={handleSendMessage}
              onStop={handleStop}
            />
          ) : (
            // 桌面端：使用完整的输入框
            <ChatInput
              input={input}
              setInput={setInput}
              isLoading={isLoading}
              isStopping={isStopping}
              selectedAgentId={currentAgentId}
              setSelectedAgentId={handleAgentChange}
              onSend={handleSendMessage}
              onStop={handleStop}
              chatId={chatId ?? undefined}
              selectedComputer={selectedComputer}
              onComputerChange={setSelectedComputer}
              attachedFiles={attachedFiles}
              onRemoveFile={handleRemoveFile}
            />
          )}
        </div>
      </div>
    </div>
  );
};

export default RemoteChatPanel;
