import httpx
import pytest

from hr_assistant.application.health import HealthStatus, ProbeResult
from hr_assistant.infrastructure.ollama.probe import OllamaProbe, is_model_available

REQUIRED = ("embeddinggemma", "gemma3:4b")


async def run_probe(models: list[str], *, status_code: int = 200) -> ProbeResult:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(status_code, json={"models": [{"name": m} for m in models]})

    async with httpx.AsyncClient(
        base_url="http://ollama.test", transport=httpx.MockTransport(handler)
    ) as client:
        return await OllamaProbe(client, REQUIRED).check()


async def test_up_when_all_required_models_are_present() -> None:
    result = await run_probe(["embeddinggemma:latest", "gemma3:4b", "qwen3:4b"])

    assert result.status is HealthStatus.UP


async def test_down_and_names_the_missing_models() -> None:
    result = await run_probe(["embeddinggemma:latest"])

    assert result.status is HealthStatus.DOWN
    assert result.detail == "missing models: gemma3:4b"


async def test_http_errors_are_raised_for_the_use_case_to_report() -> None:
    with pytest.raises(httpx.HTTPStatusError):
        await run_probe([], status_code=500)


@pytest.mark.parametrize(
    ("wanted", "available", "expected"),
    [
        ("embeddinggemma", {"embeddinggemma:latest"}, True),
        ("embeddinggemma", {"embeddinggemma:300m"}, False),
        ("gemma3:4b", {"gemma3:4b"}, True),
        ("gemma3:4b", {"gemma3:latest"}, False),
        ("qwen3:4b", set(), False),
    ],
)
def test_is_model_available(wanted: str, available: set[str], expected: bool) -> None:
    assert is_model_available(wanted, available) is expected
