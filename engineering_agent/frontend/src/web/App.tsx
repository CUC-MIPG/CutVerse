/**
 * Web App - 移动端/网页端应用入口
 * 
 * 轻量级 Web 端，用于远程控制 PC 上的 Agent：
 * - 登录/注册
 * - 提交任务到 PC
 * - 查看任务状态和结果
 * - 查看 PC 在线状态
 * 
 * 响应式架构：
 * - 移动端 (< 768px): 触摸优化布局
 * - 桌面端 (>= 1024px): 紧凑布局，与 Electron 端风格一致
 */

import React from 'react';
import { HashRouter, Navigate, Route, Routes } from 'react-router-dom';

// Web 端样式（必须在全局样式之后导入）
import './shared/styles/index.css';
import './platforms/mobile/styles/mobile.css';
import './platforms/desktop/styles/desktop.css';

// 共享模块
import { AuthProvider } from '../contexts/AuthContext';
import { ProjectProvider } from '../contexts/ProjectContext';
import ProtectedRoute from '../components/ProtectedRoute';

// 共享页面（登录/注册）
import LoginPage from '../pages/LoginPage';
import RegisterPage from '../pages/RegisterPage';
import HomePage from '../pages/HomePage';
import AuthCallbackPage from '../pages/AuthCallbackPage';
import PrivacyPolicyPage from '../pages/PrivacyPolicyPage';
import TermsOfServicePage from '../pages/TermsOfServicePage';

// Web 专用页面
import RemotePage from './pages/RemotePage';
import PageTransition from '../components/PageTransition';

export function WebApp() {
  return (
    <AuthProvider>
      <ProjectProvider>
        <HashRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Routes>
            {/* 公开页面 */}
            <Route path="/" element={<PageTransition><HomePage /></PageTransition>} />
            <Route path="/login" element={<PageTransition><LoginPage /></PageTransition>} />
            <Route path="/register" element={<PageTransition><RegisterPage /></PageTransition>} />
            <Route path="/auth/callback" element={<AuthCallbackPage />} />
            <Route path="/privacy-policy" element={<PageTransition><PrivacyPolicyPage /></PageTransition>} />
            <Route path="/terms-of-service" element={<PageTransition><TermsOfServicePage /></PageTransition>} />

            {/* Web 端主页 - 远程控制（需要登录） */}
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <RemotePage />
                </ProtectedRoute>
              }
            />

            {/* 兼容性路由 */}
            <Route path="/remote" element={<Navigate to="/dashboard" replace />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </HashRouter>
      </ProjectProvider>
    </AuthProvider>
  );
}

export default WebApp;
