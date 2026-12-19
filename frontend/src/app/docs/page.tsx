"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowLeft, ArrowUpRight, Check, Copy } from "lucide-react";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type SdkDocTab = "nodejs" | "python" | "java" | "go" | "php" | "webhook";

const SDK_DOCS: Record<
  SdkDocTab,
  { title: string; install: string; lifecycleExample: string }
> = {
  nodejs: {
    title: "Node.js / TypeScript (@paymind/sdk)",
    install: "npm install @paymind/sdk   # or npm install ./sdk/nodejs",
    lifecycleExample: `import { PayMind } from "@paymind/sdk";

const paymind = new PayMind({
  apiKey: process.env.PAYMIND_API_KEY!,
  baseURL: "http://localhost:8000",
});

// 1. Payment Initiated
await paymind.trackInitiatedPayment({
  transactionId: "TXN1001", gateway: "PAYU", amount: 1500, currency: "INR",
});

// 2. Payment Pending
await paymind.trackPendingPayment({
  transactionId: "TXN1001", gateway: "PAYU", amount: 1500, currency: "INR",
});

// 3. Payment Success OR Failed
await paymind.trackSuccessPayment({
  transactionId: "TXN1001", gateway: "PAYU", amount: 1500, currency: "INR",
});
// Or: await paymind.trackFailedPayment({ transactionId: "TXN1001", gateway: "PAYU", amount: 1500, currency: "INR", reason: "Bank timeout" });

// 4. Refund (if order failed after capture)
await paymind.trackRefund({
  transactionId: "TXN1001", gateway: "PAYU", amount: 1500, currency: "INR", refundStatus: "REFUNDED",
});

// 5. Forward Gateway Webhook
await paymind.ingestWebhook({ payload: req.body, gateway: "PAYU", signature: req.headers["x-webhook-signature"] });`,
  },
  python: {
    title: "Python (paymind-sdk)",
    install: "pip install paymind-sdk   # or pip install ./sdk/python",
    lifecycleExample: `from paymind import PayMind

client = PayMind(api_key="pm_live_your_key", base_url="http://localhost:8000")

# 1. Initiated -> 2. Pending -> 3. Success / Failed -> 4. Refund
client.track_initiated_payment("TXN1001", "PAYU", 1500, "INR")
client.track_pending_payment("TXN1001", "PAYU", 1500, "INR")
client.track_success_payment("TXN1001", "PAYU", 1500, "INR")
# Or: client.track_failed_payment("TXN1001", "PAYU", 1500, "INR", reason="Card declined")
client.track_refund("TXN1001", "PAYU", 1500, "INR", refund_status="REFUNDED")

# Forward Gateway Webhook
client.ingest_webhook(payload=webhook_json, gateway="PAYU", signature=sig_header)`,
  },
  java: {
    title: "Java 11+ (Zero-Dependency Client)",
    install: "// Copy sdk/java/PayMindClient.java into your project",
    lifecycleExample: `import ai.paymind.sdk.PayMindClient;

var client = new PayMindClient("pm_live_your_key", "http://localhost:8000");
client.trackPayment("TXN1001", "PAYU", "INITIATED", 1500.00, "INR");
client.trackPayment("TXN1001", "PAYU", "PENDING",   1500.00, "INR");
client.trackPayment("TXN1001", "PAYU", "SUCCESS",   1500.00, "INR");
client.trackPayment("TXN1001", "PAYU", "REFUNDED",  1500.00, "INR");`,
  },
  go: {
    title: "Go (Standard Library net/http)",
    install: "go get github.com/<your-org>/paymind-ai/sdk/go",
    lifecycleExample: `client := paymind.NewClient("pm_live_your_key", "http://localhost:8000")
_, err := client.TrackPayment(paymind.TrackPaymentInput{
    TransactionID: "TXN1001",
    Gateway:       "PAYU",
    Status:        "SUCCESS", // INITIATED | PENDING | SUCCESS | FAILED | REFUNDED
    Amount:        1500.00,
    Currency:      "INR",
})`,
  },
  php: {
    title: "PHP (cURL Client)",
    install: "// Require sdk/php/PayMindClient.php",
    lifecycleExample: `$client = new \\PayMind\\PayMindClient('pm_live_your_key', 'http://localhost:8000');
$client->trackPayment('TXN1001', 'PAYU', 'INITIATED', 1500.00, 'INR');
$client->trackPayment('TXN1001', 'PAYU', 'SUCCESS',   1500.00, 'INR');
$client->trackPayment('TXN1001', 'PAYU', 'REFUNDED',  1500.00, 'INR');`,
  },
  webhook: {
    title: "Direct Gateway Webhook & cURL",
    install: "POST /api/v1/webhooks/ingest?gateway=PAYU",
    lifecycleExample: `curl -X POST "http://localhost:8000/api/v1/webhooks/ingest?gateway=PAYU" \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: pm_live_your_key" \\
  -H "X-Webhook-Signature: <hmac-sha256-hex>" \\
  -d '{
    "event_id": "evt_payu_1001",
    "txnid": "TXN1001",
    "status": "REFUNDED",
    "amount": 1500,
    "currency": "INR"
  }'`,
  },
};

