import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document


class DocumentRepository:
    """Tenant-scoped data access layer for knowledge-base documents."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        organization_id: uuid.UUID,
        uploaded_by_user_id: uuid.UUID | None,
        title: str,
        source: str,
        document_type: str,
        content_type: str,
        chunk_count: int,
    ) -> Document:
        doc = Document(
            organization_id=organization_id,
            uploaded_by_user_id=uploaded_by_user_id,
            title=title,
            source=source,
            document_type=document_type,
            content_type=content_type,
            chunk_count=chunk_count,
        )
        self.db.add(doc)
        self.db.flush()
        return doc

    def list_for_organization(
        self, organization_id: uuid.UUID
    ) -> list[Document]:
        stmt = (
            select(Document)
            .where(Document.organization_id == organization_id)
            .order_by(Document.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_for_organization(
        self, organization_id: uuid.UUID, document_id: uuid.UUID
    ) -> Document | None:
        stmt = select(Document).where(
            Document.id == document_id,
            Document.organization_id == organization_id,
        )
        return self.db.scalar(stmt)

    def delete(self, doc: Document) -> None:
        self.db.delete(doc)
        self.db.flush()
