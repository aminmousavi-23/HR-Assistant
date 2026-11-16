"""Measure real token density of the embedding model on Persian and English text.

Why: chunk sizes must fit the embedding model's context window (embeddinggemma: 2048 tokens)
and Persian needs more tokens per word than English. Measure instead of guessing.

Usage (Ollama running, model pulled):
    uv run python -m hr_assistant.bootstrap.calibrate_tokens
    uv run python -m hr_assistant.bootstrap.calibrate_tokens --model bge-m3 --sizes 50 100 200

It sends growing samples to Ollama's /api/embed with truncate=false (so an oversized input is an
error instead of being silently cut) and reads `prompt_eval_count`, the real token count.
"""

import argparse
import asyncio
import sys
from pathlib import Path

import httpx

from hr_assistant.config.settings import get_settings
from hr_assistant.domain.text import normalize_text

DEFAULT_SIZES = (25, 50, 100, 200, 400, 800)
CONTEXT_SAFETY_FACTOR = 0.8  # leave headroom for the document prefix and tokenizer differences


def repeat_to_words(text: str, words: int) -> str:
    """Cycle through the words of `text` until the sample has exactly `words` words."""
    source = text.split()
    if not source:
        msg = "sample text is empty"
        raise ValueError(msg)
    return " ".join(source[i % len(source)] for i in range(words))


def tokens_per_word(token_count: int, words: int) -> float:
    return token_count / words


def safe_words_per_chunk(tokens_per_word_ratio: float, context_tokens: int) -> int:
    """How many words fit in the context window with the safety margin applied."""
    return int(context_tokens * CONTEXT_SAFETY_FACTOR / tokens_per_word_ratio)


async def measure(client: httpx.AsyncClient, model: str, text: str) -> int | None:
    """Return the real token count, or None if Ollama rejected the input (too long)."""
    response = await client.post(
        "/api/embed", json={"model": model, "input": text, "truncate": False}
    )
    if response.status_code != 200:
        return None
    return int(response.json().get("prompt_eval_count", 0))


async def calibrate(
    *, base_url: str, model: str, label: str, text: str, sizes: tuple[int, ...], context: int
) -> None:
    out = sys.stdout
    out.write(f"\n== {label} ({model}) ==\n")
    out.write(f"{'words':>6} {'chars':>7} {'tokens':>7} {'tok/word':>9} {'chars/tok':>10}\n")
    ratios: list[float] = []
    async with httpx.AsyncClient(base_url=base_url, timeout=httpx.Timeout(120.0)) as client:
        for words in sizes:
            sample = normalize_text(repeat_to_words(text, words))
            tokens = await measure(client, model, sample)
            if tokens is None:
                out.write(f"{words:>6} {len(sample):>7}   rejected (exceeds context?)\n")
                continue
            ratio = tokens_per_word(tokens, words)
            ratios.append(ratio)
            out.write(
                f"{words:>6} {len(sample):>7} {tokens:>7} {ratio:>9.2f} "
                f"{len(sample) / tokens:>10.2f}\n"
            )
    if ratios:
        worst = max(ratios)
        out.write(
            f"-> worst tokens/word = {worst:.2f}; about {safe_words_per_chunk(worst, context)} "
            f"words fit in {context} tokens with a {CONTEXT_SAFETY_FACTOR:.0%} safety margin\n"
        )


async def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--model", default=settings.ollama_embedding_model)
    parser.add_argument("--base-url", default=settings.ollama_base_url)
    parser.add_argument("--context", type=int, default=2048, help="model context in tokens")
    parser.add_argument("--sizes", type=int, nargs="+", default=list(DEFAULT_SIZES))
    parser.add_argument("--fa", type=Path, default=Path("tests/fixtures/calibration_fa.txt"))
    parser.add_argument("--en", type=Path, default=Path("tests/fixtures/calibration_en.txt"))
    args = parser.parse_args()

    for label, path in (("Persian", args.fa), ("English", args.en)):
        await calibrate(
            base_url=args.base_url,
            model=args.model,
            label=label,
            text=path.read_text(encoding="utf-8"),
            sizes=tuple(args.sizes),
            context=args.context,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
