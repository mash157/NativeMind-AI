import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { API_BASE_URL } from '../services/api.js';

const AuthContext = createContext(null);

const TOKEN_KEY = 'nm-auth-token';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true); // true until we verify session

  // Persist token to localStorage
  useEffect(() => {
    try {
      if (token) {
        localStorage.setItem(TOKEN_KEY, token);
      } else {
        localStorage.removeItem(TOKEN_KEY);
      }
    } catch { /* ignore */ }
  }, [token]);

  // On mount, verify existing token
  useEffect(() => {
    let cancelled = false;
    async function checkSession() {
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const resp = await fetch(`${API_BASE_URL}/api/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (resp.ok) {
          const data = await resp.json();
          if (!cancelled) setUser(data);
        } else {
          // Token invalid — clear it
          if (!cancelled) {
            setToken(null);
            setUser(null);
          }
        }
      } catch (err) {
        // Network error — keep token, just clear user for now
        if (!cancelled) setUser(null);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    checkSession();
    return () => { cancelled = true; };
  }, []);

  const login = useCallback(async (email, password) => {
    let resp;
    try {
      resp = await fetch(`${API_BASE_URL}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
    } catch {
      throw new Error('Could not connect to the authentication service. Please check that the server is running.');
    }
    let data;
    try {
      data = await resp.json();
    } catch {
      throw new Error('Authentication service endpoint not found. Please verify the server is running on the correct port.');
    }
    if (!resp.ok) {
      if (resp.status === 401) throw new Error('Invalid email or password.');
      if (resp.status === 409) throw new Error('An account with this email already exists.');
      if (resp.status === 404) throw new Error('Authentication service endpoint not found. Please verify the server is running.');
      if (resp.status === 422) throw new Error('Please check the information you entered.');
      if (resp.status >= 500) throw new Error('Server error. Please try again.');
      throw new Error(data.detail || 'Login failed. Please try again.');
    }
    setToken(data.access_token);
    // Fetch user profile
    const meResp = await fetch(`${API_BASE_URL}/api/auth/me`, {
      headers: { Authorization: `Bearer ${data.access_token}` },
    });
    if (meResp.ok) {
      const me = await meResp.json();
      setUser(me);
    }
    return data;
  }, []);

  const signup = useCallback(async (name, email, password) => {
    let resp;
    try {
      resp = await fetch(`${API_BASE_URL}/api/auth/signup`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, email, password }),
      });
    } catch {
      throw new Error('Could not connect to the authentication service. Please check that the server is running.');
    }
    let data;
    try {
      data = await resp.json();
    } catch {
      throw new Error('Authentication service endpoint not found. Please verify the server is running on the correct port.');
    }
    if (!resp.ok) {
      if (resp.status === 401) throw new Error('Invalid email or password.');
      if (resp.status === 409) throw new Error('An account with this email already exists.');
      if (resp.status === 404) throw new Error('Authentication service endpoint not found. Please verify the server is running.');
      if (resp.status === 422) throw new Error('Please check the information you entered.');
      if (resp.status >= 500) throw new Error('Server error. Please try again.');
      throw new Error(data.detail || 'Signup failed. Please try again.');
    }
    setToken(data.access_token);
    // Fetch user profile
    const meResp = await fetch(`${API_BASE_URL}/api/auth/me`, {
      headers: { Authorization: `Bearer ${data.access_token}` },
    });
    if (meResp.ok) {
      const me = await meResp.json();
      setUser(me);
    }
    return data;
  }, []);

  const logout = useCallback(async () => {
    // Try server-side logout (best-effort)
    if (token) {
      try {
        await fetch(`${API_BASE_URL}/api/auth/logout`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
        });
      } catch { /* ignore network errors on logout */ }
    }
    setToken(null);
    setUser(null);
  }, [token]);

  /** Return the current bearer token for use in API calls. */
  const getToken = useCallback(() => token, [token]);

  const value = {
    user,
    token,
    loading,
    isAuthenticated: !!user && !!token,
    login,
    signup,
    logout,
    getToken,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within an AuthProvider');
  return ctx;
}
