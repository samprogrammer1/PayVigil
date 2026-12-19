import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.payment import Transaction
from app.models.reconciliation import (
    ReconciliationItem,
    ReconciliationRun,
    Settlement,
)
from app.reconciliation.engine import (
    InternalTransactionRecord,
    parse_settlement_csv,
    reconcile_transactions,
)
from app.schemas.reconciliation import (
    ReconciliationExceptionReviewRequest,
    ReconciliationItemResponse,
    ReconciliationRunDetailResponse,
    ReconciliationRunResponse,
)
from app.services.audit_service import AuditService


class ReconciliationService:
    """Service for deterministic CSV settlement reconciliation and exception review."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upload_and_reconcile(
        self,
        organization_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        actor_api_key_id: uuid.UUID | None,
        filename: str,
        raw_bytes: bytes,
    ) -> ReconciliationRunDetailResponse:
        try:
            csv_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Settlement CSV must be valid UTF-8.",
            ) from exc

        try:
            valid_rows, row_errors = parse_settlement_csv(csv_text)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        if not valid_rows and row_errors:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "message": "No valid settlement rows found in CSV.",
                    "row_errors": row_errors,
                },
            )

        txns = list(
            self.db.scalars(
                select(Transaction).where(
                    Transaction.organization_id == organization_id
                )
            ).all()
        )
        internal_records = [
            InternalTransactionRecord(
                id=t.id,
                external_transaction_id=t.external_transaction_id,
                gateway=t.gateway,
                amount=t.amount,
                currency=t.currency,
                internal_status=t.internal_status,
            )
            for t in txns
        ]

        result = reconcile_transactions(
            internal_txns=internal_records,
            settlement_rows=valid_rows,
            row_errors=row_errors,
        )

        run_status = (
            "COMPLETED_WITH_EXCEPTIONS"
            if (result.exception_count > 0 or result.row_errors)
            else "COMPLETED"
        )
        run = ReconciliationRun(
            organization_id=organization_id,
            created_by_user_id=actor_user_id,
            source_filename=filename,
            status=run_status,
            total_settlement_rows=len(valid_rows),
            matched_count=result.matched_count,
            exception_count=result.exception_count,
            total_internal_amount=result.total_internal_amount,
            total_settlement_amount=result.total_settlement_amount,
            row_errors_json=result.row_errors,
        )
        self.db.add(run)
        self.db.flush()

        for row in valid_rows:
            self.db.add(
                Settlement(
                    organization_id=organization_id,
                    reconciliation_run_id=run.id,
                    external_transaction_id=row.external_transaction_id,
                    gateway=row.gateway,
                    gateway_reference=row.gateway_reference,
                    amount=row.amount,
                    currency=row.currency,
                    status=row.status,
                )
            )

        for item in result.items:
            self.db.add(
                ReconciliationItem(
                    organization_id=organization_id,
                    reconciliation_run_id=run.id,
                    transaction_id=item.transaction_id,
                    external_transaction_id=item.external_transaction_id,
                    classification=item.classification,
                    internal_amount=item.internal_amount,
                    settlement_amount=item.settlement_amount,
                    discrepancy_amount=item.discrepancy_amount,
                    currency=item.currency,
                    review_status=(
                        "RESOLVED"
                        if item.classification == "MATCHED"
                        else "OPEN"
                    ),
                    ai_explanation=item.ai_explanation,
                )
            )

        self.db.commit()
        AuditService(self.db).record(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            actor_api_key_id=actor_api_key_id,
            action="reconciliation.upload",
            resource_type="reconciliation_run",
            resource_id=str(run.id),
            status="COMPLETED",
            details={
                "matched": result.matched_count,
                "exceptions": result.exception_count,
                "row_errors": len(result.row_errors),
            },
        )
        return self.get_run(organization_id, run.id)

    def list_runs(
        self, organization_id: uuid.UUID
    ) -> list[ReconciliationRunResponse]:
        stmt = (
            select(ReconciliationRun)
            .where(ReconciliationRun.organization_id == organization_id)
            .order_by(ReconciliationRun.created_at.desc())
        )
        rows = list(self.db.scalars(stmt).all())
        return [ReconciliationRunResponse.model_validate(r) for r in rows]

    def get_run(
        self, organization_id: uuid.UUID, run_id: uuid.UUID
    ) -> ReconciliationRunDetailResponse:
        stmt = (
            select(ReconciliationRun)
            .options(selectinload(ReconciliationRun.items))
            .where(
                ReconciliationRun.id == run_id,
                ReconciliationRun.organization_id == organization_id,
            )
        )
        run = self.db.scalar(stmt)
        if run is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reconciliation run not found.",
            )
        return ReconciliationRunDetailResponse.model_validate(run)

    def list_exceptions(
        self, organization_id: uuid.UUID, run_id: uuid.UUID | None = None
    ) -> list[ReconciliationItemResponse]:
        filters = [
            ReconciliationItem.organization_id == organization_id,
            ReconciliationItem.classification != "MATCHED",
        ]
        if run_id is not None:
            # Verify run belongs to organization
            self.get_run(organization_id, run_id)
            filters.append(ReconciliationItem.reconciliation_run_id == run_id)

        stmt = (
            select(ReconciliationItem)
            .where(*filters)
            .order_by(ReconciliationItem.created_at.desc())
        )
        rows = list(self.db.scalars(stmt).all())
        return [ReconciliationItemResponse.model_validate(r) for r in rows]

    def review_exception(
        self,
        organization_id: uuid.UUID,
        run_id: uuid.UUID,
        item_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        payload: ReconciliationExceptionReviewRequest,
    ) -> ReconciliationItemResponse:
        stmt = select(ReconciliationItem).where(
            ReconciliationItem.id == item_id,
            ReconciliationItem.reconciliation_run_id == run_id,
            ReconciliationItem.organization_id == organization_id,
        )
        item = self.db.scalar(stmt)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reconciliation exception item not found.",
            )
        item.review_status = payload.review_status
        item.notes = payload.notes
        self.db.commit()
        self.db.refresh(item)
        AuditService(self.db).record(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="reconciliation.review_exception",
            resource_type="reconciliation_item",
            resource_id=str(item.id),
            status=payload.review_status,
        )
        return ReconciliationItemResponse.model_validate(item)
