import httpx

from app.core.config import get_settings


def check_qdrant_health() -> tuple[bool, str | None]:
    """Verify Qdrant vector database readiness via its HTTP /readyz endpoint."""
    settings = get_settings()
    headers = {}
    if settings.QDRANT_API_KEY:
        headers["api-key"] = settings.QDRANT_API_KEY

    try:
        response = httpx.get(
            f"{settings.qdrant_base_url}/readyz",
            headers=headers,
            timeout=2.0,
        )
        if response.status_code == 200:
            return True, None
        return False, f"Unexpected status code: {response.status_code}"
    except Exception as exc:
        return False, str(exc)
