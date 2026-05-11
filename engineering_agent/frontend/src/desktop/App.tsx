/**
 * Desktop App - Electron 桌面端应用入口
 * 
 * 这是桌面端的根组件，包含完整的工作区功能：
 * - 本地 Agent 执行
 * - Local Engine 调用
 * - 屏幕查看器
 * - 文件浏览器
 * - 远程任务轮询（接收手机端任务）
 */

import React, { useEffect } from 'react';
import { HashRouter, Navigate, Route, Routes, useParams, useNavigate } from 'react-router-dom';

// 共享模块
import { AuthProvider, useAuth } from '../contexts/AuthContext';
import { ProjectProvider, useProject } from '../contexts/ProjectContext';
import { LoadingSpinner } from '../features/chat/components/StatusIcons';
import ProtectedRoute from '../components/ProtectedRoute';

// 页面（保持原有引用，未来可以移动到 desktop/pages/）
import WorkspacePage from '../pages/WorkspacePage';
import LoginPage from '../pages/LoginPage';
import RegisterPage from '../pages/RegisterPage';
import AuthCallbackPage from '../pages/AuthCallbackPage';
import ProjectSelectionPage from '../pages/ProjectSelectionPage';

// Desktop 专用服务
import { useRemotePolling } from './stores/useRemotePolling';

// Wrapper to handle project context syncing with URL
function ProjectRoute({ children }: { children: React.ReactNode }) {
  const { projectId } = useParams();
  const { currentProject, openProject, isLoading } = useProject();
  const navigate = useNavigate();

  useEffect(() => {
    // 只在以下情况尝试打开项目：
    // 1. 不在加载中
    // 2. URL 中有 projectId
    // 3. 当前项目存在但 ID 不匹配（说明是从其他项目切换过来的）
    // 
    // 注意：如果 currentProject 为 null，不要自动打开项目！
    // 这可能是用户主动关闭项目（点击 Switch Project），应该让用户去选择页面
    if (!isLoading && projectId && currentProject && currentProject.id !== projectId) {
      console.log('[ProjectRoute] Project ID mismatch, opening project:', projectId);
      openProject(projectId).then(success => {
        if (!success) {
          navigate('/select-project', { replace: true });
        }
      });
    }
  }, [projectId, currentProject, isLoading, openProject, navigate]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-screen bg-[#F8F9FA]">
        <LoadingSpinner size="lg" />
      </div>
    );
  }
  
  // 如果没有当前项目，重定向到项目选择页
  if (!currentProject) {
    return <Navigate to="/select-project" replace />;
  }

  return <>{children}</>;
}

function ProjectRedirect() {
  const { currentProject, isLoading } = useProject();
  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-screen bg-[#F8F9FA]">
        <LoadingSpinner size="lg" />
      </div>
    );
  }
  if (currentProject) {
    return <Navigate to={`/project/${currentProject.id}/workspace`} replace />;
  }
  return <Navigate to="/select-project" replace />;
}

// 启动远程任务轮询的 Hook
function useRemoteTaskPolling() {
  const { session } = useAuth();
  const userId = session?.user?.id;
  const { startPolling, stopPolling, enabled } = useRemotePolling();

  useEffect(() => {
    // 当用户登录后，根据 enabled 状态决定是否启动远程任务轮询
    if (userId) {
      console.log('[Desktop] 初始化远程任务轮询...', { userId, enabled });
      startPolling(userId);

      return () => {
        console.log('[Desktop] 停止远程任务轮询');
        stopPolling();
      };
    }
  }, [userId, startPolling, stopPolling]);

  return null;
}

// 远程任务轮询组件（放在 ProtectedRoute 内部）
function RemoteTaskPollerProvider({ children }: { children: React.ReactNode }) {
  useRemoteTaskPolling();
  return <>{children}</>;
}

export function DesktopApp() {
  return (
    <AuthProvider>
      <ProjectProvider>
        <HashRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/auth/callback" element={<AuthCallbackPage />} />
            <Route path="/select-project" element={
              <ProtectedRoute>
                <ProjectSelectionPage />
              </ProtectedRoute>
            } />

            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <RemoteTaskPollerProvider>
                    <ProjectRedirect />
                  </RemoteTaskPollerProvider>
                </ProtectedRoute>
              }
            />

            {/* /chat route now redirects to workspace */}
            <Route
              path="/project/:projectId/chat"
              element={<Navigate to="../workspace" replace />}
            />

            <Route
              path="/project/:projectId/workspace"
              element={
                <ProtectedRoute>
                  <RemoteTaskPollerProvider>
                    <ProjectRoute>
                      <WorkspacePage />
                    </ProjectRoute>
                  </RemoteTaskPollerProvider>
                </ProtectedRoute>
              }
            />

            {/* Backward compatibility / Direct access routes */}
            <Route path="/chat" element={<Navigate to="/" replace />} />
            <Route path="/workspace" element={<Navigate to="/" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </HashRouter>
      </ProjectProvider>
    </AuthProvider>
  );
}

export default DesktopApp;
