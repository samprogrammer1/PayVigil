"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/hooks/useAuth";
import { api } from "@/services/api";
import type {
  InvestigationReport,
  ReconciliationRun,
  Transaction,
  WebhookDelivery,
} from "@/types/api";

export default function DashboardPage() {
  const { token, activeOrgId, activeOrg } = useAuth();
  const [txns, setTxns] = useState<Transaction[]>([]);
  const [webhooks, setWebhooks] = useState<WebhookDelivery[]>([]);
  const [investigations, setInvestigations] = useState<InvestigationReport[]>(
    []
  );
  const [runs, setRuns] = useState<ReconciliationRun[]>([]);

  useEffect(() => {
    if (!token || !activeOrgId) return;
    Promise.allSettled([
      api.listTransactions(token, activeOrgId),
      api.listWebhooks(token, activeOrgId),
      api.listInvestigations(token, activeOrgId),
      api.listReconciliationRuns(token, activeOrgId),
    ]).then(([t, w, i, r]) => {
      if (t.status === "fulfilled") setTxns(t.value.items);
      if (w.status === "fulfilled") setWebhooks(w.value);
      if (i.status === "fulfilled") setInvestigations(i.value);
      if (r.status === "fulfilled") setRuns(r.value);
    });
  }, [token, activeOrgId]);

  const mismatches = txns.filter((t) => t.has_status_mismatch).length;
  const failedWebhooks = webhooks.filter(
    (w) => w.processing_status === "REJECTED" || w.processing_status === "FAILED"
  ).length;
  const openExceptions = runs.reduce((acc, r) => acc + r.exception_count, 0);

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight">
          {activeOrg ? `${activeOrg.name} Overview` : "Dashboard"}
        </h1>
        <p className="text-sm text-muted-foreground">
          Monitor payment health, spot stuck orders, investigate failures with AI, and reconcile gateway payouts.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Tracked Payments"
          hint="Total transactions monitored"
          value={txns.length}
        />
        <StatCard
          label="Stuck / Mismatched"
          hint="Gateway vs your app differ"
          value={mismatches}
          highlight={mismatches > 0 ? "amber" : undefined}
        />
        <StatCard
          label="Webhook Errors"
          hint="Failed or invalid signatures"
          value={failedWebhooks}
          highlight={failedWebhooks > 0 ? "rose" : undefined}
        />
        <StatCard
          label="Settlement Exceptions"
          hint="Missing or mismatched payouts"
          value={openExceptions}
          highlight={openExceptions > 0 ? "amber" : undefined}
        />
      </div>

      {/* Payment Health & Volume Chart */}
      <Card className="mt-6">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">
            Payment Health & Volume Breakdown
          </CardTitle>
          <CardDescription>
            Live distribution across healthy, mismatched, and failed transactions
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {[
            {
              label: "Healthy / Matched",
              count: txns.filter(
                (t) => !t.has_status_mismatch && t.internal_status === "SUCCESS"
              ).length,
              color: "bg-emerald-500",
            },
            {
              label: "Stuck / Mismatched",
              count: mismatches,
              color: "bg-amber-500",
            },
            {
              label: "Failed",
              count: txns.filter((t) => t.gateway_status === "FAILED").length,
              color: "bg-red-500",
            },
          ].map((bar) => {
            const pct =
              txns.length > 0 ? Math.round((bar.count / txns.length) * 100) : 0;
            return (
              <div key={bar.label} className="space-y-1 text-xs">
                <div className="flex justify-between">
                  <span className="font-medium">{bar.label}</span>
                  <span className="text-muted-foreground">
                    {bar.count} ({pct}%)
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-secondary">
                  <div
                    className={`h-full ${bar.color} transition-all duration-500`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>

      <Card className="mt-6">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">How PayMind Helps Your Team</CardTitle>
          <CardDescription>
            Quick actions to monitor, investigate, and reconcile payments
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-lg border border-border bg-background/60 p-3">
            <div className="text-xs font-semibold">1. Spot Stuck Payments</div>
            <p className="mt-1 text-xs text-muted-foreground">
              See when a customer paid on PayU/Stripe but your app still shows Pending.
            </p>
            <Link href="/transactions" className="mt-2 inline-block">
              <Button size="sm" variant="secondary">
                View Transactions
              </Button>
            </Link>
          </div>
          <div className="rounded-lg border border-border bg-background/60 p-3">
            <div className="text-xs font-semibold">2. Investigate with AI</div>
            <p className="mt-1 text-xs text-muted-foreground">
              Get root-cause summaries backed by real event logs & webhook history.
            </p>
            <Link href="/investigations" className="mt-2 inline-block">
              <Button size="sm" variant="secondary">
                Open AI Investigator
              </Button>
            </Link>
          </div>
          <div className="rounded-lg border border-border bg-background/60 p-3">
            <div className="text-xs font-semibold">3. Match Settlement CSVs</div>
            <p className="mt-1 text-xs text-muted-foreground">
              Upload gateway payout CSVs to catch missing money or duplicate entries.
            </p>
            <Link href="/reconciliation" className="mt-2 inline-block">
              <Button size="sm" variant="secondary">
                Upload Settlement CSV
              </Button>
            </Link>
          </div>
        </CardContent>
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Recent AI Investigations</CardTitle>
          </CardHeader>
          <CardContent>
            {investigations.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No investigations run yet. Go to Transactions and click &quot;Investigate AI&quot;.
              </p>
            ) : (
              <ul className="space-y-2">
                {investigations.slice(0, 5).map((inv) => (
                  <li
                    key={inv.id}
                    className="rounded-lg border border-border bg-background/60 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between font-medium">
                      <span>{inv.external_transaction_id ?? "General Query"}</span>
                      <Badge variant="secondary">{inv.status}</Badge>
                    </div>
                    <p className="mt-1 line-clamp-2 text-muted-foreground">
                      {inv.summary}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Recent Reconciliation Runs</CardTitle>
          </CardHeader>
          <CardContent>
            {runs.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No settlement CSVs uploaded yet.
              </p>
            ) : (
              <ul className="space-y-2">
                {runs.slice(0, 5).map((run) => (
                  <li
                    key={run.id}
                    className="flex items-center justify-between rounded-lg border border-border bg-background/60 p-3 text-xs"
                  >
                    <div>
                      <div className="font-medium">{run.source_filename}</div>
                      <div className="text-muted-foreground">
                        Matched: {run.matched_count} · Exceptions:{" "}
                        {run.exception_count}
                      </div>
                    </div>
                    <Badge variant="outline">{run.status}</Badge>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}

function StatCard({
  label,
  hint,
  value,
  highlight,
}: {
  label: string;
  hint: string;
  value: number;
  highlight?: "amber" | "rose";
}) {
  const color =
    highlight === "rose"
      ? "text-red-500"
      : highlight === "amber"
        ? "text-amber-500"
        : "text-foreground";
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-xs font-medium text-muted-foreground">
          {label}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className={`text-2xl font-bold ${color}`}>{value}</div>
        <p className="mt-1 text-[11px] text-muted-foreground">{hint}</p>
      </CardContent>
    </Card>
  );
}