export default function DocsPage() {
  const [tab, setTab] = useState<SdkDocTab>("nodejs");
  const [copied, setCopied] = useState(false);

  const copyCode = () => {
    navigator.clipboard.writeText(SDK_DOCS[tab].lifecycleExample);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b border-border bg-background/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Home
          </Link>
          <div className="flex items-center gap-2">
            <ThemeToggle iconOnly />
            <a
              href="http://localhost:8000/api/v1/docs"
              target="_blank"
              rel="noreferrer"
            >
              <Button size="sm" variant="outline" className="gap-1.5 text-xs">
                Swagger API Docs
                <ArrowUpRight className="h-3.5 w-3.5" />
              </Button>
            </a>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-10 px-4 py-10 sm:px-6 animate-stagger">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground">
            Developer Documentation
          </p>
          <h1
            className="mt-2 text-3xl font-normal tracking-tight sm:text-4xl"
            style={{ fontFamily: "var(--font-serif)" }}
          >
            SDKs, Payment Lifecycle &amp; Webhook Reference
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
            Integrate PayMind in Node.js, Python, Java, Go, PHP, or direct webhooks. Track every stage from{" "}
            <span className="font-mono text-foreground">INITIATED</span> to{" "}
            <span className="font-mono text-foreground">REFUNDED</span>.
          </p>
        </div>

        {/* Payment Lifecycle Table */}
        <section className="overflow-hidden rounded-lg border border-border bg-card">
          <div className="border-b border-border bg-secondary/40 px-4 py-3 font-mono text-xs font-medium">
            Supported Payment Lifecycle States
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-muted-foreground">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Stage</th>
                  <th className="px-4 py-2.5 font-medium">Internal / Gateway</th>
                  <th className="px-4 py-2.5 font-medium">Refund Status</th>
                  <th className="px-4 py-2.5 font-medium">Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                <tr>
                  <td className="px-4 py-2.5 font-mono font-medium">1. Initiated</td>
                  <td className="px-4 py-2.5 font-mono">INITIATED</td>
                  <td className="px-4 py-2.5 font-mono text-muted-foreground">NONE</td>
                  <td className="px-4 py-2.5 text-muted-foreground">Checkout session started</td>
                </tr>
                <tr>
                  <td className="px-4 py-2.5 font-mono font-medium">2. Pending</td>
                  <td className="px-4 py-2.5 font-mono">PENDING</td>
                  <td className="px-4 py-2.5 font-mono text-muted-foreground">NONE</td>
                  <td className="px-4 py-2.5 text-muted-foreground">Awaiting bank/gateway callback</td>
                </tr>
                <tr>
                  <td className="px-4 py-2.5 font-mono font-medium text-[#1A7F5A] dark:text-emerald-400">3. Success</td>
                  <td className="px-4 py-2.5 font-mono">SUCCESS</td>
                  <td className="px-4 py-2.5 font-mono text-muted-foreground">NONE</td>
                  <td className="px-4 py-2.5 text-muted-foreground">Funds captured &amp; order confirmed</td>
                </tr>
                <tr>
                  <td className="px-4 py-2.5 font-mono font-medium text-[#B45309] dark:text-amber-400">4. Mismatch</td>
                  <td className="px-4 py-2.5 font-mono">App: PENDING / GW: SUCCESS</td>
                  <td className="px-4 py-2.5 font-mono text-muted-foreground">NONE</td>
                  <td className="px-4 py-2.5 text-muted-foreground">Flagged automatically for investigation</td>
                </tr>
                <tr>
                  <td className="px-4 py-2.5 font-mono font-medium text-destructive">5. Failed</td>
                  <td className="px-4 py-2.5 font-mono">FAILED</td>
                  <td className="px-4 py-2.5 font-mono text-muted-foreground">NONE</td>
                  <td className="px-4 py-2.5 text-muted-foreground">Declined or timed out</td>
                </tr>
                <tr>
                  <td className="px-4 py-2.5 font-mono font-medium text-primary">6. Refunded</td>
                  <td className="px-4 py-2.5 font-mono">REFUNDED</td>
                  <td className="px-4 py-2.5 font-mono">REQUESTED / REFUNDED</td>
                  <td className="px-4 py-2.5 text-muted-foreground">Auto-synced from refund webhook or SDK</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        {/* SDK Language Docs */}
        <section className="overflow-hidden rounded-lg border border-border bg-card">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-secondary/40 px-4 py-2.5">
            <div className="flex flex-wrap gap-1">
              {(
                [
                  ["nodejs", "Node.js"],
                  ["python", "Python"],
                  ["java", "Java"],
                  ["go", "Go"],
                  ["php", "PHP"],
                  ["webhook", "Webhook / cURL"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTab(key)}
                  className={cn(
                    "rounded px-2.5 py-1 text-xs transition-colors",
                    tab === key
                      ? "bg-background font-medium text-foreground shadow-xs"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {label}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={copyCode}
              className="inline-flex items-center gap-1.5 rounded px-2 py-1 font-mono text-[11px] text-muted-foreground hover:text-foreground"
            >
              {copied ? (
                <>
                  <Check className="h-3.5 w-3.5 text-[#1A7F5A]" />
                  Copied
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" />
                  Copy example
                </>
              )}
            </button>
          </div>

          <div className="space-y-3 p-5">
            <div className="text-sm font-semibold">{SDK_DOCS[tab].title}</div>
            <div className="rounded border border-border bg-secondary/40 px-3 py-2 font-mono text-xs text-muted-foreground">
              {SDK_DOCS[tab].install}
            </div>
            <pre className="overflow-x-auto rounded-lg border border-border bg-background p-4 font-mono text-xs leading-relaxed text-foreground/90">
              {SDK_DOCS[tab].lifecycleExample}
            </pre>
          </div>
        </section>
      </main>
    </div>
  );
}
