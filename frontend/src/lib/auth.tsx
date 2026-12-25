import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { api, getToken, setToken } from './api';
import type { AuthStatus, User } from '../types';

interface AuthContextValue {
  user: User | null;
  authStatus: AuthStatus | null;
  loading: boolean;
  isAdminOrManager: boolean;
  isAdmin: boolean;
  login: (username: string, password: string) => Promise<void>;
  setup: (payload: {
    farm_name: string;
    location: string;
    currency: string;
    admin_username: string;
    admin_email: string;
    admin_full_name: string;
    admin_password: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshStatus: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [authStatus, setAuthStatus] = useState<AuthStatus | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshStatus = useCallback(async () => {
    try {
      const st = await api.get<AuthStatus>('/auth/status');
      setAuthStatus(st);
    } catch {
      setAuthStatus({ initialized: true, farm_name: null });
    }
  }, []);

  useEffect(() => {
    (async () => {
      await refreshStatus();
      const token = getToken();
      if (token) {
        try {
          const me = await api.get<User>('/auth/me');
          setUser(me);
        } catch {
          setToken(null);
          setUser(null);
        }
      }
      setLoading(false);
    })();
  }, [refreshStatus]);

  const login = async (username: string, password: string) => {
    const res = await api.post<{ access_token: string; user: User }>('/auth/login', {
      username,
      password,
    });
    setToken(res.access_token);
    setUser(res.user);
  };

  const setup = async (payload: {
    farm_name: string;
    location: string;
    currency: string;
    admin_username: string;
    admin_email: string;
    admin_full_name: string;
    admin_password: string;
  }) => {
    const res = await api.post<{ access_token: string; user: User }>('/auth/setup', payload);
    setToken(res.access_token);
    setUser(res.user);
    await refreshStatus();
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // ignore
    }
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        authStatus,
        loading,
        isAdminOrManager: user?.role === 'admin' || user?.role === 'manager',
        isAdmin: user?.role === 'admin',
        login,
        setup,
        logout,
        refreshStatus,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
