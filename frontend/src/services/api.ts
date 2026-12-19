const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit & { token?: string | null; orgId?: string | null } = {}
): Promise<T> {
  const { token, orgId, headers: customHeaders, ...rest } = options;
  const headers: Record<string, string> = {
    ...(customHeaders as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (orgId) {
    headers["X-Organization-Id"] = orgId;
  }
  if (!(rest.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...rest, headers });
  } catch {
    throw new ApiError(
      `Cannot reach PayMind backend API at ${API_BASE}. Make sure the FastAPI backend is running on port 8000.`,
      0
    );
  }
  if (!res.ok) {
    let message = res.statusText;
    try {
      const data = await res.json();
      message =
        typeof data.detail === "string"
          ? data.detail
          : JSON.stringify(data.detail ?? data);
    } catch {
      // keep statusText
    }
    throw new ApiError(message, res.status);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export const api = {
  register: (email: string, password: string, full_name: string) =>
    request("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    }),
  login: (email: string, password: string) =>
    request<{
      access_token: string;
      refresh_token: string;
      requires_2fa?: boolean;
      mfa_token?: string | null;
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  verify2faLogin: (mfa_token: string, code: string) =>
    request<{ access_token: string; refresh_token: string }>(
      "/auth/2fa/verify-login",
      {
        method: "POST",
        body: JSON.stringify({ mfa_token, code }),
      }
    ),
  getMe: (token: string) =>
    request<{
      id: string;
      email: string;
      full_name: string;
      is_active: boolean;
      totp_enabled: boolean;
    }>("/auth/me", { token }),
  setup2fa: (token: string) =>
    request<{ secret: string; otpauth_uri: string }>("/auth/2fa/setup", {
      method: "POST",
      token,
    }),
  enable2fa: (token: string, code: string) =>
    request<{ totp_enabled: boolean }>("/auth/2fa/enable", {
      method: "POST",
      token,
      body: JSON.stringify({ code }),
    }),
  disable2fa: (token: string, code: string) =>
    request<{ totp_enabled: boolean }>("/auth/2fa/disable", {
      method: "POST",
      token,
      body: JSON.stringify({ code }),
    }),
  forgotPassword: (email: string) =>
    request<{ status: string; mode?: string; dev_reset_token?: string }>(
      "/auth/forgot-password",
      {
        method: "POST",
        body: JSON.stringify({ email }),
      }
    ),
  resetPassword: (token: string, new_password: string) =>
    request<void>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
    }),
  acceptInvite: (token: string, full_name: string, password: string) =>
    request<{ access_token: string; refresh_token: string }>(
      "/auth/accept-invite",
      {
        method: "POST",
        body: JSON.stringify({ token, full_name, password }),
      }
    ),
  inviteMember: (
    token: string,
    orgId: string,
    email: string,
    role: string
  ) =>
    request<{
      status: string;
      email: string;
      role: string;
      mode: string;
      dev_invite_token?: string;
    }>(`/organizations/${orgId}/invitations`, {
      method: "POST",
      token,
      body: JSON.stringify({ email, role }),
    }),
  listOrganizations: (token: string) =>
    request<import("@/types/api").Organization[]>("/organizations", { token }),
  createOrganization: (token: string, name: string) =>
    request<import("@/types/api").Organization>("/organizations", {
      method: "POST",
      token,
      body: JSON.stringify({ name }),
    }),
  addMember: (token: string, orgId: string, email: string, role: string) =>
    request(`/organizations/${orgId}/members`, {
      method: "POST",
      token,
      body: JSON.stringify({ email, role }),
    }),
  listTransactions: (token: string, orgId: string, mismatchOnly = false) =>
    request<{ items: import("@/types/api").Transaction[]; total: number }>(
      `/transactions?mismatch_only=${mismatchOnly}`,
      { token, orgId }
    ),
  getTransactionDetail: (token: string, orgId: string, txnId: string) =>
    request<import("@/types/api").TransactionDetail>(
      `/transactions/${encodeURIComponent(txnId)}`,
      { token, orgId }
    ),
  listWebhooks: (token: string, orgId: string) =>
    request<import("@/types/api").WebhookDelivery[]>("/webhooks/events", {
      token,
      orgId,
    }),
  simulateWebhook: (
    token: string,
    orgId: string,
    payload: {
      transaction_id: string;
      gateway: string;
      gateway_status: string;
      amount: string;
      currency: string;
    }
  ) =>
    request("/webhooks/simulate", {
      method: "POST",
      token,
      orgId,
      body: JSON.stringify(payload),
    }),
  listInvestigations: (token: string, orgId: string) =>
    request<import("@/types/api").InvestigationReport[]>("/ai/investigations", {
      token,
      orgId,
    }),
  runInvestigation: (
    token: string,
    orgId: string,
    query: string,
    transaction_id?: string
  ) =>
    request<import("@/types/api").InvestigationReport>("/ai/investigations", {
      method: "POST",
      token,
      orgId,
      body: JSON.stringify({ query, transaction_id: transaction_id || null }),
    }),
  reviewInvestigation: (
    token: string,
    orgId: string,
    id: string,
    decision: "APPROVED" | "REJECTED",
    review_notes: string
  ) =>
    request<import("@/types/api").InvestigationReport>(
      `/ai/investigations/${id}/review`,
      {
        method: "POST",
        token,
        orgId,
        body: JSON.stringify({ decision, review_notes }),
      }
    ),
  listDocuments: (token: string, orgId: string) =>
    request<import("@/types/api").DocumentRecord[]>("/documents", {
      token,
      orgId,
    }),
  uploadDocument: (
    token: string,
    orgId: string,
    file: File,
    documentType: string
  ) => {
    const form = new FormData();
    form.append("file", file);
    form.append("document_type", documentType);
    return request<import("@/types/api").DocumentRecord>("/documents/upload", {
      method: "POST",
      token,
      orgId,
      body: form,
    });
  },
  aiChat: (token: string, orgId: string, query: string) =>
    request<import("@/types/api").ChatResponse>("/ai/chat", {
      method: "POST",
      token,
      orgId,
      body: JSON.stringify({ query }),
    }),
  aiAssistant: (
    token: string,
    orgId: string,
    query: string,
    history: Array<{ role: string; text: string }> = []
  ) =>
    request<{
      answer: string;
      data_checked: string[];
      sources: Array<{ source: string; chunk_index: number }>;
    }>("/ai/assistant", {
      method: "POST",
      token,
      orgId,
      body: JSON.stringify({ query, history }),
    }),
  listReconciliationRuns: (token: string, orgId: string) =>
    request<import("@/types/api").ReconciliationRun[]>("/reconciliation", {
      token,
      orgId,
    }),
  getReconciliationRun: (token: string, orgId: string, runId: string) =>
    request<import("@/types/api").ReconciliationRun>(
      `/reconciliation/${runId}`,
      { token, orgId }
    ),
  uploadReconciliationCsv: (token: string, orgId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<import("@/types/api").ReconciliationRun>(
      "/reconciliation/upload",
      { method: "POST", token, orgId, body: form }
    );
  },
  listApiKeys: (token: string, orgId: string) =>
    request<import("@/types/api").ApiKey[]>("/api-keys", { token, orgId }),
  createApiKey: (token: string, orgId: string, name: string, role: string) =>
    request<import("@/types/api").ApiKey>("/api-keys", {
      method: "POST",
      token,
      orgId,
      body: JSON.stringify({ name, role }),
    }),
  revokeApiKey: (token: string, orgId: string, keyId: string) =>
    request<import("@/types/api").ApiKey>(`/api-keys/${keyId}`, {
      method: "DELETE",
      token,
      orgId,
    }),
  listIntegrations: (token: string, orgId: string) =>
    request<
      Array<{
        id: string;
        name: string;
        connector_type: string;
        config: Record<string, unknown>;
        health_status: string;
        last_tested_at: string | null;
        created_at: string;
      }>
    >("/integrations", { token, orgId }),
  createIntegration: (
    token: string,
    orgId: string,
    payload: {
      name: string;
      connector_type: string;
      config: Record<string, unknown>;
      secret?: string;
    }
  ) =>
    request<{ id: string; name: string; connector_type: string }>(
      "/integrations",
      {
        method: "POST",
        token,
        orgId,
        body: JSON.stringify(payload),
      }
    ),
  testIntegration: (token: string, orgId: string, integrationId: string) =>
    request<{ id: string; health_status: string; message: string }>(
      `/integrations/${integrationId}/test`,
      { method: "POST", token, orgId }
    ),
  deleteIntegration: (token: string, orgId: string, integrationId: string) =>
    request<void>(`/integrations/${integrationId}`, {
      method: "DELETE",
      token,
      orgId,
    }),
  listAuditLogs: (token: string, orgId: string) =>
    request<import("@/types/api").AuditLogEntry[]>("/audit-logs", {
      token,
      orgId,
    }),
};
