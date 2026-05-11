/**
 * Screenshot 存储服务
 * 负责上传截图到 Supabase Storage
 */

import { supabase } from '@/lib/supabase';
import { compressScreenshot, getBlobSizeKB, calculateCompressionRatio } from './screenshotCompressor';
import { logScreenshot } from './logger';

// 从环境变量读取配置
const SCREENSHOTS_BUCKET = import.meta.env.VITE_SUPABASE_SCREENSHOTS_BUCKET || 'useit-chat';
const SCREENSHOT_QUALITY = parseFloat(import.meta.env.VITE_SCREENSHOT_QUALITY || '0.8');
const SCREENSHOT_MAX_WIDTH = parseInt(import.meta.env.VITE_SCREENSHOT_MAX_WIDTH || '1920');
const SCREENSHOT_MAX_HEIGHT = parseInt(import.meta.env.VITE_SCREENSHOT_MAX_HEIGHT || '1080');

export interface UploadResult {
  url: string;
  path: string;
  signedUrl?: string;        // 签名 URL（临时访问）
  expiresAt?: number;        // 过期时间戳
  originalSize?: number;
  compressedSize?: number;
  compressionRatio?: number;
}

/**
 * 上传单张截图到 Supabase Storage
 * @param base64Image - base64 格式的图片
 * @param userId - 用户 ID（用于权限隔离）
 * @param chatId - 对话 ID
 * @param messageId - 消息 ID
 * @param index - 截图索引
 * @returns 上传结果（包含签名 URL）
 */
export async function uploadScreenshot(
  base64Image: string,
  userId: string,
  chatId: string,
  messageId: string,
  index: number
): Promise<UploadResult> {
  try {
    logScreenshot('开始上传截图 %d, userId=%s, chatId=%s', index, userId, chatId);
    
    // 1. 压缩截图
    const compressedBlob = await compressScreenshot(base64Image, {
      maxWidth: SCREENSHOT_MAX_WIDTH,
      maxHeight: SCREENSHOT_MAX_HEIGHT,
      quality: SCREENSHOT_QUALITY,
      format: 'jpeg'
    });

    const compressedSize = getBlobSizeKB(compressedBlob);
    const compressionRatio = calculateCompressionRatio(base64Image, compressedBlob);
    
    logScreenshot('压缩完成 %d: %dKB (%d%% 压缩率)', index, compressedSize, compressionRatio);

    // 2. 生成文件路径：{user_id}/{chat_id}/{message_id}/screenshot_{index}.jpg
    const fileName = `screenshot_${index}.jpg`;
    const filePath = `${userId}/${chatId}/${messageId}/${fileName}`;

    // 3. 上传到 Supabase Storage
    const { data, error } = await supabase.storage
      .from(SCREENSHOTS_BUCKET)
      .upload(filePath, compressedBlob, {
        contentType: 'image/jpeg',
        cacheControl: '3600',
        upsert: true // 允许覆盖同名文件
      });

    if (error) {
      console.error('[Screenshot] ❌ Upload error:', error.message);
      throw new Error(`Failed to upload screenshot: ${error.message}`);
    }

    logScreenshot('上传成功 %d: %s', index, filePath);

    // 4. 生成签名 URL（24小时有效期，用于私有访问）
    const expiresIn = 86400; // 24 小时（秒）
    
    const { data: signedData, error: signedError } = await supabase.storage
      .from(SCREENSHOTS_BUCKET)
      .createSignedUrl(filePath, expiresIn);

    if (signedError) {
      console.error('[Screenshot] ⚠️ Failed to create signed URL:', signedError);
      // 降级：返回路径，前端可以稍后重新获取签名 URL
      return {
        url: filePath,
        path: filePath,
        compressedSize,
        compressionRatio
      };
    }

    const expiresAt = Date.now() + (expiresIn * 1000);

    return {
      url: signedData.signedUrl,
      path: filePath,
      signedUrl: signedData.signedUrl,
      expiresAt,
      compressedSize,
      compressionRatio
    };
  } catch (error: any) {
    console.error(`[Screenshot] ❌ Failed to upload screenshot ${index}:`, error.message);
    throw error;
  }
}

