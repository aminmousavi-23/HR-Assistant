"""HR Assistant: a production-grade RAG assistant for Persian/English HR documents."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("hr-assistant")
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.0.0"

__all__ = ["__version__"]
