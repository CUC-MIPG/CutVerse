'use client';

import React, { forwardRef, useImperativeHandle, useEffect, useState, useCallback, useMemo } from 'react';
import { MessageSquare, File } from 'lucide-react';
import { useChat } from '../chat/hooks/useChat';
import { MessageList, ChatInput } from '../chat/components';
import type { AttachedFile } from '../chat/components/ChatInput';
import type { AttachedImage } from '../chat/handlers/types';
import type { SyncProgressInfo, DeletedFileInfo } from '../chat/components/SyncStatusCard';
import { useWorkflow } from '@/features/workflow';
import { parseQuickStartMessage, stripFileReferences, extractFilePaths } from '@/features/workflow/utils/quickStartParser';

/**
 * ChatPanel 暴露的方法接口
 */
export interface ChatPanelRef {
  chatId: string | null;
  switchToChat: (chatId: string, title?: string) => Promise<void>;
  startNewChat: () => void;
  addFile?: (filePath: string, fileName: string, type: 'file' | 'folder') => void;
  selectAgent?: (agentId: string) => void;
}

interface ChatPanelProps {
  onChatIdChange?: (chatId: string | null, title?: string) => void;
  /** 发送前执行（如先触发左侧文件上传），返回 Promise<boolean>，true 继续发送，false 取消发送 */
  onBeforeSend?: () => Promise<boolean>;
  /** 每完成一个节点时调用（如触发左侧文件 explorer 同步/刷新） */
  onNodeEnd?: () => void;
  /** 文件同步进度信息（显示在 loading 区域） */
  syncProgress?: SyncProgressInfo | null;
  /** 取消同步 */
  onCancelSync?: () => void;
  /** 文件删除确认信息 */
  deleteConfirmation?: {
    deletedFiles: DeletedFileInfo[];
  } | null;
  /** 确认删除并继续上传 */
  onConfirmDelete?: (shouldDelete: boolean) => void;
  /** 取消删除确认 */
  onCancelDeleteConfirm?: () => void;
}

/**
 * 工作区聊天面板 - 与精简版共享的核心部分
 */
