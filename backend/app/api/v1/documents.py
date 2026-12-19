import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.schemas.ai import DocumentResponse, DocumentType
from app.services.rag_service import RagService

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    document_type: DocumentType = Form(default=DocumentType.PAYMENT_RUNBOOK),
    title: str | None = Form(default=None),
    ctx: AuthContext = Depends(require_permission(Permission.AI_INVESTIGATE)),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    """Upload, sanitize, chunk, and index a knowledge-base document."""
    raw_bytes = await file.read()
    actor_id = ctx.user.id if ctx.user else None
    return RagService(db).upload_document(
        organization_id=ctx.organization_id,
        uploaded_by_user_id=actor_id,
        filename=file.filename or "document.txt",
        content_type=file.content_type or "text/plain",
        raw_bytes=raw_bytes,
        document_type=document_type,
        title=title,
    )


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    ctx: AuthContext = Depends(require_permission(Permission.ORG_READ)),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    """List indexed knowledge-base documents for the current organization."""
    return RagService(db).list_documents(ctx.organization_id)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission(Permission.AI_INVESTIGATE)),
    db: Session = Depends(get_db),
) -> None:
    """Delete a knowledge-base document and its Qdrant vectors."""
    RagService(db).delete_document(ctx.organization_id, document_id)
