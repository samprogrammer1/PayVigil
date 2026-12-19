"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { api } from "@/services/api";
import type { Organization } from "@/types/api";

interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  totp_enabled: boolean;
}

interface AuthContextValue {
  token: string | null;
  user: AuthUser | null;
  organizations: Organization[];
  activeOrgId: string | null;
  activeOrg: Organization | null;
  loading: boolean;
  setActiveOrgId: (id: string) => void;
  loginWithToken: (accessToken: string) => Promise<void>;
  refreshOrganizations: () => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [activeOrgId, setActiveOrgIdState] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshOrganizations = useCallback(
    async (overrideToken?: string) => {
      const activeToken = overrideToken ?? token;
      if (!activeToken) return;
      const [orgs, me] = await Promise.all([
        api.listOrganizations(activeToken),
        api.getMe(activeToken).catch(() => null),
      ]);
      if (me) setUser(me);
      setOrganizations(orgs);
      const savedOrg = localStorage.getItem("paymind_org_id");
      if (savedOrg && orgs.some((o) => o.id === savedOrg)) {
        setActiveOrgIdState(savedOrg);
      } else if (orgs.length > 0) {
        setActiveOrgIdState(orgs[0].id);
        localStorage.setItem("paymind_org_id", orgs[0].id);
      }
    },
    [token]
  );

  useEffect(() => {
    const stored = localStorage.getItem("paymind_token");
    if (!stored) {
      setLoading(false);
      return;
    }
    setToken(stored);
    refreshOrganizations(stored)
      .catch(() => {
        localStorage.removeItem("paymind_token");
        setToken(null);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, [refreshOrganizations]);

  const loginWithToken = async (accessToken: string) => {
    localStorage.setItem("paymind_token", accessToken);
    setToken(accessToken);
    await refreshOrganizations(accessToken);
  };

  const setActiveOrgId = (id: string) => {
    localStorage.setItem("paymind_org_id", id);
    setActiveOrgIdState(id);
  };

  const logout = () => {
    localStorage.removeItem("paymind_token");
    localStorage.removeItem("paymind_org_id");
    setToken(null);
    setUser(null);
    setOrganizations([]);
    setActiveOrgIdState(null);
  };

  const activeOrg =
    organizations.find((o) => o.id === activeOrgId) ?? null;

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        organizations,
        activeOrgId,
        activeOrg,
        loading,
        setActiveOrgId,
        loginWithToken,
        refreshOrganizations,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
