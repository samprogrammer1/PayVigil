import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.agents.investigation_graph import build_investigation_graph
from app.models.investigation import InvestigationReport
from app.schemas.investigation import (
    InvestigationCreateRequest,
    InvestigationReportResponse,
    InvestigationReviewRequest,
)


class InvestigationService:
    """Orchestrates and persists LangGraph payment investigations."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def run_investigation(
        self,
        organization_id: uuid.UUID,
        role_name: str,
        actor_user_id: uuid.UUID | None,
        payload: InvestigationCreateRequest,
    ) -> InvestigationReportResponse:
        graph = build_investigation_graph(self.db)
        thread_id = str(uuid.uuid4())
        final_state = graph.invoke(
            {
                "organization_id": str(organization_id),
                "role_name": role_name,
                "query": payload.query,
                "transaction_id": payload.transaction_id,
                "permission_granted": False,
                "transaction_evidence": None,
                "payment_events": [],
                "webhook_evidence": [],
                "doc_references": [],
                "confirmed_facts": [],
                "hypotheses": [],
                "recommended_steps": [],
                "summary": "",
                "confidence_note": "",
                "requires_human_review": False,
                "errors": [],
            },
            config={"configurable": {"thread_id": thread_id}},
        )

        if not final_state.get("permission_granted", False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to run AI investigation.",
            )

        report_status = (
            "PENDING_REVIEW"
            if final_state.get("requires_human_review")
            else "COMPLETED"
        )
        report = InvestigationReport(
            organization_id=organization_id,
            created_by_user_id=actor_user_id,
            external_transaction_id=final_state.get("transaction_id"),
            query=final_state["query"],
            status=report_status,
            summary=final_state["summary"],
            confirmed_facts_json=final_state.get("confirmed_facts", []),
            hypotheses_json=final_state.get("hypotheses", []),
            recommended_steps_json=final_state.get("recommended_steps", []),
            evidence_json={
                "transaction": final_state.get("transaction_evidence"),
                "payment_events": final_state.get("payment_events", []),
                "webhook_deliveries": final_state.get("webhook_evidence", []),
            },
            sources_json=final_state.get("doc_references", []),
            confidence_note=final_state.get("confidence_note", ""),
        )
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        from app.services.usage_service import UsageService

        UsageService(self.db).record_usage(organization_id, "ai_investigation")
        return InvestigationReportResponse.model_validate(report)

    def list_investigations(
        self, organization_id: uuid.UUID
    ) -> list[InvestigationReportResponse]:
        stmt = (
            select(InvestigationReport)
            .where(InvestigationReport.organization_id == organization_id)
            .order_by(InvestigationReport.created_at.desc())
        )
        rows = list(self.db.scalars(stmt).all())
        return [InvestigationReportResponse.model_validate(r) for r in rows]

    def get_investigation(
        self, organization_id: uuid.UUID, investigation_id: uuid.UUID
    ) -> InvestigationReportResponse:
        stmt = select(InvestigationReport).where(
            InvestigationReport.id == investigation_id,
            InvestigationReport.organization_id == organization_id,
        )
        report = self.db.scalar(stmt)
        if report is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Investigation report not found.",
            )
        return InvestigationReportResponse.model_validate(report)

    def review_investigation(
        self,
        organization_id: uuid.UUID,
        investigation_id: uuid.UUID,
        reviewer_user_id: uuid.UUID | None,
        payload: InvestigationReviewRequest,
    ) -> InvestigationReportResponse:
        stmt = select(InvestigationReport).where(
            InvestigationReport.id == investigation_id,
            InvestigationReport.organization_id == organization_id,
        )
        report = self.db.scalar(stmt)
        if report is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Investigation report not found.",
            )
        report.status = payload.decision
        report.review_notes = payload.review_notes
        report.reviewed_by_user_id = reviewer_user_id
        report.reviewed_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(report)
        return InvestigationReportResponse.model_validate(report)
