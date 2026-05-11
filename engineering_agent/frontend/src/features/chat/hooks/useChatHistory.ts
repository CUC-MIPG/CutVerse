/**
 * useChatHistory Hook - 聊天历史记录管理
 */

import { useState, useCallback, useEffect } from 'react';
import { supabase } from '@/lib/supabase';
import { useProject } from '@/contexts/ProjectContext';

export interface ChatHistoryItem {
  id: string;
  title: string;
  projectId: string;
  projectName?: string;
  messageCount: number;
  lastMessageAt: string;
  lastMessagePreview?: string;
  createdAt: string;
  updatedAt: string;
}

export function useChatHistory() {
  const { currentProject } = useProject();
  const [historyItems, setHistoryItems] = useState<ChatHistoryItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /**
   * 加载当前项目的聊天历史
   */
  const loadHistory = useCallback(async (projectId?: string) => {
    const targetProjectId = projectId || currentProject?.id;
    
    if (!targetProjectId) {
      setHistoryItems([]);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      // 查询 chats 并统计消息数量
      const { data: chats, error: chatsError } = await supabase
        .from('chats')
        .select(`
          id,
          title,
          project_id,
          created_at,
          updated_at,
          messages(id, content, created_at)
        `)
        .eq('project_id', targetProjectId)
        .order('updated_at', { ascending: false });

      if (chatsError) {
        throw chatsError;
      }

      // 转换为 ChatHistoryItem 格式
      const items: ChatHistoryItem[] = (chats || []).map((chat: any) => {
        const messages = chat.messages || [];
        const sortedMessages = [...messages].sort(
          (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
        );
        const lastMessage = sortedMessages[0];

        return {
          id: chat.id,
          title: chat.title || 'Untitled Chat',
          projectId: chat.project_id,
          messageCount: messages.length,
          lastMessageAt: lastMessage?.created_at || chat.updated_at,
          lastMessagePreview: lastMessage?.content?.slice(0, 100) || undefined,
          createdAt: chat.created_at,
          updatedAt: chat.updated_at,
        };
      });

      // 过滤掉没有消息的空聊天
      const nonEmptyItems = items.filter(item => item.messageCount > 0);

      setHistoryItems(nonEmptyItems);
    } catch (err: any) {
      setError(err.message || 'Failed to load history');
      setHistoryItems([]);
    } finally {
      setIsLoading(false);
    }
  }, [currentProject?.id]);

  /**
   * 加载所有项目的聊天历史
   */
  const loadAllHistory = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      // 获取当前用户
      const { data: authData } = await supabase.auth.getUser();
      
      if (!authData?.user) {
        throw new Error('Not authenticated');
      }

      // 查询用户所有项目的 chats
      const { data: chats, error: chatsError } = await supabase
        .from('chats')
        .select(`
          id,
          title,
          project_id,
          created_at,
          updated_at,
          projects(name),
          messages(id, content, created_at)
        `)
        .order('updated_at', { ascending: false })
        .limit(50);

      if (chatsError) {
        throw chatsError;
      }

      // 转换为 ChatHistoryItem 格式
      const items: ChatHistoryItem[] = (chats || []).map((chat: any) => {
        const messages = chat.messages || [];
        const sortedMessages = [...messages].sort(
          (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
        );
        const lastMessage = sortedMessages[0];

        return {
          id: chat.id,
          title: chat.title || 'Untitled Chat',
          projectId: chat.project_id,
          projectName: chat.projects?.name,
          messageCount: messages.length,
          lastMessageAt: lastMessage?.created_at || chat.updated_at,
          lastMessagePreview: lastMessage?.content?.slice(0, 100) || undefined,
          createdAt: chat.created_at,
          updatedAt: chat.updated_at,
        };
      });

      // 过滤掉没有消息的空聊天
      const nonEmptyItems = items.filter(item => item.messageCount > 0);

      setHistoryItems(nonEmptyItems);
    } catch (err: any) {
      setError(err.message || 'Failed to load history');
      setHistoryItems([]);
    } finally {
      setIsLoading(false);
    }
  }, []);

  /**
   * 删除聊天记录
   */
  const deleteChat = useCallback(async (chatId: string) => {
    try {
      const { error } = await supabase
        .from('chats')
        .delete()
        .eq('id', chatId);

      if (error) {
        throw error;
      }

      // 从列表中移除
      setHistoryItems(prev => prev.filter(item => item.id !== chatId));
      return true;
    } catch (err: any) {
      setError(err.message || 'Failed to delete chat');
      return false;
    }
  }, []);

  /**
   * 重命名聊天
   */
  const renameChat = useCallback(async (chatId: string, newTitle: string) => {
    try {
      const { error } = await supabase
        .from('chats')
        .update({ title: newTitle, updated_at: new Date().toISOString() })
        .eq('id', chatId);

      if (error) {
        throw error;
      }

      // 更新列表
      setHistoryItems(prev =>
        prev.map(item =>
          item.id === chatId ? { ...item, title: newTitle } : item
        )
      );
      return true;
    } catch (err: any) {
      setError(err.message || 'Failed to rename chat');
      return false;
    }
  }, []);

  // 当项目变化时自动加载历史
  useEffect(() => {
    if (currentProject?.id) {
      loadHistory();
    }
  }, [currentProject?.id, loadHistory]);

  return {
    historyItems,
    isLoading,
    error,
    loadHistory,
    loadAllHistory,
    deleteChat,
    renameChat,
    refresh: loadHistory,
  };
}
