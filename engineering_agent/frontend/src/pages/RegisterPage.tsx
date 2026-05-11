import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { supabase } from '../lib/supabase';
import { ArrowRight, ShieldCheck, UserPlus } from 'lucide-react';
import { CircuitBackground } from '../components/CircuitBackground';
import { AuthLayout } from '../components/AuthLayout';

export default function RegisterPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  
  const navigate = useNavigate();
  const { t } = useTranslation();

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (password !== confirmPassword) {
      setError(t('auth.register.errors.passwordMismatch'));
      return;
    }

    if (password.length < 6) {
        setError(t('auth.register.errors.passwordTooShort'));
        return;
    }

    setLoading(true);
    setError(null);
    setSuccessMessage(null);

    const { error } = await supabase.auth.signUp({
      email,
      password,
    });

    if (error) {
      setError(error.message);
      setLoading(false);
    } else {
      setSuccessMessage(t('auth.register.success'));
      setLoading(false);
      setTimeout(() => {
          navigate('/login');
      }, 2000);
    }
  };

  return (
    <AuthLayout>
      <div className="flex w-full h-full">
        {/* Left Panel - Industrial/Brand */}
        <div className="hidden lg:flex lg:w-1/2 relative bg-[#0A0A0A] text-white flex-col justify-between p-12 overflow-hidden">
          {/* Dynamic Circuit Background */}
          <CircuitBackground color="blue" />

          <div className="relative z-10">
            <div className="flex items-center gap-3 mb-8">
              <img src="./useit-logo-no-text.svg" alt="Logo" className="w-7 h-7 opacity-80" />
              <span className="text-[11px] font-mono font-medium tracking-[0.25em] uppercase opacity-60">USEIT AGENT STUDIO</span>
            </div>
          </div>

          <div className="relative z-10 space-y-8 max-w-lg">
            <h1 className="font-display text-5xl font-extrabold leading-[1.1] tracking-tight">
              <span className="inline-block animate-word-reveal" style={{ animationDelay: '0.1s' }}>Build</span>{' '}
              <span className="inline-block animate-word-reveal" style={{ animationDelay: '0.2s' }}>the</span>{' '}
              <span className="inline-block animate-word-reveal" style={{ animationDelay: '0.3s' }}>Future</span>{' '}
              <span className="inline-block animate-word-reveal" style={{ animationDelay: '0.4s' }}>of</span>{' '}
              <br />
              <span className="inline-block text-blue-500 animate-word-reveal" style={{ animationDelay: '0.55s' }}>Automation.</span>
            </h1>
            <p className="text-lg text-white/50 font-light leading-relaxed tracking-wide">
              Join the ecosystem of creators. Design intelligent agents, share workflows, and revolutionize your engineering processes.
            </p>
            
            <div className="flex gap-6 pt-4">
              <div className="flex flex-col gap-2">
                <UserPlus className="w-6 h-6 text-white/40" />
                <span className="text-[10px] font-mono font-medium uppercase tracking-[0.2em] text-white/40">Team Access</span>
              </div>
              <div className="w-px h-10 bg-white/10" />
              <div className="flex flex-col gap-2">
                <ShieldCheck className="w-6 h-6 text-white/40" />
                <span className="text-[10px] font-mono font-medium uppercase tracking-[0.2em] text-white/40">API Ready</span>
              </div>
            </div>
          </div>

          <div className="relative z-10 text-[10px] font-mono font-medium tracking-wider text-white/30">
            v1.0.0-beta // NEW_ACCOUNT
          </div>
        </div>

        {/* Right Panel - Register Form */}
        <div className="flex-1 flex flex-col justify-center items-center p-8 sm:p-16 lg:p-32 bg-white relative">
          <div className="w-full max-w-sm space-y-10">
            <div className="space-y-3">
              <h2 className="font-display text-3xl font-bold tracking-tight text-gray-900">
                Create Account
              </h2>
              <p className="text-sm text-gray-400 tracking-wide">
                Get started with your free account today.
              </p>
            </div>

            <form className="space-y-6" onSubmit={handleRegister}>
              <div className="space-y-5">
                <div className="group">
                  <label htmlFor="email" className="block text-[10px] font-mono font-semibold text-gray-400 uppercase tracking-[0.15em] mb-2 group-focus-within:text-blue-600 transition-colors">
                    Email Address
                  </label>
                  <input
                    id="email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    required
                    className="block w-full border-b-2 border-gray-200 bg-transparent py-2.5 text-gray-900 placeholder:text-gray-300 focus:border-blue-600 focus:outline-none transition-colors rounded-none sm:text-sm"
                    placeholder="name@company.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>
                
                <div className="group">
                  <label htmlFor="password" className="block text-[10px] font-mono font-semibold text-gray-400 uppercase tracking-[0.15em] mb-2 group-focus-within:text-blue-600 transition-colors">
                    Password
                  </label>
                  <input
                    id="password"
                    name="password"
                    type="password"
                    autoComplete="new-password"
                    required
                    className="block w-full border-b-2 border-gray-200 bg-transparent py-2.5 text-gray-900 placeholder:text-gray-300 focus:border-blue-600 focus:outline-none transition-colors rounded-none sm:text-sm"
                    placeholder="At least 6 characters"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                </div>

                <div className="group">
                  <label htmlFor="confirm-password" className="block text-[10px] font-mono font-semibold text-gray-400 uppercase tracking-[0.15em] mb-2 group-focus-within:text-blue-600 transition-colors">
                    Confirm Password
                  </label>
                  <input
                    id="confirm-password"
                    name="confirm-password"
                    type="password"
                    autoComplete="new-password"
                    required
                    className="block w-full border-b-2 border-gray-200 bg-transparent py-2.5 text-gray-900 placeholder:text-gray-300 focus:border-blue-600 focus:outline-none transition-colors rounded-none sm:text-sm"
                    placeholder="Repeat password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                  />
                </div>
              </div>

              {error && (
                <div className="p-3 bg-red-50 border-l-2 border-red-500 text-red-700 text-sm">
                  <span className="font-medium">Error:</span> {error}
                </div>
              )}

              {successMessage && (
                 <div className="p-3 bg-green-50 border-l-2 border-green-500 text-green-700 text-sm">
                  {successMessage}
                </div>
              )}

              <div className="pt-4">
                <button
                  type="submit"
                  disabled={loading}
                  className="group relative flex w-full items-center justify-center gap-2 bg-[#111] px-8 py-3.5 text-[11px] font-semibold tracking-[0.15em] text-white hover:bg-blue-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all rounded-sm"
                >
                  {loading ? (
                      'REGISTERING...'
                  ) : (
                      <>
                      <span>CREATE ACCOUNT</span>
                      <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
                      </>
                  )}
                </button>
              </div>

              <p className="text-center text-[11px] text-gray-400 mt-8 tracking-wide">
                Already have an account?{' '}
                <Link to="/login" className="font-semibold text-gray-700 hover:text-blue-600 transition-colors underline decoration-gray-300 underline-offset-4 hover:decoration-blue-600">
                  Sign in
                </Link>
              </p>
            </form>
          </div>
        </div>
      </div>
    </AuthLayout>
  );
}
