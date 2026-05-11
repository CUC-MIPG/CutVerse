import React, { useState, useEffect, useCallback } from 'react';
import { useProject } from '../contexts/ProjectContext';
import { Plus, Clock, Folder, Minus, X, Maximize2, Cloud, Monitor, ChevronDown, Trash2, Download, AlertCircle } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { batchSyncPresign } from '../features/workspace/file-explorer/services/syncService';
import { API_URL } from '../config/runtimeEnv';
import { supabase } from '../lib/supabase';

/**
 * 窗口控制按钮组件（与 Workspace/Header 对齐的硬朗风格）
 */
const WindowControlBtn = ({
  onClick,
  icon,
  title,
  hoverColor = 'hover:bg-black/5 hover:text-black/80',
  className = '',
}: {
  onClick?: () => void;
  icon: React.ReactNode;
  title?: string;
  hoverColor?: string;
  className?: string;
}) => (
  <button
    onClick={onClick}
    className={`p-1.5 rounded-none text-black/40 transition-colors outline-none focus:outline-none ${hoverColor} ${className}`}
    title={title}
  >
    {icon}
  </button>
);

export default function ProjectSelectionPage() {
  const { recentProjects, createProject, openProject, deleteProject, isLoading, currentProject, refreshRecentProjects } = useProject();
  const navigate = useNavigate();
  const [isCreating, setIsCreating] = useState(false);
  const [newProjectName, setNewProjectName] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showAllProjects, setShowAllProjects] = useState(false);
  const [deletingProjectId, setDeletingProjectId] = useState<string | null>(null);
  
  // 同步相关状态
  const [syncDialogOpen, setSyncDialogOpen] = useState(false);
  const [syncingProject, setSyncingProject] = useState<{ id: string; name: string } | null>(null);
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncProgress, setSyncProgress] = useState(0);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);
  const [downloadedFileCount, setDownloadedFileCount] = useState(0);
  const [totalSyncFileCount, setTotalSyncFileCount] = useState(0);
  const [currentSyncFile, setCurrentSyncFile] = useState('');

  const INITIAL_PROJECT_COUNT = 5;
  const displayedProjects = showAllProjects ? recentProjects : recentProjects.slice(0, INITIAL_PROJECT_COUNT);
  const hasMoreProjects = recentProjects.length > INITIAL_PROJECT_COUNT;

  // 当页面加载时，刷新项目列表（从云端获取最新数据）
  useEffect(() => {
    refreshRecentProjects();
  }, [refreshRecentProjects]);

  useEffect(() => {
    if (currentProject) {
      navigate(`/project/${currentProject.id}/workspace`);
    }
  }, [currentProject, navigate]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newProjectName.trim()) return;
    
    setIsSubmitting(true);
    try {
      await createProject(newProjectName);
      // 创建成功后重置表单
      setNewProjectName('');
      setIsCreating(false);
    } catch (error) {
      console.error(error);
      // 显示错误信息给用户
      const errorMessage = error instanceof Error ? error.message : '创建项目失败，请重试';
      alert(errorMessage);
    } finally {
      setIsSubmitting(false);
    }
  };

  const startCreating = () => {
    // 自动生成 New Project N 名称
    const existingNames = recentProjects.map(p => p.name);
    let maxN = 0;
    const regex = /^New Project (\d+)$/;
    
    existingNames.forEach(name => {
      const match = name.match(regex);
      if (match) {
        const n = parseInt(match[1], 10);
        if (n > maxN) maxN = n;
      }
    });
    
    setNewProjectName(`New Project ${maxN + 1}`);
    setIsCreating(true);
  };

  const handleDeleteProject = async (e: React.MouseEvent, projectId: string) => {
    e.stopPropagation(); // 防止触发项目打开
    
    if (!window.confirm(`确定要删除项目 "${recentProjects.find(p => p.id === projectId)?.name || projectId}" 吗？此操作将删除云端和本地的所有文件，且无法恢复。`)) {
      return;
    }

    setDeletingProjectId(projectId);
    try {
      const success = await deleteProject(projectId);
      if (!success) {
        alert('删除项目失败，请查看控制台了解详情。');
      }
    } catch (error) {
      console.error('Failed to delete project:', error);
      alert('删除项目时发生错误。');
    } finally {
      setDeletingProjectId(null);
    }
  };

  // 处理同步项目
  const handleSyncProject = (e: React.MouseEvent, project: { id: string; name: string }) => {
    e.stopPropagation(); // 防止触发项目打开
    setSyncingProject(project);
    setSyncDialogOpen(true);
  };

  // 确认同步
  const handleConfirmSync = useCallback(async () => {
    if (!syncingProject) return;

    setIsSyncing(true);
    setSyncProgress(0);
    setSyncMessage(null);
    setSyncError(null);
    setDownloadedFileCount(0);
    setTotalSyncFileCount(0);
    setCurrentSyncFile('');

    try {
      const electron = window.electron as any;
      if (!electron) {
        throw new Error('Electron API 不可用');
      }

      // 1. 创建本地项目目录（使用与创建项目相同的逻辑）
      setCurrentSyncFile('正在创建本地项目目录...');
      
      // 使用纯项目名称作为目录名（不加 uuid 后缀）
      const projectDirName = syncingProject.name;
      
      // 获取用户ID，用于构建新路径结构
      let userId: string | undefined;
      try {
        const { data: authData, error: authError } = await supabase.auth.getUser();
        if (!authError && authData?.user) {
          userId = authData.user.id;
        }
      } catch (error) {
        console.warn('Failed to get user ID:', error);
      }
      
      let baseDir = '';
      let config: any = null;
      
      // 优先使用新路径结构：UseitAgent/useitid_xxxxxxxxx/projects
      if (userId) {
        try {
          // 构建新路径：Documents/UseitAgent/useitid_xxxxxxxxx/projects
          const documentsPath = await electron.getPath?.('documents');
          if (documentsPath) {
            const pathSeparator = documentsPath.includes('\\') ? '\\' : '/';
            const useitAgentDir = `${documentsPath}${pathSeparator}UseitAgent`;
            const userDir = `${useitAgentDir}${pathSeparator}useitid_${userId}`;
            baseDir = `${userDir}${pathSeparator}projects`;
          }
        } catch (error) {
          console.warn('Failed to get documents path:', error);
        }
      }
      
      // 如果无法构建新路径，尝试从已有项目配置中获取默认路径
      if (!baseDir) {
        config = await electron.getAppConfig?.();
        if (config?.projects && Object.keys(config.projects).length > 0) {
          // 从已有项目中获取路径，提取基础目录
          const firstProject = Object.values(config.projects)[0] as any;
          if (firstProject?.path) {
            const projectPath = firstProject.path;
            // 提取基础目录（去掉项目文件夹名）
            const pathParts = projectPath.split(/[/\\]/);
            // 移除最后一部分（项目文件夹名）
            pathParts.pop();
            baseDir = pathParts.join(projectPath.includes('\\') ? '\\' : '/');
          }
        }
      }
      
      // 如果无法从配置获取，尝试从云端项目信息获取
      if (!baseDir) {
        const { data: projectData } = await supabase
          .from('projects')
          .select('workspace_path')
          .eq('id', syncingProject.id)
          .single();
        
        if (projectData?.workspace_path) {
          // 提取基础目录
          const pathParts = projectData.workspace_path.split(/[/\\]/);
          pathParts.pop(); // 移除项目文件夹名
          baseDir = pathParts.join(projectData.workspace_path.includes('\\') ? '\\' : '/');
        }
      }
      
      // 如果仍然无法获取，使用默认路径（需要用户手动创建或联系管理员）
      if (!baseDir) {
        throw new Error('无法确定项目路径。请先创建一个本地项目，或联系管理员配置项目路径。');
      }
      
      // 构建项目路径
      const basePathSeparator = baseDir.includes('\\') ? '\\' : '/';
      const projectPath = `${baseDir}${basePathSeparator}${projectDirName}`;

      // 创建项目目录
      if (electron.fsCreateFolder) {
        try {
          await electron.fsCreateFolder(projectPath);
        } catch (error: any) {
          // 如果目录已存在，继续执行
          if (!error.message?.includes('already exists')) {
            console.warn('创建项目目录失败，可能已存在:', error);
          }
        }
      }

      // 创建子目录
      const subFolders = ['uploads', 'outputs', 'downloads', 'workspace'];
      for (const folder of subFolders) {
        const folderPath = projectPath + '\\' + folder;
        if (electron.fsCreateFolder) {
          try {
            await electron.fsCreateFolder(folderPath);
          } catch (error: any) {
            if (!error.message?.includes('already exists')) {
              console.warn(`创建子目录失败 ${folder}:`, error);
            }
          }
        }
      }

      // 创建 project.json 元数据文件（在 .cua 文件夹下）
      setCurrentSyncFile('正在创建项目元数据...');
      if (electron.fsWriteFile && electron.fsCreateFolder) {
        try {
          // 确保 .cua 文件夹存在
          const cuaDirPath = `${projectPath}${basePathSeparator}.cua`;
          try {
            await electron.fsCreateFolder(cuaDirPath);
          } catch (error: any) {
            // 如果目录已存在，继续执行
            if (!error.message?.includes('already exists')) {
              console.warn('创建 .cua 目录失败，可能已存在:', error);
            }
          }

          // 尝试从云端获取项目的创建时间
          const { data: projectData } = await supabase
            .from('projects')
            .select('created_at')
            .eq('id', syncingProject.id)
            .single();
          
          const createdAt = projectData?.created_at 
            ? new Date(projectData.created_at).getTime()
            : Date.now();
          
          const projectMeta = {
            id: syncingProject.id,
            name: syncingProject.name,
            createdAt: createdAt,
            version: '1.0'
          };
          
          const projectJsonPath = `${cuaDirPath}${basePathSeparator}project.json`;
          await electron.fsWriteFile(
            projectJsonPath,
            JSON.stringify(projectMeta, null, 2),
            'utf-8'
          );
          console.log('[Sync] 已创建 project.json:', projectJsonPath);
        } catch (error: any) {
          console.warn('创建 project.json 失败:', error);
          // 不阻塞同步流程，只记录警告
        }
      }

      // 2. 更新本地项目配置
      setCurrentSyncFile('正在更新项目配置...');
      // 获取或重新获取 config
      if (!config && electron.getAppConfig) {
        config = await electron.getAppConfig();
      }
      if (config && electron.setAppConfig) {
        const projects = config.projects || {};
        projects[syncingProject.id] = {
          id: syncingProject.id,
          name: syncingProject.name,
          path: projectPath,
          lastModified: Date.now(),
        };
        await electron.setAppConfig({ projects });
      }

      // 3. 调用同步接口，获取需要同步的文件列表
      setCurrentSyncFile('正在检查云端文件...');
      const { data: authData } = await supabase.auth.getSession();
      const token = authData.session?.access_token;
      if (!token) {
        throw new Error('未登录，请先登录');
      }

      const syncRequest = {
        project_id: syncingProject.id,
        local_files: [], // 本地没有文件，所以为空数组
      };

      const syncResponse = await batchSyncPresign(syncRequest);
      console.log('[Sync] 需要同步的文件:', syncResponse.files_to_sync);
      console.log('[Sync] 需要同步的文件数:', syncResponse.total_count);

      if (syncResponse.files_to_sync.length === 0) {
        // 没有需要同步的文件
        setIsSyncing(false);
        setSyncDialogOpen(false);
        setSyncMessage('项目已同步，但没有文件需要下载');
        setTimeout(async () => {
          setSyncMessage(null);
          await refreshRecentProjects();
        }, 2000);
        return;
      }

      // 4. 下载每个需要同步的文件
      if (!electron.downloadPresignedGet) {
        throw new Error('Electron 下载 API 不可用');
      }

      let downloadedCount = 0;
      const totalFiles = syncResponse.files_to_sync.length;
      setTotalSyncFileCount(totalFiles);

      // 确定路径分隔符
      const pathSeparator = projectPath.includes('\\') ? '\\' : '/';
      const normalizedBasePath = projectPath.replace(/[/\\]+$/, '');

      for (const syncFile of syncResponse.files_to_sync) {
        // 构建本地文件路径
        let relativePath = syncFile.path || syncFile.filename;
        const normalizedRelativePath = relativePath.replace(/^[/\\]+/, '');
        
        const finalPath = normalizedRelativePath
          ? `${normalizedBasePath}${pathSeparator}${normalizedRelativePath.replace(/\//g, pathSeparator).replace(/\\/g, pathSeparator)}`
          : `${normalizedBasePath}${pathSeparator}${syncFile.filename}`;

        try {
          console.log('[Sync] 开始下载文件:', {
            filename: syncFile.filename,
            syncFilePath: syncFile.path,
            relativePath,
            localFilePath: finalPath,
          });

          setCurrentSyncFile(syncFile.filename);
          
          // 确保目录存在
          if (electron.fsCreateFolder) {
            const dirPath = finalPath.substring(0, finalPath.lastIndexOf(pathSeparator));
            if (dirPath && dirPath !== normalizedBasePath) {
              try {
                await electron.fsCreateFolder(dirPath);
              } catch (dirError: any) {
                console.warn(`[Sync] 创建目录失败，但继续尝试下载: ${dirError.message || dirError}`);
              }
            }
          }
          
          const requestId = `download-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
          const downloadResult = await electron.downloadPresignedGet({
            requestId,
            filePath: finalPath,
            downloadUrl: syncFile.download_url,
            headers: {},
          });

          if (!downloadResult.success) {
            const errorMsg = downloadResult.error || `下载失败: ${syncFile.filename}`;
            throw new Error(errorMsg);
          }

          downloadedCount++;
          setDownloadedFileCount(downloadedCount);
          setSyncProgress(Math.round((downloadedCount / totalFiles) * 100));
        } catch (error: any) {
          console.error(`[Sync] 下载失败 ${syncFile.filename}:`, error);
          if (downloadedCount === 0 && !syncError) {
            setSyncError(`下载失败: ${syncFile.filename} - ${error.message || error}`);
          }
        }
      }

      // 5. 同步完成
      if (downloadedCount === 0) {
        setSyncError(`所有文件下载失败（共 ${totalFiles} 个文件）`);
        setIsSyncing(false);
      } else if (downloadedCount < totalFiles) {
        const failedCount = totalFiles - downloadedCount;
        setIsSyncing(false);
        setSyncDialogOpen(false);
        setSyncMessage(`成功同步 ${downloadedCount}/${totalFiles} 个文件（${failedCount} 个失败）`);
        setTimeout(() => {
          setSyncMessage(null);
          refreshRecentProjects();
        }, 3000);
      } else {
        setIsSyncing(false);
        setSyncDialogOpen(false);
        setSyncMessage(`成功同步 ${downloadedCount}/${totalFiles} 个文件`);
        setTimeout(() => {
          setSyncMessage(null);
          refreshRecentProjects();
        }, 2000);
      }
    } catch (error: any) {
      console.error('Sync failed:', error);
      setSyncError(error.message || '同步失败，请重试');
      setIsSyncing(false);
    }
  }, [syncingProject, refreshRecentProjects]);

  const handleCloseSyncDialog = () => {
    if (!isSyncing) {
      setSyncDialogOpen(false);
      setSyncingProject(null);
      setSyncError(null);
      setSyncMessage(null);
    }
  };

  if (isLoading) {
    return (
      <div className="h-screen bg-bg-primary flex items-center justify-center text-black/70 font-mono text-xs tracking-widest relative">
        <div className="absolute inset-0 opacity-[0.4] pointer-events-none" 
            style={{ 
              backgroundImage: `radial-gradient(#00000008 1px, transparent 1px)`,
              backgroundSize: '24px 24px' 
            }}>
        </div>
        <div className="flex flex-col items-center gap-4 z-10">
           <div className="w-12 h-12 border-2 border-black/10 border-t-black animate-spin rounded-none" />
           <div className="animate-pulse">LOADING_PROJECTS...</div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-screen overflow-hidden font-sans selection:bg-orange-500/20 bg-bg-primary relative">
      {/* 点阵背景 (Dot Grid) */}
      <div className="absolute inset-0 opacity-[0.4] pointer-events-none" 
        style={{ 
          backgroundImage: `radial-gradient(#00000008 1px, transparent 1px)`,
          backgroundSize: '24px 24px' 
        }}>
      </div>

      {/* 顶部系统栏 */}
      <header className="draggable flex items-center justify-between px-3 h-[32px] bg-transparent border-b border-black/5 flex-shrink-0 z-10">
        <div className="flex items-center gap-2 select-none">
          <img 
            src="./useit-logo-no-text.svg" 
            alt="UseIt Logo" 
            className="w-4 h-4"
          />
          <span className="text-xs font-bold text-black/80 tracking-tight">UseIt</span>
        </div>

        <div className="flex items-center gap-1 no-drag">
          <WindowControlBtn
            onClick={() => (window.electron as any)?.minimize?.()}
            icon={<Minus className="w-3.5 h-3.5" />}
            title="Minimize"
          />
          <WindowControlBtn
            onClick={() => (window.electron as any)?.toggleMaximize?.()}
            icon={<Maximize2 className="w-3.5 h-3.5" />}
            title="Maximize"
          />
          <WindowControlBtn
            onClick={() => (window.electron as any)?.close?.()}
            icon={<X className="w-3.5 h-3.5" />}
            title="Close"
            hoverColor="hover:bg-red-600 hover:text-white"
          />
        </div>
      </header>

      {/* 主体：居中启动器布局 (无背景卡片) */}
      <div className="flex-1 flex flex-col items-center justify-center p-6 overflow-hidden z-10 relative">
        {/* Logo 区域 */}
        <div className="flex flex-col items-center mb-10 select-none animate-in fade-in slide-in-from-bottom-4 duration-700">
           <div className="flex items-center gap-5 mb-6">
             <img 
               src="./useit-logo-no-text.svg" 
               alt="UseIt Logo" 
               className="w-14 h-14 opacity-90"
             />
             <h1 className="text-3xl font-black text-black/90 font-sans tracking-tight uppercase">USEIT STUDIO</h1>
           </div>
           <p className="max-w-md text-center text-sm text-black/60 font-sans font-medium">Create agents, share files, and automate workflows.</p>
        </div>

        {/* 启动器内容 */}
        <div className="w-full max-w-[520px] flex flex-col max-h-[600px] animate-in fade-in zoom-in-95 duration-500">
           
           {/* 新建 Project 按钮 (直角实线框) */}
           <div className="mb-6 flex-shrink-0 px-4 h-16">
              {isCreating ? (
                <form onSubmit={handleCreate} className="flex items-center px-4 gap-3 bg-white border border-black/20 shadow-sm h-full w-full">
                   <div className="flex-1 h-full flex items-center">
                      <input
                        type="text"
                        autoFocus
                        value={newProjectName}
                        onChange={(e) => setNewProjectName(e.target.value)}
                        className="w-full bg-transparent text-sm text-black/90 placeholder:text-black/35 outline-none font-sans"
                        placeholder="Project Name..."
                      />
                   </div>
                   <button
                      type="submit"
                      disabled={!newProjectName.trim() || isSubmitting}
                      className="px-4 h-8 bg-black text-white text-[10px] font-bold hover:bg-black/80 transition-colors disabled:opacity-50 font-mono tracking-wider flex items-center justify-center"
                   >
                      CREATE
                   </button>
                   <button
                      type="button"
                      onClick={() => setIsCreating(false)}
                      className="w-8 h-8 hover:bg-black/5 text-black/50 transition-colors flex items-center justify-center"
                   >
                      <X className="w-4 h-4" />
                   </button>
                </form>
              ) : (
                <button
                  onClick={startCreating}
                  className="w-full h-full flex items-center gap-4 px-4 border border-black/10 hover:border-black/30 hover:bg-white transition-all group bg-white/40 text-left"
                >
                   <div className="w-8 h-8 bg-black/5 flex items-center justify-center group-hover:bg-black group-hover:text-white transition-colors text-black/60">
                      <Plus className="w-4 h-4" />
                   </div>
                   <div className="flex-1">
                      <div className="text-[13px] font-bold text-black/80 font-sans uppercase tracking-wide">Create New Project</div>
                   </div>
                   <div className="text-[10px] text-black/30 font-mono pr-2">↵</div>
                </button>
              )}
           </div>

           {/* 列表区域 */}
           <div className="flex-1 overflow-y-auto scrollbar-hide">
              {recentProjects.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-8 text-black/20 px-4">
                   <span className="text-xs font-mono">NO_RECENT_PROJECTS</span>
                </div>
              ) : (
                <div className="flex flex-col w-full">
                  {/* 小标题 */}
                  <div className="py-2 px-4 text-[10px] font-bold text-black/40 uppercase tracking-widest font-mono">
                    Recent Projects
                  </div>
                  
                  {displayedProjects.map((project) => {
                    const exists = project.exists !== false;
                    const isCloudOnly = project.isCloudOnly === true;
                    const isDeleting = deletingProjectId === project.id;
                    return (
                      <div
                        key={project.id}
                        className={`text-left px-4 py-2 flex items-center justify-between gap-4 transition-all group rounded-none relative
                          ${exists 
                            ? 'hover:bg-black/5' 
                            : 'opacity-50 grayscale'
                          }`}
                      >
                         <button
                           onClick={() => exists && !isDeleting && openProject(project.id)}
                           disabled={!exists || isDeleting}
                           className={`flex items-center gap-2 min-w-0 flex-shrink-0 flex-1 text-left
                             ${exists && !isDeleting ? 'cursor-pointer' : 'cursor-not-allowed'}
                           `}
                         >
                            <span className="text-[13px] font-bold text-black/90 truncate font-sans tracking-tight">
                              {project.name}
                            </span>
                            {isCloudOnly && (
                              <div title="仅在云端存在">
                                <Cloud className="w-3.5 h-3.5 text-black/50" />
                              </div>
                            )}
                            {!exists && !isCloudOnly && (
                              <span className="text-[9px] bg-black text-white px-1.5 py-0.5 font-mono uppercase tracking-wider flex items-center gap-1">
                                Missing
                              </span>
                            )}
                            {isDeleting && (
                              <span className="text-[9px] text-black/40 font-mono">删除中...</span>
                            )}
                         </button>
                         
                         <div className="flex items-center gap-2 flex-shrink-0">
                           <div className="text-[11px] text-black/40 truncate font-mono font-light tracking-tight text-right max-w-[200px]" title={project.path}>
                              {project.path}
                           </div>
                           {isCloudOnly && (
                             <button
                               onClick={(e) => handleSyncProject(e, { id: project.id, name: project.name })}
                               disabled={isSyncing}
                               className={`opacity-0 group-hover:opacity-100 transition-opacity p-1.5 hover:bg-blue-100 hover:text-blue-600 rounded-sm disabled:opacity-50 ${isSyncing ? 'opacity-50' : ''}`}
                               title="从云端同步到本地"
                             >
                               <Download className="w-3.5 h-3.5" />
                             </button>
                           )}
                           <button
                             onClick={(e) => handleDeleteProject(e, project.id)}
                            disabled={isDeleting}
                            className={`opacity-0 group-hover:opacity-100 transition-opacity p-1.5 hover:bg-red-100 hover:text-red-600 rounded-sm disabled:opacity-50 ${isDeleting ? 'opacity-50' : ''}`}
                            title="删除项目"
                           >
                             <Trash2 className="w-3.5 h-3.5" />
                           </button>
                         </div>
                      </div>
                    );
                  })}
                  
                  {!showAllProjects && hasMoreProjects && (
                    <button 
                      onClick={() => setShowAllProjects(true)}
                      className="w-full py-3 mt-1 text-[10px] font-mono text-black/40 hover:text-black/70 hover:bg-black/5 flex items-center justify-center gap-2 transition-colors uppercase tracking-wider group"
                    >
                      View All ({recentProjects.length - INITIAL_PROJECT_COUNT} more)
                      <ChevronDown className="w-3 h-3 transition-transform group-hover:translate-y-0.5" />
                    </button>
                  )}
                </div>
              )}
           </div>
           
           {/* 底部信息 (极淡) - 已移除 */}
        </div>
      </div>

      {/* 同步对话框 */}
      {syncDialogOpen && syncingProject && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white border border-black/20 shadow-lg max-w-md w-full mx-4 p-6">
            <div className="flex items-center gap-3 mb-4">
              <Cloud className="w-5 h-5 text-blue-600" />
              <h3 className="text-lg font-bold text-black/90">同步项目</h3>
            </div>
            
            <div className="mb-4">
              <p className="text-sm text-black/70 mb-2">
                确定要从云端同步项目 <span className="font-bold">"{syncingProject.name}"</span> 到本地吗？
              </p>
              <p className="text-xs text-black/50">
                这将下载所有云端文件到本地项目目录。
              </p>
            </div>

            {isSyncing && (
              <div className="mb-4 space-y-2">
                <div className="flex items-center justify-between text-xs text-black/60">
                  <span>{currentSyncFile || '准备中...'}</span>
                  <span>{downloadedFileCount}/{totalSyncFileCount}</span>
                </div>
                <div className="w-full bg-black/5 h-2">
                  <div 
                    className="bg-blue-600 h-full transition-all duration-300"
                    style={{ width: `${syncProgress}%` }}
                  />
                </div>
                {syncProgress > 0 && (
                  <div className="text-xs text-black/50 text-center">
                    {syncProgress}%
                  </div>
                )}
              </div>
            )}

            {syncError && (
              <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-sm">
                <div className="flex items-center gap-2 text-red-700 text-sm">
                  <AlertCircle className="w-4 h-4" />
                  <span>{syncError}</span>
                </div>
              </div>
            )}

            {syncMessage && (
              <div className="mb-4 p-3 bg-green-50 border border-green-200 rounded-sm">
                <div className="flex items-center gap-2 text-green-700 text-sm">
                  <span>{syncMessage}</span>
                </div>
              </div>
            )}

            <div className="flex items-center justify-end gap-2">
              <button
                onClick={handleCloseSyncDialog}
                disabled={isSyncing}
                className="px-4 py-2 text-sm text-black/60 hover:text-black/80 hover:bg-black/5 transition-colors disabled:opacity-50"
              >
                取消
              </button>
              {!isSyncing && !syncMessage && (
                <button
                  onClick={handleConfirmSync}
                  className="px-4 py-2 text-sm bg-blue-600 text-white hover:bg-blue-700 transition-colors font-medium"
                >
                  开始同步
                </button>
              )}
              {syncMessage && (
                <button
                  onClick={handleCloseSyncDialog}
                  className="px-4 py-2 text-sm bg-black text-white hover:bg-black/80 transition-colors font-medium"
                >
                  关闭
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
