"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ChevronLeft, ChevronRight, Search, X } from "lucide-react";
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
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/hooks/useAuth";
import { formatDateTime, formatMoney } from "@/lib/utils";
import { api } from "@/services/api";
import type { Transaction, TransactionDetail } from "@/types/api";

const PAGE_SIZE = 8;

export default function TransactionsPage() {
  const router = useRouter();
  const { token, activeOrgId } = useAuth();
  const [items, setItems] = useState<Transaction[]>([]);
  const [search, setSearch] = useState("");
  const [gatewayFilter, setGatewayFilter] = useState("ALL");
  const [mismatchOnly, setMismatchOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<TransactionDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const load = useCallback(async () => {
    if (!token || !activeOrgId) return;
    const res = await api.listTransactions(token, activeOrgId, false);
    setItems(res.items);
  }, [token, activeOrgId]);

  useEffect(() => {
    load();
  }, [load]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter((txn) => {
      if (mismatchOnly && !txn.has_status_mismatch) return false;
      if (gatewayFilter !== "ALL" && txn.gateway !== gatewayFilter) return false;
      if (
        q &&
        !txn.external_transaction_id.toLowerCase().includes(q) &&
        !(txn.gateway_reference ?? "").toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [items, search, gatewayFilter, mismatchOnly]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const paginated = filtered.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE
  );

  const openLogs = async (txnId: string) => {
    if (!token || !activeOrgId) return;
    setLoadingDetail(true);
    try {
      const detail = await api.getTransactionDetail(token, activeOrgId, txnId);
      setSelected(detail);
    } finally {
      setLoadingDetail(false);
    }
  };

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight">Transactions</h1>
        <p className="text-sm text-muted-foreground">
          Search, filter, and inspect gateway vs app statuses, event timelines, and webhook logs.
        </p>
      </div>

      {/* Search & Filters Bar */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            type="text"
            placeholder="Search by Transaction ID or Gateway Reference..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="pl-9 text-xs"
          />
        </div>
        <select
          value={gatewayFilter}
          onChange={(e) => {
            setGatewayFilter(e.target.value);
            setPage(1);
          }}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs text-foreground"
        >
          <option value="ALL">All Gateways</option>
          <option value="PAYU">PAYU</option>
          <option value="RAZORPAY">RAZORPAY</option>
          <option value="STRIPE">STRIPE</option>
          <option value="SIMULATED">SIMULATED</option>
        </select>
        <label className="flex items-center gap-2 rounded-md border border-input bg-background px-3 py-2 text-xs text-muted-foreground">
          <input
            type="checkbox"
            checked={mismatchOnly}
            onChange={(e) => {
              setMismatchOnly(e.target.checked);
              setPage(1);
            }}
            className="rounded border-input bg-background"
          />
          Mismatches only
        </label>
      </div>

      <Card>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Transaction ID</TableHead>
              <TableHead>Gateway</TableHead>
              <TableHead>Amount</TableHead>
              <TableHead>Gateway Says</TableHead>
              <TableHead>Your App Says</TableHead>
              <TableHead>Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {paginated.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={6}
                  className="text-center text-muted-foreground"
                >
                  No matching transactions found.
                </TableCell>
              </TableRow>
            ) : (
              paginated.map((txn) => (
                <TableRow key={txn.id}>
                  <TableCell className="font-mono text-xs font-medium">
                    <div>{txn.external_transaction_id}</div>
                    <div className="text-[11px] font-normal text-muted-foreground">
                      {formatDateTime(txn.created_at)}
                    </div>
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {txn.gateway}
                  </TableCell>
                  <TableCell className="font-medium">
                    {formatMoney(txn.amount, txn.currency)}
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline">{txn.gateway_status}</Badge>
                  </TableCell>
                  <TableCell>
                    <Badge
                      variant={
                        txn.has_status_mismatch ? "warning" : "success"
                      }
                    >
                      {txn.has_status_mismatch
                        ? `${txn.internal_status} (Mismatch)`
                        : txn.internal_status}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-1.5">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => openLogs(txn.external_transaction_id)}
                      >
                        Logs & Timeline
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          router.push(
                            `/investigations?txn=${encodeURIComponent(
                              txn.external_transaction_id
                            )}`
                          )
                        }
                      >
                        Investigate AI
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>

        {/* Pagination Footer */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-4 py-3 text-xs text-muted-foreground">
          <span>
            Showing {filtered.length === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1}
            –{Math.min(currentPage * PAGE_SIZE, filtered.length)} of{" "}
            {filtered.length} transactions
          </span>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={currentPage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Prev
            </Button>
            <span>
              Page {currentPage} of {totalPages}
            </span>
            <Button
              size="sm"
              variant="outline"
              disabled={currentPage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next
              <ChevronRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      </Card>

      {(loadingDetail || selected) && (
        <Card className="mt-6">
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">
                {loadingDetail
                  ? "Loading transaction logs..."
                  : `Logs & Timeline — ${selected?.external_transaction_id}`}
              </CardTitle>
              {selected && (
                <CardDescription>
                  {selected.has_status_mismatch
                    ? `Attention: ${selected.gateway} reports ${selected.gateway_status}, while your app shows ${selected.internal_status}.`
                    : `Healthy: Both ${selected.gateway} and your app agree on ${selected.internal_status}.`}
                </CardDescription>
              )}
            </div>
            <Button
              size="icon"
              variant="ghost"
              onClick={() => setSelected(null)}
              aria-label="Close logs panel"
            >
              <X className="h-4 w-4" />
            </Button>
          </CardHeader>

          {selected && (
            <CardContent className="grid gap-6 md:grid-cols-2">
              <div>
                <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Payment Events ({selected.events.length})
                </h4>
                {selected.events.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No payment lifecycle events recorded yet.
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {selected.events.map((ev) => (
                      <li
                        key={ev.id}
                        className="rounded-lg border border-border bg-background/60 p-3 text-xs"
                      >
                        <div className="flex items-center justify-between font-medium">
                          <span>{ev.event_type}</span>
                          <span className="text-muted-foreground">
                            {formatDateTime(ev.occurred_at)}
                          </span>
                        </div>
                        <div className="mt-1 font-mono text-[11px] text-muted-foreground">
                          Event ID: {ev.event_id}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div>
                <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Webhook Delivery Logs ({selected.webhook_deliveries.length})
                </h4>
                {selected.webhook_deliveries.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No webhook deliveries received for this transaction.
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {selected.webhook_deliveries.map((wh) => (
                      <li
                        key={wh.id}
                        className="rounded-lg border border-border bg-background/60 p-3 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-medium">
                            {wh.event_id}
                          </span>
                          <Badge
                            variant={
                              wh.processing_status === "PROCESSED"
                                ? "success"
                                : "warning"
                            }
                          >
                            {wh.processing_status}
                          </Badge>
                        </div>
                        <div className="mt-1 text-muted-foreground">
                          Signature: {wh.signature_valid ? "Valid" : "Invalid"} ·{" "}
                          {formatDateTime(wh.received_at)}
                        </div>
                        {wh.error_message && (
                          <div className="mt-1 text-red-400">
                            Error: {wh.error_message}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </CardContent>
          )}
        </Card>
      )}
    </AppShell>
  );
}
