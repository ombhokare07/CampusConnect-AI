import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { ApiError, authApi, getStoredToken, setStoredToken } from "@/lib/api";
import type { User } from "@/types";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  isStaff: boolean;
  isAdminOrHod: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    department?: string;
    academic_year?: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }
    try {
      const me = await authApi.getMe();
      setUser(me);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setStoredToken(null);
        setUser(null);
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const handleUnauthorized = () => {
      setStoredToken(null);
      setUser(null);
      setIsLoading(false);
    };
    window.addEventListener("campusconnect:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("campusconnect:unauthorized", handleUnauthorized);
  }, []);

  const login = async (email: string, password: string) => {
    const res = await authApi.login(email, password);
    setStoredToken(res.access_token);
    setUser(res.user);
    return res.user;
  };

  const register = async (payload: {
    email: string;
    password: string;
    full_name: string;
    department?: string;
    academic_year?: string;
  }) => {
    await authApi.register(payload);
    await login(payload.email, payload.password);
  };

  const logout = async () => {
    try {
      if (getStoredToken()) {
        await authApi.logout();
      }
    } catch {
      // ignore network/token errors on logout
    } finally {
      setStoredToken(null);
      setUser(null);
    }
  };

  const role = user?.role;
  const isAdminOrHod = role === "admin" || role === "hod";
  const isStaff = isAdminOrHod || role === "faculty" || role === "moderator";

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: !!user,
        isStaff,
        isAdminOrHod,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
