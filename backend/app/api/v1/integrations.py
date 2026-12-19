import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.services.integration_service import (
    IntegrationCreateRequest,
    IntegrationResponse,
    IntegrationService,
    IntegrationTestResponse,
)

router = APIRouter(prefix="/integrations", tags=["Integrations"])


@router.get("", response_model=list[IntegrationResponse])
def list_integrations(
    ctx: AuthContext = Depends(require_permission(Permission.ORG_READ)),
    db: Session = Depends(get_db),
) -> list[IntegrationResponse]:
    """List configured connectors for the current organization."""
    return IntegrationService(db).list_for_organization(ctx.organization_id)


@router.post(
    "",
    response_model=IntegrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_integration(
    payload: IntegrationCreateRequest,
    ctx: AuthContext = Depends(require_permission(Permission.ORG_UPDATE)),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    """Register a payment gateway or Slack/webhook alerting integration."""
    actor_id = ctx.user.id if ctx.user else None
    return IntegrationService(db).create(
        organization_id=ctx.organization_id,
        actor_user_id=actor_id,
        payload=payload,
    )


@router.post(
    "/{integration_id}/test", response_model=IntegrationTestResponse
)
def test_integration(
    integration_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission(Permission.ORG_UPDATE)),
    db: Session = Depends(get_db),
) -> IntegrationTestResponse:
    """Validate connector configuration and health status."""
    return IntegrationService(db).test_connection(
        ctx.organization_id, integration_id
    )


@router.post("/{integration_id}/sync")
def sync_transaction_from_gateway(
    integration_id: uuid.UUID,
    payload: dict,
    ctx: AuthContext = Depends(require_permission(Permission.TRANSACTION_WRITE)),
    db: Session = Depends(get_db),
) -> dict:
    """Sync a transaction's live status from the configured payment gateway."""
    from fastapi import HTTPException
    from app.integrations.gateways import sync_transaction_status
    from app.repositories.transaction_repository import TransactionRepository

    ext_id = str(payload.get("external_transaction_id", "")).strip()
    if not ext_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="external_transaction_id is required.",
        )
    service = IntegrationService(db)
    record = service._get(ctx.organization_id, integration_id)
    gw_name = record.connector_type.upper()
    try:
        synced = sync_transaction_status(gw_name, ext_id, record.config_json or {})
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gateway sync failed: {exc}",
        ) from exc

    txn_repo = TransactionRepository(db)
    txn = txn_repo.get_by_external_id(ctx.organization_id, ext_id)
    if txn is not None:
        txn.gateway_status = synced["gateway_status"]
        db.add(txn)
        db.commit()
        synced["updated_transaction_id"] = str(txn.id)
    return synced


@router.delete("/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_integration(
    integration_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission(Permission.ORG_UPDATE)),
    db: Session = Depends(get_db),
) -> None:
    """Delete an integration configuration."""
    IntegrationService(db).delete(ctx.organization_id, integration_id)
