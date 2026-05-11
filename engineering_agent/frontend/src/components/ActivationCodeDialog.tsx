import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { X, Key, AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { API_URL } from '@/config/runtimeEnv';
import { supabase } from '@/lib/supabase';
import { CircuitBackground } from './CircuitBackground';

interface ActivationCodeDialogProps {
  open: boolean;
  onSuccess: () => void;
  onClose?: () => void;
}

export const ActivationCodeDialog: React.FC<ActivationCodeDialogProps> = ({
  open,
  onSuccess,
  onClose,
}) => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [visible, setVisible] = useState(false);
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (open) {
      setVisible(true);
      setCode('');
      setError(null);
      setSuccess(false);
    } else {
      const timer = setTimeout(() => setVisible(false), 200);
      return () => clearTimeout(timer);
    }
  }, [open]);

  // 处理 ESC 键关闭
  useEffect(() => {
    if (!open || success) return;
    
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        handleBackToLogin();
      }
    };

    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('keydown', handleEscape);
    };
  }, [open, success]);


  // 格式化邀请码输入（自动添加连字符）
  const formatCode = (value: string) => {
    // 只允许字母和数字
    const cleaned = value.replace(/[^A-Za-z0-9]/g, '').toUpperCase();
    
    // 限制长度为15位
    const limited = cleaned.slice(0, 15);
    
    // 格式化为 5-5-5
    if (limited.length <= 5) {
      return limited;
    } else if (limited.length <= 10) {
      return `${limited.slice(0, 5)}-${limited.slice(5)}`;
    } else {
      return `${limited.slice(0, 5)}-${limited.slice(5, 10)}-${limited.slice(10)}`;
    }
  };

  const handleCodeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const formatted = formatCode(e.target.value);
    setCode(formatted);
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (code.replace(/-/g, '').length !== 15) {
      setError(t('auth.activation.errors.invalidCode'));
      return;
    }

    setLoading(true);
    setError(null);

    try {
      // 获取当前用户的 token
      const { data: { session } } = await supabase.auth.getSession();
      if (!session) {
        setError(t('auth.activation.errors.notLoggedIn'));
        setLoading(false);
        return;
      }

      const response = await fetch(`${API_URL}/auth/activate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${session.access_token}`,
        },
        body: JSON.stringify({ code }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || data.message || t('auth.activation.errors.activationFailed'));
      }

      if (data.success) {
        setSuccess(true);
        // 等待2秒后关闭并刷新用户信息
        setTimeout(() => {
          onSuccess();
        }, 2000);
      } else {
        setError(data.message || t('auth.activation.errors.activationFailed'));
      }
    } catch (err: any) {
      setError(err.message || t('auth.activation.errors.network'));
    } finally {
      setLoading(false);
    }
  };

  const handleBackToLogin = async () => {
    try {
      await supabase.auth.signOut();
    } catch (err) {
      console.error('[Activation] signOut failed:', err);
    } finally {
      onClose?.();
      navigate('/login');
    }
  };

  if (!visible && !open) return null;

  return createPortal(
    <div 
      className={`fixed inset-0 z-[120] flex items-center justify-center transition-opacity duration-200 ${
        open ? 'opacity-100' : 'opacity-0 pointer-events-none'
      }`}
    >
      {/* Background */}
      <CircuitBackground color="orange" />
      <div
        className="absolute inset-0"
        onClick={success ? undefined : handleBackToLogin}
      />
      
      {/* Dialog Panel */}
      <div className={`
        relative w-full max-w-[480px] bg-white border border-gray-200 shadow-[0_18px_48px_-24px_rgba(0,0,0,0.45)] overflow-hidden transform transition-all duration-200 rounded-sm
        ${open ? 'scale-100 translate-y-0' : 'scale-95 translate-y-2'}
      `}>
        {/* Header */}
        <div className="px-6 pt-5 pb-4 border-b border-gray-100 flex-shrink-0 relative">
          <div className="flex items-center">
            <div className="flex items-center gap-3">
              <div className="flex-shrink-0 w-11 h-11 flex items-center justify-center bg-black/5">
                <Key className="w-5 h-5 text-black/70" strokeWidth={2} />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-gray-900">
                  {t('auth.activation.title')}
                </h3>
                <p className="text-[10px] mt-1 text-gray-400 uppercase tracking-[0.15em] font-mono">
                  {t('auth.activation.subtitle')}
                </p>
              </div>
            </div>
          </div>
          {!success && (
            <button
              onClick={handleBackToLogin}
              className="absolute top-5 right-6 p-1.5 hover:bg-black/5 transition-colors"
              title={t('auth.activation.backToLogin')}
            >
              <X className="w-4 h-4 text-gray-400 hover:text-gray-600" />
            </button>
          )}
        </div>

        {/* Content */}
        <div className="px-6 pt-4 pb-5">
          {success ? (
            <div className="flex flex-col items-center justify-center py-8 space-y-4">
              <div className="w-16 h-16 bg-emerald-50 flex items-center justify-center border border-emerald-100">
                <CheckCircle2 className="w-8 h-8 text-emerald-600" strokeWidth={2} />
              </div>
              <div className="text-center">
                <h4 className="text-lg font-semibold text-gray-900 mb-1">
                  {t('auth.activation.successTitle')}
                </h4>
                <p className="text-sm text-gray-600">
                  {t('auth.activation.successMessage')}
                </p>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <p className="text-[11px] text-gray-500 leading-relaxed">
                {t('auth.activation.reason')}
              </p>

              {/* Input Field */}
              <div className="space-y-1 group">
                <label htmlFor="activation-code" className="block text-[10px] font-mono font-semibold text-gray-400 uppercase tracking-[0.15em] group-focus-within:text-orange-600 transition-colors">
                  {t('auth.activation.codeLabel')}
                </label>
                <input
                  id="activation-code"
                  type="text"
                  value={code}
                  onChange={handleCodeChange}
                  placeholder={t('auth.activation.placeholder')}
                  maxLength={17} // 5-5-5 format with dashes
                  disabled={loading}
                  className={`
                    w-full border-b-2 border-gray-200 bg-transparent py-2 text-gray-900 placeholder:text-gray-300 focus:border-orange-600 focus:outline-none transition-colors rounded-none text-lg font-mono tracking-wider
                    ${error 
                      ? 'border-red-500' 
                      : 'hover:border-gray-400'
                    }
                    disabled:opacity-50 disabled:cursor-not-allowed
                  `}
                  autoFocus
                />
              </div>

              {/* Error Message */}
              {error && (
                <div className="p-3 bg-red-50 border-l-2 border-red-500 text-red-700 text-sm flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 text-red-600 mt-0.5 flex-shrink-0" />
                  <p className="text-sm text-red-700">{error}</p>
                </div>
              )}

            </form>
          )}
        </div>

        {/* Footer / Actions */}
        {!success && (
          <div className="px-6 py-3 bg-gray-50/60 flex items-center justify-between border-t border-gray-100">
              <p className="text-[11px] text-gray-600">
                {t('auth.activation.getCodeHintPrefix')}{' '}
                <a
                  href="https://discord.gg/aUmB42vEga"
                  target="_blank"
                  rel="noreferrer"
                  className="text-orange-600 hover:text-orange-700 font-semibold"
                >
                  {t('auth.activation.getCodeLinkDiscord')}
                </a>
                {' '}{t('auth.activation.or')}{' '}
                <a
                  href="#"
                  target="_blank"
                  rel="noreferrer"
                  className="text-orange-600 hover:text-orange-700 font-semibold"
                >
                  {t('auth.activation.getCodeLinkWeChat')}
                </a>
                {t('auth.activation.getCodeHintSuffix')}
              </p>
              <button
                onClick={handleSubmit}
                disabled={loading || code.replace(/-/g, '').length !== 15}
                className="group relative flex items-center justify-center gap-2 bg-[#111] px-3 py-1.5 text-[10px] font-semibold tracking-[0.15em] text-white hover:bg-orange-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all rounded-sm uppercase"
              >
                {loading && <Loader2 className="w-4 h-4 animate-spin" />}
                {loading ? t('auth.activation.submitting') : t('auth.activation.submit')}
              </button>
          </div>
        )}
      </div>
    </div>,
    document.body
  );
};

