"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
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
import type { ChatResponse, DocumentRecord } from "@/types/api";

export default function KnowledgeBasePage() {
  const { token, activeOrgId } = useAuth();
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [docType, setDocType] = useState("payment_runbook");
  const [query, setQuery] = useState("");
  const [chatResp, setChatResp] = useState<ChatResponse | null>(null);

  const load = useCallback(async () => {
    if (!token || !activeOrgId) return;
    setDocs(await api.listDocuments(token, activeOrgId));
  }, [token, activeOrgId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !token || !activeOrgId) return;
    await api.uploadDocument(token, activeOrgId, file, docType);
    await load();
  };

  const handleChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !activeOrgId || !query.trim()) return;
    setChatResp(await api.aiChat(token, activeOrgId, query.trim()));
  };

  return (
    <AppShell>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Knowledge Base & RAG Chat
          </h1>
          <p className="text-sm text-muted-foreground">
            Index payment runbooks in Qdrant with strict organization isolation.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            className="h-9 rounded-md border border-input bg-background px-2.5 text-xs text-foreground"
          >
            <option value="payment_runbook">Payment Runbook</option>
            <option value="incident_knowledge">Incident Knowledge</option>
            <option value="finance_policy">Finance Policy</option>
          </select>
          <label className="inline-flex h-9 cursor-pointer items-center justify-center rounded-md bg-primary px-4 text-xs font-medium text-primary-foreground shadow hover:bg-primary/90">
            Upload Document
            <input
              type="file"
              accept=".txt,.md,.csv,.json,.log"
              onChange={handleUpload}
              className="hidden"
            />
          </label>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Indexed Documents ({docs.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2">
              {docs.map((d) => (
                <li
                  key={d.id}
                  className="flex items-center justify-between rounded-lg border border-border bg-background/60 p-3 text-xs"
                >
                  <div>
                    <div className="font-medium">{d.title}</div>
                    <div className="text-muted-foreground">
                      {d.document_type} · {d.chunk_count} chunk(s)
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Ask Knowledge Base</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleChat} className="flex gap-2">
              <Input
                type="text"
                placeholder="Ask about webhook failures, runbooks..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="flex-1 text-xs"
              />
              <Button type="submit" size="sm">
                Ask
              </Button>
            </form>

            {chatResp && (
              <div className="mt-4 space-y-3 rounded-lg border border-border bg-background/60 p-4 text-xs">
                <p>{chatResp.answer}</p>
                {chatResp.sources.length > 0 && (
                  <div>
                    <div className="font-semibold text-muted-foreground">
                      Sources:
                    </div>
                    <ul className="mt-1 space-y-1 text-muted-foreground">
                      {chatResp.sources.map((s, idx) => (
                        <li key={idx}>
                          {s.source} (chunk {s.chunk_index}, score {s.score})
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
