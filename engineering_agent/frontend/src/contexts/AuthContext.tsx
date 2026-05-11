import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { Session, User } from '@supabase/supabase-js';
import { supabase } from '../lib/supabase';

export interface Profile {
  id: string;
  username: string | null;
  email: string | null;
  avatar_url: string | null;
  status: 'pending_activation' | 'active' | 'banned' | string | null;
  subscription_tier: 'free' | 'pro' | 'enterprise' | string | null;
  subscription_status: string | null;
  // PostgREST may return numeric as string depending on configuration
  credits_balance: number | string | null;
  last_daily_login_bonus_at?: string | null;
}

interface AuthContextType {
  session: Session | null;
  user: User | null;
  profile: Profile | null;
  loading: boolean;
  signOut: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [profileLoading, setProfileLoading] = useState(false);

  const loadProfile = useCallback(async (userId: string, u?: User | null, silent = false) => {
    if (!silent) {
      setProfileLoading(true);
    }
    try {
      const { data, error } = await supabase
        .from('profiles')
        .select('id, username, email, avatar_url, status, subscription_tier, subscription_status, credits_balance, last_daily_login_bonus_at')
        .eq('id', userId)
        .maybeSingle();

      if (error) throw error;

      // If trigger hasn't created the profile row yet, keep profile as null and retry later.
      setProfile((data as Profile) ?? null);
    } finally {
      if (!silent) {
        setProfileLoading(false);
      }
    }
  }, [user]);

  const refreshProfile = useCallback(async () => {
    if (!user) return;
    // Use silent mode to avoid UI flicker
    await loadProfile(user.id, undefined, true);
  }, [loadProfile, user]);

  useEffect(() => {
    // 获取初始 session
    supabase.auth.getSession().then(({ data: { session } }) => {
      setSession(session);
      setUser(session?.user ?? null);
      setProfile(null);
      setLoading(false);
    });

    // 监听 auth 变化
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      setSession(session);
      
      // Smart update for user to avoid unnecessary re-renders/profile reloads
      const newUser = session?.user ?? null;
      setUser(prevUser => {
        // If IDs match, keep the old object reference (unless one is null and other isn't)
        if (prevUser?.id === newUser?.id) {
          // If both are null, return null (stable)
          // If both have same ID, return prevUser (stable)
          return prevUser;
        }
        // If ID changed, return new user
        return newUser;
      });

      // Only clear profile if user actually changed (handled by useEffect dependency on user)
      // We do NOT setProfile(null) here to avoid flickering on session refresh
      
      setLoading(false);
    });

    return () => subscription.unsubscribe();
  }, []);

  // Load profile whenever user changes
  useEffect(() => {
    if (!user) {
      setProfile(null);
      return;
    }

    loadProfile(user.id, user).catch((e) => {
      console.warn('[Auth] Failed to load profile:', e);
    });
  }, [loadProfile, user]);

  // Claim daily login bonus once per session (safe: server returns awarded=0 if already claimed today)
  useEffect(() => {
    if (!user) return;

    (async () => {
      try {
        const { data, error } = await supabase.rpc('claim_daily_login_bonus');
        if (error) return;
        if (data && typeof (data as any).awarded === 'number' && (data as any).awarded > 0) {
          await loadProfile(user.id, user);
        }
      } catch (e) {
        // Non-blocking: ignore if RPC not deployed yet
      }
    })();
  }, [loadProfile, user]);

  const signOut = async () => {
    await supabase.auth.signOut();
  };

  const value = useMemo(() => ({
    session,
    user,
    profile,
    loading: loading || profileLoading,
    signOut,
    refreshProfile,
  }), [session, user, profile, loading, profileLoading, refreshProfile]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

