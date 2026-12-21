"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  Copy,
  Terminal,
} from "lucide-react";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/useAuth";
import { APP_INITIAL, APP_NAME, APP_SHORT_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";

type PreviewTab = "monitor" | "ai" | "reconcile";
type CodeTab = "node" | "python" | "java" | "go" | "php" | "curl" | "widget" | "mcp";

const LIVE_TRACE_STEPS = [
  {
    time: "09:41:02 UTC",
    label: "PayU captured ₹1,500.00",
    detail: "gateway_status = SUCCESS",
    tone: "text-[#1A7F5A] dark:text-emerald-400",
  },
  {
    time: "09:41:05 UTC",
    label: "Webhook delivery failed (0 received)",
    detail: "internal_status = PENDING",
    tone: "text-[#B45309] dark:text-amber-400",
  },
  {
    time: "09:41:06 UTC",
    label: "LangGraph matched runbook (94%)",
    detail: "Check WEBHOOK_SIGNING_SECRET & replay",
    tone: "text-primary",
  },
];

const CODE_SNIPPETS: Record<CodeTab, { label: string; filename: string; code: string }> = {
  node: {
    label: "Node.js",
    filename: "paymind-lifecycle.ts",
    code: `// npm install @paymind/sdk
import { PayMind } from "@paymind/sdk";

const paymind = new PayMind({
  apiKey: process.env.PAYMIND_API_KEY!,
  baseURL: "http://localhost:8000",
});

// 1. Track initiated -> pending -> success / failed / refund
await paymind.trackInitiatedPayment({ transactionId: "TXN1001", gateway: "PAYU", amount: 1500, currency: "INR" });
await paymind.trackSuccessPayment({ transactionId: "TXN1001", gateway: "PAYU", amount: 1500, currency: "INR" });
await paymind.trackFailedPayment({ transactionId: "TXN1002", gateway: "PAYU", amount: 899, currency: "INR", reason: "Bank timeout" });
await paymind.trackRefund({ transactionId: "TXN1001", gateway: "PAYU", amount: 1500, currency: "INR", refundStatus: "REFUNDED" });

// 2. Forward gateway webhook (success, failed, or refund)
await paymind.ingestWebhook({ payload: req.body, gateway: "PAYU", signature: req.headers["x-webhook-signature"] });`,
  },
  python: {
    label: "Python",
    filename: "paymind_lifecycle.py",
    code: `# pip install paymind-sdk
from paymind import PayMind

client = PayMind(api_key="pm_live_your_key", base_url="http://localhost:8000")

# 1. Track initiated -> pending -> success / failed / refund
client.track_initiated_payment("TXN1001", "PAYU", 1500, "INR")
client.track_success_payment("TXN1001", "PAYU", 1500, "INR")
client.track_failed_payment("TXN1002", "PAYU", 899, "INR", reason="Card declined")
client.track_refund("TXN1001", "PAYU", 1500, "INR", refund_status="REFUNDED")

# 2. Forward gateway webhook
client.ingest_webhook(payload=webhook_json, gateway="PAYU", signature=sig_header)`,
  },
  java: {
    label: "Java",
    filename: "PayMindExample.java",
    code: `// Copy sdk/java/PayMindClient.java (Zero-dependency Java 11+)
import ai.paymind.sdk.PayMindClient;

var client = new PayMindClient("pm_live_your_key", "http://localhost:8000");
client.trackPayment("TXN1001", "PAYU", "INITIATED", 1500.00, "INR");
client.trackPayment("TXN1001", "PAYU", "PENDING",   1500.00, "INR");
client.trackPayment("TXN1001", "PAYU", "SUCCESS",   1500.00, "INR");
client.trackPayment("TXN1002", "PAYU", "FAILED",     899.00, "INR");
client.trackPayment("TXN1001", "PAYU", "REFUNDED",  1500.00, "INR");`,
  },
  go: {
    label: "Go",
    filename: "main.go",
    code: `// go get github.com/<your-org>/paymind-ai/sdk/go
client := paymind.NewClient("pm_live_your_key", "http://localhost:8000")

// Status: INITIATED | PENDING | SUCCESS | FAILED | REFUNDED
_, err := client.TrackPayment(paymind.TrackPaymentInput{
    TransactionID: "TXN1001",
    Gateway:       "PAYU",
    Status:        "SUCCESS",
    Amount:        1500.00,
    Currency:      "INR",
})`,
  },
  php: {
    label: "PHP",
    filename: "track_payment.php",
    code: `// require_once 'sdk/php/PayMindClient.php';
$client = new \\PayMind\\PayMindClient('pm_live_your_key', 'http://localhost:8000');

$client->trackPayment('TXN1001', 'PAYU', 'INITIATED', 1500.00, 'INR');
$client->trackPayment('TXN1001', 'PAYU', 'SUCCESS',   1500.00, 'INR');
$client->trackPayment('TXN1002', 'PAYU', 'FAILED',     899.00, 'INR');
$client->trackPayment('TXN1001', 'PAYU', 'REFUNDED',  1500.00, 'INR');`,
  },
  curl: {
    label: "cURL / REST",
    filename: "request.sh",
    code: `# Track transaction lifecycle (INITIATED | PENDING | SUCCESS | FAILED | REFUNDED)
curl -X POST http://localhost:8000/api/v1/transactions \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: pm_live_your_key" \\
  -d '{"transaction_id":"TXN1001","gateway":"PAYU","internal_status":"PENDING","gateway_status":"SUCCESS","amount":1500,"currency":"INR"}'

# Ingest gateway webhook (auto-syncs REFUNDED & mismatches)
curl -X POST "http://localhost:8000/api/v1/webhooks/ingest?gateway=PAYU" \\
  -H "Content-Type: application/json" -H "X-API-Key: pm_live_your_key" \\
  -d '{"event_id":"evt_1001","txnid":"TXN1001","status":"REFUNDED","amount":1500,"currency":"INR"}'`,
  },
  widget: {
    label: "Widget",
    filename: "index.html",
    code: `<!-- Paste into any website or internal admin panel -->
<script
  src="http://localhost:8000/api/v1/widget.js"
  data-api-key="pm_live_your_key"
  data-base-url="http://localhost:8000">
</script>`,
  },
  mcp: {
    label: "MCP",
    filename: "mcp_config.json",
    code: `{
  "mcpServers": {
    "paymind": {
      "command": "python",
      "args": ["mcp-server/server.py"],
      "env": { "PAYMIND_API_KEY": "pm_live_your_key" }
    }
  }
}`,
  },
};

const PREVIEW_ORDER: PreviewTab[] = ["monitor", "ai", "reconcile"];

export function LandingPage() {
  const { token } = useAuth();
  const [previewTab, setPreviewTab] = useState<PreviewTab>("monitor");
  const [slideDir, setSlideDir] = useState<"left" | "right">("right");
  const [codeTab, setCodeTab] = useState<CodeTab>("node");
  const [copied, setCopied] = useState(false);
  const [liveStep, setLiveStep] = useState(0);

  const handlePreviewTab = (next: PreviewTab) => {
    if (next === previewTab) return;
    setSlideDir(
      PREVIEW_ORDER.indexOf(next) > PREVIEW_ORDER.indexOf(previewTab)
        ? "right"
        : "left"
    );
    setPreviewTab(next);
  };

  useEffect(() => {
    const timer = setInterval(() => {
      setLiveStep((prev) => (prev + 1) % LIVE_TRACE_STEPS.length);
    }, 2600);
    return () => clearInterval(timer);
  }, []);

  const handleCopy = () => {
    navigator.clipboard.writeText(CODE_SNIPPETS[codeTab].code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-border bg-background/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-7 w-7 items-center justify-center rounded-md bg-primary font-mono text-xs font-semibold text-primary-foreground">
              {APP_INITIAL}
            </span>
            <span className="text-[15px] font-semibold tracking-tight">
              {APP_SHORT_NAME}
            </span>
            <span className="hidden rounded border border-border px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground sm:inline-block">
              v1.0
            </span>
          </Link>

          <nav className="hidden items-center gap-7 text-[13px] text-muted-foreground md:flex">
            <a href="#preview" className="transition-colors hover:text-foreground">
              Workbench
            </a>
            <a href="#features" className="transition-colors hover:text-foreground">
              Architecture
            </a>
            <a href="#integrations" className="transition-colors hover:text-foreground">
              SDK &amp; MCP
            </a>
            <Link href="/docs" className="transition-colors hover:text-foreground">
              Docs
            </Link>
          </nav>

          <div className="flex items-center gap-2">
            <ThemeToggle iconOnly />
            {token ? (
              <Link href="/dashboard">
                <Button size="sm" className="gap-1.5 text-[13px]">
                  Open Dashboard
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            ) : (
              <>
                <Link href="/login">
                  <Button variant="ghost" size="sm" className="text-[13px]">
                    Sign in
                  </Button>
                </Link>
                <Link href="/login">
                  <Button size="sm" className="gap-1.5 text-[13px]">
                    Open workspace
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 sm:px-6 animate-stagger">
        {/* Editorial Hero */}
        <section className="grid gap-10 border-b border-border py-14 md:grid-cols-12 md:items-center md:py-20">
          <div className="md:col-span-7 animate-stagger">
            <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground">
              00 · Payment Operations &amp; Reconciliation
            </p>

            <h1
              className="mt-4 text-4xl font-normal leading-[1.08] tracking-[-0.025em] sm:text-5xl lg:text-[54px]"
              style={{ fontFamily: "var(--font-serif)" }}
            >
              Know why a payment{" "}
              <span className="italic text-primary">stalled</span> before
              finance asks.
            </h1>

            <p className="mt-5 max-w-xl text-[15px] leading-relaxed text-muted-foreground">
              PayMind reconciles gateway webhooks, internal order states, and
              settlement CSVs in one place. When PayU or Stripe says{" "}
              <span className="font-mono text-[13px] text-foreground">PAID</span>{" "}
              and your database still says{" "}
              <span className="font-mono text-[13px] text-foreground">PENDING</span>
              , our LangGraph engine surfaces the exact root cause with evidence.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link href={token ? "/dashboard" : "/login"}>
                <Button className="h-10 gap-2 px-5 text-[13px] transition-transform duration-200 hover:-translate-y-0.5">
                  {token ? "Open Dashboard" : "Launch Workspace"}
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
              <a
                href="http://localhost:8000/api/v1/docs"
                target="_blank"
                rel="noreferrer"
              >
                <Button
                  variant="outline"
                  className="h-10 gap-1.5 px-5 text-[13px] transition-transform duration-200 hover:-translate-y-0.5"
                >
                  REST API Docs
                  <ArrowUpRight className="h-3.5 w-3.5 text-muted-foreground" />
                </Button>
              </a>
            </div>

            <div className="mt-10 grid grid-cols-3 gap-6 border-t border-border pt-6">
              <div>
                <div className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                  Gateways
                </div>
                <div className="mt-1 text-[13px] font-medium">
                  PayU · Razorpay · Stripe · +Custom
                </div>
              </div>
              <div>
                <div className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                  Finance Math
                </div>
                <div className="mt-1 text-[13px] font-medium tabular-nums">
                  100% Decimal
                </div>
              </div>
              <div>
                <div className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                  Open-Source
                </div>
                <div className="mt-1 text-[13px] font-medium">
                  MIT · Docker &amp; 2FA
                </div>
              </div>
            </div>
          </div>

          {/* Right: Tactile Live Evidence Sheet */}
          <div className="md:col-span-5">
            <div className="animate-float-zigzag rounded-lg border border-border bg-card shadow-sm transition-shadow duration-300 hover:shadow-md">
              <div className="flex items-center justify-between border-b border-border px-4 py-3">
                <div className="flex items-center gap-2">
                  <span className="relative flex h-2 w-2">
                    <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary opacity-75" />
                    <span className="relative inline-flex h-2 w-2 rounded-full bg-primary" />
                  </span>
                  <span className="font-mono text-xs font-medium">
                    TXN-1001 · Mismatch Detected
                  </span>
                </div>
                <span className="font-mono text-[11px] text-muted-foreground">
                  PAYU · ₹1,500.00
                </span>
              </div>

              <div className="divide-y divide-border px-4 text-[13px]">
                {LIVE_TRACE_STEPS.map((step, idx) => {
                  const isActive = idx === liveStep;
                  return (
                    <button
                      key={step.time}
                      type="button"
                      onClick={() => setLiveStep(idx)}
                      className={cn(
                        "flex w-full items-start justify-between gap-3 py-3 text-left transition-all duration-300",
                        isActive ? "opacity-100" : "opacity-55 hover:opacity-85"
                      )}
                    >
                      <div className="flex items-start gap-2.5">
                        <span
                          className={cn(
                            "mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full transition-transform duration-300",
                            isActive ? "scale-125 bg-primary" : "bg-border"
                          )}
                        />
                        <div>
                          <div className="font-medium text-foreground">
                            {step.label}
                          </div>
                          <div className={cn("mt-0.5 font-mono text-[11px]", step.tone)}>
                            {step.detail}
                          </div>
                        </div>
                      </div>
                      <span className="shrink-0 font-mono text-[10px] text-muted-foreground tabular-nums">
                        {step.time}
                      </span>
                    </button>
                  );
                })}
              </div>

              <div className="border-t border-border bg-secondary/50 px-4 py-3.5">
                <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                  <span>Sample Walkthrough · Demo</span>
                  <span>Step {liveStep + 1} / {LIVE_TRACE_STEPS.length}</span>
                </div>
                <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-border">
                  <div
                    className="h-full bg-primary transition-all duration-500 ease-out"
                    style={{
                      width: `${((liveStep + 1) / LIVE_TRACE_STEPS.length) * 100}%`,
                    }}
                  />
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Interactive Workbench */}
        <section id="preview" className="border-b border-border py-14">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground">
                01 · Interactive Workbench
              </p>
              <h2
                className="mt-2 text-2xl font-normal tracking-[-0.02em] sm:text-3xl"
                style={{ fontFamily: "var(--font-serif)" }}
              >
                One ledger for engineering and finance
              </h2>
            </div>

            <div className="flex gap-6 border-b border-border" role="tablist">
              {(
                [
                  ["monitor", "Mismatch Monitor"],
                  ["ai", "AI Investigation"],
                  ["reconcile", "CSV Reconciliation"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => handlePreviewTab(key)}
                  className={cn(
                    "pb-2.5 text-[13px] transition-colors",
                    previewTab === key
                      ? "border-b-2 border-primary font-medium text-foreground"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-6 overflow-hidden rounded-lg border border-border bg-card">
            <div
              key={previewTab}
              className={slideDir === "right" ? "animate-slide-right" : "animate-slide-left"}
            >
            {previewTab === "monitor" && (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-[13px]">
                  <thead className="border-b border-border bg-secondary/40 font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-medium">Transaction</th>
                      <th className="px-4 py-3 font-medium">Gateway</th>
                      <th className="px-4 py-3 font-medium">Gateway State</th>
                      <th className="px-4 py-3 font-medium">Internal State</th>
                      <th className="px-4 py-3 text-right font-medium">Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    <tr className="hover:bg-secondary/30">
                      <td className="px-4 py-3 font-mono font-medium">TXN1001</td>
                      <td className="px-4 py-3 text-muted-foreground">PAYU</td>
                      <td className="px-4 py-3 font-mono text-xs text-[#1A7F5A] dark:text-emerald-400">
                        SUCCESS
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-[#B45309] dark:text-amber-400">
                        PENDING (Mismatch)
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums">
                        ₹1,500.00
                      </td>
                    </tr>
                    <tr className="hover:bg-secondary/30">
                      <td className="px-4 py-3 font-mono font-medium">TXN1002</td>
                      <td className="px-4 py-3 text-muted-foreground">RAZORPAY</td>
                      <td className="px-4 py-3 font-mono text-xs text-[#1A7F5A] dark:text-emerald-400">
                        SUCCESS
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-[#1A7F5A] dark:text-emerald-400">
                        SUCCESS
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums">
                        ₹2,500.00
                      </td>
                    </tr>
                    <tr className="hover:bg-secondary/30">
                      <td className="px-4 py-3 font-mono font-medium">TXN1003</td>
                      <td className="px-4 py-3 text-muted-foreground">STRIPE</td>
                      <td className="px-4 py-3 font-mono text-xs text-destructive">
                        FAILED
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-destructive">
                        FAILED
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums">
                        ₹899.00
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}

            {previewTab === "ai" && (
              <div className="grid divide-y divide-border md:grid-cols-2 md:divide-x md:divide-y-0">
                <div className="p-6">
                  <div className="font-mono text-[11px] uppercase tracking-wider text-[#1A7F5A] dark:text-emerald-400">
                    Confirmed Facts (Telemetry)
                  </div>
                  <ul className="mt-3 space-y-2 text-[13px] text-muted-foreground">
                    <li>
                      • <span className="font-mono text-foreground">TXN1001</span>{" "}
                      (PAYU) shows <span className="font-mono">gateway_status=SUCCESS</span>{" "}
                      while <span className="font-mono">internal_status=PENDING</span>.
                    </li>
                    <li>• 0 webhook deliveries recorded for TXN1001.</li>
                    <li>
                      • Grounded in runbook:{" "}
                      <span className="font-mono text-foreground">
                        payu_webhook_timeout.md
                      </span>
                    </li>
                  </ul>
                </div>
                <div className="p-6">
                  <div className="font-mono text-[11px] uppercase tracking-wider text-primary">
                    Hypothesis &amp; Next Step
                  </div>
                  <p className="mt-3 text-[13px] leading-relaxed text-muted-foreground">
                    The PayU callback was either dropped by a firewall or failed
                    HMAC verification before persisting. Check{" "}
                    <span className="font-mono text-foreground">
                      WEBHOOK_SIGNING_SECRET
                    </span>{" "}
                    and replay the event from the Webhooks tab.
                  </p>
                </div>
              </div>
            )}

            {previewTab === "reconcile" && (
              <div className="grid divide-y divide-border sm:grid-cols-3 sm:divide-x sm:divide-y-0">
                <div className="p-6">
                  <div className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                    Matched Payouts
                  </div>
                  <div className="mt-2 font-mono text-3xl font-medium tabular-nums text-[#1A7F5A] dark:text-emerald-400">
                    ₹2,500.00
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    TXN1002 · Settled &amp; verified
                  </div>
                </div>
                <div className="p-6">
                  <div className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                    Amount Variance
                  </div>
                  <div className="mt-2 font-mono text-3xl font-medium tabular-nums text-[#B45309] dark:text-amber-400">
                    -₹20.00
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    TXN1004 · Undocumented gateway fee
                  </div>
                </div>
                <div className="p-6">
                  <div className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                    Exceptions Queue
                  </div>
                  <div className="mt-2 font-mono text-3xl font-medium tabular-nums text-destructive">
                    4 items
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    Missing settlement or duplicate row
                  </div>
                </div>
              </div>
            )}
            </div>
          </div>
        </section>

        {/* Numbered Capabilities */}
        <section id="features" className="border-b border-border py-14">
          <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground">
            02 · Architecture Principles
          </p>
          <h2
            className="mt-2 max-w-2xl text-2xl font-normal tracking-[-0.02em] sm:text-3xl"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            Built for auditability, not black-box guesses
          </h2>

          <div className="mt-10 grid gap-8 md:grid-cols-3">
            {[
              {
                num: "01",
                title: "Gateway & Webhook Telemetry",
                desc: "Ingest PayU, Razorpay, Stripe, or custom gateway events with HMAC signature verification, idempotency keys, and instant mismatch flags.",
              },
              {
                num: "02",
                title: "Evidence-Grounded LangGraph AI",
                desc: "Queries Qdrant runbooks and telemetry with strict tenant filtering and PII masking. Separates confirmed facts from hypotheses—never hallucinates.",
              },
              {
                num: "03",
                title: "Deterministic Decimal Reconciliation",
                desc: "Upload settlement CSVs to detect missing payouts, duplicates, and fee variances using pure Python Decimal math and immutable audit trails.",
              },
            ].map((item) => (
              <div key={item.num} className="border-t border-border pt-5">
                <span className="font-mono text-xs text-primary">{item.num}</span>
                <h3 className="mt-2 text-[15px] font-semibold tracking-tight">
                  {item.title}
                </h3>
                <p className="mt-2 text-[13px] leading-relaxed text-muted-foreground">
                  {item.desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* SDK & MCP Integration Sheet */}
        <section id="integrations" className="py-14">
          <div className="grid gap-10 md:grid-cols-12 md:items-start">
            <div className="md:col-span-5">
              <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground">
                03 · Developer Ecosystem
              </p>
              <h2
                className="mt-2 text-2xl font-normal tracking-[-0.02em] sm:text-3xl"
                style={{ fontFamily: "var(--font-serif)" }}
              >
                Connect your stack in sixty seconds
              </h2>
              <p className="mt-3 text-[13px] leading-relaxed text-muted-foreground">
                Stream events from Node.js, Python, Java, Go, or PHP, drop our
                embeddable support widget into your admin panel, or attach
                PayMind as a read-only MCP server inside Claude or Cursor.
              </p>

              <div className="mt-4">
                <Link
                  href="/docs"
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline"
                >
                  Read SDK &amp; Payment Lifecycle Docs
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>

              <ul className="mt-6 space-y-2.5 border-t border-border pt-5 text-[13px] text-muted-foreground">
                <li className="flex items-center justify-between">
                  <span>Tenant Isolation</span>
                  <span className="font-mono text-xs text-foreground">Org RBAC</span>
                </li>
                <li className="flex items-center justify-between">
                  <span>Credential Security</span>
                  <span className="font-mono text-xs text-foreground">SHA-256 Keys</span>
                </li>
                <li className="flex items-center justify-between">
                  <span>Self-Hosted Runtime</span>
                  <span className="font-mono text-xs text-foreground">Docker Compose</span>
                </li>
              </ul>
            </div>

            <div className="md:col-span-7">
              <div className="overflow-hidden rounded-lg border border-border bg-card">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-secondary/40 px-4 py-2.5">
                  <div className="flex flex-wrap gap-1">
                    {(Object.keys(CODE_SNIPPETS) as CodeTab[]).map((k) => (
                      <button
                        key={k}
                        type="button"
                        onClick={() => setCodeTab(k)}
                        className={cn(
                          "rounded px-2.5 py-1 text-xs transition-colors",
                          codeTab === k
                            ? "bg-background font-medium text-foreground shadow-xs"
                            : "text-muted-foreground hover:text-foreground"
                        )}
                      >
                        {CODE_SNIPPETS[k].label}
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    onClick={handleCopy}
                    className="inline-flex items-center gap-1.5 rounded px-2 py-1 font-mono text-[11px] text-muted-foreground transition-colors hover:text-foreground"
                  >
                    {copied ? (
                      <>
                        <Check className="h-3.5 w-3.5 text-[#1A7F5A]" />
                        Copied
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5" />
                        {CODE_SNIPPETS[codeTab].filename}
                      </>
                    )}
                  </button>
                </div>
                <pre className="overflow-x-auto p-5 font-mono text-xs leading-relaxed text-foreground/90">
                  {CODE_SNIPPETS[codeTab].code}
                </pre>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border py-8 text-xs text-muted-foreground">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 sm:flex-row sm:px-6">
          <span>{APP_NAME} · Payment Intelligence &amp; Reconciliation</span>
          <span className="inline-flex items-center gap-1.5 font-mono">
            <Terminal className="h-3.5 w-3.5" />
            docker compose up -d --build
          </span>
        </div>
      </footer>
    </div>
  );
}
