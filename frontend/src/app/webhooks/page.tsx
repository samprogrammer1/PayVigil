"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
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
import { formatDateTime } from "@/lib/utils";
import { api } from "@/services/api";
import type { WebhookDelivery } from "@/types/api";

const PAGE_SIZE = 8;

export default function WebhooksPage() {
  const { token, activeOrgId } = useAuth();
  const [events, setEvents] = useState<WebhookDelivery[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [page, setPage] = useState(1);
  const [simTxnId, setSimTxnId] = useState("TXN_SIM_1001");
  const [simStatus, setSimStatus] = useState("SUCCESS");

  const load = useCallback(async () => {
    if (!token || !activeOrgId) return;
    setEvents(await api.listWebhooks(token, activeOrgId));
  }, [token, activeOrgId]);

  useEffect(() => {
    load();
  }, [load]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return events.filter((ev) => {
      if (statusFilter !== "ALL" && ev.processing_status !== statusFilter) {
        return false;
      }
      if (
        q &&
        !ev.event_id.toLowerCase().includes(q) &&
        !(ev.external_transaction_id ?? "").toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [events, search, statusFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const paginated = filtered.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE
  );

  const handleSimulate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !activeOrgId) return;
    await api.simulateWebhook(token, activeOrgId, {
      transaction_id: simTxnId,
      gateway: "SIMULATED",
      gateway_status: simStatus,
      amount: "1500.00",
      currency: "INR",
    });
    await load();
  };

  return (
    <AppShell>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Webhook Monitor</h1>
          <p className="text-sm text-muted-foreground">
            Track incoming gateway webhooks, signature verification, and duplicates.
          </p>
        </div>

        <form
          onSubmit={handleSimulate}
          className="flex w-full flex-wrap items-center gap-2 sm:w-auto"
        >
          <Input
            type="text"
            value={simTxnId}
            onChange={(e) => setSimTxnId(e.target.value)}
            className="w-full text-xs sm:w-44"
          />
          <select
            value={simStatus}
            onChange={(e) => setSimStatus(e.target.value)}
            className="h-9 flex-1 rounded-md border border-input bg-background px-2.5 text-xs text-foreground sm:flex-none"
          >
            <option value="SUCCESS">SUCCESS</option>
            <option value="FAILED">FAILED</option>
          </select>
          <Button type="submit" size="sm" className="w-full sm:w-auto">
            Simulate Webhook
          </Button>
        </form>
      </div>

      {/* Search & Status Filter */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            type="text"
            placeholder="Search by Event ID or Transaction ID..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="pl-9 text-xs"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs text-foreground"
        >
          <option value="ALL">All Statuses</option>
          <option value="PROCESSED">PROCESSED</option>
          <option value="DUPLICATE">DUPLICATE</option>
          <option value="REJECTED">REJECTED</option>
        </select>
      </div>

      <Card>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Event ID</TableHead>
              <TableHead>Transaction</TableHead>
              <TableHead>Gateway</TableHead>
              <TableHead>Signature</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Received</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {paginated.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={6}
                  className="text-center text-muted-foreground"
                >
                  No matching webhook deliveries found.
                </TableCell>
              </TableRow>
            ) : (
              paginated.map((ev) => (
                <TableRow key={ev.id}>
                  <TableCell className="font-mono text-xs">
                    {ev.event_id}
                  </TableCell>
                  <TableCell className="font-mono text-xs text-muted-foreground">
                    {ev.external_transaction_id ?? "-"}
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {ev.gateway}
                  </TableCell>
                  <TableCell>
                    <Badge
                      variant={ev.signature_valid ? "success" : "destructive"}
                    >
                      {ev.signature_valid ? "Valid" : "Invalid"}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    <Badge variant="secondary">{ev.processing_status}</Badge>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">
                    {formatDateTime(ev.received_at)}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-4 py-3 text-xs text-muted-foreground">
          <span>
            Showing {filtered.length === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1}
            –{Math.min(currentPage * PAGE_SIZE, filtered.length)} of{" "}
            {filtered.length} deliveries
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
    </AppShell>
  );
}
