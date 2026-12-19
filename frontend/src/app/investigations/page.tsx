"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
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
import { api } from "@/services/api";
import type { InvestigationReport } from "@/types/api";

function InvestigationsInner() {
  const searchParams = useSearchParams();
  const { token, activeOrgId } = useAuth();
  const [reports, setReports] = useState<InvestigationReport[]>([]);
  const [query, setQuery] = useState(
    searchParams.get("txn")
      ? `Why does ${searchParams.get("txn")} have a status issue?`
      : ""
  );
  const [running, setRunning] = useState(false);

  const load = useCallback(async () => {
    if (!token || !activeOrgId) return;
    setReports(await api.listInvestigations(token, activeOrgId));
  }, [token, activeOrgId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !activeOrgId || !query.trim()) return;
    setRunning(true);
    try {
      await api.runInvestigation(
        token,
        activeOrgId,
        query.trim(),
        searchParams.get("txn") ?? undefined
      );
      setQuery("");
      await load();
    } finally {
      setRunning(false);
    }
  };

  const handleReview = async (
    id: string,
    decision: "APPROVED" | "REJECTED"
  ) => {
    if (!token || !activeOrgId) return;
    await api.reviewInvestigation(
      token,
      activeOrgId,
      id,
      decision,
      `Marked ${decision} from workspace`
    );
    await load();
  };

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight">AI Investigations</h1>
        <p className="text-sm text-muted-foreground">
          LangGraph evidence-based investigation separating confirmed facts from hypotheses.
        </p>
      </div>

      <form onSubmit={handleRun} className="mb-6 flex flex-col gap-2 sm:flex-row">
        <Input
          type="text"
          placeholder="e.g. Why is TXN1001 showing SUCCESS in PayU but PENDING internally?"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="flex-1"
        />
        <Button type="submit" disabled={running} className="w-full sm:w-auto">
          {running ? "Investigating..." : "Run Investigation"}
        </Button>
      </form>

      <div className="space-y-4">
        {reports.length === 0 ? (
          <Card>
            <CardContent className="p-6 text-sm text-muted-foreground">
              No investigations yet. Ask a question above to inspect a transaction.
            </CardContent>
          </Card>
        ) : (
          reports.map((rep) => (
            <Card key={rep.id}>
              <CardHeader className="pb-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-sm">{rep.query}</CardTitle>
                  <Badge variant="secondary">{rep.status}</Badge>
                </div>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">{rep.summary}</p>

                <div className="mt-4 grid gap-4 md:grid-cols-2">
                  <div>
                    <div className="text-xs font-semibold uppercase text-emerald-400">
                      Confirmed Facts
                    </div>
                    <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                      {rep.confirmed_facts_json.map((f, idx) => (
                        <li key={idx}>{f}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <div className="text-xs font-semibold uppercase text-amber-400">
                      Hypotheses & Next Steps
                    </div>
                    <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                      {rep.hypotheses_json.map((h, idx) => (
                        <li key={idx}>{h}</li>
                      ))}
                      {rep.recommended_steps_json.map((s, idx) => (
                        <li key={`s-${idx}`} className="text-foreground">
                          {s}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                {rep.status === "PENDING_REVIEW" && (
                  <div className="mt-4 flex gap-2">
                    <Button
                      size="sm"
                      onClick={() => handleReview(rep.id, "APPROVED")}
                    >
                      Approve Report
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => handleReview(rep.id, "REJECTED")}
                    >
                      Reject Report
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </AppShell>
  );
}

export default function InvestigationsPage() {
  return (
    <Suspense
      fallback={<div className="p-8 text-muted-foreground">Loading...</div>}
    >
      <InvestigationsInner />
    </Suspense>
  );
}
