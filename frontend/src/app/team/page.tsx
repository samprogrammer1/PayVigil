"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, Copy, ShieldCheck } from "lucide-react";
import QRCode from "qrcode";
import { AppShell } from "@/components/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/hooks/useAuth";
import { formatDateTime } from "@/lib/utils";
import { api } from "@/services/api";
import type { AuditLogEntry } from "@/types/api";

export default function TeamAndAuditPage() {
  const { token, activeOrgId } = useAuth();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("developer");
  const [message, setMessage] = useState<string | null>(null);
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);

  // 2FA state
  const [totpEnabled, setTotpEnabled] = useState(false);
  const [setupData, setSetupData] = useState<{
    secret: string;
    otpauth_uri: string;
    qrDataUrl: string;
  } | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [twoFaMsg, setTwoFaMsg] = useState<string | null>(null);
  const [copiedSecret, setCopiedSecret] = useState(false);

  const loadData = useCallback(async () => {
    if (!token) return;
    try {
      const me = await api.getMe(token);
      setTotpEnabled(me.totp_enabled);
    } catch {
      // ignore
    }
    if (!activeOrgId) return;
    try {
      setLogs(await api.listAuditLogs(token, activeOrgId));
    } catch {
      setLogs([]);
    }
  }, [token, activeOrgId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !activeOrgId || !email.trim()) return;
    setMessage(null);
    try {
      await api.addMember(token, activeOrgId, email.trim(), role);
      setMessage(`Added ${email} as ${role}.`);
      setEmail("");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed to add member");
    }
  };

  const handleStart2faSetup = async () => {
    if (!token) return;
    setTwoFaMsg(null);
    try {
      const res = await api.setup2fa(token);
      const qrDataUrl = await QRCode.toDataURL(res.otpauth_uri, {
        width: 160,
        margin: 1,
      });
      setSetupData({ ...res, qrDataUrl });
      setTotpCode("");
    } catch (err) {
      setTwoFaMsg(err instanceof Error ? err.message : "Failed to start 2FA setup");
    }
  };

  const handleEnable2fa = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !totpCode.trim()) return;
    setTwoFaMsg(null);
    try {
      const res = await api.enable2fa(token, totpCode.trim());
      setTotpEnabled(res.totp_enabled);
      setSetupData(null);
      setTotpCode("");
      setTwoFaMsg("2FA is now active on your account.");
    } catch (err) {
      setTwoFaMsg(err instanceof Error ? err.message : "Invalid code");
    }
  };

  const handleDisable2fa = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !totpCode.trim()) return;
    setTwoFaMsg(null);
    try {
      const res = await api.disable2fa(token, totpCode.trim());
      setTotpEnabled(res.totp_enabled);
      setTotpCode("");
      setTwoFaMsg("2FA has been disabled.");
    } catch (err) {
      setTwoFaMsg(err instanceof Error ? err.message : "Invalid code");
    }
  };

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight">
          Team, Security &amp; Audit Logs
        </h1>
        <p className="text-sm text-muted-foreground">
          Manage organization RBAC members, enable Two-Factor Authentication (2FA), and review audit events.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Add Team Member</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAddMember} className="space-y-3">
              <Input
                type="email"
                required
                placeholder="colleague@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="text-xs"
              />
              <select
                value={role}
                onChange={(e) => setRole(e.target.value)}
                className="h-9 w-full rounded-md border border-input bg-background px-3 text-xs text-foreground"
              >
                <option value="admin">Admin</option>
                <option value="developer">Developer</option>
                <option value="finance_manager">Finance Manager</option>
                <option value="finance_analyst">Finance Analyst</option>
                <option value="viewer">Viewer</option>
              </select>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" size="sm">
                  Add Existing User
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    if (!token || !activeOrgId || !email.trim()) return;
                    setMessage(null);
                    try {
                      const res = await api.inviteMember(
                        token,
                        activeOrgId,
                        email.trim(),
                        role
                      );
                      setMessage(
                        res.dev_invite_token
                          ? `Invite link generated (dev mode): /login?invite_token=${res.dev_invite_token}`
                          : `Invitation email sent to ${res.email}.`
                      );
                      setEmail("");
                    } catch (err) {
                      setMessage(
                        err instanceof Error ? err.message : "Invite failed"
                      );
                    }
                  }}
                >
                  Send Email Invite
                </Button>
              </div>
              <p className="text-[11px] text-muted-foreground">
                Use <strong>Send Email Invite</strong> if your colleague hasn&apos;t registered yet.
              </p>
              {message && (
                <p className="break-all text-xs font-medium text-primary">{message}</p>
              )}
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <CardTitle className="flex items-center gap-2 text-sm">
              <ShieldCheck className="h-4 w-4 text-primary" />
              Two-Factor Authentication (2FA)
            </CardTitle>
            <Badge variant={totpEnabled ? "success" : "secondary"}>
              {totpEnabled ? "Enabled" : "Disabled"}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <p className="text-muted-foreground">
              Protect payment audit data with a 6-digit TOTP authenticator code
              (Google Authenticator, Authy, or 1Password).
            </p>

            {!totpEnabled && !setupData && (
              <Button size="sm" onClick={handleStart2faSetup}>
                Setup 2FA Authenticator
              </Button>
            )}

            {!totpEnabled && setupData && (
              <form onSubmit={handleEnable2fa} className="space-y-3 rounded-md border border-border bg-secondary/40 p-3">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                  <img
                    src={setupData.qrDataUrl}
                    alt="Scan with Google Authenticator or Authy"
                    className="h-32 w-32 shrink-0 rounded-md border border-border bg-white p-1"
                  />
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="font-medium text-foreground">
                      1. Scan this QR code (or enter key) in Google Authenticator / Authy:
                    </div>
                    <div className="flex items-center justify-between gap-2 rounded border border-border bg-background px-2.5 py-1.5 font-mono text-[11px]">
                      <span className="break-all">{setupData.secret}</span>
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard.writeText(setupData.secret);
                          setCopiedSecret(true);
                          setTimeout(() => setCopiedSecret(false), 1500);
                        }}
                        className="shrink-0 text-muted-foreground hover:text-foreground"
                        title="Copy secret"
                      >
                        {copiedSecret ? (
                          <Check className="h-3.5 w-3.5 text-[#1A7F5A]" />
                        ) : (
                          <Copy className="h-3.5 w-3.5" />
                        )}
                      </button>
                    </div>
                  </div>
                </div>
                <div className="space-y-1.5">
                  <div className="font-medium text-foreground">
                    2. Enter the 6-digit code shown in your Authenticator app:
                  </div>
                  <div className="flex gap-2">
                    <Input
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      required
                      placeholder="123456"
                      value={totpCode}
                      onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, ""))}
                      className="font-mono tracking-widest"
                    />
                    <Button type="submit" size="sm">
                      Activate 2FA
                    </Button>
                  </div>
                </div>
              </form>
            )}

            {totpEnabled && (
              <form onSubmit={handleDisable2fa} className="flex gap-2">
                <Input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  required
                  placeholder="Enter 6-digit code to disable"
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, ""))}
                  className="font-mono text-xs"
                />
                <Button type="submit" size="sm" variant="outline">
                  Disable 2FA
                </Button>
              </form>
            )}

            {twoFaMsg && (
              <p className="text-xs font-medium text-primary">{twoFaMsg}</p>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-sm">Recent Audit Logs</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2">
              {logs.length === 0 ? (
                <li className="text-xs text-muted-foreground">
                  No audit logs available (requires Owner/Admin/Finance Manager role).
                </li>
              ) : (
                logs.slice(0, 10).map((log) => (
                  <li
                    key={log.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-background/60 p-2.5 text-xs"
                  >
                    <div>
                      <div className="font-mono font-medium">{log.action}</div>
                      <div className="text-[11px] text-muted-foreground">
                        {log.resource_type}
                        {log.resource_id ? ` · ${log.resource_id}` : ""} ·{" "}
                        {formatDateTime(log.created_at)}
                      </div>
                    </div>
                    <Badge variant="secondary">{log.status}</Badge>
                  </li>
                ))
              )}
            </ul>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
