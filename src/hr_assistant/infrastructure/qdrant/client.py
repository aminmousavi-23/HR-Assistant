from qdrant_client import AsyncQdrantClient


def create_qdrant_client(url: str, *, timeout_s: int = 10) -> AsyncQdrantClient:
    """Create an async Qdrant client (REST). It connects lazily on first use."""
    return AsyncQdrantClient(url=url, timeout=timeout_s)
