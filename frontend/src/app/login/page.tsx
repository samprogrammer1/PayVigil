"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ShieldCheck } from "lucide-react";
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
import { APP_NAME, APP_SHORT_NAME } from "@/lib/brand";
import { api } from "@/services/api";

type AuthMode = "login" | "register" | "forgot" | "reset" | "invite";

export default function LoginPage() {
  const router = useRouter();
  const { loginWithToken } = useAuth();
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [actionToken, setActionToken] = useState("");
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [info, setInfo] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const invite = params.get("invite_token");
    const reset = params.get("reset_token");
    if (invite) {
      setActionToken(invite);
      setMode("invite");
    } else if (reset) {
      setActionToken(reset);
      setMode("reset");
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setSubmitting(true);
    try {
      if (mfaToken) {
        const tokens = await api.verify2faLogin(mfaToken, totpCode.trim());
        await loginWithToken(tokens.access_token);
        router.push("/dashboard");
        return;
      }

      if (mode === "forgot") {
        const res = await api.forgotPassword(email);
        if (res.dev_reset_token) {
          setActionToken(res.dev_reset_token);
          setMode("reset");
          setInfo("Reset token generated (dev mode). Enter your new password below.");
        } else {
          setInfo("If the account exists, a password reset email has been sent.");
        }
        return;
      }

      if (mode === "reset") {
        await api.resetPassword(actionToken, password);
        setPassword("");
        setMode("login");
        setInfo("Password updated! Sign in with your new password.");
        return;
      }

      if (mode === "invite") {
        const tokens = await api.acceptInvite(actionToken, fullName, password);
        await loginWithToken(tokens.access_token);
        router.push("/dashboard");
        return;
      }

      if (mode === "register") {
        await api.register(email, password, fullName);
      }
      const tokens = await api.login(email, password);
      if (tokens.requires_2fa && tokens.mfa_token) {
        setMfaToken(tokens.mfa_token);
        setTotpCode("");
        return;
      }
      await loginWithToken(tokens.access_token);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background p-6">
      <div className="mb-4 flex w-full max-w-md items-center justify-between animate-fade-in-up">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Home
        </Link>
        <ThemeToggle iconOnly />
      </div>

      <Card className="w-full max-w-md animate-fade-in-up">
        <CardHeader>
          <CardTitle className="text-2xl">
            {mfaToken
              ? "Two-Factor Verification"
              : mode === "invite"
                ? "Accept Workspace Invite"
                : mode === "forgot"
                  ? "Reset Password"
                  : mode === "reset"
                    ? "Set New Password"
                    : APP_NAME}
          </CardTitle>
          <CardDescription>
            {mfaToken
              ? "Enter the 6-digit code from your authenticator app to access your payment audit workspace."
              : mode === "invite"
                ? "Complete your profile to join the invited organization."
                : mode === "forgot"
                  ? "Enter your email to receive a password reset link."
                  : mode === "reset"
                    ? `Choose a new password for your ${APP_SHORT_NAME} account.`
                    : mode === "login"
                      ? "Sign in to your workspace"
                      : "Create your developer or finance account"}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <div className="mb-4 rounded-md border border-destructive/40 bg-destructive/15 p-3 text-xs text-destructive">
              {error}
            </div>
          )}
          {info && (
            <div className="mb-4 rounded-md border border-primary/30 bg-primary/10 p-3 text-xs text-foreground">
              {info}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mfaToken ? (
              <div className="space-y-1.5">
                <label className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                  <ShieldCheck className="h-3.5 w-3.5 text-primary" />
                  Authenticator 6-Digit Code
                </label>
                <Input
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  required
                  maxLength={6}
                  placeholder="000000"
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, ""))}
                  className="text-center font-mono text-lg tracking-[0.35em]"
                />
              </div>
            ) : (
              <>
                {(mode === "register" || mode === "invite") && (
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-muted-foreground">
                      Full Name
                    </label>
                    <Input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                    />
                  </div>
                )}

                {(mode === "login" || mode === "register" || mode === "forgot") && (
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-muted-foreground">
                      Email
                    </label>
                    <Input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                    />
                  </div>
                )}

                {(mode === "login" ||
                  mode === "register" ||
                  mode === "reset" ||
                  mode === "invite") && (
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <label className="text-xs font-medium text-muted-foreground">
                        {mode === "reset" ? "New Password" : "Password"}
                      </label>
                      {mode === "login" && (
                        <button
                          type="button"
                          onClick={() => {
                            setMode("forgot");
                            setError(null);
                            setInfo(null);
                          }}
                          className="text-[11px] text-primary hover:underline"
                        >
                          Forgot password?
                        </button>
                      )}
                    </div>
                    <Input
                      type="password"
                      required
                      minLength={8}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                    />
                  </div>
                )}
              </>
            )}

            <Button type="submit" disabled={submitting} className="w-full">
              {submitting
                ? "Please wait..."
                : mfaToken
                  ? "Verify & Sign In"
                  : mode === "forgot"
                    ? "Send Reset Link"
                    : mode === "reset"
                      ? "Update Password"
                      : mode === "invite"
                        ? "Accept & Join Workspace"
                        : mode === "login"
                          ? "Sign In"
                          : "Create Account"}
            </Button>
          </form>

          {mfaToken ? (
            <Button
              variant="ghost"
              onClick={() => {
                setMfaToken(null);
                setTotpCode("");
                setError(null);
              }}
              className="mt-4 w-full text-xs text-muted-foreground"
            >
              Use a different account
            </Button>
          ) : (
            <Button
              variant="ghost"
              onClick={() => {
                setMode(mode === "login" ? "register" : "login");
                setError(null);
                setInfo(null);
              }}
              className="mt-4 w-full text-xs text-muted-foreground"
            >
              {mode === "login"
                ? "Need an account? Register"
                : "Back to Sign In"}
            </Button>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
