/**
 * MobileAgentSelector - 移动端 Agent 选择器
 * 
 * 放在 Header 中间，显示当前 Agent 和 PC 状态
 * 点击可展开选择菜单
 */

import React, { useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { useChatAgents } from '../../../../features/chat/hooks/useChatAgents';
import type { AgentId } from '../../../../features/chat/hooks/useChat';
import { AgentDropdown } from '../../../../features/chat/components/AgentDropdown';

interface PCStatus {
  is_online: boolean;
  is_busy: boolean;
}

interface MobileAgentSelectorProps {
  /** 当前选中的 Agent ID */
  selectedAgentId: AgentId;
  /** Agent 变更回调 */
  onAgentChange: (agentId: AgentId) => void;
  /** PC 状态 */
  pcStatus: PCStatus | null;
  /** 是否禁用 */
  disabled?: boolean;
}

/**
 * 移动端 Agent 选择器
 */
export const MobileAgentSelector: React.FC<MobileAgentSelectorProps> = ({
  selectedAgentId,
  onAgentChange,
  pcStatus,
  disabled = false,
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const { agents, loading: agentsLoading } = useChatAgents();
  const currentAgent = agents.find(a => a.id === selectedAgentId) || agents[0];

  // PC 状态颜色
  const getStatusColor = () => {
    if (!pcStatus) return 'bg-gray-400';
    if (!pcStatus.is_online) return 'bg-red-500';
    if (pcStatus.is_busy) return 'bg-yellow-500';
    return 'bg-green-500';
  };

  const handleSelect = (agentId: string) => {
    onAgentChange(agentId as AgentId);
    setIsOpen(false);
  };

  return (
    <div className="relative">
      {/* 选择器按钮 */}
      <button
        type="button"
        onClick={() => !disabled && setIsOpen(!isOpen)}
        disabled={disabled}
        className="
          mobile-selector
          flex items-center gap-2
          px-3 py-2
          bg-black/[0.04] active:bg-black/[0.08]
          rounded
          text-sm font-medium text-black/70
          transition-colors
          disabled:opacity-50
        "
      >
        {/* Agent 名称 */}
        <span className={`max-w-[100px] truncate ${currentAgent ? '' : 'text-black/40'}`}>
          {currentAgent?.label || (agentsLoading ? 'Loading...' : 'Select')}
        </span>
        
        {/* 分隔点 */}
        <span className="text-black/20">·</span>
        
        {/* PC 状态点 */}
        <span className={`w-2 h-2 rounded-full ${getStatusColor()}`} />
        
        {/* 下拉箭头 */}
        <ChevronDown className="w-3.5 h-3.5 text-black/40" />
      </button>

      {/* 下拉菜单 */}
      {isOpen && (
        <AgentDropdown
          agents={agents}
          loading={agentsLoading}
          selectedAgentId={selectedAgentId}
          onSelect={(agentId) => handleSelect(agentId)}
          onClose={() => setIsOpen(false)}
          position="bottom"
          width={200}
          centered
          isMobile
        />
      )}
    </div>
  );
};

export default MobileAgentSelector;
