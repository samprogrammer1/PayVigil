import re
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.repositories.payment_repository import PaymentRepository
from app.schemas.ai import ChatRequest, ChatResponse, SourceReference
from app.services.rag_service import RagService
from app.services.reconciliation_service import ReconciliationService
from app.services.usage_service import UsageService

router = APIRouter(tags=["AI Assistant"])

_TXN_RE = re.compile(r"\b(TXN[A-Za-z0-9_-]{2,})\b", re.IGNORECASE)


class AssistantRequest(BaseModel):
    """Unified natural-language assistant query for UI & embedded widget."""

    query: str = Field(min_length=1, max_length=2000)
    history: list[dict[str, str]] = Field(default_factory=list)


class AssistantResponse(BaseModel):
    """Evidence-backed assistant reply."""

    answer: str
    sources: list[SourceReference] = Field(default_factory=list)
    data_checked: list[str] = Field(default_factory=list)


@router.post("/ai/chat", response_model=ChatResponse)
def ai_chat(
    payload: ChatRequest,
    ctx: AuthContext = Depends(require_permission(Permission.AI_INVESTIGATE)),
    db: Session = Depends(get_db),
) -> ChatResponse:
    """Answer payment operations questions grounded in organization runbooks."""
    return RagService(db).chat(ctx.organization_id, payload)


