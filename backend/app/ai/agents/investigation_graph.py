import re
import uuid
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.ai.llm.provider import LLMProvider, get_llm_provider
from app.ai.security import mask_sensitive_data
from app.core.rbac import Permission, has_permission
from app.repositories.payment_repository import PaymentRepository
from app.services.rag_service import RagService

_TXN_ID_RE = re.compile(r"\b(TXN[A-Za-z0-9_-]{2,})\b", re.IGNORECASE)


class InvestigationState(TypedDict):
    """Typed state passed across LangGraph investigation nodes."""

    organization_id: str
    role_name: str
    query: str
    transaction_id: str | None
    permission_granted: bool
    transaction_evidence: dict[str, Any] | None
    payment_events: list[dict[str, Any]]
    webhook_evidence: list[dict[str, Any]]
    doc_references: list[dict[str, Any]]
    confirmed_facts: list[str]
    hypotheses: list[str]
    recommended_steps: list[str]
    summary: str
    confidence_note: str
    requires_human_review: bool
    errors: list[str]


def build_investigation_graph(
    db: Session,
    rag_service: RagService | None = None,
    llm: LLMProvider | None = None,
):
    """Build and compile the stateful LangGraph investigation workflow."""
    payment_repo = PaymentRepository(db)
    rag = rag_service or RagService(db)
    llm_provider = llm or get_llm_provider()

    def parse_user_query(state: InvestigationState) -> dict[str, Any]:
        masked_query = mask_sensitive_data(state["query"])
        txn_id = state.get("transaction_id")
        if not txn_id:
            match = _TXN_ID_RE.search(masked_query)
            if match:
                txn_id = match.group(1)
        return {"query": masked_query, "transaction_id": txn_id}

    def check_user_permissions(state: InvestigationState) -> dict[str, Any]:
        allowed = has_permission(state["role_name"], Permission.AI_INVESTIGATE)
        errors = list(state.get("errors", []))
        if not allowed:
            errors.append("Permission denied: missing ai:investigate.")
        return {"permission_granted": allowed, "errors": errors}

    def _route_after_permissions(state: InvestigationState) -> str:
        return "identify_transaction" if state["permission_granted"] else END

    def identify_transaction(state: InvestigationState) -> dict[str, Any]:
        txn_id = state.get("transaction_id")
        if not txn_id:
            return {
                "transaction_evidence": None,
                "payment_events": [],
                "webhook_evidence": [],
            }
        org_uuid = uuid.UUID(state["organization_id"])
        txn = payment_repo.get_transaction_detail(org_uuid, txn_id)
        if txn is None:
            return {
                "transaction_evidence": None,
                "payment_events": [],
                "webhook_evidence": [],
            }
        evidence = {
            "id": str(txn.id),
            "external_transaction_id": txn.external_transaction_id,
            "gateway": txn.gateway,
            "gateway_reference": txn.gateway_reference,
            "gateway_status": txn.gateway_status,
            "internal_status": txn.internal_status,
            "has_status_mismatch": txn.has_status_mismatch,
            "amount": str(txn.amount),
            "currency": txn.currency,
            "refund_status": txn.refund_status,
        }
        events = [
            {
                "event_id": ev.event_id,
                "event_type": ev.event_type,
                "gateway_status": ev.gateway_status,
                "internal_status": ev.internal_status,
                "occurred_at": ev.occurred_at.isoformat(),
            }
            for ev in txn.events
        ]
        webhooks = [
            {
                "event_id": wh.event_id,
                "event_type": wh.event_type,
                "signature_valid": wh.signature_valid,
                "processing_status": wh.processing_status,
                "error_message": wh.error_message,
                "received_at": wh.received_at.isoformat(),
            }
            for wh in txn.webhook_deliveries
        ]
        return {
            "transaction_evidence": evidence,
            "payment_events": events,
            "webhook_evidence": webhooks,
        }

    def collect_payment_evidence(state: InvestigationState) -> dict[str, Any]:
        facts: list[str] = []
        txn = state.get("transaction_evidence")
        if txn:
            facts.append(
                f"Transaction {txn['external_transaction_id']} ({txn['gateway']}) "
                f"has gateway_status={txn['gateway_status']} and "
                f"internal_status={txn['internal_status']} "
                f"for {txn['amount']} {txn['currency']}."
            )
            if txn["has_status_mismatch"]:
                facts.append(
                    "Confirmed status mismatch between payment gateway and internal database."
                )
            facts.append(
                f"Recorded payment events count: {len(state.get('payment_events', []))}."
            )
        return {"confirmed_facts": facts}

    def collect_webhook_evidence(state: InvestigationState) -> dict[str, Any]:
        facts = list(state.get("confirmed_facts", []))
        webhooks = state.get("webhook_evidence", [])
        txn = state.get("transaction_evidence")
        if txn is not None:
            if not webhooks:
                facts.append(
                    "No webhook deliveries were recorded for this transaction."
                )
            else:
                rejected = [
                    w for w in webhooks if w["processing_status"] == "REJECTED"
                ]
                dups = [
                    w for w in webhooks if w["processing_status"] == "DUPLICATE"
                ]
                facts.append(
                    f"Webhook deliveries recorded: {len(webhooks)} "
                    f"(rejected={len(rejected)}, duplicate={len(dups)})."
                )
        return {"confirmed_facts": facts}

    def retrieve_documentation(state: InvestigationState) -> dict[str, Any]:
        org_uuid = uuid.UUID(state["organization_id"])
        chunks = rag.retrieve(
            organization_id=org_uuid,
            query=state["query"],
            top_k=4,
        )
        relevant = [c for c in chunks if c.score > 0.0]
        refs = [
            {
                "document_id": c.document_id,
                "document_type": c.document_type,
                "source": c.source,
                "chunk_index": c.chunk_index,
                "score": round(c.score, 4),
                "excerpt": c.text[:240],
            }
            for c in relevant
        ]
        return {"doc_references": refs}

    def analyze_evidence(state: InvestigationState) -> dict[str, Any]:
        txn = state.get("transaction_evidence")
        webhooks = state.get("webhook_evidence", [])
        docs = state.get("doc_references", [])
        facts = list(state.get("confirmed_facts", []))
        hypotheses: list[str] = []
        steps: list[str] = []

        if txn is None and not docs:
            return {
                "summary": (
                    "Insufficient evidence: no matching transaction or "
                    "knowledge-base documentation was found for this query."
                ),
                "hypotheses": [],
                "recommended_steps": [
                    "Verify the transaction ID and ensure payment events or runbooks are indexed."
                ],
                "confidence_note": (
                    "Low confidence: neither transaction records nor runbooks matched."
                ),
                "requires_human_review": False,
            }

        if txn and txn["has_status_mismatch"]:
            if not webhooks:
                hypotheses.append(
                    "Webhook delivery from the gateway may be missing, delayed, or blocked before reaching PayMind."
                )
                steps.append(
                    "Check gateway webhook delivery logs and verify the webhook endpoint URL and network reachability."
                )
            elif any(w["processing_status"] == "REJECTED" for w in webhooks):
                hypotheses.append(
                    "Incoming webhook was rejected due to an invalid HMAC signature."
                )
                steps.append(
                    "Verify WEBHOOK_SIGNING_SECRET matches the gateway configuration and replay the webhook."
                )
            else:
                hypotheses.append(
                    "Internal order state machine failed to transition after receiving the gateway update."
                )
                steps.append(
                    "Inspect application worker logs for the transaction ID and reconcile internal status."
                )

        if docs:
            facts.append(
                f"Retrieved {len(docs)} relevant knowledge-base reference(s)."
            )
            steps.append(
                f"Review cited runbook: {docs[0]['source']} (chunk {docs[0]['chunk_index']})."
            )

        # Optionally enrich summary via configured LLM provider without inventing facts
        context_str = "\n".join(facts) if facts else "NO_EVIDENCE"
        if llm_provider.__class__.__name__ != "LocalGroundedLLMProvider":
            summary = llm_provider.generate_text(
                "Summarize the payment investigation strictly from confirmed facts. Do not invent evidence.",
                f"Query: {state['query']}\nConfirmed facts:\n{context_str}",
            )
        else:
            summary = (
                " ".join(facts)
                if facts
                else "Insufficient evidence to determine root cause."
            )

        confidence = (
            "High confidence: grounded in transaction records and webhook telemetry."
            if txn is not None
            else "Moderate confidence: grounded in knowledge-base documentation only."
        )
        return {
            "confirmed_facts": facts,
            "hypotheses": hypotheses,
            "recommended_steps": steps,
            "summary": summary,
            "confidence_note": confidence,
            "requires_human_review": bool(txn and txn["has_status_mismatch"]),
        }

    graph = StateGraph(InvestigationState)
    graph.add_node("parse_user_query", parse_user_query)
    graph.add_node("check_user_permissions", check_user_permissions)
    graph.add_node("identify_transaction", identify_transaction)
    graph.add_node("collect_payment_evidence", collect_payment_evidence)
    graph.add_node("collect_webhook_evidence", collect_webhook_evidence)
    graph.add_node("retrieve_documentation", retrieve_documentation)
    graph.add_node("analyze_evidence", analyze_evidence)

    graph.add_edge(START, "parse_user_query")
    graph.add_edge("parse_user_query", "check_user_permissions")
    graph.add_conditional_edges(
        "check_user_permissions",
        _route_after_permissions,
        {"identify_transaction": "identify_transaction", END: END},
    )
    graph.add_edge("identify_transaction", "collect_payment_evidence")
    graph.add_edge("collect_payment_evidence", "collect_webhook_evidence")
    graph.add_edge("collect_webhook_evidence", "retrieve_documentation")
    graph.add_edge("retrieve_documentation", "analyze_evidence")
    graph.add_edge("analyze_evidence", END)

    return graph.compile(checkpointer=MemorySaver())
