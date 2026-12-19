from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from app.core.config import get_settings

T = TypeVar("T", bound=BaseModel)


class LLMProvider(Protocol):
    """Provider-agnostic LLM interface."""

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a plain text response."""
        ...

    def generate_structured(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> T:
        """Generate a structured Pydantic model response."""
        ...


class OpenAILLMProvider:
    """LangChain-backed OpenAI & OpenAI-compatible (Groq/Ollama/OpenRouter) provider."""

    def __init__(
        self, api_key: str, model: str, base_url: str | None = None
    ) -> None:
        from langchain_openai import ChatOpenAI

        self._client = ChatOpenAI(
            api_key=api_key,
            model=model,
            base_url=base_url or None,
            temperature=0.0,
        )

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage

        result = self._client.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )
        return str(result.content)

    def generate_structured(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> T:
        from langchain_core.messages import HumanMessage, SystemMessage

        structured = self._client.with_structured_output(schema)
        return structured.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )


class LocalGroundedLLMProvider:
    """Deterministic offline LLM provider for local dev & tests without API keys."""

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        if "NO_EVIDENCE" in user_prompt or "Context:\n(none)" in user_prompt:
            return (
                "Insufficient evidence in the knowledge base to answer this "
                "question."
            )
        return (
            "Based on the retrieved documentation, review the referenced "
            "runbook sections for diagnostic and remediation steps."
        )

    def generate_structured(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> T:
        # Build a minimal valid instance using schema defaults or sensible placeholders
        fields: dict[str, Any] = {}
        for name, field in schema.model_fields.items():
            if field.default is not None:
                fields[name] = field.default
            elif field.annotation is str:
                fields[name] = self.generate_text(system_prompt, user_prompt)
            elif field.annotation is bool:
                fields[name] = False
            elif field.annotation is float:
                fields[name] = 0.5
        return schema.model_validate(fields)


def _extract_text(content: Any) -> str:
    """Normalize LangChain AIMessage.content (str or list of content blocks) to plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(p for p in parts if p).strip()
    return str(content)


class GeminiLLMProvider:
    """LangChain-backed Google Gemini LLM provider."""

    def __init__(self, api_key: str, model: str) -> None:
        from langchain_google_genai import ChatGoogleGenerativeAI

        self._client = ChatGoogleGenerativeAI(
            google_api_key=api_key,
            model=model,
            temperature=0.0,
        )

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage

        result = self._client.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )
        return _extract_text(result.content)

    def generate_structured(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> T:
        from langchain_core.messages import HumanMessage, SystemMessage

        structured = self._client.with_structured_output(schema)
        return structured.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )


class AnthropicLLMProvider:
    """LangChain-backed Anthropic Claude LLM provider."""

    def __init__(self, api_key: str, model: str) -> None:
        from langchain_anthropic import ChatAnthropic

        self._client = ChatAnthropic(
            api_key=api_key,
            model=model,
            temperature=0.0,
        )

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage

        result = self._client.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )
        return str(result.content)

    def generate_structured(
        self, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> T:
        from langchain_core.messages import HumanMessage, SystemMessage

        structured = self._client.with_structured_output(schema)
        return structured.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )


def get_llm_provider() -> LLMProvider:
    """Factory returning the configured LLM provider from unified AI_* settings."""
    settings = get_settings()
    api_key = settings.effective_ai_api_key
    model = settings.effective_ai_model
    base_url = settings.AI_BASE_URL or settings.OPENAI_BASE_URL

    if settings.AI_PROVIDER == "openai" and api_key:
        return OpenAILLMProvider(
            api_key=api_key,
            model=model,
            base_url=base_url,
        )
    if settings.AI_PROVIDER == "gemini" and api_key:
        return GeminiLLMProvider(api_key=api_key, model=model)
    if settings.AI_PROVIDER == "anthropic" and api_key:
        return AnthropicLLMProvider(api_key=api_key, model=model)
    return LocalGroundedLLMProvider()
