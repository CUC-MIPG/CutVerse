/**
 * useRemoteChat Hook - Web 端远程聊天逻辑
 * 
 * 复用 Desktop 端的 Message 类型和事件处理：
 * - 复用 processEvent 处理 UI 事件（cua_start, cua_delta, node_start 等）
 * - 复用 createEmptyAssistantMessage 创建消息
 * 
 * 与 useChat 的区别：
 * - useChat: 直接调用 Backend workflow API + 处理 tool_call（调用 Local Engine）
 * - useRemoteChat: 通过 Remote API 提交任务，接收 SSE 流更新 UI，但不处理 tool_call
 * 
 * 架构说明：
 * - Web 端：显示 UI + 持久化（谁显示谁持久化）
 * - Desktop 端：只执行 Local Engine 操作
 * 
 * 注意：远程模式下暂时禁用持久化，因为：
 * - workflow_run_id 需要从 task_start 事件获取
 * - 但 SSE 流中的 run_id 是 task_id，不是 workflow_run_id
 * - 需要后端支持返回真正的 workflow_run_id
 */

import { useState, useCallback, useEffect, useRef } from 'react';
import { getApiUrl } from '../../config/runtimeEnv';
import { useAuth } from '../../contexts/AuthContext';
import { useChatAgents } from '../../features/chat/hooks/useChatAgents';
import { 
  processEvent, 
  createEmptyAssistantMessage,
  type Message,
  type StreamEvent,
} from '../../features/chat/handlers';

export type AgentId = string;

// 支持的事件类型（UI 更新用）
const SUPPORTED_EVENT_TYPES = [
  'text',
  'error',
  'token',
  'tool_start',
  'tool_delta',
  'tool_end',
  'tool_result',
  'cua_start',
  'cua_delta',
  'cua_update',
  'cua_end',
  'node_start',
  'node_update',
  'node_end',
  'node_complete',
  'workflow_start',
  'workflow_complete',
  'workflow_completed',
  'workflow_progress',
  'task_start',
  'execution_pending',
  'action_completed',
  'action_failed',
  'action_pending',
  'planner_complete',
  'status',
];

// 判断是否是支持的事件
function isSupportedEvent(event: any): event is StreamEvent {
  return event && typeof event.type === 'string' && SUPPORTED_EVENT_TYPES.includes(event.type);
}

// 从 agentId 中提取 workflow_id
const getWorkflowIdFromAgent = (agentId: string, agents: any[]): string | null => {
  if (agentId.startsWith('workflow:')) {
    return agentId.slice('workflow:'.length) || null;
  }
  // 兼容旧格式，尝试从 agents 列表中查找
  const agent = agents.find((a: any) => a.id === agentId);
  if (agent?.workflow_id) {
    return agent.workflow_id;
  }
  return null;
};

/**
 * 创建一个用户消息
 */
function createUserMessage(content: string): Message {
  return {
    id: `user-${Date.now()}`,
    role: 'user',
    timestamp: Date.now(),
    blocks: [{ type: 'text', content }],
    content,
  };
}