const ChatPanel = forwardRef<ChatPanelRef, ChatPanelProps>(({ 
  onChatIdChange, 
  onBeforeSend, 
  onNodeEnd, 
  syncProgress,
  onCancelSync,
  deleteConfirmation,
  onConfirmDelete,
  onCancelDeleteConfirm,
}, ref) => {
  const [selectedComputer, setSelectedComputer] = useState<string>('This PC');
  const [attachedFiles, setAttachedFiles] = useState<AttachedFile[]>([]);
  const [attachedImages, setAttachedImages] = useState<AttachedImage[]>([]);

  const {
    input,
    setInput,
    messages,
    setMessages,
    isLoading,
    setIsLoading,
    isStopping,
    selectedAgentId,
    setSelectedAgentId,
    sendMessage,
    handleStop,
    clearMessages,
    chatId,
    chatTitle,
    switchToChat,
    startNewChat,
  } = useChat({ onNodeEnd });

  // Extract workflow ID from selectedAgentId (format: "workflow:{uuid}")
  const selectedWorkflowId = useMemo(() => {
    if (selectedAgentId && selectedAgentId.startsWith('workflow:')) {
      return selectedAgentId.replace('workflow:', '');
    }
    return null;
  }, [selectedAgentId]);

  // Get workflow data for quick start messages
  const { workflow: selectedWorkflow } = useWorkflow(selectedWorkflowId);
  const quickStartMessages = selectedWorkflow?.quick_start_messages;

  // 包装 sendMessage：先显示用户消息，再执行 onBeforeSend（如发送前上传），最后发送
  const handleSendMessage = useCallback(async (message: string) => {
    const finalMessage = message.trim();
    
    // 只有当有消息内容或附加文件时才发送
    if (finalMessage || attachedFiles.length > 0 || attachedImages.length > 0) {
      // 1. 先在界面上显示用户消息
      const tempMessageId = `pending-${Date.now()}`;
      const filesToSend = attachedFiles.length > 0 
        ? attachedFiles.map(f => ({ path: f.path, name: f.name, type: f.type }))
        : undefined;
      const imagesToSend = attachedImages.length > 0
        ? [...attachedImages]
        : undefined;
      
      const userMessage = {
        id: tempMessageId,
        role: 'user' as const,
        content: finalMessage || '',
        timestamp: Date.now(),
        blocks: [{ type: 'text' as const, content: finalMessage || '' }],
        attachedFiles: filesToSend?.map((f, idx) => ({ ...f, id: `file-${Date.now()}-${idx}` })),
        attachedImages: imagesToSend,
      };
      
      // 添加用户消息到界面（移除欢迎消息）
      setMessages((prev) => {
        const withoutWelcome = prev.filter((msg) => msg.id !== 'welcome');
        return [...withoutWelcome, userMessage];
      });
      
      // 清空输入框
      setInput('');
      
      // 设置 loading 状态（显示同步卡片）
      setIsLoading(true);
      
      // 2. 执行 onBeforeSend（文件上传/确认）
      if (onBeforeSend) {
        const shouldContinue = await onBeforeSend();
        if (!shouldContinue) {
          // 用户取消，移除刚添加的用户消息，恢复输入
          setMessages((prev) => prev.filter((msg) => msg.id !== tempMessageId));
          setInput(finalMessage);
          setIsLoading(false);
          return;
        }
      }
      
      // 3. 移除临时消息（sendMessage 会重新添加带正确 ID 的消息）
      setMessages((prev) => prev.filter((msg) => msg.id !== tempMessageId));
      setIsLoading(false);
      
      // 4. 调用真正的 sendMessage
      sendMessage(finalMessage || '', selectedComputer, filesToSend, imagesToSend);
      // 发送后清空附加文件和图片列表
      setAttachedFiles([]);
      setAttachedImages([]);
    }
  }, [sendMessage, selectedComputer, attachedFiles, attachedImages, onBeforeSend, setMessages, setInput, setIsLoading]);

  // 添加文件到聊天
  const handleAddFile = useCallback((filePath: string, fileName: string, type: 'file' | 'folder') => {
    const newFile: AttachedFile = {
      id: `${Date.now()}-${Math.random()}`,
      path: filePath,
      name: fileName,
      type,
    };
    setAttachedFiles((prev) => [...prev, newFile]);
  }, []);

  // 移除文件
  const handleRemoveFile = useCallback((fileId: string) => {
    setAttachedFiles((prev) => prev.filter((f) => f.id !== fileId));
  }, []);

  // 添加图片
  const handleAddImages = useCallback((images: AttachedImage[]) => {
    setAttachedImages((prev) => [...prev, ...images]);
  }, []);

  // 移除图片
  const handleRemoveImage = useCallback((imageId: string) => {
    setAttachedImages((prev) => prev.filter((img) => img.id !== imageId));
  }, []);

  // 暴露方法给父组件
  useImperativeHandle(ref, () => ({
    chatId,
    switchToChat,
    startNewChat,
    addFile: handleAddFile,
    selectAgent: setSelectedAgentId,
  }), [chatId, switchToChat, startNewChat, handleAddFile, setSelectedAgentId]);

  // 当 chatId 或 chatTitle 变化时通知父组件
  useEffect(() => {
    if (onChatIdChange) {
      onChatIdChange(chatId, chatTitle || undefined);
    }
  }, [chatId, chatTitle, onChatIdChange]);


  // Check if we should show quick start messages - only show when no messages sent yet
  const hasUserMessages = messages.some(msg => msg.role === 'user');
  const showQuickStart = quickStartMessages && quickStartMessages.length > 0 && !hasUserMessages;

  // Handle quick start message click - parse @file references and attach them
  const handleQuickStartClick = useCallback(async (message: string) => {
    const filePaths = extractFilePaths(message);
    const cleanText = filePaths.length > 0 ? stripFileReferences(message) : message;
    setInput(cleanText);

    if (filePaths.length > 0) {
      const electron = (window as any).electron;
      if (electron?.fsGetProjectRoot) {
        try {
          const projectId = (window as any).__currentProjectId;
          const projectRoot = await electron.fsGetProjectRoot(projectId);
          const normalize = (p: string) => p.replace(/\\/g, '/').replace(/\/$/, '');
          const root = normalize(projectRoot);

          for (const relPath of filePaths) {
            const absPath = `${root}/${relPath}`;
            const name = relPath.split('/').pop() || relPath;
            handleAddFile(absPath, name, 'file');
          }
        } catch (err) {
          console.error('Failed to resolve file paths for quick start:', err);
        }
      }
    }
  }, [setInput, handleAddFile]);

  return (
    <div className="flex flex-col h-full bg-canvas overflow-hidden">
      {/* 移除了顶部的 AgentSelector 和清空按钮 */}

      {/* 消息区域 - 使用超薄悬浮滚动条 */}
      <div className="flex-1 min-h-0 overflow-y-auto scrollbar-thin-overlay">
        <MessageList 
          messages={messages} 
          isLoading={isLoading}
          syncProgress={syncProgress}
          onCancelSync={onCancelSync}
          deleteConfirmation={deleteConfirmation}
          onConfirmDelete={onConfirmDelete}
          onCancelDeleteConfirm={onCancelDeleteConfirm}
        />
      </div>

      {/* Quick Start Messages - 显示在输入框上方，左对齐，每行一个 */}
      {showQuickStart && (
        <div className="flex-shrink-0 px-4 pb-1.5">
          <div className="max-w-5xl mx-auto w-full">
            <div className="text-[10px] text-black/70 font-medium uppercase tracking-wider mb-1 px-2.5">Quick Start</div>
            <div className="flex flex-col gap-1">
              {quickStartMessages.map((msg, index) => (
                <button
                  key={index}
                  type="button"
                  onClick={() => handleQuickStartClick(msg)}
                  className="inline-flex items-center flex-wrap gap-0.5 px-2.5 py-1 text-[12px] text-black/50 hover:text-black/80 hover:bg-black/5 rounded transition-colors text-left"
                >
                  {parseQuickStartMessage(msg).map((seg, si) =>
                    seg.type === 'text' ? (
                      <span key={si}>{seg.value}</span>
                    ) : (
                      <span
                        key={si}
                        className="inline-flex items-center gap-1 px-1.5 py-0.5 bg-orange-50/80 border border-orange-200/60 rounded text-[11px] text-orange-800 font-medium"
                      >
                        <File className="w-2.5 h-2.5 flex-shrink-0" />
                        {seg.name}
                      </span>
                    )
                  )}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 输入区域 - 移除 border-t */}
      <div className="flex-shrink-0 px-4 pb-4">
        <div className="max-w-5xl mx-auto w-full">
          <ChatInput  
            input={input}
            setInput={setInput}
            isLoading={isLoading}
            isStopping={isStopping}
            selectedAgentId={selectedAgentId}
            setSelectedAgentId={setSelectedAgentId}
            onSend={handleSendMessage}
            onStop={handleStop}
            chatId={chatId ?? undefined}
            selectedComputer={selectedComputer}
            onComputerChange={setSelectedComputer}
            attachedFiles={attachedFiles}
            onRemoveFile={handleRemoveFile}
            attachedImages={attachedImages}
            onAddImages={handleAddImages}
            onRemoveImage={handleRemoveImage}
          />
        </div>
      </div>
    </div>
  );
});

ChatPanel.displayName = 'ChatPanel';

export default ChatPanel;
