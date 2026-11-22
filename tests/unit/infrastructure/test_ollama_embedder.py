import json

import httpx
import pytest

from hr_assistant.application.errors import EmbeddingError
from hr_assistant.infrastructure.ollama.embedder import OllamaEmbedder


def make_embedder(
    handler: httpx.MockTransport, *, model: str = "embeddinggemma", dimensions: int = 3
) -> tuple[OllamaEmbedder, httpx.AsyncClient]:
    client = httpx.AsyncClient(base_url="http://ollama.test", transport=handler)
    return OllamaEmbedder(client, model=model, dimensions=dimensions, context=2048), client


def test_embeddinggemma_uses_its_task_prefixes() -> None:
    embedder, _ = make_embedder(httpx.MockTransport(lambda r: httpx.Response(200)))

    assert embedder.format_query("annual leave") == "task: search result | query: annual leave"
    assert embedder.format_document(title="Policy > Leave", text="26 days") == (
        "title: Policy > Leave | text: 26 days"
    )
    assert embedder.format_document(title="", text="x") == "title: none | text: x"


def test_other_models_get_plain_text() -> None:
    embedder, _ = make_embedder(httpx.MockTransport(lambda r: httpx.Response(200)), model="bge-m3")

    assert embedder.format_query("annual leave") == "annual leave"
    assert embedder.format_document(title="Policy", text="26 days") == "26 days"


async def test_request_disables_truncation_and_sets_the_context() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]})

    embedder, client = make_embedder(httpx.MockTransport(handler))
    async with client:
        vectors = await embedder.embed(["a", "b"])

    assert vectors == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
    assert seen["model"] == "embeddinggemma"
    assert seen["input"] == ["a", "b"]
    assert seen["truncate"] is False
    assert seen["options"] == {"num_ctx": 2048}


async def test_oversized_input_is_an_error_not_a_silent_cut() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "input length exceeds the context length"})

    embedder, client = make_embedder(httpx.MockTransport(handler))
    async with client:
        with pytest.raises(EmbeddingError, match="400"):
            await embedder.embed(["x"])


async def test_wrong_number_of_embeddings_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2, 0.3]]})

    embedder, client = make_embedder(httpx.MockTransport(handler))
    async with client:
        with pytest.raises(EmbeddingError, match="unexpected number"):
            await embedder.embed(["a", "b"])


async def test_unreachable_ollama_is_reported_clearly() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    embedder, client = make_embedder(httpx.MockTransport(handler))
    async with client:
        with pytest.raises(EmbeddingError, match="cannot reach Ollama"):
            await embedder.embed(["a"])


async def test_empty_input_makes_no_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    embedder, client = make_embedder(httpx.MockTransport(handler))
    async with client:
        assert await embedder.embed([]) == []