@router.post("/ai/assistant", response_model=AssistantResponse)
def ai_assistant(
    payload: AssistantRequest,
    ctx: AuthContext = Depends(require_permission(Permission.AI_INVESTIGATE)),
    db: Session = Depends(get_db),
) -> AssistantResponse:
    """Smart assistant checking live transactions, reconciliation, and runbooks."""
    from app.ai.llm.provider import get_llm_provider
    from app.ai.security import mask_sensitive_data

    q = mask_sensitive_data(payload.query.strip())
    q_lower = q.lower()
    payment_repo = PaymentRepository(db)
    parts: list[str] = []
    data_checked: list[str] = []

    # 1. Always gather compact live snapshot (tenant-scoped, with dates)
    txn_match = _TXN_RE.search(q)
    specific_txn_text = ""
    if txn_match:
        txn_id = txn_match.group(1)
        data_checked.append(f"transaction:{txn_id}")
        txn = payment_repo.get_transaction_detail(ctx.organization_id, txn_id)
        if txn is None:
            specific_txn_text = (
                f"Transaction {txn_id} was not found in your organization."
            )
        else:
            mismatch_note = (
                "STATUS MISMATCH detected!"
                if txn.has_status_mismatch
                else "Statuses match."
            )
            specific_txn_text = (
                f"{txn.external_transaction_id} ({txn.gateway}) on {txn.created_at.strftime('%Y-%m-%d %H:%M UTC')} — "
                f"Amount: {txn.amount:.2f} {txn.currency}. "
                f"Gateway says {txn.gateway_status}, App says {txn.internal_status}. "
                f"{mismatch_note} (Events: {len(txn.events)}, Webhooks: {len(txn.webhook_deliveries)})."
            )
        parts.append(specific_txn_text)

    data_checked.append("transactions")
    txns, total = payment_repo.list_transactions(ctx.organization_id, limit=25)
    mismatches = [t for t in txns if t.has_status_mismatch]
    recent_lines = [
        f"- {t.external_transaction_id} ({t.gateway}) | Date: {t.created_at.strftime('%Y-%m-%d %H:%M UTC')} | Amount: {t.amount:.2f} {t.currency} | Gateway: {t.gateway_status}, App: {t.internal_status}"
        for t in txns[:15]
    ]

    data_checked.append("reconciliation")
    runs = ReconciliationService(db).list_runs(ctx.organization_id)
    exceptions = ReconciliationService(db).list_exceptions(ctx.organization_id)

    data_checked.append("knowledge_base")
    chunks = RagService(db).retrieve(
        organization_id=ctx.organization_id, query=q, top_k=3
    )
    relevant = [c for c in chunks if c.score > 0.0]
    sources = [
        SourceReference(
            document_id=c.document_id,
            document_type=c.document_type,
            source=c.source,
            chunk_index=c.chunk_index,
            score=round(c.score, 4),
            excerpt=c.text[:200],
        )
        for c in relevant
    ]

    # 2. If OpenAI / Gemini / Anthropic is configured, synthesize a natural answer with conversation history
    llm = get_llm_provider()
    if llm.__class__.__name__ != "LocalGroundedLLMProvider":
        history_lines = [
            f"{m.get('role', 'user').upper()}: {mask_sensitive_data(m.get('text', ''))}"
            for m in payload.history[-6:]
            if m.get("text")
        ]
        history_block = (
            "Recent Conversation:\n" + "\n".join(history_lines) + "\n\n"
            if history_lines
            else ""
        )
        live_context = (
            f"Specific Transaction: {specific_txn_text or 'None mentioned'}\n"
            f"Transactions ({total} total, {len(mismatches)} mismatched):\n"
            + ("\n".join(recent_lines) if recent_lines else "None")
            + f"\nReconciliation Runs: {len(runs)}, Open/Total Exceptions: {len(exceptions)}\n"
            + (
                f"Latest Run ({runs[0].created_at.strftime('%Y-%m-%d')}): {runs[0].source_filename} (Matched={runs[0].matched_count}, Exceptions={runs[0].exception_count})\n"
                if runs
                else ""
            )
            + "Runbooks:\n"
            + (
                "\n".join(f"[{s.source}] {s.excerpt}" for s in sources)
                if sources
                else "None"
            )
        )
        answer = llm.generate_text(
            "You are PayMind AI Assistant. Answer naturally and concisely (in the same language/style as the user) "
            "using ONLY the provided live organization data and conversation history. "
            "Use plain text without markdown asterisks (**). Never invent transaction IDs, amounts, dates, or statuses.",
            f"{history_block}User Question: {q}\n\nLive Organization Data:\n{live_context}",
        )
    else:
        # Offline deterministic fallback (used only when AI_PROVIDER=local without an LLM key)
        small_talk = (
            "hi",
            "hello",
            "hey",
            "theek",
            "kaise ho",
            "kaisa hai",
            "how are you",
            "thanks",
            "thank you",
            "shukriya",
        )
        if not txn_match and any(w in q_lower for w in small_talk):
            answer = (
                "Main theek hoon! Main PayMind AI Assistant hoon. "
                "Aap mujhse kisi bhi transaction (jaise TXN1001), stuck/mismatched payments, "
                "settlement reconciliation, ya uploaded runbooks ke baare mein pooch sakte hain.\n\n"
                "(Note: Abhi AI_PROVIDER=local mode active hai — full natural-language LLM "
                "ke liye .env mein AI_PROVIDER=openai aur OPENAI_API_KEY set karein.)"
            )
        else:
            if not txn_match:
                if total == 0:
                    parts.append("No transactions are recorded yet.")
                elif any(
                    k in q_lower
                    for k in ("reconcil", "settlement", "csv", "exception", "payout")
                ):
                    if runs:
                        latest = runs[0]
                        parts.append(
                            f"Latest reconciliation ({latest.source_filename}): "
                            f"{latest.matched_count} matched, {latest.exception_count} exceptions "
                            f"(total exceptions: {len(exceptions)})."
                        )
                    else:
                        parts.append("No settlement CSVs uploaded yet.")
                else:
                    latest = txns[0]
                    parts.append(
                        f"Latest payment: {latest.external_transaction_id} ({latest.gateway}) "
                        f"for {latest.amount:.2f} {latest.currency} "
                        f"[Gateway: {latest.gateway_status}, App: {latest.internal_status}].\n"
                        f"Summary: {total} tracked, {len(mismatches)} mismatched."
                    )
                    if mismatches:
                        parts.append(
                            "Mismatched:\n"
                            + "\n".join(
                                f"- {m.external_transaction_id}: {m.amount:.2f} {m.currency} ({m.gateway_status} vs {m.internal_status})"
                                for m in mismatches[:5]
                            )
                        )
            if relevant:
                parts.append(
                    f"Runbook ({relevant[0].source}): {relevant[0].text[:220]}"
                )
            answer = "\n\n".join(parts)

    UsageService(db).record_usage(ctx.organization_id, "ai_assistant")
    return AssistantResponse(
        answer=answer,
        sources=sources,
        data_checked=data_checked,
    )


