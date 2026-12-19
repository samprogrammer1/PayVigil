from fastapi import HTTPException, status

ALLOWED_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".log"}


def extract_text_from_upload(filename: str, raw_bytes: bytes) -> str:
    """Validate file extension and decode UTF-8 text safely."""
    lower = filename.lower()
    if not any(lower.endswith(ext) for ext in ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Unsupported file type. Allowed extensions: "
                + ", ".join(sorted(ALLOWED_EXTENSIONS))
            ),
        )
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be valid UTF-8 text.",
        ) from exc

    if not text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded document is empty.",
        )
    return text


def chunk_text(
    text: str, chunk_size: int = 800, overlap: int = 120
) -> list[str]:
    """Split text into overlapping character chunks."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(cleaned):
        end = start + chunk_size
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(cleaned):
            break
        start += step
    return chunks
