/**
 * 消息加载工具
 * 从 Supabase 加载历史消息
 */

import { supabase } from '@/lib/supabase';
import type { Message, ContentBlock } from '@/features/chat/handlers/types';

// ============================================================
// 类型定义
// ============================================================

export interface LoadMessagesOptions {
  chatId: string;
  limit?: number;
  offset?: number;
}

interface DbMessage {
  id: string;
  chat_id: string;
  workflow_run_id: string | null;
  role: 'user' | 'assistant' | 'system';
  type: string;
  content: string | null;
  metadata: Record<string, any> | null;
  created_at: string;
}

// ============================================================
// 主要加载函数
// ============================================================

/**
 * 从 Supabase 加载历史消息
 * 自动从三层结构重建前端 Message 格式
 */
export async function loadChatMessages(
  options: LoadMessagesOptions
): Promise<Message[]> {
  const { chatId, limit = 50, offset = 0 } = options;

  console.log(`[MessageLoader] 📖 Loading messages for chat ${chatId}`);

  try {
    // 加载 messages（简单查询，不 JOIN workflow_runs 避免歧义）
    const { data, error } = await supabase
      .from('messages')
      .select('*')
      .eq('chat_id', chatId)
      .order('created_at', { ascending: true })
      .range(offset, offset + limit - 1);

    if (error) {
      console.error('[MessageLoader] ❌ Failed to load messages:', error);
      throw error;
    }

    if (!data || data.length === 0) {
      console.log('[MessageLoader] ℹ️ No messages found');
      return [];
    }

    console.log(`[MessageLoader] 📦 Raw data from Supabase (${data.length} rows):`);
    data.forEach((row, idx) => {
      console.log(`[MessageLoader] 📦 [${idx}] id=${row.id}, role=${row.role}, type=${row.type}, content_length=${row.content?.length || 0}`);
      console.log(`[MessageLoader] 📦 [${idx}] metadata keys:`, row.metadata ? Object.keys(row.metadata) : 'null');
    });

    // 转换为前端 Message 格式
    const messages: Message[] = data.map((dbMsg, idx) => {
      const msg = convertToFrontendMessage(dbMsg as DbMessage);
      console.log(`[MessageLoader] 🔄 [${idx}] Converted: role=${msg.role}, blocks=${msg.blocks.length}, screenshots=${msg.screenshots?.length || 0}`);
      return msg;
    });

    console.log(`[MessageLoader] ✅ Loaded ${messages.length} messages`);
    return messages;
  } catch (error) {
    console.error('[MessageLoader] ❌ Error loading messages:', error);
    throw error;
  }
}

/**
 * 加载单条消息
 */
export async function loadMessage(messageId: string): Promise<Message | null> {
  try {
    const { data, error } = await supabase
      .from('messages')
      .select('*')
      .eq('id', messageId)
      .single();

    if (error) {
      console.error('[MessageLoader] ❌ Failed to load message:', error);
      return null;
    }

    if (!data) {
      return null;
    }

    return convertToFrontendMessage(data as DbMessage);
  } catch (error) {
    console.error('[MessageLoader] ❌ Error loading message:', error);
    return null;
  }
}

// ============================================================
// 转换函数
// ============================================================

/**
 * 将数据库消息转换为前端 Message 格式
 * 简化版本：只从 messages 表加载基础数据
 */
function convertToFrontendMessage(dbMsg: DbMessage): Message {
  const blocks: ContentBlock[] = [];
  const metadata = dbMsg.metadata || {};

  console.log(`[MessageLoader] 🔧 Converting message ${dbMsg.id}:`);
  console.log(`[MessageLoader] 🔧 - role: ${dbMsg.role}`);
  console.log(`[MessageLoader] 🔧 - type: ${dbMsg.type}`);
  console.log(`[MessageLoader] 🔧 - content: ${dbMsg.content?.slice(0, 100) || '(empty)'}...`);
  console.log(`[MessageLoader] 🔧 - metadata:`, metadata);

  // 从 metadata 中提取 blocks（如果有）
  if (metadata.blocks && Array.isArray(metadata.blocks)) {
    console.log(`[MessageLoader] 🔧 - Found ${metadata.blocks.length} blocks in metadata:`);
    metadata.blocks.forEach((block: any, i: number) => {
      console.log(`[MessageLoader] 🔧   block[${i}]:`, JSON.stringify(block).slice(0, 200));
    });
    blocks.push(...metadata.blocks);
  } else if (dbMsg.content) {
    // 如果没有 blocks，使用 content 创建文本块
    console.log(`[MessageLoader] 🔧 - No blocks in metadata, using content as text block`);
    blocks.push({ type: 'text', content: dbMsg.content });
  } else {
    console.log(`[MessageLoader] 🔧 - No blocks and no content!`);
  }

  // 从 metadata 中提取截图 URL（如果有）
  const screenshots = metadata.screenshot_urls || [];
  console.log(`[MessageLoader] 🔧 - Screenshots: ${screenshots.length}`);

  return {
    id: dbMsg.id,
    role: dbMsg.role as 'user' | 'assistant',
    timestamp: new Date(dbMsg.created_at).getTime(),
    blocks,
    screenshots,
    content: dbMsg.content || undefined,
    details: metadata,
  };
}

// ============================================================
// 辅助函数
// ============================================================

/**
 * 统计对话的消息数量
 */
export async function countChatMessages(chatId: string): Promise<number> {
  try {
    const { count, error } = await supabase
      .from('messages')
      .select('*', { count: 'exact', head: true })
      .eq('chat_id', chatId);

    if (error) {
      return 0;
    }

    return count || 0;
  } catch (error) {
    console.error('[MessageLoader] ❌ Error counting messages:', error);
    return 0;
  }
}
