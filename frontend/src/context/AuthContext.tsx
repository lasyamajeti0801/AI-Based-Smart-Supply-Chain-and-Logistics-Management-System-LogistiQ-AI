import { createContext, useContext, useState, type ReactNode } from "react";
import { apiClient } from "../services/api";
import type { AuthTokens, UserProfile } from "../types/auth";

interface AuthContextValue {
  user: UserProfile | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<UserProfile>;
  logout: () => void;
  setSession: (user: UserProfile, tokens: AuthTokens) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function readStoredUser(): UserProfile | null {
  const raw = localStorage.getItem("logistiq_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserProfile;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(readStoredUser);

  const setSession = (nextUser: UserProfile, tokens: AuthTokens) => {
    localStorage.setItem("logistiq_access_token", tokens.access);
    localStorage.setItem("logistiq_refresh_token", tokens.refresh);
    localStorage.setItem("logistiq_user", JSON.stringify(nextUser));
    setUser(nextUser);
  };

  const login = async (email: string, password: string): Promise<UserProfile> => {
    const { data } = await apiClient.post<{ user: UserProfile; tokens: AuthTokens }>("/auth/login/", {
      email,
      password,
    });
    setSession(data.user, data.tokens);
    return data.user;
  };

  const logout = () => {
    const refresh = localStorage.getItem("logistiq_refresh_token");
    if (refresh) {
      apiClient.post("/auth/logout/", { refresh }).catch(() => undefined);
    }
    localStorage.removeItem("logistiq_access_token");
    localStorage.removeItem("logistiq_refresh_token");
    localStorage.removeItem("logistiq_user");
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, isAuthenticated: Boolean(user), login, logout, setSession }}>
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
