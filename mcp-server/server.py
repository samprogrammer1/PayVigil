import os
import sys
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from sqlalchemy.orm import Session

# Ensure backend/ is importable so MCP tools use controlled backend services.
ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.models  # noqa: E402, F401
from app.api.deps import AuthContext  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.core.rbac import Permission, has_permission  # noqa: E402
from app.core.security import hash_api_key  # noqa: E402
from app.repositories.api_key_repository import ApiKeyRepository  # noqa: E402
from app.repositories.payment_repository import PaymentRepository  # noqa: E402
from app.schemas.investigation import InvestigationCreateRequest  # noqa: E402
from app.schemas.payment import (  # noqa: E402
    PaymentEventResponse,
    TransactionDetailResponse,
    TransactionResponse,
    WebhookDeliveryResponse,
)
from app.services.audit_service import AuditService  # noqa: E402
from app.services.investigation_service import InvestigationService  # noqa: E402
from app.services.rag_service import RagService  # noqa: E402
from app.services.reconciliation_service import ReconciliationService  # noqa: E402

mcp = MCPServer("PayMind AI")


class MCPAuthorizationError(PermissionError):
    """Raised when MCP authentication or RBAC authorization fails."""


class PayMindMCPToolbox:
    """Controlled, permission-checked, audit-logged backend adapter for MCP."""

    def __init__(
        self,
        session_factory: Callable[[], Session] = SessionLocal,
        default_api_key: str | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._default_api_key = default_api_key or os.getenv("PAYMIND_API_KEY")

    def _authenticate_and_authorize(
        self,
        db: Session,
        permission: Permission,
        tool_name: str,
        api_key: str | None = None,
        resource_id: str | None = None,
    ) -> AuthContext:
        raw_key = api_key or self._default_api_key or os.getenv("PAYMIND_API_KEY")
        if not raw_key:
            raise MCPAuthorizationError("PAYMIND_API_KEY is required.")

        record = ApiKeyRepository(db).get_by_hash(hash_api_key(raw_key))
        if record is None or record.is_revoked:
            raise MCPAuthorizationError("Invalid or revoked API key.")

        if record.expires_at is not None:
            exp = record.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp <= datetime.now(timezone.utc):
                raise MCPAuthorizationError("API key has expired.")

        if not has_permission(record.role_name, permission):
            AuditService(db).record(
                organization_id=record.organization_id,
                actor_api_key_id=record.id,
                action=f"mcp.{tool_name}",
                resource_type="mcp_tool",
                resource_id=resource_id,
                status="DENIED",
                details={"missing_permission": permission.value},
            )
            raise MCPAuthorizationError(
                f"Permission denied: {permission.value} required."
            )

        return AuthContext(
            organization_id=record.organization_id,
            role_name=record.role_name,
            api_key_id=record.id,
        )

    def search_transactions(
        self,
        search: str | None = None,
        gateway: str | None = None,
        mismatch_only: bool = False,
        limit: int = 20,
        api_key: str | None = None,
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db, Permission.TRANSACTION_READ, "search_transactions", api_key
            )
            items, total = PaymentRepository(db).list_transactions(
                organization_id=ctx.organization_id,
                gateway=gateway,
                mismatch_only=mismatch_only,
                search=search,
                limit=min(max(limit, 1), 100),
            )
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.search_transactions",
                resource_type="transaction",
                status="ALLOWED",
                details={"count": len(items)},
            )
            return {
                "total": total,
                "items": [
                    TransactionResponse.model_validate(t).model_dump(mode="json")
                    for t in items
                ],
            }

    def get_transaction_details(
        self, transaction_id: str, api_key: str | None = None
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db,
                Permission.TRANSACTION_READ,
                "get_transaction_details",
                api_key,
                resource_id=transaction_id,
            )
            txn = PaymentRepository(db).get_transaction_detail(
                ctx.organization_id, transaction_id
            )
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.get_transaction_details",
                resource_type="transaction",
                resource_id=transaction_id,
                status="ALLOWED",
            )
            if txn is None:
                return {"found": False, "transaction": None}
            return {
                "found": True,
                "transaction": TransactionDetailResponse.model_validate(
                    txn
                ).model_dump(mode="json"),
            }

    def get_payment_events(
        self, transaction_id: str, api_key: str | None = None
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db,
                Permission.TRANSACTION_READ,
                "get_payment_events",
                api_key,
                resource_id=transaction_id,
            )
            txn = PaymentRepository(db).get_transaction_detail(
                ctx.organization_id, transaction_id
            )
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.get_payment_events",
                resource_type="payment_event",
                resource_id=transaction_id,
                status="ALLOWED",
            )
            events = txn.events if txn else []
            return {
                "transaction_id": transaction_id,
                "events": [
                    PaymentEventResponse.model_validate(e).model_dump(mode="json")
                    for e in events
                ],
            }

    def get_webhook_history(
        self,
        transaction_id: str | None = None,
        limit: int = 25,
        api_key: str | None = None,
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db,
                Permission.WEBHOOK_READ,
                "get_webhook_history",
                api_key,
                resource_id=transaction_id,
            )
            deliveries = PaymentRepository(db).list_webhook_deliveries(
                organization_id=ctx.organization_id,
                external_transaction_id=transaction_id,
                limit=min(max(limit, 1), 100),
            )
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.get_webhook_history",
                resource_type="webhook_delivery",
                resource_id=transaction_id,
                status="ALLOWED",
            )
            return {
                "items": [
                    WebhookDeliveryResponse.model_validate(w).model_dump(
                        mode="json"
                    )
                    for w in deliveries
                ]
            }

    def get_transaction_logs(
        self, transaction_id: str, api_key: str | None = None
    ) -> dict[str, Any]:
        """Return correlated payment events and webhook delivery logs."""
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db,
                Permission.TRANSACTION_READ,
                "get_transaction_logs",
                api_key,
                resource_id=transaction_id,
            )
            txn = PaymentRepository(db).get_transaction_detail(
                ctx.organization_id, transaction_id
            )
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.get_transaction_logs",
                resource_type="transaction",
                resource_id=transaction_id,
                status="ALLOWED",
            )
            if txn is None:
                return {"found": False, "logs": []}
            logs = [
                {
                    "kind": "payment_event",
                    "timestamp": e.occurred_at.isoformat(),
                    "event_type": e.event_type,
                    "gateway_status": e.gateway_status,
                }
                for e in txn.events
            ] + [
                {
                    "kind": "webhook_delivery",
                    "timestamp": w.received_at.isoformat(),
                    "event_type": w.event_type,
                    "processing_status": w.processing_status,
                    "signature_valid": w.signature_valid,
                    "error": w.error_message,
                }
                for w in txn.webhook_deliveries
            ]
            return {"found": True, "logs": logs}

    def search_payment_runbooks(
        self, query: str, top_k: int = 5, api_key: str | None = None
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db, Permission.AI_INVESTIGATE, "search_payment_runbooks", api_key
            )
            chunks = RagService(db).retrieve(
                organization_id=ctx.organization_id,
                query=query,
                top_k=min(max(top_k, 1), 10),
            )
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.search_payment_runbooks",
                resource_type="document",
                status="ALLOWED",
                details={"hits": len(chunks)},
            )
            return {
                "results": [
                    {
                        "document_id": c.document_id,
                        "source": c.source,
                        "document_type": c.document_type,
                        "chunk_index": c.chunk_index,
                        "score": round(c.score, 4),
                        "excerpt": c.text,
                    }
                    for c in chunks
                    if c.score > 0.0
                ]
            }

    def investigate_transaction(
        self,
        query: str,
        transaction_id: str | None = None,
        api_key: str | None = None,
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db,
                Permission.AI_INVESTIGATE,
                "investigate_transaction",
                api_key,
                resource_id=transaction_id,
            )
            report = InvestigationService(db).run_investigation(
                organization_id=ctx.organization_id,
                role_name=ctx.role_name,
                actor_user_id=None,
                payload=InvestigationCreateRequest(
                    query=query, transaction_id=transaction_id
                ),
            )
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.investigate_transaction",
                resource_type="investigation_report",
                resource_id=str(report.id),
                status="ALLOWED",
            )
            return report.model_dump(mode="json")

    def get_reconciliation_summary(
        self, api_key: str | None = None
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db,
                Permission.RECONCILIATION_READ,
                "get_reconciliation_summary",
                api_key,
            )
            runs = ReconciliationService(db).list_runs(ctx.organization_id)
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.get_reconciliation_summary",
                resource_type="reconciliation",
                status="ALLOWED",
                details={"runs": len(runs)},
            )
            return {
                "runs": [r.model_dump(mode="json") for r in runs],
                "total_runs": len(runs),
            }

    def get_reconciliation_exceptions(
        self, run_id: str | None = None, api_key: str | None = None
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            ctx = self._authenticate_and_authorize(
                db,
                Permission.RECONCILIATION_READ,
                "get_reconciliation_exceptions",
                api_key,
                resource_id=run_id,
            )
            parsed_run_id = uuid.UUID(run_id) if run_id else None
            exceptions = ReconciliationService(db).list_exceptions(
                ctx.organization_id, run_id=parsed_run_id
            )
            AuditService(db).record(
                organization_id=ctx.organization_id,
                actor_api_key_id=ctx.api_key_id,
                action="mcp.get_reconciliation_exceptions",
                resource_type="reconciliation_item",
                resource_id=run_id,
                status="ALLOWED",
                details={"exceptions": len(exceptions)},
            )
            return {
                "run_id": run_id,
                "exceptions": [e.model_dump(mode="json") for e in exceptions],
            }


_toolbox = PayMindMCPToolbox()


@mcp.tool()
def search_transactions(
    search: str | None = None,
    gateway: str | None = None,
    mismatch_only: bool = False,
    limit: int = 20,
) -> dict[str, Any]:
    """Search payment transactions for the authenticated organization."""
    return _toolbox.search_transactions(
        search=search,
        gateway=gateway,
        mismatch_only=mismatch_only,
        limit=limit,
    )


@mcp.tool()
def get_transaction_details(transaction_id: str) -> dict[str, Any]:
    """Get transaction details, events, and webhook history."""
    return _toolbox.get_transaction_details(transaction_id=transaction_id)


@mcp.tool()
def get_payment_events(transaction_id: str) -> dict[str, Any]:
    """Get payment lifecycle events for a transaction."""
    return _toolbox.get_payment_events(transaction_id=transaction_id)


@mcp.tool()
def get_webhook_history(
    transaction_id: str | None = None, limit: int = 25
) -> dict[str, Any]:
    """Get webhook delivery history for the organization or a transaction."""
    return _toolbox.get_webhook_history(
        transaction_id=transaction_id, limit=limit
    )


@mcp.tool()
def get_transaction_logs(transaction_id: str) -> dict[str, Any]:
    """Get correlated event and webhook logs for a transaction."""
    return _toolbox.get_transaction_logs(transaction_id=transaction_id)


@mcp.tool()
def search_payment_runbooks(query: str, top_k: int = 5) -> dict[str, Any]:
    """Search organization-scoped payment runbooks in Qdrant."""
    return _toolbox.search_payment_runbooks(query=query, top_k=top_k)


@mcp.tool()
def investigate_transaction(
    query: str, transaction_id: str | None = None
) -> dict[str, Any]:
    """Run a read-only LangGraph evidence-based investigation."""
    return _toolbox.investigate_transaction(
        query=query, transaction_id=transaction_id
    )


@mcp.tool()
def get_reconciliation_summary() -> dict[str, Any]:
    """Get finance reconciliation run summaries for the organization."""
    return _toolbox.get_reconciliation_summary()


@mcp.tool()
def get_reconciliation_exceptions(run_id: str | None = None) -> dict[str, Any]:
    """Get finance reconciliation exceptions for a run."""
    return _toolbox.get_reconciliation_exceptions(run_id=run_id)


if __name__ == "__main__":
    mcp.run()
