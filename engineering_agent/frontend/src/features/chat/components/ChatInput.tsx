import React, { useRef, useEffect, useState, useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { ArrowUp, Square, ChevronDown, X, File, Folder, ImageIcon } from 'lucide-react';
import type { AgentId } from '../hooks/useChat';
import type { AttachedImage } from '../handlers/types';
import { useChatAgents } from '../hooks/useChatAgents';
import { ComputerSelector } from './ComputerSelector';
import { ComputerConflictDialog } from './ComputerConflictDialog';
import { AgentDropdown } from './AgentDropdown';
import { ImagePreviewModal } from './ImagePreviewModal';

export interface AttachedFile {
  id: string;
  path: string;
  name: string;
  type: 'file' | 'folder';
}

const MAX_IMAGE_SIZE = 10 * 1024 * 1024; // 10MB
const ACCEPTED_IMAGE_TYPES = ['image/png', 'image/jpeg', 'image/gif', 'image/webp', 'image/bmp'];

interface ChatInputProps {
  input: string;
  setInput: (value: string) => void;
  isLoading: boolean;
  isStopping: boolean;
  selectedAgentId: AgentId;
  setSelectedAgentId: (agentId: AgentId) => void;
  onSend: (message: string) => void;
  onStop: () => void;
  // 电脑选择相关
  chatId?: string;
  selectedComputer?: string;
  onComputerChange?: (computerName: string) => void;
  // 附加文件相关
  attachedFiles?: AttachedFile[];
  onRemoveFile?: (fileId: string) => void;
  // 附加图片相关
  attachedImages?: AttachedImage[];
  onAddImages?: (images: AttachedImage[]) => void;
  onRemoveImage?: (imageId: string) => void;
}

export const ChatInput: React.FC<ChatInputProps> = ({ 
  input, 
  setInput, 
  isLoading, 
  isStopping,
  selectedAgentId, 
  setSelectedAgentId,
  onSend,
  onStop,
  chatId,
  selectedComputer = 'This PC',
  onComputerChange,
  attachedFiles = [],
  onRemoveFile,
  attachedImages = [],
  onAddImages,
  onRemoveImage,
}) => {
  const { t } = useTranslation();
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isAgentMenuOpen, setIsAgentMenuOpen] = useState(false);
  
  // 电脑冲突对话框状态
  const [conflictDialog, setConflictDialog] = useState<{
    isOpen: boolean;
    computerName: string;
    occupiedBy: string;
  }>({ isOpen: false, computerName: '', occupiedBy: '' });

  const [previewImage, setPreviewImage] = useState<{ src: string; alt: string } | null>(null);

  const { agents, loading: agentsLoading } = useChatAgents();
  const currentAgent = agents.find(a => a.id === selectedAgentId) || agents[0];

  // 处理电脑选择冲突
  const handleComputerConflict = (computerName: string, occupiedBy: string) => {
    setConflictDialog({ isOpen: true, computerName, occupiedBy });
  };

  // 关闭冲突对话框
  const handleCloseConflict = () => {
    setConflictDialog({ isOpen: false, computerName: '', occupiedBy: '' });
  };

  // 切换到其他电脑
  const handleSwitchComputer = () => {
    handleCloseConflict();
    // 不做任何选择，让用户重新选择
  };

  // 排队等待
  const handleWaitInQueue = () => {
    // TODO: 实现排队逻辑
    handleCloseConflict();
  };

  const fileToAttachedImage = useCallback((file: File): Promise<AttachedImage | null> => {
    return new Promise((resolve) => {
      if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) {
        resolve(null);
        return;
      }
      if (file.size > MAX_IMAGE_SIZE) {
        resolve(null);
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        const base64 = reader.result as string;
        resolve({
          id: `img-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
          name: file.name || `image.${file.type.split('/')[1]}`,
          base64,
          mimeType: file.type,
          size: file.size,
        });
      };
      reader.onerror = () => resolve(null);
      reader.readAsDataURL(file);
    });
  }, []);

  const handlePaste = useCallback(async (e: React.ClipboardEvent) => {
    const items = e.clipboardData?.items;
    if (!items) return;

    const imageFiles: File[] = [];
    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      if (item.type.startsWith('image/')) {
        const file = item.getAsFile();
        if (file) imageFiles.push(file);
      }
    }

    if (imageFiles.length === 0) return;

    e.preventDefault();
    const results = await Promise.all(imageFiles.map(fileToAttachedImage));
    const validImages = results.filter((img): img is AttachedImage => img !== null);
    if (validImages.length > 0) {
      onAddImages?.(validImages);
    }
  }, [fileToAttachedImage, onAddImages]);

  const handleFileInputChange = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    const results = await Promise.all(Array.from(files).map(fileToAttachedImage));
    const validImages = results.filter((img): img is AttachedImage => img !== null);
    if (validImages.length > 0) {
      onAddImages?.(validImages);
    }
    // 清空 input 以允许重复选择同一文件
    e.target.value = '';
  }, [fileToAttachedImage, onAddImages]);

  // 自动调整高度
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      // 先重置高度为 auto，这样当删除内容时高度能缩回去
      textarea.style.height = 'auto';
      
      // 获取内容高度
      const scrollHeight = textarea.scrollHeight;
      
      // 设置新高度，限制最大高度
      textarea.style.height = `${Math.min(scrollHeight, 200)}px`;
    }
  }, [input]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      onSend(input);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSend(input);
  };

  return (
    <form 
      onSubmit={handleSubmit} 
      className="relative group flex flex-col rounded-sm bg-black/[0.04] transition-all duration-200"
    >
      {/* 隐藏的文件选择器 */}
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        multiple
        className="hidden"
        onChange={handleFileInputChange}
      />

      {/* 输入区域：包含文件块、图片预览和文本输入 */}
      <div className="flex flex-col min-h-[40px]">
        {/* 附加图片预览区域 */}
        {attachedImages.length > 0 && (
          <div className="flex flex-wrap gap-2 px-3 pt-2.5 pb-1">
            {attachedImages.map((img) => (
              <div
                key={img.id}
                className="relative group/img w-16 h-16 rounded-md overflow-hidden border border-gray-200 bg-gray-50 cursor-pointer"
                onDoubleClick={() => setPreviewImage({ src: img.base64, alt: img.name })}
              >
                <img
                  src={img.base64}
                  alt={img.name}
                  className="w-full h-full object-cover"
                  draggable={false}
                />
                {onRemoveImage && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onRemoveImage(img.id);
                    }}
                    className="absolute top-0.5 right-0.5 opacity-0 group-hover/img:opacity-100 transition-opacity p-0.5 bg-black/50 hover:bg-black/70 rounded-full flex-shrink-0"
                    title="移除"
                  >
                    <X className="w-3 h-3 text-white" />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {/* 附加文件块显示区域 - 在输入框内部 */}
        {attachedFiles.length > 0 && (
          <div className="flex flex-wrap gap-1.5 px-3 pt-2.5 pb-1">
            {attachedFiles.map((file) => (
              <div
                key={file.id}
                className="inline-flex items-center gap-1.5 px-2 py-1 bg-orange-50/80 border border-orange-200/60 rounded-md text-xs text-orange-900 group hover:bg-orange-100/80 transition-colors"
              >
                {file.type === 'folder' ? (
                  <Folder className="w-3 h-3 flex-shrink-0 text-orange-700" />
                ) : (
                  <File className="w-3 h-3 flex-shrink-0 text-orange-700" />
                )}
                <span className="max-w-[200px] truncate font-medium">{file.name}</span>
                {onRemoveFile && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onRemoveFile(file.id);
                    }}
                    className="opacity-0 group-hover:opacity-100 transition-opacity p-0.5 hover:bg-orange-200 rounded flex-shrink-0 ml-0.5"
                    title="移除"
                  >
                    <X className="w-3 h-3 text-orange-700" />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
        
        {/* 文本输入区域 */}
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          onPaste={handlePaste}
          placeholder={t('workspace.chat.inputPlaceholder')}
          className="w-full bg-transparent border-none outline-none text-app-sm px-3 pt-3 pb-0 text-[#1A1A1A] placeholder:text-black/20 font-medium resize-none max-h-[200px] overflow-y-auto scrollbar-hide leading-relaxed"
          disabled={isLoading}
          rows={1}
        />
      </div>
      
      {/* 底部工具栏 */}
      <div className="flex items-end justify-between px-2 py-2 bg-transparent gap-2">
        
        {/* 左侧选择器组 - 可缩小 */}
        <div className="flex items-end min-w-0 flex-1">
          {/* Agent 选择器 (嵌入式) */}
          <div className="relative min-w-0 flex-shrink">
            <button
              type="button"
              onClick={() => setIsAgentMenuOpen(!isAgentMenuOpen)}
              className="flex items-center gap-1.5 px-2 py-1 rounded-sm hover:bg-black/5 transition-colors text-xs font-medium text-black/70 group/selector max-w-full"
            >
              <span className={`truncate ${currentAgent ? '' : 'text-black/40'}`}>
                {currentAgent?.label || (agentsLoading ? 'Loading...' : 'Select Workflow')}
              </span>
              <ChevronDown className="w-2.5 h-2.5 text-black/30 group-hover/selector:text-black/60 flex-shrink-0" />
            </button>

            {/* Agent 下拉菜单 */}
            {isAgentMenuOpen && (
              <AgentDropdown
                agents={agents}
                loading={agentsLoading}
                selectedAgentId={selectedAgentId}
                onSelect={(agentId) => {
                  setSelectedAgentId(agentId);
                  setIsAgentMenuOpen(false);
                }}
                onClose={() => setIsAgentMenuOpen(false)}
                position="top"
                width={220}
              />
            )}
          </div>

          {/* 分隔符 */}
          <div className="w-px h-4 bg-black/10 mx-1 flex-shrink-0" />

          {/* 电脑选择器 */}
          <div className="min-w-0 flex-shrink">
          <ComputerSelector
            value={selectedComputer}
            onChange={(name) => {
              onComputerChange?.(name);
            }}
            chatId={chatId}
            disabled={isLoading}
            onConflict={handleComputerConflict}
          />
          </div>
        </div>

        {/* 右侧按钮组 - 固定不缩小 */}
        <div className="flex items-end gap-1 flex-shrink-0">
          {/* 图片上传 */}
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="w-7 h-7 rounded-sm flex items-center justify-center text-black/40 hover:text-black/70 hover:bg-black/5 transition-colors"
            title="上传图片 (也可直接粘贴)"
          >
            <ImageIcon className="w-4 h-4" />
          </button>

          {/* 发送/停止按钮 */}
          {isLoading && selectedAgentId.startsWith('workflow:') ? (
            <button
              type="button"
              onClick={onStop}
              disabled={isStopping}
              className={`
                w-7 h-7 rounded-sm flex items-center justify-center flex-shrink-0 transition-all duration-200
                bg-red-500 text-white hover:bg-red-600
                ${isStopping ? 'opacity-50 cursor-not-allowed' : ''}
              `}
              title="停止任务"
            >
              <Square className="w-3.5 h-3.5 fill-current" />
            </button>
          ) : (
            <button
              type="submit"
              disabled={(!input.trim() && attachedFiles.length === 0 && attachedImages.length === 0) || isLoading}
              className={`
                w-7 h-7 rounded-sm flex items-center justify-center flex-shrink-0 transition-all duration-200
                ${(input.trim() || attachedFiles.length > 0 || attachedImages.length > 0) && !isLoading
                  ? 'bg-[#FF4D00] text-white hover:bg-[#E64500]' 
                  : 'bg-black/10 text-black/30 cursor-not-allowed'
                }
              `}
            >
              <ArrowUp className="w-4 h-4 stroke-[2.5px]" />
            </button>
          )}
        </div>
      </div>

      {/* 电脑冲突对话框 */}
      <ComputerConflictDialog
        isOpen={conflictDialog.isOpen}
        computerName={conflictDialog.computerName}
        occupiedBy={conflictDialog.occupiedBy}
        onClose={handleCloseConflict}
        onSwitchComputer={handleSwitchComputer}
        onWaitInQueue={handleWaitInQueue}
      />

      {/* 图片预览弹窗 */}
      {previewImage && (
        <ImagePreviewModal
          src={previewImage.src}
          alt={previewImage.alt}
          onClose={() => setPreviewImage(null)}
        />
      )}
    </form>
  );
};
