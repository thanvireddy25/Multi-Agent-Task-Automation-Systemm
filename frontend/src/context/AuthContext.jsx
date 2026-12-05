import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { apiFetch, getStoredToken, setStoredToken, clearStoredToken } from '../utils/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState('');

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    try {
      const res = await apiFetch('/api/auth/me', { skipAuthEvent: true });
      if (res.ok) {
        const data = await res.json();
        setUser(data.user || null);
      } else {
        if (token) {
          clearStoredToken();
        }
        setUser(null);
      }
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const handleUnauthorized = () => {
      clearStoredToken();
      setUser((prev) => {
        if (prev) {
          setSessionNotice('Your session expired or was signed out. Please log in again.');
        }
        return null;
      });
    };
    window.addEventListener('dynaagent:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('dynaagent:unauthorized', handleUnauthorized);
  }, []);

  const login = async (email, password) => {
    setSessionNotice('');
    const res = await apiFetch('/api/auth/login', {
      method: 'POST',
      skipAuthEvent: true,
      body: JSON.stringify({ email, password }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(formatErrorDetail(data.detail) || 'Login failed. Please check your credentials.');
    }
    if (data.access_token) {
      setStoredToken(data.access_token);
    }
    setUser(data.user);
    return data.user;
  };

  const register = async (fullName, email, password, confirmPassword) => {
    setSessionNotice('');
    const res = await apiFetch('/api/auth/register', {
      method: 'POST',
      skipAuthEvent: true,
      body: JSON.stringify({
        full_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(formatErrorDetail(data.detail) || 'Registration failed. Please verify your details.');
    }
    // Do NOT authenticate or store any token during registration; require manual login.
    return {
      message: data.message || 'Account created successfully! Please log in to continue.',
      user: data.user,
    };
  };

  const logout = async () => {
    try {
      await apiFetch('/api/auth/logout', { method: 'POST', skipAuthEvent: true });
    } catch {
      // Ignore network errors during logout
    } finally {
      clearStoredToken();
      setUser(null);
      setSessionNotice('');
    }
  };

  const updateProfile = async (payload) => {
    const res = await apiFetch('/api/auth/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(formatErrorDetail(data.detail) || 'Failed to update profile.');
    }
    setUser(data.user);
    return data.user;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        loading,
        sessionNotice,
        clearSessionNotice: () => setSessionNotice(''),
        login,
        register,
        logout,
        refreshUser,
        updateProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

function formatErrorDetail(detail) {
  if (!detail) return '';
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d) => d.msg || String(d)).join(' ');
  }
  return String(detail);
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}

