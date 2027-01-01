"""Embedding provider interface, Gemini REST adapter, and cosine similarity helper."""

import logging
import math
from abc import ABC, abstractmethod

import httpx

from app.core.config import Settings
from app.core.errors import RateLimitError, ServiceUnavailableError, ValidationAppError

logger = logging.getLogger("app.services.embeddings")


class EmbeddingProvider(ABC):
    """Abstract embedding generator ensuring consistent model/dimension metadata."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Configured embedding model identifier."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Expected vector dimension."""

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Return one embedding vector per input string in order."""


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Gemini REST embedding adapter using header-based auth and dimension verification."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-embedding-001",
        dimension: int = 768,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout_seconds: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._dimension = dimension
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._client = client

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dimension(self) -> int:
        return self._dimension

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        url = f"{self._base_url}/models/{self._model}:batchEmbedContents"
        payload = {
            "requests": [
                {
                    "model": f"models/{self._model}",
                    "content": {"parts": [{"text": text}]},
                    "outputDimensionality": self._dimension,
                }
                for text in texts
            ]
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }

        try:
            if self._client is not None:
                response = await self._client.post(
                    url, json=payload, headers=headers, timeout=self._timeout_seconds
                )
            else:
                async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                    response = await client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            logger.warning("embeddings.timeout", extra={"model": self._model})
            raise ServiceUnavailableError(
                message="The embedding request timed out.", code="embeddings_timeout"
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "embeddings.network_error",
                extra={"model": self._model, "error_type": type(exc).__name__},
            )
            raise ServiceUnavailableError(
                message="Unable to reach the embedding provider.", code="embeddings_unavailable"
            ) from exc

        if response.status_code == 429:
            raise RateLimitError("The embedding provider rate limit was reached.")
        if response.status_code >= 400:
            logger.warning(
                "embeddings.http_error",
                extra={"model": self._model, "status_code": response.status_code},
            )
            raise ServiceUnavailableError(
                message="The embedding provider returned an error.",
                code="embeddings_provider_error",
            )

        try:
            data = response.json()
            embeddings_raw = data["embeddings"]
            vectors = [[float(v) for v in item["values"]] for item in embeddings_raw]
        except (ValueError, KeyError, TypeError) as exc:
            raise ServiceUnavailableError(
                message="The embedding provider returned an invalid payload.",
                code="embeddings_malformed_response",
            ) from exc

        if len(vectors) != len(texts):
            raise ServiceUnavailableError(
                message="Embedding count did not match input batch size.",
                code="embeddings_count_mismatch",
            )

        for vec in vectors:
            if len(vec) != self._dimension:
                raise ValidationAppError(
                    message=(
                        f"Embedding dimension mismatch: expected {self._dimension}, "
                        f"received {len(vec)}."
                    ),
                    code="embedding_dimension_mismatch",
                )

        return vectors


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length float vectors."""
    if len(vec_a) != len(vec_b) or not vec_a:
        raise ValueError("Vectors must be non-empty and share the same dimension.")
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def build_embedding_provider(settings: Settings) -> EmbeddingProvider | None:
    """Return configured EmbeddingProvider, or None when API key is not configured."""
    if settings.embedding_provider == "gemini" and settings.gemini_api_key:
        return GeminiEmbeddingProvider(
            api_key=settings.gemini_api_key,
            model=settings.embedding_model,
            dimension=settings.embedding_dimension,
            base_url=settings.gemini_api_base_url,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    return None
