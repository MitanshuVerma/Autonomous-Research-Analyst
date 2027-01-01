"""Provider-neutral LLM interface and Gemini REST implementation."""

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import RateLimitError, ServiceUnavailableError

logger = logging.getLogger("app.providers.llm")


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """Normalized text response returned by any LLM provider adapter."""

    text: str
    model_name: str


class LLMProvider(ABC):
    """Abstract interface isolating workflow services from vendor-specific LLM SDKs."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Identifier of the configured model."""

    @abstractmethod
    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.2,
    ) -> LLMResponse:
        """Generate a schema-constrained JSON string response from the model."""


class GeminiLLMProvider(LLMProvider):
    """Gemini REST API adapter using header-based auth and structured JSON output."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout_seconds: float = 45.0,
        rate_limit_retries: int = 3,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._rate_limit_retries = max(0, rate_limit_retries)
        self._client = client

    @property
    def model_name(self) -> str:
        return self._model

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.2,
    ) -> LLMResponse:
        url = f"{self._base_url}/models/{self._model}:generateContent"
        generation_config: dict[str, Any] = {
            "temperature": temperature,
            "responseMimeType": "application/json",
        }
        if json_schema is not None:
            generation_config["responseJsonSchema"] = _strip_unsupported_schema_keys(json_schema)

        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": generation_config,
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }

        response: httpx.Response | None = None
        for attempt in range(self._rate_limit_retries + 1):
            try:
                if self._client is not None:
                    response = await self._client.post(
                        url, json=payload, headers=headers, timeout=self._timeout_seconds
                    )
                else:
                    async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                        response = await client.post(url, json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                logger.warning("llm.timeout", extra={"model": self._model})
                raise ServiceUnavailableError(
                    message="The language model request timed out. Please retry.",
                    code="llm_timeout",
                ) from exc
            except httpx.HTTPError as exc:
                logger.warning(
                    "llm.network_error",
                    extra={"model": self._model, "error_type": type(exc).__name__},
                )
                raise ServiceUnavailableError(
                    message="Unable to reach the language model provider.",
                    code="llm_unavailable",
                ) from exc

            if response.status_code != 429 or attempt >= self._rate_limit_retries:
                break

            retry_after_raw = response.headers.get("Retry-After")
            delay = 2.0 * (2**attempt)
            if retry_after_raw and retry_after_raw.strip().isdigit():
                delay = min(20.0, max(1.0, float(retry_after_raw.strip())))
            logger.warning(
                "llm.rate_limited_retrying",
                extra={"model": self._model, "attempt": attempt + 1, "delay_s": delay},
            )
            await asyncio.sleep(delay)

        assert response is not None
        if response.status_code == 429:
            logger.warning("llm.rate_limited", extra={"model": self._model})
            raise RateLimitError("The language model provider rate limit was reached.")
        if response.status_code >= 400:
            logger.warning(
                "llm.http_error",
                extra={"model": self._model, "status_code": response.status_code},
            )
            raise ServiceUnavailableError(
                message="The language model provider returned an error.",
                code="llm_provider_error",
            )

        try:
            data = response.json()
            candidates = data.get("candidates") or []
            parts = candidates[0]["content"]["parts"]
            text = "".join(str(part.get("text", "")) for part in parts if isinstance(part, dict))
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.warning("llm.malformed_response", extra={"model": self._model})
            raise ServiceUnavailableError(
                message="The language model returned an unreadable response.",
                code="llm_malformed_response",
            ) from exc

        if not text.strip():
            raise ServiceUnavailableError(
                message="The language model returned an empty response.",
                code="llm_empty_response",
            )

        return LLMResponse(text=text, model_name=self._model)


_UNSUPPORTED_SCHEMA_KEYS: frozenset[str] = frozenset(
    {
        "title",
        "$schema",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "format",
        "default",
    }
)


def _strip_unsupported_schema_keys(node: Any) -> Any:
    """Remove JSON Schema keywords rejected or over-constrained by Gemini responseJsonSchema.

    Preserves user-defined field names inside ``properties`` and ``$defs`` dicts
    (for example, a model property literally named ``title``).
    """
    if isinstance(node, dict):
        result: dict[str, Any] = {}
        for key, value in node.items():
            if key in _UNSUPPORTED_SCHEMA_KEYS:
                continue
            if key in {"properties", "$defs"} and isinstance(value, dict):
                result[key] = {
                    prop_name: _strip_unsupported_schema_keys(prop_schema)
                    for prop_name, prop_schema in value.items()
                }
            else:
                result[key] = _strip_unsupported_schema_keys(value)
        return result
    if isinstance(node, list):
        return [_strip_unsupported_schema_keys(item) for item in node]
    return node


def build_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured LLMProvider or raise 503 if credentials are missing."""
    if settings.llm_provider == "gemini":
        if not settings.gemini_api_key:
            raise ServiceUnavailableError(
                message="GEMINI_API_KEY is not configured on the backend.",
                code="llm_not_configured",
            )
        return GeminiLLMProvider(
            api_key=settings.gemini_api_key,
            model=settings.llm_model,
            base_url=settings.gemini_api_base_url,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    raise ServiceUnavailableError(
        message=f"Unsupported LLM provider '{settings.llm_provider}'.",
        code="llm_provider_unsupported",
    )
