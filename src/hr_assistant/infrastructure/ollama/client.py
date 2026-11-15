import httpx


def create_ollama_http_client(base_url: str, *, timeout_s: float = 5.0) -> httpx.AsyncClient:
    """HTTP client for lightweight Ollama calls (health checks).

    The LLM and embedding adapters (later steps) use their own clients with longer timeouts.
    """
    return httpx.AsyncClient(base_url=base_url, timeout=httpx.Timeout(timeout_s))
