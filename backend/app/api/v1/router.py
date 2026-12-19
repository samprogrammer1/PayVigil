from fastapi import APIRouter

from app.api.v1.ai import router as ai_router
from app.api.v1.api_keys import router as api_keys_router
from app.api.v1.audit import router as audit_router
from app.api.v1.auth import router as auth_router
from app.api.v1.documents import router as documents_router
from app.api.v1.health import router as health_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.investigations import router as investigations_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.reconciliation import router as reconciliation_router
from app.api.v1.transactions import router as transactions_router
from app.api.v1.usage import router as usage_router
from app.api.v1.webhooks import router as webhooks_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(organizations_router)
api_v1_router.include_router(api_keys_router)
api_v1_router.include_router(transactions_router)
api_v1_router.include_router(webhooks_router)
api_v1_router.include_router(documents_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(investigations_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(reconciliation_router)
api_v1_router.include_router(usage_router)
api_v1_router.include_router(integrations_router)
