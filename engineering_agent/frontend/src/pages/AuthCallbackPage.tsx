/**
 * OAuth 回调处理页面
 * 
 * Web 端 Google OAuth 认证完成后，Supabase 会重定向到此页面。
 * 页面职责：
 * 1. 显示加载状态
 * 2. Supabase JS 客户端自动从 URL 中提取 auth 参数（code / access_token）并交换 session
 * 3. 当 AuthContext 检测到 session 变化后，自动跳转到 /dashboard
 */

import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { supabase } from '../lib/supabase';

export default function AuthCallbackPage() {
  const navigate = useNavigate();
  const { session } = useAuth();
  const [error, setError] = useState<string | null>(null);

  // 当 session 就绪时，跳转到 dashboard
  useEffect(() => {
    if (session) {
      navigate('/dashboard', { replace: true });
    }
  }, [session, navigate]);

  // 尝试手动处理 URL 中的 auth 参数（兜底逻辑）
  useEffect(() => {
    const handleCallback = async () => {
      try {
        const currentUrl = window.location.href;
        console.log('[AuthCallback] Processing URL:', currentUrl);

        // 1. 检查 URL query string 中的 code（PKCE flow）
        const urlParams = new URLSearchParams(window.location.search);
        const code = urlParams.get('code');

        if (code) {
          console.log('[AuthCallback] Found PKCE code in query string, exchanging...');
          const { error: exchangeError } = await supabase.auth.exchangeCodeForSession(code);
          if (exchangeError) {
            console.error('[AuthCallback] exchangeCodeForSession error:', exchangeError);
            setError(exchangeError.message);
            return;
          }
          console.log('[AuthCallback] Successfully exchanged code for session');
          return; // session 变化会触发上面的 useEffect 进行跳转
        }

        // 2. 检查 hash 中的 code（HashRouter 环境下 code 可能出现在 hash 中）
        const hash = window.location.hash;
        const hashCodeMatch = hash.match(/[?&]code=([^&#]+)/);
        if (hashCodeMatch) {
          const hashCode = hashCodeMatch[1];
          console.log('[AuthCallback] Found PKCE code in hash, exchanging...');
          const { error: exchangeError } = await supabase.auth.exchangeCodeForSession(hashCode);
          if (exchangeError) {
            console.error('[AuthCallback] exchangeCodeForSession error:', exchangeError);
            setError(exchangeError.message);
            return;
          }
          console.log('[AuthCallback] Successfully exchanged code for session');
          return;
        }

        // 3. 检查 hash 中的 access_token（implicit flow）
        const hashTokenMatch = hash.match(/access_token=([^&#]+)/);
        const hashRefreshMatch = hash.match(/refresh_token=([^&#]+)/);
        if (hashTokenMatch && hashRefreshMatch) {
          const accessToken = hashTokenMatch[1];
          const refreshToken = hashRefreshMatch[1];
          console.log('[AuthCallback] Found tokens in hash (implicit flow), setting session...');
          const { error: setSessionError } = await supabase.auth.setSession({
            access_token: accessToken,
            refresh_token: refreshToken,
          });
          if (setSessionError) {
            console.error('[AuthCallback] setSession error:', setSessionError);
            setError(setSessionError.message);
            return;
          }
          console.log('[AuthCallback] Successfully set session from tokens');
          return;
        }

        // 4. Supabase JS 客户端可能已自动处理了回调，等待 session 出现
        console.log('[AuthCallback] No explicit auth params found, waiting for Supabase auto-detection...');

        // 设置超时：如果 5 秒后仍无 session，显示错误
        setTimeout(() => {
          setError((prev) => {
            if (prev) return prev; // 已有错误，不覆盖
            return 'Authentication timeout. Please try logging in again.';
          });
        }, 5000);
      } catch (err: any) {
        console.error('[AuthCallback] Unexpected error:', err);
        setError(err.message || 'An unexpected error occurred during authentication.');
      }
    };

    // 如果已有 session 则无需处理
    if (!session) {
      handleCallback();
    }
  }, []); // 仅在组件挂载时执行一次

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-white">
      {error ? (
        <div className="text-center space-y-4">
          <div className="w-12 h-12 mx-auto rounded-full bg-red-50 flex items-center justify-center">
            <svg className="w-6 h-6 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </div>
          <h2 className="text-lg font-semibold text-gray-900">Authentication Failed</h2>
          <p className="text-sm text-gray-500 max-w-sm">{error}</p>
          <button
            onClick={() => navigate('/login', { replace: true })}
            className="mt-4 px-6 py-2 bg-[#111] text-white text-sm font-medium rounded-sm hover:bg-orange-600 transition-colors"
          >
            Back to Login
          </button>
        </div>
      ) : (
        <div className="text-center space-y-4">
          <div className="w-12 h-12 mx-auto relative">
            <div className="absolute inset-0 rounded-full border-2 border-gray-200" />
            <div className="absolute inset-0 rounded-full border-2 border-t-orange-500 animate-spin" />
          </div>
          <h2 className="text-lg font-semibold text-gray-900">Authenticating...</h2>
          <p className="text-sm text-gray-400">Please wait while we verify your identity.</p>
        </div>
      )}
    </div>
  );
}
