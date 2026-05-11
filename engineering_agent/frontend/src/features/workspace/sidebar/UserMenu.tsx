import React, { useState, useRef, useEffect } from 'react';
import { 
  LogOut, 
  Settings, 
  UserPlus, 
  Gift, 
  HelpCircle, 
  Database,
  Zap
} from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';
import { useNavigate } from 'react-router-dom';
import { ProfileSettingsDialog } from '../settings/ProfileSettingsDialog';
import { useTranslation } from 'react-i18next';

export function UserMenu() {
  const { user, profile, signOut, refreshProfile } = useAuth();
  const navigate = useNavigate();
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const [isDarkMode, setIsDarkMode] = useState(false);

  const subscriptionStatus = (profile?.subscription_tier || 'free').toString().toUpperCase();
  const coins = Number(profile?.credits_balance ?? 0);

  // Detect dark mode
  useEffect(() => {
    const updateTheme = () => {
      setIsDarkMode(document.documentElement.classList.contains('dark'));
    };
    updateTheme();
    
    const observer = new MutationObserver(updateTheme);
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['class']
    });
    
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleLogout = async () => {
    try {
      await signOut();
      navigate('/login');
    } catch (error) {
      console.error('Logout failed:', error);
    }
  };

  const getInitials = (email?: string) => {
    if (!email) return 'U';
    return email.substring(0, 2).toUpperCase();
  };

  const displayName = profile?.username || (user?.user_metadata as any)?.name || 'User';
  const avatarUrl = profile?.avatar_url || (user?.user_metadata as any)?.avatar_url || null;

  const handleSettingsClick = () => {
    setIsOpen(false);
    setIsSettingsOpen(true);
  };

  const handleUpgradeClick = () => {
    setIsOpen(false);
    // TODO: Open subscription/upgrade dialog
    console.log('Upgrade clicked');
  };

  const menuItems = [
    // Hidden for now - Upgrade Plan feature
    // { 
    //   id: 'upgrade',
    //   icon: Zap, 
    //   label: t('userMenu.menuItems.upgradePlan'), 
    //   onClick: handleUpgradeClick,
    //   variant: 'primary' // Special styling for upgrade
    // },
    { icon: Settings, label: t('userMenu.menuItems.settings'), onClick: handleSettingsClick },
    // Hidden for now - Invite feature
    // { icon: UserPlus, label: t('userMenu.menuItems.invite'), onClick: () => console.log('Invite clicked') },
    { icon: HelpCircle, label: t('userMenu.menuItems.help'), onClick: () => console.log('Help Center clicked') },
  ];

  return (
    <>
      <div className="relative mb-3" ref={menuRef}>
        {/* Popover Menu */}
        {isOpen && (
          <div className="absolute left-[54px] bottom-0 w-64 bg-white dark:bg-neutral-900 rounded-sm shadow-2xl border border-black/10 dark:border-white/10 animate-in fade-in slide-in-from-left-2 duration-200 z-50 overflow-hidden">
            
            {/* Header Section */}
            <div className="p-3 bg-neutral-50/50 dark:bg-neutral-800/50 border-b border-black/5 dark:border-white/5">
              <div className="flex items-start gap-3">
                 <div className="w-10 h-10 rounded-sm bg-white dark:bg-neutral-700 border border-black/10 dark:border-white/10 flex items-center justify-center text-black/70 dark:text-white/70 font-bold text-sm shrink-0 shadow-sm overflow-hidden">
                    {avatarUrl ? (
                      <img 
                          src={avatarUrl || ''} 
                          alt="Avatar" 
                          className="w-full h-full object-cover"
                      />
                    ) : (
                      getInitials(user?.email)
                    )}
                 </div>
                 <div className="flex-1 min-w-0">
                   <div className="flex items-center justify-between">
                      <p className="text-sm font-bold text-black/80 dark:text-white/80 truncate">
                          {displayName}
                      </p>
                      <span className="px-1.5 py-0.5 rounded-sm text-[10px] font-bold uppercase tracking-wide bg-black/5 dark:bg-white/5 text-black/60 dark:text-white/60 border border-black/5 dark:border-white/5">
                          {subscriptionStatus}
                      </span>
                   </div>
                   <p className="text-[11px] text-black/40 dark:text-white/40 truncate mt-0.5 font-medium" title={user?.email}>
                      {user?.email}
                   </p>
                 </div>
              </div>
            </div>

            {/* Credits / Coins Section - Technical Style */}
            <div className="px-3 py-2 border-b border-black/5 dark:border-white/5">
              <div className="bg-black/[0.02] dark:bg-white/[0.02] border border-black/5 dark:border-white/5 rounded-sm p-2 flex items-center justify-between group hover:border-black/10 dark:hover:border-white/10 transition-colors cursor-pointer">
                  <div className="flex items-center gap-2.5">
                      <div className="w-6 h-6 rounded-sm bg-white dark:bg-neutral-700 border border-black/5 dark:border-white/5 flex items-center justify-center text-black/60 dark:text-white/60 shadow-sm">
                          <Database className="w-3.5 h-3.5" />
                      </div>
                      <div className="flex flex-col">
                          <span className="text-[10px] font-bold text-black/40 dark:text-white/40 uppercase tracking-wider leading-none mb-0.5">{t('userMenu.balance')}</span>
                          <span className="text-xs font-mono font-bold text-black/80 dark:text-white/80 leading-none">{coins.toLocaleString()} <span className="text-[9px] text-black/40 dark:text-white/40 font-normal">{t('userMenu.points')}</span></span>
                      </div>
                  </div>
                  <div className="flex items-center gap-1.5 px-2 py-1 rounded-sm bg-orange-50 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400 border border-orange-100 dark:border-orange-800 hover:bg-orange-100 dark:hover:bg-orange-900/50 transition-colors">
                      <Gift className="w-3 h-3" />
                      <span className="text-[10px] font-bold">{t('userMenu.getFree')}</span>
                  </div>
              </div>
            </div>

            {/* Menu Items */}
            <div className="p-1.5 flex flex-col gap-0.5">
              {menuItems.map((item, index) => {
                const isPrimary = (item as any).variant === 'primary';
                return (
                  <button
                      key={index}
                      onClick={item.onClick}
                      className={`
                        w-full text-left px-2.5 py-2 rounded-sm text-xs font-medium flex items-center gap-2.5 transition-all group
                        ${isPrimary 
                          ? 'bg-orange-50/50 dark:bg-orange-900/10 text-orange-700 dark:text-orange-400 hover:bg-orange-50 dark:hover:bg-orange-900/20 border border-orange-100/50 dark:border-orange-500/10' 
                          : 'text-black/70 dark:text-white/70 hover:bg-black/5 dark:hover:bg-white/5 hover:text-black dark:hover:text-white border border-transparent'
                        }
                      `}
                  >
                      <item.icon 
                        className={`
                          w-3.5 h-3.5 
                          ${isPrimary 
                            ? 'text-orange-500 dark:text-orange-400' 
                            : 'text-black/40 dark:text-white/40 group-hover:text-black/60 dark:group-hover:text-white/60'
                          }
                        `} 
                      />
                      <span className={isPrimary ? 'font-semibold' : ''}>{item.label}</span>
                  </button>
                );
              })}
              
              <div className="h-px bg-black/5 dark:bg-white/5 mx-2 my-1" />

              <button
                onClick={handleLogout}
                className="w-full text-left px-2.5 py-2 rounded-sm text-xs font-medium text-red-600/80 dark:text-red-400/80 hover:bg-red-50 dark:hover:bg-red-900/20 hover:text-red-700 dark:hover:text-red-400 flex items-center gap-2.5 transition-colors group"
              >
                <LogOut className="w-3.5 h-3.5 opacity-70 group-hover:opacity-100" />
                <span>{t('userMenu.signOut')}</span>
              </button>
            </div>
          </div>
        )}

        {/* Avatar Trigger - Updated to match new style */}
        <button
          onClick={() => {
            const willOpen = !isOpen;
            setIsOpen(willOpen);
            // Refresh profile (including credits) when opening menu
            if (willOpen) {
              refreshProfile();
            }
          }}
          className={`w-9 h-9 rounded-sm flex items-center justify-center transition-all duration-200 border 
            ${isOpen 
              ? 'border-black/20 dark:border-white/20 bg-black/5 dark:bg-white/5 shadow-inner' 
              : 'border-transparent hover:bg-black/5 dark:hover:bg-white/5 hover:border-black/5 dark:hover:border-white/5'}
          `}
          title={user?.email || "User Profile"}
        >
          {avatarUrl ? (
              <div className="w-7 h-7 rounded-sm overflow-hidden">
                  <img 
                      src={avatarUrl || ''} 
                      alt="Avatar" 
                      className="w-full h-full object-cover"
                  />
              </div>
          ) : (
              <div className="w-7 h-7 rounded-sm bg-black/5 dark:bg-white/5 flex items-center justify-center text-black/60 dark:text-white/60 text-[10px] font-bold border border-black/5 dark:border-white/5">
                   {getInitials(user?.email)}
              </div>
          )}
        </button>
      </div>

      <ProfileSettingsDialog 
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
      />
    </>
  );
}