/**
 * 批量上传截图
 * @param base64Images - base64 格式的图片数组
 * @param userId - 用户 ID
 * @param chatId - 对话 ID
 * @param messageId - 消息 ID
 * @returns 上传结果数组
 */
export async function uploadScreenshots(
  base64Images: string[],
  userId: string,
  chatId: string,
  messageId: string
): Promise<UploadResult[]> {
  logScreenshot('批量上传开始: %d 张截图', base64Images.length);
  
  const results: UploadResult[] = [];
  
  // 逐个上传（避免并发过多）
  for (let i = 0; i < base64Images.length; i++) {
    try {
      const result = await uploadScreenshot(base64Images[i], userId, chatId, messageId, i);
      results.push(result);
    } catch (error) {
      console.error(`[Screenshot] ❌ Failed to upload screenshot ${i}:`, error);
      // 继续上传其他截图，不中断流程
    }
  }
  
  logScreenshot('批量上传完成: %d/%d 成功', results.length, base64Images.length);
  
  return results;
}

/**
 * 删除消息的所有截图
 * @param userId - 用户 ID
 * @param chatId - 对话 ID
 * @param messageId - 消息 ID
 */
export async function deleteMessageScreenshots(
  userId: string,
  chatId: string,
  messageId: string
): Promise<void> {
  try {
    const folderPath = `${userId}/${chatId}/${messageId}`;
    
    // 列出文件夹中的所有文件
    const { data: files, error: listError } = await supabase.storage
      .from(SCREENSHOTS_BUCKET)
      .list(folderPath);

    if (listError) {
      console.error('[Screenshot] Failed to list files:', listError);
      return;
    }

    if (!files || files.length === 0) {
      logScreenshot('没有需要删除的文件: %s', folderPath);
      return;
    }

    // 删除所有文件
    const filePaths = files.map(file => `${folderPath}/${file.name}`);
    const { error: deleteError } = await supabase.storage
      .from(SCREENSHOTS_BUCKET)
      .remove(filePaths);

    if (deleteError) {
      console.error('[Screenshot] Failed to delete files:', deleteError);
      throw deleteError;
    }

    logScreenshot('已删除 %d 张截图: %s', files.length, folderPath);
  } catch (error) {
    console.error('[Screenshot] Error deleting screenshots:', error);
    throw error;
  }
}

/**
 * 刷新签名 URL（当 URL 过期时使用）
 * @param filePath - 文件路径
 * @param expiresIn - 有效期（秒），默认 24 小时
 * @returns 新的签名 URL
 */
export async function refreshSignedUrl(
  filePath: string,
  expiresIn: number = 86400
): Promise<string | null> {
  try {
    const { data, error } = await supabase.storage
      .from(SCREENSHOTS_BUCKET)
      .createSignedUrl(filePath, expiresIn);

    if (error) {
      console.error('[Screenshot] Failed to refresh signed URL:', error);
      return null;
    }

    return data.signedUrl;
  } catch (error) {
    console.error('[Screenshot] Error refreshing signed URL:', error);
    return null;
  }
}

/**
 * 检查 Storage bucket 是否可用
 */
export async function checkStorageHealth(): Promise<boolean> {
  try {
    const { data, error } = await supabase.storage
      .from(SCREENSHOTS_BUCKET)
      .list('', { limit: 1 });

    if (error) {
      console.error('[Screenshot] Storage health check failed:', error);
      return false;
    }

    logScreenshot('Storage 健康检查通过');
    return true;
  } catch (error) {
    console.error('[Screenshot] Storage health check error:', error);
    return false;
  }
}

