import React, { useState } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { supabase } from '../lib/supabase';
import { useAuth } from '../contexts/AuthContext';
import { ArrowRight, Cpu, Layers } from 'lucide-react';
import { CircuitBackground } from '../components/CircuitBackground';
import { AuthLayout } from '../components/AuthLayout';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  const navigate = useNavigate();
  const location = useLocation();
  const { session } = useAuth();

  React.useEffect(() => {
    if (session) {
        // 如果 from 是根路径，则跳转到 /dashboard，否则跳转到原始意图路径
        const from = (location.state as any)?.from?.pathname;
        const target = (!from || from === '/') ? '/dashboard' : from;
        navigate(target, { replace: true });
    }
  }, [session, navigate, location]);


  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    const { error } = await supabase.auth.signInWithPassword({
      email,
      password,
    });

    if (error) {
      setError(error.message);
      setLoading(false);
    }
  };

  const handleGoogleLogin = async () => {
    try {
      setLoading(true);
      setError(null);

      // 检查是否在 Electron 环境中
      const isElectron = typeof window !== 'undefined' && window.electron?.startGoogleOAuth;

      if (isElectron && window.electron?.startGoogleOAuth) {
        // Electron 环境：使用默认浏览器进行 OAuth
        const redirectTo = 'useit://auth/callback';
        const { data, error: oauthError } = await supabase.auth.signInWithOAuth({
          provider: 'google',
          options: {
            redirectTo,
            skipBrowserRedirect: true, // 不自动打开浏览器，我们手动处理
          },
        });

        if (oauthError) throw oauthError;
        if (!data?.url) throw new Error('Failed to get OAuth URL');

        // 通过 Electron 打开默认浏览器
        const result = await window.electron.startGoogleOAuth(data.url);
        
        if (!result.success) {
          throw new Error(result.error || 'OAuth failed');
        }

        if (result.url) {
          // Supabase OAuth 回调 URL 可能包含 hash fragment (#) 或 query string (?)
          // 例如: useit://auth/callback#access_token=xxx&refresh_token=yyy
          // 或: useit://auth/callback?code=xxx
          
          try {
            console.log('[OAuth] Processing callback URL:', result.url);
            
            // 手动解析自定义协议 URL（因为 new URL() 可能不支持自定义协议）
            let code: string | null = null;
            let accessToken: string | null = null;
            let refreshToken: string | null = null;
            
            // 检查 query string (PKCE flow)
            const queryMatch = result.url.match(/\?([^#]+)/);
            if (queryMatch) {
              const params = new URLSearchParams(queryMatch[1]);
              code = params.get('code');
              console.log('[OAuth] Found code in query string:', !!code);
            }
            
            // 检查 hash fragment (传统 implicit flow)
            const hashMatch = result.url.match(/#(.+)$/);
            if (hashMatch) {
              const params = new URLSearchParams(hashMatch[1]);
              accessToken = params.get('access_token');
              refreshToken = params.get('refresh_token');
              console.log('[OAuth] Found tokens in hash:', { hasAccessToken: !!accessToken, hasRefreshToken: !!refreshToken });
            }
            
            // 优先处理 PKCE flow (code)
            if (code) {
              console.log('[OAuth] Using PKCE flow, exchanging code for session...');
              const { data: exchangeData, error: exchangeError } = await supabase.auth.exchangeCodeForSession(code);
              if (exchangeError) {
                console.error('[OAuth] exchangeCodeForSession error:', exchangeError);
                throw exchangeError;
              }
              console.log('[OAuth] Successfully exchanged code for session');
              // Session 会自动设置，AuthContext 会监听变化并触发导航
              setLoading(false);
              return;
            }
            
            // 处理传统 implicit flow (access_token + refresh_token)
            if (accessToken && refreshToken) {
              console.log('[OAuth] Using implicit flow, setting session with tokens...');
              const { error: setSessionError } = await supabase.auth.setSession({
                access_token: accessToken,
                refresh_token: refreshToken,
              });
              if (setSessionError) {
                console.error('[OAuth] setSession error:', setSessionError);
                throw setSessionError;
              }
              console.log('[OAuth] Successfully set session');
              // Session 会自动设置，AuthContext 会监听变化并触发导航
              setLoading(false);
              return;
            }
            
            // 如果都没有找到
            throw new Error('No authentication code or tokens found in callback URL');
          } catch (parseError: any) {
            console.error('[OAuth] Failed to parse callback URL:', parseError);
            throw new Error(`Failed to process OAuth callback: ${parseError.message}`);
          }
        } else {
          throw new Error('No callback URL received from OAuth flow');
        }
      } else {
        // Web 环境：使用原来的方法，回调到 auth/callback 页面处理
        const { error } = await supabase.auth.signInWithOAuth({
          provider: 'google',
          options: {
            redirectTo: `${window.location.origin}/#/auth/callback`,
          },
        });
        if (error) throw error;
      }
    } catch (error: any) {
      console.error('[OAuth] Login error:', error);
      setError(error.message);
      setLoading(false);
    }
  };

  return (
    <AuthLayout>
      <div className="flex w-full h-full">
        {/* Left Panel - Industrial/Brand */}
        <div className="hidden lg:flex lg:w-1/2 relative bg-[#0A0A0A] text-white flex-col justify-between p-12 overflow-hidden">
          {/* Dynamic Circuit Background */}
          <CircuitBackground color="orange" />
          
          <div className="relative z-10">
            <div className="flex items-center gap-3 mb-8">
              <img src="./useit-logo-no-text.svg" alt="Logo" className="w-7 h-7 opacity-80" />
              <span className="text-[11px] font-mono font-medium tracking-[0.25em] uppercase opacity-60">USEIT AGENT STUDIO</span>
            </div>
          </div>

          <div className="relative z-10 space-y-8 max-w-lg">
            <h1 className="font-display text-5xl font-extrabold leading-[1.1] tracking-tight">
              <span className="inline-block animate-word-reveal" style={{ animationDelay: '0.1s' }}>Create.</span>{' '}
              <span className="inline-block animate-word-reveal" style={{ animationDelay: '0.25s' }}>Deploy.</span>{' '}
              <span className="inline-block text-orange-500 animate-word-reveal" style={{ animationDelay: '0.45s' }}>Collaborate.</span>
            </h1>
            <p className="text-lg text-white/50 font-light leading-relaxed tracking-wide">
              The professional environment for orchestrating autonomous agents. 
              Build complex workflows, manage virtual environments, and accelerate your productivity.
            </p>
            
            <div className="flex gap-6 pt-4">
              <div className="flex flex-col gap-2">
                <Cpu className="w-6 h-6 text-white/40" />
                <span className="text-[10px] font-mono font-medium uppercase tracking-[0.2em] text-white/40">Intelligent Core</span>
              </div>
              <div className="w-px h-10 bg-white/10" />
              <div className="flex flex-col gap-2">
                <Layers className="w-6 h-6 text-white/40" />
                <span className="text-[10px] font-mono font-medium uppercase tracking-[0.2em] text-white/40">Workflow Engine</span>
              </div>
            </div>
          </div>

          <div className="relative z-10 text-[10px] font-mono font-medium tracking-wider text-white/30">
            v1.0.0-beta // STUDIO_ACCESS
          </div>
        </div>

        {/* Right Panel - Login Form */}
        <div className="flex-1 flex flex-col justify-center items-center p-8 sm:p-16 lg:p-32 bg-white relative">
          <div className="w-full max-w-sm space-y-10">
            <div className="space-y-3">
              <h2 className="font-display text-3xl font-bold tracking-tight text-gray-900">
                Welcome back
              </h2>
              <p className="text-sm text-gray-400 tracking-wide">
                Enter your credentials to access the workspace.
              </p>
            </div>

            <form className="space-y-6" onSubmit={handleLogin}>
              <div className="space-y-5">
                <div className="group">
                  <label htmlFor="email" className="block text-[10px] font-mono font-semibold text-gray-400 uppercase tracking-[0.15em] mb-2 group-focus-within:text-orange-600 transition-colors">
                    Email Address
                  </label>
                  <input
                    id="email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    required
                    className="block w-full border-b-2 border-gray-200 bg-transparent py-2.5 text-gray-900 placeholder:text-gray-300 focus:border-orange-600 focus:outline-none transition-colors rounded-none sm:text-sm"
                    placeholder="name@company.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>
                
                <div className="group">
                  <div className="flex justify-between items-center mb-2">
                      <label htmlFor="password" className="block text-[10px] font-mono font-semibold text-gray-400 uppercase tracking-[0.15em] group-focus-within:text-orange-600 transition-colors">
                      Password
                      </label>
                  </div>
                  <input
                    id="password"
                    name="password"
                    type="password"
                    autoComplete="current-password"
                    required
                    className="block w-full border-b-2 border-gray-200 bg-transparent py-2.5 text-gray-900 placeholder:text-gray-300 focus:border-orange-600 focus:outline-none transition-colors rounded-none sm:text-sm"
                    placeholder="••••••••"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                </div>
              </div>

              {error && (
                <div className="p-3 bg-red-50 border-l-2 border-red-500 text-red-700 text-sm">
                  <span className="font-medium">Error:</span> {error}
                </div>
              )}

              <div className="pt-4 space-y-4">
                <button
                  type="submit"
                  disabled={loading}
                  className="group relative flex w-full items-center justify-center gap-2 bg-[#111] px-8 py-3.5 text-[11px] font-semibold tracking-[0.15em] text-white hover:bg-orange-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-orange-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all rounded-sm"
                >
                  {loading ? (
                      'AUTHENTICATING...'
                  ) : (
                      <>
                      <span>SIGN IN</span>
                      <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
                      </>
                  )}
                </button>

                <div className="relative">
                  <div className="absolute inset-0 flex items-center">
                    <span className="w-full border-t border-gray-200" />
                  </div>
                  <div className="relative flex justify-center text-[10px] uppercase">
                    <span className="bg-white px-3 text-gray-400 font-mono font-medium tracking-[0.2em]">Or continue with</span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleGoogleLogin}
                  disabled={loading}
                  className="flex w-full items-center justify-center gap-3 bg-white border border-gray-200 px-8 py-3.5 text-sm font-medium text-gray-600 hover:bg-gray-50 hover:border-gray-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gray-400 disabled:opacity-50 disabled:cursor-not-allowed transition-all rounded-sm"
                >
                  <svg className="w-5 h-5" viewBox="0 0 24 24">
                    <path
                      d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                      fill="#4285F4"
                    />
                    <path
                      d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                      fill="#34A853"
                    />
                    <path
                      d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
                      fill="#FBBC05"
                    />
                    <path
                      d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                      fill="#EA4335"
                    />
                  </svg>
                  <span>Google Account</span>
                </button>
              </div>

              <p className="text-center text-[11px] text-gray-400 mt-8 tracking-wide">
                Don't have an account?{' '}
                <Link to="/register" className="font-semibold text-gray-700 hover:text-orange-600 transition-colors underline decoration-gray-300 underline-offset-4 hover:decoration-orange-600">
                  Create one now
                </Link>
              </p>
            </form>
          </div>
        </div>
      </div>
    </AuthLayout>
  );
}
