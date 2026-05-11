import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { 
  X, 
  User, 
  Save, 
  Loader2, 
  Upload, 
  Trash2,
  Settings,
  CreditCard,
  Crown,
  ChevronDown,
  FileText,
  Activity,
  ArrowUpRight,
  ArrowDownLeft,
  Search,
  Key,
  Plus,
  Eye,
  EyeOff,
  Shield
} from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { supabase } from '@/lib/supabase';
import { useAuth } from '@/contexts/AuthContext';
import { compressImage } from '@/utils/imageUtils';
import { useApiKeySource } from '@/hooks/useApiKeySource';

interface ProfileSettingsDialogProps {
  isOpen: boolean;
  onClose: () => void;
}

type SettingsTab = 'account' | 'general' | 'apikeys' | 'transactions' | 'billing';
type Appearance = 'light' | 'dark' | 'system';
type Language = 'en' | 'zh';

interface Transaction {
  id: string;
  amount: number;
  type: string;
  description: string;
  created_at: string;
}

const BUCKET_NAME = import.meta.env.VITE_SUPABASE_SCREENSHOTS_BUCKET || 'useit-chat';

export function ProfileSettingsDialog({ isOpen, onClose }: ProfileSettingsDialogProps) {
  const { user, profile, refreshProfile } = useAuth();
  const { t, i18n } = useTranslation();
  const [activeTab, setActiveTab] = useState<SettingsTab>('account');
  
  // Account Form State
  const [displayName, setDisplayName] = useState('');
  const [avatarUrl, setAvatarUrl] = useState('');
  
  // General Form State - Lock to 'light' and 'en' for now
  const [appearance, setAppearance] = useState<Appearance>('light');
  const [language, setLanguage] = useState<Language>('en');

  // Transactions State
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [isLoadingTransactions, setIsLoadingTransactions] = useState(false);

  // API Keys State
  const [apiKeys, setApiKeys] = useState<Array<{ id: string; provider: string; key_hint: string; created_at: string }>>([]);
  const [isLoadingApiKeys, setIsLoadingApiKeys] = useState(false);
  const [showAddKeyForm, setShowAddKeyForm] = useState(false);
  const [newKeyProvider, setNewKeyProvider] = useState<'openai' | 'anthropic' | 'google'>('openai');
  const [newKeyValue, setNewKeyValue] = useState('');
  const [isSavingKey, setIsSavingKey] = useState(false);
  const [showKeyValue, setShowKeyValue] = useState(false);
  const { source: apiKeySource, setSource: setApiKeySource } = useApiKeySource();

  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const subscriptionTier = (profile?.subscription_tier || 'free').toLowerCase();
  const isPro = subscriptionTier === 'pro' || subscriptionTier === 'enterprise';

  useEffect(() => {
    if (isOpen && user) {
      setDisplayName(profile?.username || (user.user_metadata as any)?.name || '');
      setAvatarUrl(profile?.avatar_url || (user.user_metadata as any)?.avatar_url || '');
      setError(null);
    }
  }, [isOpen, user, profile]);

  // Fetch Transactions when tab is active
  useEffect(() => {
    if (activeTab === 'transactions' && user) {
      setIsLoadingTransactions(true);
      supabase
        .from('credit_transactions')
        .select('*')
        .eq('user_id', user.id)
        .order('created_at', { ascending: false })
        .limit(50)
        .then(({ data, error }) => {
          if (!error && data) {
            setTransactions(data as Transaction[]);
          } else if (error) {
            console.error('Failed to load transactions:', error);
          }
          setIsLoadingTransactions(false);
        });
    }
  }, [activeTab, user]);

  // Persist General settings
  useEffect(() => {
    localStorage.setItem('app-appearance', appearance);
    if (appearance === 'dark' || (appearance === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
        document.documentElement.classList.add('dark');
    } else {
        document.documentElement.classList.remove('dark');
    }
  }, [appearance]);

  useEffect(() => {
    localStorage.setItem('app-language', language);
    i18n.changeLanguage(language);
  }, [language, i18n]);

  // Fetch API Keys when tab is active
  useEffect(() => {
    if (activeTab === 'apikeys' && user) {
      loadApiKeys();
    }
  }, [activeTab, user]);

  const loadApiKeys = async () => {
    setIsLoadingApiKeys(true);
    try {
      const { data, error } = await supabase.rpc('get_user_api_keys_list');
      if (!error && data) {
        setApiKeys(Array.isArray(data) ? data : []);
      } else if (error) {
        console.error('Failed to load API keys:', error);
      }
    } catch (err) {
      console.error('Failed to load API keys:', err);
    } finally {
      setIsLoadingApiKeys(false);
    }
  };

  const handleSaveApiKey = async () => {
    if (!newKeyValue.trim()) return;
    setIsSavingKey(true);
    setError(null);
    try {
      const { data, error: rpcError } = await supabase.rpc('store_user_api_key', {
        p_provider: newKeyProvider,
        p_api_key: newKeyValue.trim(),
      });
      if (rpcError) throw rpcError;
      setNewKeyValue('');
      setShowAddKeyForm(false);
      setShowKeyValue(false);
      await loadApiKeys();
    } catch (err: any) {
      setError(err.message || 'Failed to save API key');
    } finally {
      setIsSavingKey(false);
    }
  };

  const handleDeleteApiKey = async (keyId: string) => {
    setError(null);
    try {
      const { error: rpcError } = await supabase.rpc('delete_user_api_key', {
        p_key_id: keyId,
      });
      if (rpcError) throw rpcError;
      await loadApiKeys();
    } catch (err: any) {
      setError(err.message || 'Failed to delete API key');
    }
  };

  const handleFileChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file || !user) return;

    setIsUploading(true);
    setError(null);

    try {
      const compressedBlob = await compressImage(file, {
        maxWidth: 256,
        maxHeight: 256,
        quality: 0.8,
        format: 'image/jpeg'
      });

      const timestamp = Date.now();
      const filePath = `avatars/${user.id}/${timestamp}.jpg`;

      const { error: uploadError } = await supabase.storage
        .from(BUCKET_NAME)
        .upload(filePath, compressedBlob, {
          contentType: 'image/jpeg',
          upsert: true
        });

      if (uploadError) throw uploadError;

      const { data } = supabase.storage
        .from(BUCKET_NAME)
        .getPublicUrl(filePath);

      setAvatarUrl(data.publicUrl);
    } catch (err: any) {
      console.error('Upload failed:', err);
      setError('Failed to upload image. Please try again.');
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleSave = async () => {
    if (activeTab === 'general' || activeTab === 'apikeys' || activeTab === 'transactions' || activeTab === 'billing') {
        onClose();
        return;
    }

    if (!user) return;
    setIsLoading(true);
    setError(null);

    try {
      const { error: authErr } = await supabase.auth.updateUser({
        data: {
          name: displayName,
          avatar_url: avatarUrl
        }
      });

      if (authErr) throw authErr;

      const { error: profileErr } = await supabase
        .from('profiles')
        .update({
          username: displayName || null,
          avatar_url: avatarUrl || null,
        })
        .eq('id', user.id);

      if (profileErr) throw profileErr;

      await refreshProfile();
      onClose();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  if (!isOpen) return null;

  const tabs = [
    { id: 'account', label: t('settings.tabs.account'), icon: User },
    { id: 'general', label: t('settings.tabs.general'), icon: Settings },
    // Hidden for now - conflicts with activity bar
    // { id: 'apikeys', label: t('settings.tabs.apikeys'), icon: Key },
    { id: 'transactions', label: t('settings.tabs.transactions'), icon: Activity },
    { id: 'billing', label: t('settings.tabs.billing'), icon: CreditCard },
  ] as const;

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  return createPortal(
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 font-sans text-[#1A1A1A] dark:text-[#E5E5E5]">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-black/20 dark:bg-black/60 backdrop-blur-[2px] animate-in fade-in duration-200"
        onClick={onClose}
      />

      {/* Dialog Container - Sharp, Technical Style */}
      <div className="relative w-full max-w-4xl bg-[#FAF9F6] dark:bg-[#1A1A1A] shadow-2xl animate-in zoom-in-95 duration-200 flex h-[640px] border border-black/10 dark:border-white/10 rounded-sm">
        
        {/* Sidebar (Left) */}
        <div className="w-64 bg-[#F2F1EF] dark:bg-[#0F0F0F] border-r border-black/5 dark:border-white/5 flex flex-col">
          {/* Header */}
          <div className="p-6">
            <h2 className="text-[18px] font-bold text-black/90 dark:text-white/90 tracking-tight">{t('settings.title')}</h2>
          </div>

          {/* Navigation */}
          <div className="flex-1 overflow-y-auto px-3 py-2 flex flex-col gap-1">
            {tabs.map((tab) => {
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`
                    w-full flex items-center gap-3 px-3 py-2.5 text-sm font-medium transition-colors border border-transparent rounded-sm
                    ${isActive 
                      ? 'bg-black/5 dark:bg-white/10 text-black dark:text-white font-bold shadow-sm border-black/5 dark:border-white/5' 
                      : 'text-black/60 dark:text-white/60 hover:bg-black/5 dark:hover:bg-white/5 hover:text-black dark:hover:text-white'}
                  `}
                >
                  <tab.icon className={`w-4 h-4 ${isActive ? 'text-black dark:text-white' : 'text-black/40 dark:text-white/40'}`} />
                  {tab.label}
                </button>
              );
            })}
          </div>

          {/* Sidebar Footer */}
          <div className="p-4 border-t border-black/5 dark:border-white/5">
             <div className="flex items-center gap-2 px-2 opacity-60">
                <div className="w-1.5 h-1.5 rounded-sm bg-green-500"></div>
                <div className="text-[11px] font-mono font-medium text-black dark:text-white truncate">
                    {user?.email}
                </div>
             </div>
          </div>
        </div>

        {/* Content Area (Right) */}
        <div className="flex-1 flex flex-col bg-[#FAF9F6] dark:bg-[#1A1A1A] relative">
            {/* Close Button */}
            <button 
              onClick={onClose}
              className="absolute top-4 right-4 p-2 hover:bg-black/5 dark:hover:bg-white/5 rounded-sm transition-colors text-black/40 dark:text-white/40 hover:text-black dark:hover:text-white z-10"
            >
              <X className="w-5 h-5" />
            </button>

            {/* Content Header */}
            <div className="px-8 py-6 border-b border-black/5 dark:border-white/5 flex items-center justify-between">
                <h3 className="text-[18px] font-bold text-black/90 dark:text-white/90 capitalize tracking-tight">
                    {tabs.find(t => t.id === activeTab)?.label}
                </h3>
            </div>

            {/* Scrollable Content */}
            <div className="flex-1 overflow-y-auto">
              {activeTab === 'account' && (
                <div className="p-8 max-w-2xl mx-auto w-full min-h-full flex flex-col">
                    
                    {/* Subscription Status Banner - Sharp & Clean */}
                    <div className="mb-10 p-5 border border-black/10 dark:border-white/10 bg-neutral-50/50 dark:bg-white/5 flex items-center justify-between rounded-sm">
                        <div className="flex items-center gap-4">
                            <div className={`w-12 h-12 flex items-center justify-center border border-black/10 dark:border-white/10 rounded-sm ${isPro ? 'bg-black dark:bg-white text-white dark:text-black' : 'bg-white dark:bg-black/50 text-black/60 dark:text-white/60'}`}>
                                <Crown className="w-6 h-6" />
                            </div>
                            <div>
                                <div className="text-[10px] font-bold text-black/40 dark:text-white/40 uppercase tracking-wider mb-0.5">{t('settings.account.subscription.currentPlan')}</div>
                                <div className="text-base font-bold text-black dark:text-white flex items-center gap-2">
                                    {isPro ? t('settings.account.subscription.proMember') : t('settings.account.subscription.freePlan')}
                                    {isPro && <span className="text-[10px] bg-black dark:bg-white text-white dark:text-black px-1.5 py-0.5 rounded-sm">{t('settings.account.subscription.active')}</span>}
                                </div>
                            </div>
                        </div>
                        {/* Hidden for now - Upgrade Plan feature */}
                        {/* {!isPro && (
                            <button className="px-4 py-2 bg-black dark:bg-white text-white dark:text-black text-xs font-bold rounded-sm hover:bg-black/80 dark:hover:bg-white/90 transition-all shadow-sm">
                                {t('settings.account.subscription.upgradeToPro')}
                            </button>
                        )} */}
                    </div>

                    <div className="space-y-8">
                        {/* Avatar Section */}
                        <div className="space-y-4">
                            <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide block">
                                {t('settings.account.profilePicture.label')}
                            </label>
                            <div className="flex items-start gap-6 pt-1">
                                <div className="w-20 h-20 bg-neutral-50 dark:bg-white/5 border border-black/10 dark:border-white/10 flex items-center justify-center overflow-hidden relative group shrink-0 rounded-sm">
                                    {avatarUrl ? (
                                        <img src={avatarUrl} alt="Preview" className="w-full h-full object-cover" />
                                    ) : (
                                        <User className="w-8 h-8 text-black/20 dark:text-white/20" />
                                    )}
                                    {isUploading && (
                                        <div className="absolute inset-0 bg-black/50 flex items-center justify-center">
                                            <Loader2 className="w-6 h-6 text-white animate-spin" />
                                        </div>
                                    )}
                                </div>
                                <div className="flex-1 space-y-3 pt-1">
                                    <div className="flex items-center gap-3">
                                        <button
                                            onClick={() => fileInputRef.current?.click()}
                                            disabled={isUploading}
                                            className="px-3 py-1.5 bg-[#FAF9F6] dark:bg-white/5 border border-black/10 dark:border-white/10 rounded-sm text-sm font-bold text-black/70 dark:text-white/70 shadow-sm hover:bg-black/5 dark:hover:bg-white/10 hover:text-black dark:hover:text-white hover:border-black/20 dark:hover:border-white/20 transition-all"
                                        >
                                            {t('settings.account.profilePicture.upload')}
                                        </button>
                                        {avatarUrl && (
                                            <button
                                                onClick={() => setAvatarUrl('')}
                                                className="px-3 py-1.5 bg-transparent text-sm font-bold text-red-600/80 dark:text-red-400/80 hover:text-red-700 dark:hover:text-red-300 hover:bg-red-50 dark:hover:bg-red-500/10 rounded-sm transition-colors"
                                            >
                                                {t('settings.account.profilePicture.remove')}
                                            </button>
                                        )}
                                    </div>
                                    <p className="text-[11px] text-black/40 dark:text-white/40 font-medium">
                                        {t('settings.account.profilePicture.recommendation')}
                                    </p>
                                    <input
                                        ref={fileInputRef}
                                        type="file"
                                        accept="image/*"
                                        className="hidden"
                                        onChange={handleFileChange}
                                    />
                                </div>
                            </div>
                        </div>

                        {/* Display Name Section */}
                        <div className="space-y-4">
                            <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide block">
                                {t('settings.account.displayName.label')}
                            </label>
                            <div className="flex flex-col gap-2">
                                <input
                                    type="text"
                                    value={displayName}
                                    onChange={(e) => setDisplayName(e.target.value)}
                                    placeholder={t('settings.account.displayName.placeholder')}
                                    className="w-full max-w-md px-4 py-2.5 bg-[#FAF9F6] dark:bg-white/5 border border-black/15 dark:border-white/15 rounded-sm text-sm font-medium text-black dark:text-white placeholder:text-black/30 dark:placeholder:text-white/30 focus:outline-none focus:border-black/40 dark:focus:border-white/40 focus:ring-1 focus:ring-black/5 dark:focus:ring-white/5 transition-all shadow-sm"
                                />
                                <p className="text-[11px] text-black/40 dark:text-white/40 font-medium">
                                    {t('settings.account.displayName.hint')}
                                </p>
                            </div>
                        </div>

                        {error && (
                            <div className="p-3 bg-red-50 dark:bg-red-500/10 border border-red-100 dark:border-red-500/20 rounded-sm text-xs text-red-600 dark:text-red-400 flex items-center gap-2 font-medium">
                                <span className="block w-1.5 h-1.5 rounded-sm bg-red-500"></span>
                                {error}
                            </div>
                        )}
                    </div>

                    {/* Footer Actions */}
                    <div className="mt-auto pt-6 border-t border-black/5 dark:border-white/5 flex items-center justify-end gap-3">
                         <button
                            onClick={onClose}
                            className="px-4 py-2 text-sm font-bold text-black/60 dark:text-white/60 hover:text-black dark:hover:text-white hover:bg-black/5 dark:hover:bg-white/5 rounded-sm transition-colors"
                        >
                            {t('settings.account.actions.cancel')}
                        </button>
                        <button
                            onClick={handleSave}
                            disabled={isLoading || isUploading}
                            className="flex items-center gap-2 px-6 py-2 bg-black dark:bg-white text-white dark:text-black text-sm font-bold rounded-sm hover:bg-black/80 dark:hover:bg-white/90 transition-all shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            {isLoading ? (
                                <Loader2 className="w-4 h-4 animate-spin" />
                            ) : (
                                <Save className="w-4 h-4" />
                            )}
                            {t('settings.account.actions.save')}
                        </button>
                    </div>
                </div>
              )}

              {activeTab === 'general' && (
                <div className="p-8 max-w-2xl mx-auto w-full min-h-full flex flex-col">
                  
                  <div className="space-y-6">
                      {/* Appearance Row */}
                      <div className="flex items-center justify-between py-2">
                        <div className="flex flex-col gap-0.5">
                            <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide">
                                {t('settings.general.appearance.label')}
                            </label>
                            <p className="text-[11px] text-black/40 dark:text-white/40 font-medium">
                                {t('settings.general.appearance.description')}
                            </p>
                        </div>
                        <div className="relative w-48">
                           <select 
                              value={appearance}
                              onChange={(e) => setAppearance(e.target.value as Appearance)}
                              className="w-full pl-3 pr-8 py-1.5 bg-[#FAF9F6] dark:bg-white/5 border border-black/15 dark:border-white/15 rounded-sm text-sm font-medium text-black dark:text-white appearance-none focus:outline-none focus:border-black/40 dark:focus:border-white/40 focus:ring-1 focus:ring-black/5 dark:focus:ring-white/5 transition-all cursor-pointer hover:border-black/30 dark:hover:border-white/30"
                           >
                              <option value="light">{t('settings.general.appearance.options.light')}</option>
                              <option value="dark" disabled className="text-black/40">{t('settings.general.appearance.options.dark')}</option>
                              <option value="system" disabled className="text-black/40">{t('settings.general.appearance.options.system')}</option>
                           </select>
                           <ChevronDown className="absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-black/40 dark:text-white/40 pointer-events-none" />
                        </div>
                      </div>
                      
                      <div className="h-px bg-black/5 dark:bg-white/5 w-full" />

                      {/* Language Row */}
                      <div className="flex items-center justify-between py-2">
                        <div className="flex flex-col gap-0.5">
                            <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide">
                                {t('settings.general.language.label')}
                            </label>
                            <p className="text-[11px] text-black/40 dark:text-white/40 font-medium">
                                {t('settings.general.language.description')}
                            </p>
                        </div>
                        <div className="relative w-48">
                           <select 
                              value={language}
                              onChange={(e) => setLanguage(e.target.value as Language)}
                              className="w-full pl-3 pr-8 py-1.5 bg-[#FAF9F6] dark:bg-white/5 border border-black/15 dark:border-white/15 rounded-sm text-sm font-medium text-black dark:text-white appearance-none focus:outline-none focus:border-black/40 dark:focus:border-white/40 focus:ring-1 focus:ring-black/5 dark:focus:ring-white/5 transition-all cursor-pointer hover:border-black/30 dark:hover:border-white/30"
                           >
                              <option value="en">{t('settings.general.language.options.en')}</option>
                              <option value="zh" disabled className="text-black/40">{t('settings.general.language.options.zh')}</option>
                           </select>
                           <ChevronDown className="absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-black/40 dark:text-white/40 pointer-events-none" />
                        </div>
                      </div>

                       {/* Voice Mode Placeholder */}
                       {/* <div className="h-px bg-black/5 w-full" /> */}
                       
                       {/* <div className="flex items-center justify-between py-2 opacity-50 grayscale pointer-events-none"> */}
                           {/* <div className="flex flex-col gap-0.5">
                                <label className="text-xs font-bold text-black/60 uppercase tracking-wide">
                                    {t('settings.general.voiceMode.label')}
                                </label>
                                <p className="text-[11px] text-black/40 font-medium">
                                    {t('settings.general.voiceMode.description')}
                                </p>
                           </div> */}
                           {/* <div className="w-10 h-5 bg-black/10 rounded-full relative flex-shrink-0">
                                <div className="absolute left-1 top-0.5 w-4 h-4 bg-white rounded-full shadow-sm"></div>
                           </div> */}
                       {/* </div> */}
                  </div>
                </div>
              )}

              {activeTab === 'transactions' && (
                  <div className="flex flex-col h-full">
                      {isLoadingTransactions ? (
                          <div className="flex-1 flex flex-col items-center justify-center text-black/40 dark:text-white/40 gap-3">
                              <Loader2 className="w-6 h-6 animate-spin" />
                              <p className="text-xs font-medium">{t('settings.transactions.loading')}</p>
                          </div>
                      ) : transactions.length > 0 ? (
                          <div className="flex-1 overflow-y-auto">
                              <table className="w-full text-left border-collapse">
                                  <thead className="bg-black/5 dark:bg-white/5 sticky top-0 z-10">
                                      <tr>
                                          <th className="px-6 py-3 text-[10px] font-bold text-black/50 dark:text-white/50 uppercase tracking-wider">{t('settings.transactions.table.date')}</th>
                                          <th className="px-6 py-3 text-[10px] font-bold text-black/50 dark:text-white/50 uppercase tracking-wider">{t('settings.transactions.table.description')}</th>
                                          <th className="px-6 py-3 text-[10px] font-bold text-black/50 dark:text-white/50 uppercase tracking-wider text-right">{t('settings.transactions.table.amount')}</th>
                                      </tr>
                                  </thead>
                                  <tbody className="divide-y divide-black/5 dark:divide-white/5">
                                      {transactions.map((tx) => (
                                          <tr key={tx.id} className="hover:bg-black/[0.02] dark:hover:bg-white/[0.02] transition-colors group">
                                              <td className="px-6 py-3.5 text-xs font-medium text-black/60 dark:text-white/60 font-mono whitespace-nowrap">
                                                  {formatDate(tx.created_at)}
                                              </td>
                                              <td className="px-6 py-3.5">
                                                  <div className="flex items-center gap-2">
                                                      <div className={`w-1.5 h-1.5 rounded-full ${tx.amount > 0 ? 'bg-green-500' : 'bg-orange-500'}`}></div>
                                                      <span className="text-sm font-medium text-black/80 dark:text-white/80">{tx.description || tx.type}</span>
                                                  </div>
                                              </td>
                                              <td className={`px-6 py-3.5 text-sm font-bold font-mono text-right ${tx.amount > 0 ? 'text-green-600 dark:text-green-400' : 'text-black/80 dark:text-white/80'}`}>
                                                  {tx.amount > 0 ? '+' : ''}{tx.amount}
                                              </td>
                                          </tr>
                                      ))}
                                  </tbody>
                              </table>
                          </div>
                      ) : (
                          <div className="flex-1 flex flex-col items-center justify-center text-black/40 dark:text-white/40 gap-3 p-8">
                              <div className="w-12 h-12 rounded-full bg-black/5 dark:bg-white/5 flex items-center justify-center">
                                  <FileText className="w-6 h-6 opacity-50" />
                              </div>
                              <p className="text-sm font-medium">{t('settings.transactions.noTransactions')}</p>
                          </div>
                      )}
                  </div>
              )}

              {activeTab === 'apikeys' && (
                <div className="p-8 max-w-2xl mx-auto w-full min-h-full flex flex-col">
                  <p className="text-xs text-black/50 dark:text-white/50 mb-6">
                    {t('settings.apiKeys.description')}
                  </p>

                  {/* API Source Toggle */}
                  <div className="mb-8 space-y-3">
                    <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide block">
                      {t('settings.apiKeys.source.label')}
                    </label>
                    <div className="flex gap-3">
                      <button
                        onClick={() => setApiKeySource('official')}
                        className={`flex-1 p-3 border rounded-sm text-left transition-all ${
                          apiKeySource === 'official'
                            ? 'border-black/30 dark:border-white/30 bg-black/5 dark:bg-white/10'
                            : 'border-black/10 dark:border-white/10 hover:border-black/20 dark:hover:border-white/20'
                        }`}
                      >
                        <div className="text-sm font-bold text-black/80 dark:text-white/80">{t('settings.apiKeys.source.official')}</div>
                        <div className="text-[11px] text-black/40 dark:text-white/40 mt-0.5">{t('settings.apiKeys.source.officialDesc')}</div>
                      </button>
                      <button
                        onClick={() => setApiKeySource('own')}
                        className={`flex-1 p-3 border rounded-sm text-left transition-all ${
                          apiKeySource === 'own'
                            ? 'border-black/30 dark:border-white/30 bg-black/5 dark:bg-white/10'
                            : 'border-black/10 dark:border-white/10 hover:border-black/20 dark:hover:border-white/20'
                        }`}
                      >
                        <div className="text-sm font-bold text-black/80 dark:text-white/80">{t('settings.apiKeys.source.own')}</div>
                        <div className="text-[11px] text-black/40 dark:text-white/40 mt-0.5">{t('settings.apiKeys.source.ownDesc')}</div>
                      </button>
                    </div>
                  </div>

                  <div className="h-px bg-black/5 dark:bg-white/5 w-full mb-6" />

                  {/* Stored Keys */}
                  {isLoadingApiKeys ? (
                    <div className="flex items-center justify-center py-8 text-black/40 dark:text-white/40">
                      <Loader2 className="w-5 h-5 animate-spin" />
                    </div>
                  ) : apiKeys.length > 0 ? (
                    <div className="space-y-3 mb-6">
                      {apiKeys.map((key) => (
                        <div key={key.id} className="flex items-center justify-between p-3 border border-black/10 dark:border-white/10 rounded-sm">
                          <div className="flex items-center gap-3">
                            <div className="w-8 h-8 bg-black/5 dark:bg-white/5 rounded-sm flex items-center justify-center">
                              <Key className="w-4 h-4 text-black/40 dark:text-white/40" />
                            </div>
                            <div>
                              <div className="text-sm font-bold text-black/80 dark:text-white/80 capitalize">{key.provider}</div>
                              <div className="text-xs text-black/40 dark:text-white/40 font-mono">{key.key_hint}</div>
                            </div>
                          </div>
                          <button
                            onClick={() => handleDeleteApiKey(key.id)}
                            className="px-3 py-1 text-xs font-bold text-red-600/70 dark:text-red-400/70 hover:text-red-700 dark:hover:text-red-300 hover:bg-red-50 dark:hover:bg-red-500/10 rounded-sm transition-colors"
                          >
                            {t('settings.apiKeys.delete')}
                          </button>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-black/40 dark:text-white/40 mb-6">{t('settings.apiKeys.notSet')}</p>
                  )}

                  {/* Add Key Form */}
                  {showAddKeyForm ? (
                    <div className="p-4 border border-black/10 dark:border-white/10 rounded-sm space-y-4 mb-6">
                      <div className="space-y-2">
                        <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide block">
                          {t('settings.apiKeys.provider')}
                        </label>
                        <div className="relative w-full">
                          <select
                            value={newKeyProvider}
                            onChange={(e) => setNewKeyProvider(e.target.value as any)}
                            className="w-full pl-3 pr-8 py-2 bg-[#FAF9F6] dark:bg-white/5 border border-black/15 dark:border-white/15 rounded-sm text-sm font-medium text-black dark:text-white appearance-none focus:outline-none focus:border-black/40 dark:focus:border-white/40 transition-all cursor-pointer"
                          >
                            <option value="openai">OpenAI</option>
                            <option value="anthropic">Anthropic</option>
                            <option value="google">Google</option>
                          </select>
                          <ChevronDown className="absolute right-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-black/40 dark:text-white/40 pointer-events-none" />
                        </div>
                      </div>
                      <div className="space-y-2">
                        <label className="text-xs font-bold text-black/60 dark:text-white/60 uppercase tracking-wide block">
                          {t('settings.apiKeys.apiKey')}
                        </label>
                        <div className="relative">
                          <input
                            type={showKeyValue ? 'text' : 'password'}
                            value={newKeyValue}
                            onChange={(e) => setNewKeyValue(e.target.value)}
                            placeholder={t('settings.apiKeys.placeholder')}
                            className="w-full px-4 py-2 pr-10 bg-[#FAF9F6] dark:bg-white/5 border border-black/15 dark:border-white/15 rounded-sm text-sm font-mono text-black dark:text-white placeholder:text-black/30 dark:placeholder:text-white/30 focus:outline-none focus:border-black/40 dark:focus:border-white/40 transition-all"
                          />
                          <button
                            type="button"
                            onClick={() => setShowKeyValue(!showKeyValue)}
                            className="absolute right-2.5 top-1/2 -translate-y-1/2 text-black/30 dark:text-white/30 hover:text-black/60 dark:hover:text-white/60"
                          >
                            {showKeyValue ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                          </button>
                        </div>
                      </div>
                      <div className="flex items-center gap-3 pt-1">
                        <button
                          onClick={() => { setShowAddKeyForm(false); setNewKeyValue(''); setShowKeyValue(false); setError(null); }}
                          className="px-4 py-1.5 text-sm font-bold text-black/60 dark:text-white/60 hover:text-black dark:hover:text-white hover:bg-black/5 dark:hover:bg-white/5 rounded-sm transition-colors"
                        >
                          {t('settings.apiKeys.cancel')}
                        </button>
                        <button
                          onClick={handleSaveApiKey}
                          disabled={isSavingKey || !newKeyValue.trim()}
                          className="flex items-center gap-2 px-4 py-1.5 bg-black dark:bg-white text-white dark:text-black text-sm font-bold rounded-sm hover:bg-black/80 dark:hover:bg-white/90 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                          {isSavingKey && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                          {isSavingKey ? t('settings.apiKeys.saving') : t('settings.apiKeys.saveKey')}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button
                      onClick={() => setShowAddKeyForm(true)}
                      className="flex items-center gap-2 px-4 py-2 border border-dashed border-black/15 dark:border-white/15 rounded-sm text-sm font-bold text-black/60 dark:text-white/60 hover:border-black/30 dark:hover:border-white/30 hover:text-black dark:hover:text-white hover:bg-black/5 dark:hover:bg-white/5 transition-all mb-6"
                    >
                      <Plus className="w-4 h-4" />
                      {t('settings.apiKeys.addKey')}
                    </button>
                  )}

                  {error && (
                    <div className="p-3 bg-red-50 dark:bg-red-500/10 border border-red-100 dark:border-red-500/20 rounded-sm text-xs text-red-600 dark:text-red-400 flex items-center gap-2 font-medium mb-6">
                      <span className="block w-1.5 h-1.5 rounded-sm bg-red-500"></span>
                      {error}
                    </div>
                  )}

                  {/* Security Notice */}
                  <div className="mt-auto pt-4">
                    <div className="flex items-start gap-2 text-[11px] text-black/40 dark:text-white/40">
                      <Shield className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
                      <span>{t('settings.apiKeys.securityNotice')}</span>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'billing' && (
                  <div className="p-8 flex flex-col items-center justify-center h-full text-black/40 dark:text-white/40">
                      <CreditCard className="w-16 h-16 mb-4 opacity-10 stroke-[1.5]" />
                      <p className="text-sm font-bold uppercase tracking-wider">{t('settings.billing.comingSoon')}</p>
                  </div>
              )}
            </div>
        </div>

      </div>
    </div>,
    document.body
  );
}