@router.get("/widget.js", include_in_schema=False)
def embeddable_widget_js() -> Response:
    """Serve a self-contained embeddable PayMind AI chatbot widget script."""
    js = r"""(function(){
  var s=document.currentScript;
  var apiKey=(s&&s.getAttribute("data-api-key"))||"";
  var baseUrl=((s&&s.getAttribute("data-base-url"))||"http://localhost:8000").replace(/\/+$/,"");
  if(!apiKey){console.warn("[PayMind Widget] Missing data-api-key attribute.");}
  var root=document.createElement("div");
  root.id="paymind-widget-root";
  root.style.cssText="position:fixed;bottom:20px;right:20px;z-index:99999;font-family:system-ui,-apple-system,sans-serif;";
  var btn=document.createElement("button");
  btn.textContent="PayMind AI";
  btn.style.cssText="background:#18181b;color:#fff;border:1px solid #3f3f46;border-radius:9999px;padding:10px 16px;font-size:13px;font-weight:600;cursor:pointer;box-shadow:0 8px 24px rgba(0,0,0,0.25);";
  var box=document.createElement("div");
  box.style.cssText="display:none;width:340px;max-width:90vw;height:420px;background:#09090b;color:#fafafa;border:1px solid #27272a;border-radius:12px;box-shadow:0 16px 40px rgba(0,0,0,0.4);flex-direction:column;overflow:hidden;margin-bottom:10px;";
  box.innerHTML='<div style="padding:12px 14px;border-bottom:1px solid #27272a;display:flex;justify-content:space-between;align-items:center;font-size:13px;font-weight:600;"><span>PayMind AI Assistant</span><button id="pm-close" style="background:none;border:none;color:#a1a1aa;cursor:pointer;font-size:16px;">×</button></div><div id="pm-msgs" style="flex:1;overflow-y:auto;padding:12px;font-size:12px;line-height:1.5;"><div style="color:#a1a1aa;">Ask about any transaction (e.g. TXN1001), mismatches, or reconciliation.</div></div><form id="pm-form" style="padding:10px;border-top:1px solid #27272a;display:flex;gap:6px;"><input id="pm-in" placeholder="Ask PayMind..." style="flex:1;background:#18181b;color:#fff;border:1px solid #3f3f46;border-radius:6px;padding:7px 10px;font-size:12px;"/><button type="submit" style="background:#fff;color:#09090b;border:none;border-radius:6px;padding:7px 12px;font-size:12px;font-weight:600;cursor:pointer;">Ask</button></form>';
  root.appendChild(box);root.appendChild(btn);document.body.appendChild(root);
  btn.onclick=function(){box.style.display=box.style.display==="none"?"flex":"none";};
  box.querySelector("#pm-close").onclick=function(){box.style.display="none";};
  var msgs=box.querySelector("#pm-msgs");
  box.querySelector("#pm-form").onsubmit=function(e){
    e.preventDefault();
    var inp=box.querySelector("#pm-in");var q=inp.value.trim();if(!q)return;
    inp.value="";
    msgs.innerHTML+='<div style="margin:8px 0;text-align:right;"><span style="background:#27272a;padding:6px 10px;border-radius:8px;display:inline-block;">'+q.replace(/</g,"&lt;")+'</span></div>';
    fetch(baseUrl+"/api/v1/ai/assistant",{method:"POST",headers:{"Content-Type":"application/json","X-API-Key":apiKey},body:JSON.stringify({query:q})})
      .then(function(r){return r.json();})
      .then(function(d){
        var ans=(d.answer||d.detail||"Error").replace(/</g,"&lt;").replace(/\n/g,"<br/>");
        msgs.innerHTML+='<div style="margin:8px 0;"><span style="background:#18181b;border:1px solid #27272a;padding:8px 10px;border-radius:8px;display:inline-block;">'+ans+'</span></div>';
        msgs.scrollTop=msgs.scrollHeight;
      })
      .catch(function(){msgs.innerHTML+='<div style="color:#f87171;">Could not reach PayMind API.</div>';});
  };
})();"""
    return Response(content=js, media_type="application/javascript")
