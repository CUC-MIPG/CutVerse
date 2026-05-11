/**
 * MobileChatInput - 移动端聊天输入框
 * 
 * 布局：
 * - 单行时：[Agent图标] [输入框] [发送按钮] - 水平一行
 * - 多行时：上方输入框 + 下方工具栏（Agent名称、发送）
 */

import React, { useRef, useEffect, useState } from 'react';
import { ArrowUp, Square, ChevronDown } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { useChatAgents } from '../../../../features/chat/hooks/useChatAgents';
import type { AgentId } from '../../../../features/chat/hooks/useChat';
import { AgentDropdown } from '../../../../features/chat/components/AgentDropdown';

interface MobileChatInputProps {
  /** 输入内容 */
  input: string;
  /** 设置输入内容 */
  setInput: (value: string) => void;
  /** 是否正在加载 */
  isLoading: boolean;
  /** 是否正在停止 */
  isStopping: boolean;
  /** 当前选中的 Agent ID */
  selectedAgentId: AgentId;
  /** Agent 变更回调 */
  setSelectedAgentId: (agentId: AgentId) => void;
  /** 发送消息回调 */
  onSend: (message: string) => void;
  /** 停止任务回调 */
  onStop: () => void;
}

/**
 * 移动端聊天输入框
 */
export const MobileChatInput: React.FC<MobileChatInputProps> = ({
  input,
  setInput,
  isLoading,
  isStopping,
  selectedAgentId,
  setSelectedAgentId,
  onSend,
  onStop,
}) => {
  const { t } = useTranslation();
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const [isAgentMenuOpen, setIsAgentMenuOpen] = useState(false);
  const { agents, loading: agentsLoading } = useChatAgents();
  const currentAgent = agents.find(a => a.id === selectedAgentId) || agents[0];

  // 自动调整高度
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      const scrollHeight = textarea.scrollHeight;
      // 最大高度 150px（约 6 行）
      textarea.style.height = `${Math.min(scrollHeight, 150)}px`;
    }
  }, [input]);

  // 判断是否多行：只看是否有换行符
  // 自动换行不切换布局，保持简洁
  const shouldShowMultilineLayout = input.includes('\n');

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (input.trim()) {
        onSend(input);
      }
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (input.trim()) {
      onSend(input);
    }
  };

  const handleAgentSelect = (agentId: string) => {
    setSelectedAgentId(agentId as AgentId);
    setIsAgentMenuOpen(false);
  };

  // 是否显示停止按钮
  const showStopButton = isLoading && selectedAgentId.startsWith('workflow:');

  // Agent 选择菜单
  const AgentMenu = () => (
    <AgentDropdown
      agents={agents}
      loading={agentsLoading}
      selectedAgentId={selectedAgentId}
      onSelect={(agentId) => handleAgentSelect(agentId)}
      onClose={() => setIsAgentMenuOpen(false)}
      position="top"
      width={200}
      isMobile
    />
  );

  // 发送/停止按钮
  const SendButton = ({ size = 'normal' }: { size?: 'normal' | 'small' }) => {
    const sizeClass = size === 'small' ? 'w-8 h-8' : 'w-9 h-9';
    const iconSize = size === 'small' ? 'w-4 h-4' : 'w-5 h-5';
    
    if (showStopButton) {
      return (
        <button
          type="button"
          onClick={onStop}
          disabled={isStopping}
          className={`
            flex items-center justify-center
            ${sizeClass}
            rounded
            bg-red-500 text-white
            active:bg-red-600
            transition-colors
            ${isStopping ? 'opacity-50' : ''}
          `}
          aria-label={t('workspace.chat.stop')}
        >
          <Square className={`${iconSize} fill-current`} />
        </button>
      );
    }

    return (
      <button
        type="submit"
        disabled={!input.trim() || isLoading}
        className={`
          flex items-center justify-center
          ${sizeClass}
          rounded
          transition-colors
          ${input.trim() && !isLoading
            ? 'bg-[#FF4D00] text-white active:bg-[#E64500]'
            : 'bg-black/10 text-black/30'
          }
        `}
        aria-label={t('workspace.chat.send')}
      >
        <ArrowUp className={`${iconSize} stroke-[2.5px]`} />
      </button>
    );
  };

  return (
    <form 
      onSubmit={handleSubmit}
      className="bg-black/[0.04] rounded"
    >
      {shouldShowMultilineLayout ? (
        // ========== 多行模式：上下结构 ==========
        <>
          {/* 上方：输入框 */}
          <div className="px-3 pt-3 pb-2">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={t('workspace.chat.inputPlaceholder')}
              disabled={isLoading}
              rows={1}
              className="
                w-full
                bg-transparent
                border-none outline-none
                text-base text-black/90
                placeholder:text-black/30
                resize-none
                leading-6
                max-h-[150px]
              "
              style={{ fontSize: '16px' }}
            />
          </div>

          {/* 下方：工具栏 */}
          <div className="flex items-center justify-between px-2 pb-2">
            {/* 左侧：Agent 选择 */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setIsAgentMenuOpen(!isAgentMenuOpen)}
                className="
                  flex items-center gap-1.5
                  h-9 px-2.5
                  rounded
                  active:bg-black/10
                  transition-colors
                "
                aria-label={t('workspace.chat.selectAgent')}
              >
                <span className={`text-sm font-medium max-w-[120px] truncate ${currentAgent ? 'text-black/70' : 'text-black/40'}`}>
                {currentAgent?.label || (agentsLoading ? 'Loading...' : 'Select Workflow')}
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-black/30" />
              </button>
              {isAgentMenuOpen && <AgentMenu />}
            </div>

            {/* 右侧：发送按钮 */}
            <SendButton />
          </div>
        </>
      ) : (
        // ========== 单行模式：左中右结构 ==========
        <div className="flex items-center gap-2 p-2 pl-1">
          {/* 左侧：Agent 图标 */}
          <div className="relative flex-shrink-0">
            <button
              type="button"
              onClick={() => setIsAgentMenuOpen(!isAgentMenuOpen)}
              className="
                flex items-center justify-center
                w-9 h-9
                rounded
                active:bg-black/10
                transition-colors
              "
              aria-label={t('workspace.chat.selectAgent')}
            >
              <span className={`text-xs font-medium max-w-[80px] truncate ${currentAgent ? 'text-black/70' : 'text-black/40'}`}>
                {currentAgent?.label || (agentsLoading ? '...' : 'Select')}
              </span>
              <ChevronDown className="w-3 h-3 text-black/30" />
            </button>
            {isAgentMenuOpen && <AgentMenu />}
          </div>

          {/* 中间：输入框 */}
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t('workspace.chat.inputPlaceholder')}
            disabled={isLoading}
            rows={1}
            className="
              flex-1 min-w-0
              bg-transparent
              border-none outline-none
              text-base text-black/90
              placeholder:text-black/30
              resize-none
              py-1.5
              leading-6
              overflow-hidden
            "
            style={{ fontSize: '16px' }}
          />

          {/* 右侧：发送按钮 */}
          <div className="flex-shrink-0">
            <SendButton size="small" />
          </div>
        </div>
      )}
    </form>
  );
};

export default MobileChatInput;
