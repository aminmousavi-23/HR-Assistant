import httpx


def create_ollama_http_client(base_url: str, *, timeout_s: float = 5.0) -> httpx.AsyncClient:
    """HTTP client for lightweight Ollama calls (health checks).

    The LLM and embedding adapters (later steps) use their own clients with longer timeouts.
    """
    return httpx.AsyncClient(base_url=base_url, timeout=httpx.Timeout(timeout_s))


def create_ollama_embedding_client(base_url: str, *, timeout_s: float = 300.0) -> httpx.AsyncClient:
    """HTTP client for embedding requests: CPU inference of a batch can take a while."""
    return httpx.AsyncClient(base_url=base_url, timeout=httpx.Timeout(timeout_s, connect=5.0))
