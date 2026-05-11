import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { Project } from '../types/project';
import { supabase } from '@/lib/supabase';
import { API_URL } from '@/config/runtimeEnv';

interface ProjectContextType {
  currentProject: Project | null;
  recentProjects: Project[];
  isLoading: boolean;
  createProject: (name: string, parentPath?: string) => Promise<Project | null>;
  openProject: (projectId: string) => Promise<boolean>;
  importProject: () => Promise<boolean>;
  deleteProject: (projectId: string) => Promise<boolean>;
  refreshRecentProjects: () => Promise<void>;
  closeProject: () => void;
}

const ProjectContext = createContext<ProjectContextType | undefined>(undefined);

export function useProject() {
  const context = useContext(ProjectContext);
  if (context === undefined) {
    throw new Error('useProject must be used within a ProjectProvider');
  }
  return context;
}

export function ProjectProvider({ children }: { children: React.ReactNode }) {
  const [currentProject, setCurrentProject] = useState<Project | null>(null);
  const [recentProjects, setRecentProjects] = useState<Project[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const refreshRecentProjects = useCallback(async () => {
    try {
      // 1. 获取本地项目列表
      let localProjects: Project[] = [];
      if (window.electron?.getRecentProjects) {
        try {
          localProjects = await window.electron.getRecentProjects();
        } catch (error) {
          console.error('Failed to load local projects:', error);
        }
      }

      // 2. 从云端获取当前用户的项目列表
      let cloudProjects: any[] = [];
      let isUserAuthenticated = false;
      try {
        const { data: authData, error: authError } = await supabase.auth.getUser();
        if (!authError && authData?.user) {
          isUserAuthenticated = true;
          const { data: projectsData, error: projectsError } = await supabase
            .from('projects')
            .select('id, name, workspace_path, updated_at')
            .order('updated_at', { ascending: false });
          
          if (projectsError) {
            console.error('Failed to fetch cloud projects:', projectsError);
          } else if (projectsData) {
            cloudProjects = projectsData.map(p => ({
              id: p.id,
              name: p.name,
              path: p.workspace_path || '',
              lastModified: p.updated_at ? new Date(p.updated_at).getTime() : Date.now(),
            }));
          }
        } else {
          console.warn('User not authenticated, skipping cloud projects fetch');
        }
      } catch (error) {
        console.error('Error fetching cloud projects:', error);
      }

      // 3. 合并项目列表：仅显示用户拥有的项目（即云端项目）
      const localProjectsMap = new Map<string, Project>();
      localProjects.forEach(p => {
        localProjectsMap.set(p.id, { ...p, exists: (p as any).exists !== false });
      });

      const mergedProjects: Project[] = [];

      // 如果用户已登录，只显示云端项目（即用户拥有的项目），即使为空也要显示空列表
      if (isUserAuthenticated) {
        cloudProjects.forEach(cloudProject => {
          const localProject = localProjectsMap.get(cloudProject.id);
          if (localProject && localProject.exists !== false) {
            // 本地和云端都存在，使用本地信息
            mergedProjects.push({
              ...localProject,
              exists: true,
              isCloudOnly: false,
            });
          } else {
            // 仅在云端存在，本地没有或路径不存在
            mergedProjects.push({
              ...cloudProject,
              exists: false,
              isCloudOnly: true,
            });
          }
        });
        // 如果用户已登录但云端项目为空，mergedProjects 也会是空数组，这样就不会显示本地项目了
      } else {
        // 用户未登录，显示所有本地项目（作为后备方案）
        mergedProjects.push(...localProjects.map(p => ({
          ...p,
          exists: (p as any).exists !== false,
          isCloudOnly: false,
        })));
      }

      // 4. 按最后修改时间排序
      mergedProjects.sort((a, b) => b.lastModified - a.lastModified);

      setRecentProjects(mergedProjects);
    } catch (error) {
      console.error('Failed to refresh recent projects:', error);
      // 如果出错，至少尝试加载本地项目
      if (window.electron?.getRecentProjects) {
        try {
          const projects = await window.electron.getRecentProjects();
          setRecentProjects(projects.map(p => ({
            ...p,
            exists: (p as any).exists !== false,
            isCloudOnly: false,
          })));
        } catch (localError) {
          console.error('Failed to load local projects as fallback:', localError);
        }
      }
    }
  }, []);

  // Initialize
  useEffect(() => {
    const init = async () => {
      setIsLoading(true);
      try {
        await refreshRecentProjects();
        
        if (window.electron?.getAppConfig) {
          const lastOpenedId = await window.electron.getAppConfig('lastOpenedProjectId');
          if (lastOpenedId && window.electron.openProject) {
            try {
              const project = await window.electron.openProject(lastOpenedId);
              setCurrentProject(project);
            } catch (e) {
              console.warn('Failed to open last project:', e);
            }
          }
        }
      } catch (error) {
        console.error('Project initialization error:', error);
      } finally {
        setIsLoading(false);
      }
    };
    init();
  }, [refreshRecentProjects]);

  const createProject = async (name: string, parentPath?: string): Promise<Project | null> => {
    if (!window.electron?.createProject) return null;
    try {
      // 获取用户ID，用于构建项目路径
      let userId: string | undefined;
      try {
        const { data: authData, error: authError } = await supabase.auth.getUser();
        if (!authError && authData?.user) {
          userId = authData.user.id;
          
          // 检查 Supabase 中是否已存在同名项目（同一用户下）
          const { data: existingProjects, error: checkError } = await supabase
            .from('projects')
            .select('id, name')
            .eq('owner_id', userId)
            .eq('name', name.trim());
          
          if (checkError) {
            console.error('Failed to check existing projects:', checkError);
          } else if (existingProjects && existingProjects.length > 0) {
            throw new Error(`项目名称 "${name}" 已存在，请使用其他名称`);
          }
        }
      } catch (error) {
        console.warn('Failed to get user ID or check duplicate:', error);
        // 如果是重复名称错误，直接抛出
        if (error instanceof Error && error.message.includes('已存在')) {
          throw error;
        }
      }
      
      // 调用 electron 创建项目（electron 端也会检查本地文件系统是否有重复）
      // 如果失败，preload.ts 中的 createProject 会抛出错误
      const { projectId, projectPath } = await window.electron.createProject(name, parentPath, userId);
      
      // 创建 Supabase project
      try {
        const { data: authData, error: authError } = await supabase.auth.getUser();
        if (!authError && authData?.user) {
          const userId = authData.user.id;
          const upsertPayload = {
            id: projectId,
            owner_id: userId,
            name: name || 'Untitled Project',
            workspace_path: projectPath,
          };
          
          const { error: upsertError } = await supabase
            .from('projects')
            .upsert(upsertPayload, { onConflict: 'id' });
          
          if (upsertError) {
            console.error('Failed to create Supabase project:', upsertError);
            // 不阻塞项目创建流程，只记录错误
          } else {
            console.log('✅ Supabase project created successfully:', projectId);
          }
        } else {
          console.warn('User not authenticated, skipping Supabase project creation');
        }
      } catch (supabaseError) {
        console.error('Error creating Supabase project:', supabaseError);
        // 不阻塞项目创建流程，只记录错误
      }
      
      // After creation, open it
      const success = await openProject(projectId);
      if (success) {
        await refreshRecentProjects();
        return currentProject;
      }
      // 如果打开项目失败，返回 null
      return null;
    } catch (error) {
      console.error('Failed to create project:', error);
      // 将错误信息传递给调用者
      if (error instanceof Error) {
        throw error;
      }
      throw new Error('创建项目失败');
    }
  };

  const openProject = async (projectId: string) => {
    if (!window.electron?.openProject) return false;
    try {
      const project = await window.electron.openProject(projectId);
      setCurrentProject(project);
      await refreshRecentProjects();
      return true;
    } catch (error) {
      console.error('Failed to open project:', error);
      return false;
    }
  };
  
  const importProject = async () => {
    if (!window.electron?.importProjectFolder) return false;
    try {
        const project = await window.electron.importProjectFolder();
        if (project) {
            // 创建 Supabase project
            try {
              const { data: authData, error: authError } = await supabase.auth.getUser();
              if (!authError && authData?.user) {
                const userId = authData.user.id;
                const upsertPayload = {
                  id: project.id,
                  owner_id: userId,
                  name: project.name,
                  workspace_path: project.path,
                };
                
                const { error: upsertError } = await supabase
                  .from('projects')
                  .upsert(upsertPayload, { onConflict: 'id' });
                
                if (upsertError) {
                  console.error('Failed to create Supabase project:', upsertError);
                  // 不阻塞项目导入流程，只记录错误
                } else {
                  console.log('✅ Supabase project created successfully for imported project:', project.id);
                }
              } else {
                console.warn('User not authenticated, skipping Supabase project creation');
              }
            } catch (supabaseError) {
              console.error('Error creating Supabase project:', supabaseError);
              // 不阻塞项目导入流程，只记录错误
            }
            
            setCurrentProject(project);
            await refreshRecentProjects();
            return true;
        }
    } catch (error) {
        console.error('Failed to import project:', error);
    }
    return false;
  }

  const deleteProject = async (projectId: string) => {
    try {
      // 1. 获取认证 token
      const { data: authData } = await supabase.auth.getSession();
      const token = authData.session?.access_token;
      if (!token) {
        throw new Error('Not authenticated');
      }

      // 2. 调用后端API获取批量删除的预签名URL
      const batchDeleteResponse = await fetch(`${API_URL}/delete/batch-presign`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`,
        },
        body: JSON.stringify({ project_id: projectId }),
      });

      if (!batchDeleteResponse.ok) {
        const errorText = await batchDeleteResponse.text();
        throw new Error(`Failed to get delete URLs: ${batchDeleteResponse.status} - ${errorText}`);
      }

      const { deleted_files } = await batchDeleteResponse.json();

      // 3. 使用预签名URL删除S3中的文件
      if (deleted_files && deleted_files.length > 0) {
        console.log(`[DeleteProject] 开始删除 ${deleted_files.length} 个文件`);
        
        // 并发删除所有文件
        const deletePromises = deleted_files.map(async (file: any) => {
          try {
            const deleteResponse = await fetch(file.delete_url, {
              method: 'DELETE',
            });
            
            // S3 DELETE 操作成功时返回 204 No Content 或 200 OK
            if (deleteResponse.status !== 200 && deleteResponse.status !== 204) {
              const errorText = await deleteResponse.text().catch(() => '');
              console.warn(`[DeleteProject] 删除文件失败 ${file.s3_key}: HTTP ${deleteResponse.status} - ${errorText}`);
              return false;
            }
            return true;
          } catch (error: any) {
            console.error(`[DeleteProject] 删除文件异常 ${file.s3_key}:`, error);
            return false;
          }
        });

        const results = await Promise.all(deletePromises);
        const successCount = results.filter(r => r).length;
        console.log(`[DeleteProject] 文件删除完成: 成功 ${successCount}/${deleted_files.length}`);
      }

      // 4. 删除 Supabase 中的项目记录
      const { error: supabaseError } = await supabase
        .from('projects')
        .delete()
        .eq('id', projectId);

      if (supabaseError) {
        console.error('[DeleteProject] 删除 Supabase 项目记录失败:', supabaseError);
        // 不阻止删除流程，只记录错误
      } else {
        console.log(`[DeleteProject] ✅ Supabase 项目记录已删除: ${projectId}`);
      }

      // 5. 删除 Electron 本地配置中的项目
      if (window.electron?.deleteProject) {
        const result = await window.electron.deleteProject(projectId);
        if (!result.success) {
          console.error('[DeleteProject] 删除本地项目配置失败:', result.error);
        }
      }

      // 6. 如果当前项目是被删除的项目，关闭它
      if (currentProject?.id === projectId) {
        closeProject();
      }

      // 7. 刷新项目列表
      await refreshRecentProjects();

      return true;
    } catch (error) {
      console.error('Failed to delete project:', error);
      return false;
    }
  };

  const closeProject = () => {
    setCurrentProject(null);
    if (window.electron?.setAppConfig) {
      window.electron.setAppConfig({ lastOpenedProjectId: null });
    }
  };

  return (
    <ProjectContext.Provider
      value={{
        currentProject,
        recentProjects,
        isLoading,
        createProject,
        openProject,
        importProject,
        deleteProject,
        refreshRecentProjects,
        closeProject,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
}

