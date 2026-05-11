import React, { useState, useEffect } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { LoadingSpinner } from '../features/chat/components/StatusIcons';
import { ActivationCodeDialog } from './ActivationCodeDialog';

export default function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { session, loading, profile, refreshProfile } = useAuth();
  const location = useLocation();
  const [showActivationDialog, setShowActivationDialog] = useState(false);

  // 检查用户激活状态
  useEffect(() => {
    if (!loading && session && profile) {
      // 如果用户状态是 pending_activation，显示激活对话框
      if (profile.status === 'pending_activation') {
        setShowActivationDialog(true);
      }
    }
  }, [loading, session, profile]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-screen bg-[#F8F9FA]">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (!session) {
    // Redirect to login page, but save the current location they were trying to go to
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  // 如果用户未激活，显示激活对话框（阻止访问其他页面）
  if (profile?.status === 'pending_activation') {
    return (
      <>
        <ActivationCodeDialog
          open={true}
          onSuccess={async () => {
            // 刷新用户信息
            await refreshProfile();
            setShowActivationDialog(false);
          }}
        />
        {/* 显示一个遮罩层，阻止用户操作 */}
        <div className="flex items-center justify-center h-screen bg-[#F8F9FA]">
          <div className="text-center space-y-4">
            <LoadingSpinner size="lg" />
            <p className="text-sm text-gray-600">请先激活您的账户</p>
          </div>
        </div>
      </>
    );
  }

  return <>{children}</>;
}
