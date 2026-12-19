"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/hooks/useAuth";
import { formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { ReconciliationRun } from "@/types/api";

export default function ReconciliationPage() {
  const { token, activeOrgId } = useAuth();
  const [runs, setRuns] = useState<ReconciliationRun[]>([]);
  const [selectedRun, setSelectedRun] = useState<ReconciliationRun | null>(
    null
  );
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!token || !activeOrgId) return;
    setRuns(await api.listReconciliationRuns(token, activeOrgId));
  }, [token, activeOrgId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !token || !activeOrgId) return;
    setError(null);
    try {
      const run = await api.uploadReconciliationCsv(token, activeOrgId, file);
      setSelectedRun(run);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  };

  const inspectRun = async (runId: string) => {
    if (!token || !activeOrgId) return;
    setSelectedRun(await api.getReconciliationRun(token, activeOrgId, runId));
  };

  return (
    <AppShell>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Finance Reconciliation
          </h1>
          <p className="text-sm text-muted-foreground">
            Upload a gateway settlement CSV to automatically spot missing payouts, duplicates, and amount differences.
          </p>
        </div>
        <label className="inline-flex h-9 cursor-pointer items-center justify-center rounded-md bg-primary px-4 text-xs font-medium text-primary-foreground shadow hover:bg-primary/90">
          Upload Settlement CSV
          <input
            type="file"
            accept=".csv"
            onChange={handleUpload}
            className="hidden"
          />
        </label>
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-red-500/40 bg-destructive/20 p-3 text-xs text-red-400">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Reconciliation Runs</CardTitle>
          </CardHeader>
          <CardContent>
            {runs.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No CSV uploaded yet. Upload a file to compare against your transactions.
              </p>
            ) : (
              <ul className="space-y-2">
                {runs.map((r) => (
                  <li key={r.id}>
                    <button
                      onClick={() => inspectRun(r.id)}
                      className="w-full rounded-lg border border-border bg-background/60 p-3 text-left text-xs transition-colors hover:bg-secondary/60"
                    >
                      <div className="font-medium">{r.source_filename}</div>
                      <div className="mt-1 text-muted-foreground">
                        Matched: {r.matched_count} · Exceptions:{" "}
                        {r.exception_count}
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-sm">
              {selectedRun
                ? `Results — ${selectedRun.source_filename}`
                : "Select a reconciliation run"}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {selectedRun?.items && (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Transaction</TableHead>
                    <TableHead>Result</TableHead>
                    <TableHead>Your App</TableHead>
                    <TableHead>Gateway CSV</TableHead>
                    <TableHead>Difference</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {selectedRun.items.map((item) => (
                    <TableRow key={item.id}>
                      <TableCell className="font-mono text-xs">
                        <div>{item.external_transaction_id}</div>
                        {item.ai_explanation && (
                          <div className="mt-1 font-sans text-[11px] text-muted-foreground">
                            {item.ai_explanation}
                          </div>
                        )}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={
                            item.classification === "MATCHED"
                              ? "success"
                              : "warning"
                          }
                        >
                          {item.classification}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {formatMoney(item.internal_amount, item.currency)}
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {formatMoney(item.settlement_amount, item.currency)}
                      </TableCell>
                      <TableCell className="font-medium">
                        {formatMoney(item.discrepancy_amount, item.currency)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
