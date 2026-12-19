class PayMindError(Exception):
    """Base exception for PayMind SDK errors."""


class PayMindAPIError(PayMindError):
    """Raised when the PayMind API returns a 4xx or 5xx error response."""

    def __init__(
        self,
        message: str,
        status_code: int,
        detail: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail


class PayMindConnectionError(PayMindError):
    """Raised when the SDK cannot reach the PayMind API or times out."""
