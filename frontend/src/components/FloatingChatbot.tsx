"use client";

import React, { useState } from "react";
import {
  Bot,
  Maximize2,
  MessageSquare,
  Minimize2,
  Send,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/hooks/useAuth";
import { APP_NAME, APP_SHORT_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";
import { api } from "@/services/api";

interface ChatMsg {
  role: "user" | "assistant";
  text: string;
  checked?: string[];
}

const QUICK_PROMPTS = [
  "Show mismatched payments",
  "Check TXN1001 status",
  "Any reconciliation exceptions?",
];

export function FloatingChatbot() {
  const { token, activeOrgId, activeOrg } = useAuth();
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: "assistant",
      text: "Hi! Ask me about any transaction (e.g. TXN1001), mismatched payments, reconciliation exceptions, or runbooks.",
    },
  ]);

  if (!token || !activeOrgId) return null;

  const sendQuery = async (text: string) => {
    const q = text.trim();
    if (!q || loading) return;
    const history = messages.slice(-6).map((m) => ({
      role: m.role,
      text: m.text,
    }));
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setInput("");
    setLoading(true);
    try {
      const res = await api.aiAssistant(token, activeOrgId, q, history);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.answer,
          checked: res.data_checked,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text:
            err instanceof Error
              ? err.message
              : `Could not reach ${APP_SHORT_NAME} Assistant.`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className={cn(
        "fixed z-50 flex flex-col items-end",
        open && expanded ? "inset-4" : "bottom-5 right-5"
      )}
    >
      {/* Chat Popup */}
      <div
        className={cn(
          "flex flex-col overflow-hidden rounded-xl border border-border bg-card text-card-foreground shadow-2xl transition-all duration-200 origin-bottom-right",
          open
            ? expanded
              ? "h-full w-full scale-100 opacity-100 pointer-events-auto"
              : "mb-3 h-[540px] w-[420px] max-w-[calc(100vw-2rem)] max-h-[calc(100vh-6rem)] scale-100 opacity-100 pointer-events-auto"
            : "h-0 w-0 mb-0 border-0 scale-95 opacity-0 pointer-events-none"
        )}
      >
        <div className="flex items-center justify-between border-b border-border bg-secondary/40 px-4 py-3">
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-primary" />
            <div>
              <div className="text-xs font-semibold">{APP_NAME} Assistant</div>
              <div className="text-[11px] text-muted-foreground">
                {activeOrg?.name ?? "Workspace"} · Live Data + RAG
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={() => setExpanded((prev) => !prev)}
              className="h-7 w-7"
              title={expanded ? "Restore size" : "Full screen"}
              aria-label={expanded ? "Restore size" : "Full screen"}
            >
              {expanded ? (
                <Minimize2 className="h-3.5 w-3.5" />
              ) : (
                <Maximize2 className="h-3.5 w-3.5" />
              )}
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={() => {
                setOpen(false);
                setExpanded(false);
              }}
              className="h-7 w-7"
              aria-label="Close assistant"
            >
              <X className="h-4 w-4" />
            </Button>
          </div>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto p-4 text-xs sm:text-sm">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={cn(
                "flex flex-col",
                m.role === "user" ? "items-end" : "items-start"
              )}
            >
              <div
                className={cn(
                  "max-w-[85%] whitespace-pre-line rounded-lg px-3.5 py-2.5 leading-relaxed",
                  m.role === "user"
                    ? "bg-primary text-primary-foreground"
                    : "border border-border bg-background text-foreground"
                )}
              >
                {m.text}
              </div>
              {m.checked && m.checked.length > 0 && (
                <span className="mt-1 text-[10px] text-muted-foreground">
                  Checked: {m.checked.join(", ")}
                </span>
              )}
            </div>
          ))}
          {loading && (
            <div className="text-xs text-muted-foreground">
              Checking live payment data...
            </div>
          )}
        </div>

        <div className="flex flex-wrap gap-1.5 border-t border-border px-3 py-2">
          {QUICK_PROMPTS.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => sendQuery(p)}
              className="rounded-full border border-border bg-background px-2.5 py-1 text-[11px] text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
            >
              {p}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuery(input);
          }}
          className="flex gap-2 border-t border-border p-3"
        >
          <Input
            type="text"
            placeholder="Ask anything about payments..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            className="h-9 text-xs sm:text-sm"
          />
          <Button
            type="submit"
            size="icon"
            disabled={loading}
            className="h-9 w-9 shrink-0"
            aria-label="Send message"
          >
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </div>

      {/* Floating Toggle Button (hidden when fullscreen is open) */}
      {!(open && expanded) && (
        <Button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          className="h-11 gap-2 rounded-full px-4 shadow-lg"
        >
          <MessageSquare className="h-4 w-4" />
          <span className="text-xs font-semibold">
            {open ? "Close AI" : `Ask ${APP_NAME}`}
          </span>
        </Button>
      )}
    </div>
  );
}
