import React, { createContext, useContext, useEffect, useRef, useState } from 'react';
import { authApi } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const skipMeFetchRef = useRef(false);
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('logsage_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem('logsage_token'));
  const [loading, setLoading] = useState(Boolean(localStorage.getItem('logsage_token')));
  const [darkMode, setDarkMode] = useState(() => {
    const saved = localStorage.getItem('logsage_theme');
    return saved ? saved === 'dark' : true;
  });

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      localStorage.setItem('logsage_theme', 'dark');
    } else {
      root.classList.remove('dark');
      localStorage.setItem('logsage_theme', 'light');
    }
  }, [darkMode]);

  useEffect(() => {
    const handleUnauthorized = () => {
      setToken(null);
      setUser(null);
    };
    window.addEventListener('logsage:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('logsage:unauthorized', handleUnauthorized);
  }, []);

  useEffect(() => {
    let active = true;
    if (!token) {
      setLoading(false);
      return;
    }
    if (skipMeFetchRef.current) {
      skipMeFetchRef.current = false;
      setLoading(false);
      return;
    }
    authApi
      .me()
      .then((profile) => {
        if (!active) return;
        setUser(profile);
        localStorage.setItem('logsage_user', JSON.stringify(profile));
      })
      .catch(() => {
        if (!active) return;
        localStorage.removeItem('logsage_token');
        localStorage.removeItem('logsage_user');
        setToken(null);
        setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  const setSession = (authData) => {
    skipMeFetchRef.current = true;
    localStorage.setItem('logsage_token', authData.access_token);
    localStorage.setItem('logsage_user', JSON.stringify(authData.user));
    setToken(authData.access_token);
    setUser(authData.user);
  };

  const login = async (credentials) => {
    const data = await authApi.login(credentials);
    setSession(data);
    return data;
  };

  const register = async (payload) => {
    const data = await authApi.register(payload);
    setSession(data);
    return data;
  };

  const logout = () => {
    localStorage.removeItem('logsage_token');
    localStorage.removeItem('logsage_user');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        isAuthenticated: Boolean(token && user),
        login,
        register,
        logout,
        darkMode,
        toggleTheme: () => setDarkMode((prev) => !prev),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
