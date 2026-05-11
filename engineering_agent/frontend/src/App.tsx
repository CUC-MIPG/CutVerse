import React, { useEffect } from 'react';
import { HashRouter, Navigate, Route, Routes, useParams, useNavigate } from 'react-router-dom';
import WorkspacePage from './pages/WorkspacePage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import AuthCallbackPage from './pages/AuthCallbackPage';
import ProjectSelectionPage from './pages/ProjectSelectionPage';
import HomePage from './pages/HomePage';
import ProtectedRoute from './components/ProtectedRoute';
import { AuthProvider } from './contexts/AuthContext';
import { ProjectProvider, useProject } from './contexts/ProjectContext';
import { isWeb } from './platform';

import { LoadingSpinner } from './features/chat/components/StatusIcons';
import PageTransition from './components/PageTransition';

// Wrapper to handle project context syncing with URL
function ProjectRoute({ children }: { children: React.ReactNode }) {
  const { projectId } = useParams();
  const { currentProject, openProject, isLoading } = useProject();
  const navigate = useNavigate();

  useEffect(() => {
    if (!isLoading && projectId && (!currentProject || currentProject.id !== projectId)) {
      openProject(projectId).then(success => {
        if (!success) {
          navigate('/select-project');
        }
      });
    } else if (!isLoading && !projectId && !currentProject) {
        navigate('/select-project');
    }
  }, [projectId, currentProject, isLoading, openProject, navigate]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-screen bg-[#F8F9FA]">
        <LoadingSpinner size="lg" />
      </div>
    );
  }
  if (!currentProject && !projectId) return <Navigate to="/select-project" replace />;
  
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

// Homepage wrapper: show HomePage on web, redirect to login on Electron
function HomePageWrapper() {
  if (isWeb()) {
    return <HomePage />;
  }
  // Electron environment - skip homepage, go to login
  return <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <ProjectProvider>
        <HashRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Routes>
            {/* Public routes - HomePage only for web, Electron redirects to login */}
            <Route path="/" element={<PageTransition><HomePageWrapper /></PageTransition>} />
            <Route path="/login" element={<PageTransition><LoginPage /></PageTransition>} />
            <Route path="/register" element={<PageTransition><RegisterPage /></PageTransition>} />
            <Route path="/auth/callback" element={<AuthCallbackPage />} />
            
            {/* Protected routes */}
            <Route path="/select-project" element={
              <ProtectedRoute>
                <ProjectSelectionPage />
              </ProtectedRoute>
            } />
            
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <ProjectRedirect />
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
                  <ProjectRoute>
                    <WorkspacePage />
                  </ProjectRoute>
                </ProtectedRoute>
              }
            />
            
            {/* Backward compatibility / Direct access routes - redirect to project aware routes or selection */}
             <Route
              path="/chat"
              element={<Navigate to="/dashboard" replace />}
            />
             <Route
              path="/workspace"
              element={<Navigate to="/dashboard" replace />}
            />

            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </HashRouter>
      </ProjectProvider>
    </AuthProvider>
  );
}
