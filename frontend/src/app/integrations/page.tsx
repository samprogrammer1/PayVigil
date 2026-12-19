"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plug, Trash2 } from "lucide-react";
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
import type { ApiKey } from "@/types/api";

interface IntegrationItem {
  id: string;
  name: string;
  connector_type: string;
  config: Record<string, unknown>;
  health_status: string;
  last_tested_at: string | null;
  created_at: string;
}

export default function IntegrationsPage() {
  const { token, activeOrgId } = useAuth();
  const [keys, setKeys] = useState<ApiKey[]>([]);
  const [keyName, setKeyName] = useState("");
  const [newRawKey, setNewRawKey] = useState<string | null>(null);

  // Payment Gateways & Connectors state
  const [integrations, setIntegrations] = useState<IntegrationItem[]>([]);
  const [gwName, setGwName] = useState("");
  const [connectorType, setConnectorType] = useState("custom_gateway");
  const [statusUrlTemplate, setStatusUrlTemplate] = useState("");
  const [bearerToken, setBearerToken] = useState("");
  const [statusFieldPath, setStatusFieldPath] = useState("status");
  const [gatewaySecret, setGatewaySecret] = useState("");
  const [gwMessage, setGwMessage] = useState<string | null>(null);
  const [sdkLang, setSdkLang] = useState<"node" | "python" | "java" | "go" | "php" | "curl">("node");

  const SDK_EXAMPLES: Record<"node" | "python" | "java" | "go" | "php" | "curl", { label: string; code: string }> = {
    node: {
      label: "Node.js",
      code: `import { PayMind } from "@paymind/sdk";
const paymind = new PayMind({ apiKey: process.env.PAYMIND_API_KEY, baseURL: "http://localhost:8000" });
await paymind.trackPayment({ transactionId: "TXN1001", gateway: "PAYU", status: "SUCCESS", amount: 1500, currency: "INR" });`,
    },
    python: {
      label: "Python",
      code: `from paymind import PayMind
client = PayMind(api_key="YOUR_PAYMIND_API_KEY", base_url="http://localhost:8000")
client.track_payment(transaction_id="TXN1001", gateway="PAYU", status="SUCCESS", amount=1500, currency="INR")`,
    },
    java: {
      label: "Java",
      code: `// sdk/java/PayMindClient.java (Zero-dependency Java 11+)
import ai.paymind.sdk.PayMindClient;
var client = new PayMindClient("YOUR_PAYMIND_API_KEY", "http://localhost:8000");
client.trackPayment("TXN1001", "PAYU", "SUCCESS", 1500.00, "INR");`,
    },
    go: {
      label: "Go",
      code: `// sdk/go/paymind.go
client := paymind.NewClient("YOUR_PAYMIND_API_KEY", "http://localhost:8000")
client.TrackPayment(paymind.TrackPaymentInput{ TransactionID: "TXN1001", Gateway: "PAYU", Status: "SUCCESS", Amount: 1500.00, Currency: "INR" })`,
    },
    php: {
      label: "PHP",
      code: `// sdk/php/PayMindClient.php
$client = new \\PayMind\\PayMindClient('YOUR_PAYMIND_API_KEY', 'http://localhost:8000');
$client->trackPayment('TXN1001', 'PAYU', 'SUCCESS', 1500.00, 'INR');`,
    },
    curl: {
      label: "cURL / Any Language",
      code: `curl -X POST http://localhost:8000/api/v1/transactions \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: YOUR_PAYMIND_API_KEY" \\
  -d '{"external_transaction_id":"TXN1001","gateway":"PAYU","internal_status":"PENDING","gateway_status":"SUCCESS","amount":1500,"currency":"INR"}'`,
    },
  };

  const load = useCallback(async () => {
    if (!token || !activeOrgId) return;
    const [kList, iList] = await Promise.all([
      api.listApiKeys(token, activeOrgId),
      api.listIntegrations(token, activeOrgId).catch(() => []),
    ]);
    setKeys(kList);
    setIntegrations(iList);
  }, [token, activeOrgId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreateKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !activeOrgId || !keyName.trim()) return;
    const created = await api.createApiKey(
      token,
      activeOrgId,
      keyName.trim(),
      "developer"
    );
    setNewRawKey(created.raw_key ?? null);
    setKeyName("");
    await load();
  };

  const handleRevoke = async (id: string) => {
    if (!token || !activeOrgId) return;
    await api.revokeApiKey(token, activeOrgId, id);
    await load();
  };

  const handleCreateIntegration = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !activeOrgId || !gwName.trim()) return;
    setGwMessage(null);
    const config: Record<string, unknown> = {};
    if (connectorType === "custom_gateway" || connectorType === "generic_webhook") {
      if (statusUrlTemplate.trim()) config.status_url_template = statusUrlTemplate.trim();
      if (bearerToken.trim()) config.bearer_token = bearerToken.trim();
      if (statusFieldPath.trim()) config.status_field_path = statusFieldPath.trim();
    } else if (connectorType === "stripe") {
      if (bearerToken.trim()) config.secret_key = bearerToken.trim();
    } else if (connectorType === "razorpay") {
      if (bearerToken.trim()) config.key_id = bearerToken.trim();
      if (gatewaySecret.trim()) config.key_secret = gatewaySecret.trim();
    } else if (connectorType === "payu") {
      if (bearerToken.trim()) config.merchant_key = bearerToken.trim();
      if (gatewaySecret.trim()) config.merchant_salt = gatewaySecret.trim();
    }

    try {
      await api.createIntegration(token, activeOrgId, {
        name: gwName.trim(),
        connector_type: connectorType,
        config,
        secret: gatewaySecret.trim() || undefined,
      });
      setGwName("");
      setStatusUrlTemplate("");
      setBearerToken("");
      setGatewaySecret("");
      setGwMessage("Gateway connector saved.");
      await load();
    } catch (err) {
      setGwMessage(err instanceof Error ? err.message : "Failed to connect gateway");
    }
  };

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight">
          Gateways, Integrations &amp; API Keys
        </h1>
        <p className="text-sm text-muted-foreground">
          Connect PayU, Razorpay, Stripe, or any of 100+ custom REST/webhook gateways, plus manage API keys &amp; SDKs.
        </p>
      </div>

      {newRawKey && (
        <div className="mb-6 rounded-lg border border-[#1A7F5A]/40 bg-[#1A7F5A]/10 p-4 text-xs">
          <div className="font-semibold text-[#1A7F5A] dark:text-emerald-400">
            API Key Created (copy now — shown once):
          </div>
          <code className="mt-1 block break-all font-mono text-foreground">
            {newRawKey}
          </code>
        </div>
      )}

      {/* Payment Gateways & Universal Custom Connector */}
      <Card className="mb-6">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <Plug className="h-4 w-4 text-primary" />
            Connect Any Payment Gateway (Built-in or Custom REST/Webhook)
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-6 lg:grid-cols-2">
          <form onSubmit={handleCreateIntegration} className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-2">
              <Input
                type="text"
                required
                placeholder="Name (e.g. Cashfree Prod)"
                value={gwName}
                onChange={(e) => setGwName(e.target.value)}
                className="text-xs"
              />
              <select
                value={connectorType}
                onChange={(e) => setConnectorType(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-xs text-foreground"
              >
                <option value="custom_gateway">Universal Custom Gateway (Any PG)</option>
                <option value="payu">PayU</option>
                <option value="razorpay">Razorpay</option>
                <option value="stripe">Stripe</option>
                <option value="generic_webhook">Generic Webhook</option>
                <option value="simulated">Simulated Gateway</option>
              </select>
            </div>

            {(connectorType === "custom_gateway" || connectorType === "generic_webhook") && (
              <>
                <Input
                  type="url"
                  placeholder="Status API URL Template (e.g. https://api.cashfree.com/pg/orders/{external_transaction_id})"
                  value={statusUrlTemplate}
                  onChange={(e) => setStatusUrlTemplate(e.target.value)}
                  className="text-xs"
                />
                <div className="grid gap-2 sm:grid-cols-2">
                  <Input
                    type="password"
                    placeholder="Bearer Token / API Key"
                    value={bearerToken}
                    onChange={(e) => setBearerToken(e.target.value)}
                    className="text-xs"
                  />
                  <Input
                    type="text"
                    placeholder="Status JSON path (e.g. data.status)"
                    value={statusFieldPath}
                    onChange={(e) => setStatusFieldPath(e.target.value)}
                    className="text-xs"
                  />
                </div>
              </>
            )}

            {(connectorType === "stripe" || connectorType === "razorpay" || connectorType === "payu") && (
              <div className="grid gap-2 sm:grid-cols-2">
                <Input
                  type="password"
                  placeholder={
                    connectorType === "stripe"
                      ? "Stripe Secret Key (sk_live_...)"
                      : connectorType === "razorpay"
                        ? "Razorpay Key ID"
                        : "PayU Merchant Key"
                  }
                  value={bearerToken}
                  onChange={(e) => setBearerToken(e.target.value)}
                  className="text-xs"
                />
                {connectorType !== "stripe" && (
                  <Input
                    type="password"
                    placeholder={
                      connectorType === "razorpay" ? "Razorpay Key Secret" : "PayU Merchant Salt"
                    }
                    value={gatewaySecret}
                    onChange={(e) => setGatewaySecret(e.target.value)}
                    className="text-xs"
                  />
                )}
              </div>
            )}

            <Button type="submit" size="sm">
              Connect Gateway
            </Button>
            {gwMessage && (
              <p className="text-xs font-medium text-primary">{gwMessage}</p>
            )}
          </form>

          <div className="space-y-2">
            <div className="text-xs font-medium text-muted-foreground">
              Connected Gateways ({integrations.length})
            </div>
            {integrations.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No gateways configured yet. Add PayU, Razorpay, Stripe, or any custom REST gateway on the left.
              </p>
            ) : (
              <ul className="space-y-2">
                {integrations.map((item) => (
                  <li
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-background/60 p-3 text-xs"
                  >
                    <div>
                      <div className="font-medium">{item.name}</div>
                      <div className="font-mono text-[11px] text-muted-foreground">
                        {item.connector_type} · {item.health_status}
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={async () => {
                          if (!token || !activeOrgId) return;
                          const res = await api.testIntegration(token, activeOrgId, item.id);
                          setGwMessage(`${item.name}: ${res.health_status} — ${res.message}`);
                          await load();
                        }}
                      >
                        Test
                      </Button>
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={async () => {
                          if (!token || !activeOrgId) return;
                          await api.deleteIntegration(token, activeOrgId, item.id);
                          await load();
                        }}
                        title="Remove"
                      >
                        <Trash2 className="h-3.5 w-3.5 text-destructive" />
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">API Keys</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreateKey} className="mb-4 flex gap-2">
              <Input
                type="text"
                placeholder="Key name (e.g. Production Checkout)"
                value={keyName}
                onChange={(e) => setKeyName(e.target.value)}
                className="flex-1 text-xs"
              />
              <Button type="submit" size="sm">
                Create Key
              </Button>
            </form>

            <ul className="space-y-2">
              {keys.map((k) => (
                <li
                  key={k.id}
                  className="flex items-center justify-between rounded-lg border border-border bg-background/60 p-3 text-xs"
                >
                  <div>
                    <div className="font-medium">{k.name}</div>
                    <div className="font-mono text-muted-foreground">
                      {k.key_prefix}... · {k.role_name}
                    </div>
                  </div>
                  {k.is_revoked ? (
                    <Badge variant="destructive">Revoked</Badge>
                  ) : (
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => handleRevoke(k.id)}
                    >
                      Revoke
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              SDK &amp; Embeddable Chatbot Widget
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="mb-1.5 text-xs font-medium text-muted-foreground">
                1. Embed PayMind AI Chatbot in your own website/admin panel:
              </div>
              <pre className="overflow-x-auto rounded-lg border border-border bg-background p-3 text-xs text-muted-foreground">
{`<script
  src="http://localhost:8000/api/v1/widget.js"
  data-api-key="YOUR_PAYMIND_API_KEY"
  data-base-url="http://localhost:8000">
</script>`}
              </pre>
            </div>
            <div>
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-medium text-muted-foreground">
                  2. Track payments from any language:
                </span>
                <div className="flex flex-wrap gap-1">
                  {(Object.keys(SDK_EXAMPLES) as Array<keyof typeof SDK_EXAMPLES>).map((lang) => (
                    <Button
                      key={lang}
                      type="button"
                      size="sm"
                      variant={sdkLang === lang ? "default" : "outline"}
                      onClick={() => setSdkLang(lang)}
                      className="h-7 px-2 text-[11px]"
                    >
                      {SDK_EXAMPLES[lang].label}
                    </Button>
                  ))}
                </div>
              </div>
              <pre className="overflow-x-auto rounded-lg border border-border bg-background p-3 text-xs text-muted-foreground">
                {SDK_EXAMPLES[sdkLang].code}
              </pre>
            </div>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
