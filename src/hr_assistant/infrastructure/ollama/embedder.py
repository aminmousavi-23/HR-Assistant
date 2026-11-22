from collections.abc import Sequence
from typing import Any

import httpx

from hr_assistant.application.errors import EmbeddingError


class OllamaEmbedder:
    """Adapter for the `Embedder` port using Ollama's /api/embed.

    - `truncate=false`: an input longer than the context window is an error, never silently cut.
    - `options.num_ctx` is set explicitly instead of relying on the model default.
    - Model-specific prompt formats live here: embeddinggemma needs task prefixes, other models
      (for example bge-m3) take plain text.
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        model: str,
        dimensions: int,
        context: int = 2048,
        keep_alive: str = "10m",
    ) -> None:
        self._client = client
        self._model = model
        self._dimensions = dimensions
        self._context = context
        self._keep_alive = keep_alive
        self._gemma_format = model.split(":")[0] == "embeddinggemma"

    @property
    def model(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def format_document(self, *, title: str, text: str) -> str:
        if self._gemma_format:
            return f"title: {title or 'none'} | text: {text}"
        return text

    def format_query(self, text: str) -> str:
        if self._gemma_format:
            return f"task: search result | query: {text}"
        return text

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        payload: dict[str, Any] = {
            "model": self._model,
            "input": list(texts),
            "truncate": False,
            "keep_alive": self._keep_alive,
            "options": {"num_ctx": self._context},
        }
        try:
            response = await self._post(payload)
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"cannot reach Ollama: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise EmbeddingError(f"Ollama returned {response.status_code}: {response.text[:200]}")
        vectors = response.json().get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise EmbeddingError("Ollama returned an unexpected number of embeddings")
        return [[float(value) for value in vector] for vector in vectors]

    async def _post(self, payload: dict[str, Any]) -> httpx.Response:
        try:
            return await self._client.post("/api/embed", json=payload)
        except httpx.TransportError:
            # one retry: the model may have been unloading when the first request arrived
            return await self._client.post("/api/embed", json=payload)
