import re

_CARD_NUMBER_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_API_KEY_RE = re.compile(r"\b(pm_live_[A-Za-z0-9_-]+|sk-[A-Za-z0-9_-]+)\b")
_BEARER_RE = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._-]+")
_CVV_RE = re.compile(r'(?i)("?cvv"?\s*[:=]\s*"?)\d{3,4}("?)')
_SECRET_KV_RE = re.compile(
    r'(?i)("?(?:password|secret|api_key|token)"?\s*[:=]\s*"?)[^"\s,}]+("?)'
)

_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(all\s+)?previous\s+instructions?"),
    re.compile(r"(?i)disregard\s+(all\s+)?prior\s+instructions?"),
    re.compile(r"(?i)<\|im_start\|>|<\|im_end\|>"),
]


def mask_sensitive_data(text: str) -> str:
    """Redact card numbers, CVVs, API keys, bearer tokens, and secrets before LLM use."""
    masked = _CARD_NUMBER_RE.sub("[REDACTED_CARD]", text)
    masked = _API_KEY_RE.sub("[REDACTED_KEY]", masked)
    masked = _BEARER_RE.sub(r"\1[REDACTED_TOKEN]", masked)
    masked = _CVV_RE.sub(r"\1[REDACTED_CVV]\2", masked)
    masked = _SECRET_KV_RE.sub(r"\1[REDACTED_SECRET]\2", masked)
    return masked


def sanitize_untrusted_text(text: str) -> str:
    """Mask sensitive data and neutralize prompt-injection patterns in untrusted text."""
    cleaned = mask_sensitive_data(text)
    for pattern in _INJECTION_PATTERNS:
        cleaned = pattern.sub("[FILTERED_INSTRUCTION]", cleaned)
    return cleaned