export function useRemoteChat() {
  const { session } = useAuth();
  const { agents } = useChatAgents();
  
  // 初始化消息：根据当前选中的 agent 获取对应的欢迎语
  const getInitialMessage = useCallback((agentId: AgentId): Message => {
    const agent = agents.find((a) => a.id === agentId) || agents[0];
    const welcomeMessage = agent?.welcomeMessage || 'Hello! Please choose an agent to start the conversation.';
    return {
      id: 'welcome',
      role: 'assistant',
      content: welcomeMessage,
      timestamp: Date.now(),
      blocks: [{ type: 'text', content: welcomeMessage }],
    };
  }, [agents]);
  
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<Message[]>(() => []);
  const [isLoading, setIsLoading] = useState(false);
  const [isStopping, setIsStopping] = useState(false);
  // 初始为空，等待 agents 加载后自动选择第一个
  const [selectedAgentId, setSelectedAgentId] = useState<AgentId>('');
  const [chatId, setChatId] = useState<string | null>(null);
  const [chatTitle, setChatTitle] = useState<string | null>(null);
  const [initialized, setInitialized] = useState(false);
  
  // 当前 AbortController（用于取消 SSE 流）
  const abortControllerRef = useRef<AbortController | null>(null);
  
  const userId = session?.user?.id || '';
  
  // 自动选择第一个可用的 agent（当 selectedAgentId 为空或无效时）
  useEffect(() => {
    if (agents.length > 0 && (!selectedAgentId || !agents.find((a) => a.id === selectedAgentId))) {
      setSelectedAgentId(agents[0].id as AgentId);
    }
  }, [agents, selectedAgentId]);

  // 初始化时设置欢迎消息
  useEffect(() => {
    if (!initialized && agents.length > 0 && selectedAgentId) {
      setMessages([getInitialMessage(selectedAgentId)]);
      setInitialized(true);
    }
  }, [agents, initialized, selectedAgentId, getInitialMessage]);
  
  // 切换 Agent 时更新欢迎消息（如果当前只有欢迎消息）
  const handleAgentChange = useCallback((newAgentId: AgentId) => {
    setSelectedAgentId(newAgentId);
    
    setMessages((prev) => {
      const onlyWelcome = prev.length === 1 && prev[0].id === 'welcome';
      if (onlyWelcome) {
        return [getInitialMessage(newAgentId)];
      }
      return prev;
    });
  }, [getInitialMessage]);

  // 发送消息
  const sendMessage = useCallback(async (message: string, selectedComputer?: string) => {
    if (!message.trim() || isLoading) return;
    
    // 创建用户消息
    const userMessage = createUserMessage(message.trim());
    
    // 创建 AI 消息（复用 Desktop 的 createEmptyAssistantMessage）
    const botMessageId = `assistant-${Date.now()}`;
    const botMessage = createEmptyAssistantMessage(botMessageId);
    
    // 添加消息到列表
    setMessages(prev => [...prev, userMessage, botMessage]);
    setInput('');
    setIsLoading(true);
    
    // 创建 AbortController
    const abortController = new AbortController();
    abortControllerRef.current = abortController;
    
    try {
      // 获取 workflow_id（所有 agent 都是 workflow）
      const workflowId = getWorkflowIdFromAgent(selectedAgentId, agents);
      
      // 提交任务到 Remote API（返回 SSE 流）
      const response = await fetch(`${getApiUrl()}/api/v1/remote/task`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: message.trim(),
          user_id: userId,
          workflow_id: workflowId,
          agent_id: selectedAgentId,
          computer: selectedComputer || 'This PC',
          // 请求 SSE 流式响应
          stream: true,
        }),
        signal: abortController.signal,
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.message || `HTTP ${response.status}`);
      }
      
      // 检查是否是 SSE 流
      const contentType = response.headers.get('content-type') || '';
      if (!contentType.includes('text/event-stream') && !contentType.includes('application/json')) {
        // 如果不是 SSE，尝试解析 JSON 响应
        const data = await response.json();
        if (data.status === 'rejected' || data.status === 'error') {
          setMessages(prev => prev.map(msg => {
            if (msg.id === botMessageId) {
              return {
                ...msg,
                blocks: [{ type: 'text', content: `❌ ${data.message}` }],
              };
            }
            return msg;
          }));
          setIsLoading(false);
          return;
        }
      }
      
      // 处理 SSE 流式响应
      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('无法读取响应流');
      }
      
      const decoder = new TextDecoder();
      let buffer = '';
      
      // 注意：远程模式暂时禁用持久化
      // 原因：需要有效的 workflow_run_id 才能创建 run_nodes
      // TODO: 后端需要在 task_start 事件中返回 workflow_run_id
      
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || ''; // 保留最后一个不完整的行
        
        for (const line of lines) {
          if (!line.trim()) continue;
          
          try {
            // 解析事件
            let event: any;
            if (line.startsWith('data:')) {
              const jsonStr = line.replace(/^data:\s*/, '');
              if (!jsonStr || jsonStr === '[DONE]') continue;
              event = JSON.parse(jsonStr);
            } else {
              event = JSON.parse(line);
            }
            
            const eventType = event.type;
            console.log(`[useRemoteChat] 📨 收到事件: type=${eventType}`);
            
            // ==================== 跳过 tool_call 和 client_request ====================
            // 这些事件由 Desktop 端的 remoteTaskPoller 处理
            if (eventType === 'tool_call' || eventType === 'client_request') {
              console.log(`[useRemoteChat] ⏭️ 跳过 ${eventType}（由 Desktop 处理）`);
              continue;
            }
            
            // ==================== 处理特殊事件 ====================
            
            // execution_pending: Desktop 正在执行操作
            if (eventType === 'execution_pending') {
              console.log(`[useRemoteChat] ⏳ 等待 Desktop 执行: ${event.event_type}`);
              // 可以在这里更新 UI 显示 "正在执行..."
              continue;
            }
            
            // task_start: 任务开始
            if (eventType === 'task_start') {
              console.log(`[useRemoteChat] 🚀 任务开始: ${event.task_id}`);
              continue;
            }
            
            // ==================== 处理 UI 事件 ====================
            if (isSupportedEvent(event)) {
              // 特别记录 tool_result 事件
              if (eventType === 'tool_result') {
                console.log(`[useRemoteChat] 🔍 tool_result 事件:`, {
                  name: event.name,
                  success: event.success,
                  hasStructuredData: !!event.structured_data,
                  chunksCount: event.structured_data?.chunks?.length || 0,
                });
              }
              
              // 更新 UI（复用 Desktop 的 processEvent）
              setMessages(prev => prev.map(msg => {
                if (msg.id !== botMessageId) return msg;
                return processEvent(event as StreamEvent, msg);
              }));
              
              // 注意：远程模式暂时不进行持久化
              // 原因：需要后端返回有效的 workflow_run_id
              
              // 工作流完成
              if (eventType === 'workflow_complete' || eventType === 'workflow_completed') {
                console.log('[useRemoteChat] 🏁 工作流完成');
                setIsLoading(false);
              }
            }
            
            // ==================== 处理错误 ====================
            if (eventType === 'error') {
              const errorMsg = event.message || event.content || '未知错误';
              console.error(`[useRemoteChat] ❌ 收到错误: ${errorMsg}`);
              setMessages(prev => prev.map(msg => {
                if (msg.id !== botMessageId) return msg;
                return {
                  ...msg,
                  blocks: [...msg.blocks, { type: 'text', content: `\n❌ 错误: ${errorMsg}` }],
                };
              }));
            }
            
          } catch (parseError) {
            // 跳过无法解析的行
            if (line.trim() && !line.startsWith(':')) {
              console.warn(`[useRemoteChat] ⚠️ 无法解析: ${line.substring(0, 100)}...`);
            }
          }
        }
      }
      
      setIsLoading(false);
      
    } catch (error: any) {
      if (error.name === 'AbortError') {
        console.log('[useRemoteChat] 请求已取消');
      } else {
        console.error('[useRemoteChat] 发送消息失败:', error);
        setMessages(prev => prev.map(msg => {
          if (msg.id === botMessageId) {
            return {
              ...msg,
              blocks: [{ type: 'text', content: `❌ ${error.message || '网络错误'}` }],
            };
          }
          return msg;
        }));
      }
      setIsLoading(false);
    } finally {
      abortControllerRef.current = null;
    }
  }, [isLoading, userId, selectedAgentId, agents, chatId]);

  // 停止任务
  const handleStop = useCallback(() => {
    setIsStopping(true);
    
    // 取消 SSE 流
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    
    // TODO: 调用后端取消任务 API
    
    setIsLoading(false);
    setIsStopping(false);
  }, []);

  // 清空消息（保留欢迎消息）
  const clearMessages = useCallback(() => {
    setMessages([getInitialMessage(selectedAgentId)]);
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setIsLoading(false);
  }, [selectedAgentId, getInitialMessage]);

  // 开始新对话
  const startNewChat = useCallback(() => {
    clearMessages();
    setChatId(null);
    setChatTitle(null);
  }, [clearMessages]);

  // 切换到历史对话
  const switchToChat = useCallback(async (newChatId: string, title?: string) => {
    // TODO: 加载历史消息
    setChatId(newChatId);
    setChatTitle(title || null);
    setMessages([getInitialMessage(selectedAgentId)]);
  }, [selectedAgentId, getInitialMessage]);

  // 清理
  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, []);

  return {
    input,
    setInput,
    messages,
    isLoading,
    isStopping,
    selectedAgentId,
    setSelectedAgentId: handleAgentChange,
    sendMessage,
    handleStop,
    clearMessages,
    chatId,
    chatTitle,
    switchToChat,
    startNewChat,
  };
}
