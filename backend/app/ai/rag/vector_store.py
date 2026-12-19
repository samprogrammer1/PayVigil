import uuid
from dataclasses import dataclass
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.core.config import get_settings

DEFAULT_COLLECTIONS = (
    "payment_runbooks",
    "incident_knowledge",
    "finance_policies",
)


@dataclass
class RetrievedChunk:
    """Retrieved document chunk with score and source metadata."""

    document_id: str
    document_type: str
    source: str
    chunk_index: int
    text: str
    score: float


class QdrantVectorStore:
    """Tenant-isolated Qdrant vector store wrapper."""

    def __init__(self, client: QdrantClient | None = None) -> None:
        if client is not None:
            self.client = client
        else:
            settings = get_settings()
            self.client = QdrantClient(
                url=settings.qdrant_base_url,
                api_key=settings.QDRANT_API_KEY or None,
                timeout=5.0,
            )

    def ensure_collection(
        self, collection_name: str, vector_size: int
    ) -> None:
        if not self.client.collection_exists(collection_name):
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=vector_size,
                    distance=models.Distance.COSINE,
                ),
            )

    def upsert_chunks(
        self,
        collection_name: str,
        organization_id: uuid.UUID,
        document_id: uuid.UUID,
        document_type: str,
        source: str,
        chunks: list[str],
        vectors: list[list[float]],
    ) -> None:
        if not chunks:
            return
        self.ensure_collection(collection_name, len(vectors[0]))

        points = [
            models.PointStruct(
                id=str(
                    uuid.uuid5(
                        uuid.NAMESPACE_DNS, f"{document_id}:{idx}"
                    )
                ),
                vector=vec,
                payload={
                    "organization_id": str(organization_id),
                    "document_id": str(document_id),
                    "document_type": document_type,
                    "source": source,
                    "chunk_index": idx,
                    "text": chunk,
                },
            )
            for idx, (chunk, vec) in enumerate(zip(chunks, vectors, strict=True))
        ]
        self.client.upsert(collection_name=collection_name, points=points)

    def search(
        self,
        collection_name: str,
        organization_id: uuid.UUID,
        query_vector: list[float],
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        try:
            exists = self.client.collection_exists(collection_name)
        except Exception as exc:
            import logging

            logging.getLogger(__name__).warning(
                "Qdrant unavailable during search (%s): %s",
                collection_name,
                exc,
            )
            return []

        if not exists:
            return []

        # Mandatory organization-level filter to prevent cross-tenant leakage
        tenant_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="organization_id",
                    match=models.MatchValue(value=str(organization_id)),
                )
            ]
        )
        response = self.client.query_points(
            collection_name=collection_name,
            query=query_vector,
            query_filter=tenant_filter,
            limit=top_k,
            with_payload=True,
        )
        results: list[RetrievedChunk] = []
        for point in response.points:
            payload: dict[str, Any] = point.payload or {}
            results.append(
                RetrievedChunk(
                    document_id=str(payload.get("document_id", "")),
                    document_type=str(payload.get("document_type", "")),
                    source=str(payload.get("source", "")),
                    chunk_index=int(payload.get("chunk_index", 0)),
                    text=str(payload.get("text", "")),
                    score=float(point.score),
                )
            )
        return results

    def delete_document(
        self,
        collection_name: str,
        organization_id: uuid.UUID,
        document_id: uuid.UUID,
    ) -> None:
        if not self.client.collection_exists(collection_name):
            return
        self.client.delete(
            collection_name=collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="organization_id",
                            match=models.MatchValue(value=str(organization_id)),
                        ),
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=str(document_id)),
                        ),
                    ]
                )
            ),
        )
