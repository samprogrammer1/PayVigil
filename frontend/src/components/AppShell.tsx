"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BookOpen,
  Bot,
  ChevronRight,
  FileSpreadsheet,
  Home,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Users,
  Webhook,
  X,
} from "lucide-react";
import { FloatingChatbot } from "@/components/FloatingChatbot";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/hooks/useAuth";
import { APP_INITIAL, APP_NAME, APP_SHORT_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";
import { api } from "@/services/api";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/transactions", label: "Transactions", icon: Activity },
  { href: "/webhooks", label: "Webhooks", icon: Webhook },
  { href: "/investigations", label: "AI Investigations", icon: Bot },
  { href: "/reconciliation", label: "Reconciliation", icon: FileSpreadsheet },
  { href: "/knowledge-base", label: "Knowledge Base", icon: BookOpen },
  { href: "/integrations", label: "Integrations & Keys", icon: KeyRound },
  { href: "/team", label: "Team & Audit Logs", icon: Users },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    token,
    user,
    organizations,
    activeOrgId,
    activeOrg,
    setActiveOrgId,
    refreshOrganizations,
    logout,
    loading,
  } = useAuth();
  const [newOrgName, setNewOrgName] = useState("");
  const [creatingOrg, setCreatingOrg] = useState(false);
  const [showCreateOrg, setShowCreateOrg] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-muted-foreground">
        Loading {APP_NAME}...
      </div>
    );
  }

  if (!token) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-background p-4 sm:p-6">
        <Card className="w-full max-w-md text-center">
          <CardHeader>
            <CardTitle className="text-2xl">{APP_NAME}</CardTitle>
            <CardDescription>
              Sign in or create an account to access your payment intelligence workspace.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link href="/login">
              <Button className="w-full">Go to Sign In</Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  const handleCreateOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOrgName.trim() || !token) return;
    setCreatingOrg(true);
    try {
      const created = await api.createOrganization(token, newOrgName.trim());
      setNewOrgName("");
      setShowCreateOrg(false);
      await refreshOrganizations();
      setActiveOrgId(created.id);
    } finally {
      setCreatingOrg(false);
    }
  };

  const userInitials = (user?.full_name || user?.email || "U")
    .split(/\s+/)
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const sidebarContent = (
    <>
      <div className="mb-5 flex items-center gap-2.5 px-1">
        <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary font-mono text-sm font-bold text-primary-foreground">
          {APP_INITIAL}
        </div>
        <div>
          <div className="text-sm font-semibold tracking-tight">{APP_NAME}</div>
          <div className="text-[11px] text-muted-foreground">
            Payment Intelligence
          </div>
        </div>
      </div>

      {/* Clean Organization Switcher */}
      <div className="mb-4 rounded-lg border border-border bg-secondary/40 p-2.5">
        <div className="mb-1.5 flex items-center justify-between">
          <span className="font-mono text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
            Workspace
          </span>
          <button
            type="button"
            onClick={() => setShowCreateOrg((prev) => !prev)}
            className="inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[11px] font-medium text-primary transition-colors hover:bg-primary/10"
          >
            <Plus className="h-3 w-3" />
            {showCreateOrg ? "Cancel" : "New"}
          </button>
        </div>

        {organizations.length > 0 ? (
          <select
            value={activeOrgId ?? ""}
            onChange={(e) => setActiveOrgId(e.target.value)}
            className="h-8 w-full rounded-md border border-border bg-background px-2.5 text-xs font-medium text-foreground focus:outline-none focus:ring-1 focus:ring-primary"
          >
            {organizations.map((org) => (
              <option key={org.id} value={org.id}>
                {org.name} · {org.role}
              </option>
            ))}
          </select>
        ) : (
          <p className="text-xs text-primary">Create your first workspace below</p>
        )}

        {(showCreateOrg || organizations.length === 0) && (
          <form onSubmit={handleCreateOrg} className="mt-2 flex gap-1.5">
            <Input
              type="text"
              placeholder="Workspace name..."
              value={newOrgName}
              onChange={(e) => setNewOrgName(e.target.value)}
              className="h-8 text-xs"
            />
            <Button
              type="submit"
              size="sm"
              disabled={creatingOrg}
              className="h-8 shrink-0 px-2.5 text-xs"
            >
              Add
            </Button>
          </form>
        )}
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileMenuOpen(false)}
              className={cn(
                "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-all duration-200 ease-out",
                active
                  ? "bg-primary/10 font-medium text-primary shadow-xs"
                  : "text-muted-foreground hover:translate-x-0.5 hover:bg-secondary/70 hover:text-foreground"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {item.label}
            </Link>
          );
        })}
      </nav>

      {/* User Profile + Sign Out */}
      <div className="mt-4 space-y-2 border-t border-border pt-3">
        {user && (
          <Link
            href="/team"
            onClick={() => setMobileMenuOpen(false)}
            className="flex items-center gap-2.5 rounded-md px-2 py-1.5 transition-colors hover:bg-secondary/70"
            title="Account & 2FA Security"
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary/15 font-mono text-xs font-semibold text-primary">
              {userInitials}
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-xs font-medium text-foreground">
                {user.full_name}
              </div>
              <div className="truncate text-[11px] text-muted-foreground">
                {user.email}
              </div>
            </div>
          </Link>
        )}

        <div className="flex items-center justify-between gap-2">
          <Button
            variant="ghost"
            onClick={() => {
              logout();
              router.push("/login");
            }}
            className="flex-1 justify-start gap-2 text-muted-foreground hover:text-red-500"
          >
            <LogOut className="h-4 w-4" />
            Sign Out
          </Button>
          <ThemeToggle iconOnly />
        </div>
      </div>
    </>
  );

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground md:flex-row">
      {/* Mobile Header */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-border bg-card/95 px-4 py-3 backdrop-blur md:hidden">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-foreground">
            {APP_INITIAL}
          </div>
          <span className="text-sm font-semibold">{APP_NAME}</span>
        </div>
        <div className="flex items-center gap-2">
          <ThemeToggle iconOnly />
          <Button
            type="button"
            variant="outline"
            size="icon"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-label="Toggle navigation menu"
            className="h-9 w-9"
          >
            {mobileMenuOpen ? (
              <X className="h-4 w-4" />
            ) : (
              <Menu className="h-4 w-4" />
            )}
          </Button>
        </div>
      </header>

      {/* Mobile Drawer with smooth slide transition */}
      <div
        className={cn(
          "fixed inset-0 z-40 bg-black/50 transition-opacity duration-200 md:hidden",
          mobileMenuOpen
            ? "pointer-events-auto opacity-100"
            : "pointer-events-none opacity-0"
        )}
        onClick={() => setMobileMenuOpen(false)}
      >
        <aside
          className={cn(
            "flex h-full w-72 flex-col overflow-y-auto border-r border-border bg-card p-4 shadow-xl transition-transform duration-200 ease-out",
            mobileMenuOpen ? "translate-x-0" : "-translate-x-full"
          )}
          onClick={(e) => e.stopPropagation()}
        >
          {sidebarContent}
        </aside>
      </div>

      {/* Desktop Sticky Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-border bg-card/60 p-4 md:sticky md:top-0 md:flex md:h-screen">
        {sidebarContent}
      </aside>

      {/* Main Content */}
      <main className="min-w-0 flex-1 overflow-x-hidden p-4 sm:p-6 md:p-8">
        <div key={pathname} className="mx-auto max-w-7xl animate-stagger">
          <nav
            aria-label="Breadcrumb"
            className="mb-4 flex items-center gap-1.5 text-xs text-muted-foreground"
          >
            <Link
              href="/"
              className="inline-flex items-center gap-1 transition-colors hover:text-foreground"
            >
              <Home className="h-3.5 w-3.5" />
              <span>{APP_SHORT_NAME}</span>
            </Link>
            {activeOrg && (
              <>
                <ChevronRight className="h-3.5 w-3.5 shrink-0 opacity-60" />
                <Link
                  href="/dashboard"
                  className="max-w-[160px] truncate font-mono text-[11px] transition-colors hover:text-foreground"
                >
                  {activeOrg.name}
                </Link>
              </>
            )}
            <ChevronRight className="h-3.5 w-3.5 shrink-0 opacity-60" />
            <span className="font-medium text-foreground">
              {NAV_ITEMS.find((item) => item.href === pathname)?.label ??
                (pathname
                  .split("/")
                  .filter(Boolean)
                  .map((s) => s.charAt(0).toUpperCase() + s.slice(1))
                  .join(" / ") ||
                  "Dashboard")}
            </span>
          </nav>
          {children}
        </div>
      </main>
      <FloatingChatbot />
    </div>
  );
}
