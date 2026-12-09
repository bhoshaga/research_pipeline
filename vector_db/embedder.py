"""Voyage AI embeddings, batched under the API limits, with retries.

voyage-4-large: 32,000-token context, 1,000 texts and 120,000 tokens per request
(https://docs.voyageai.com/docs/embeddings). Documents and queries are embedded
with input_type "document" and "query" respectively, as Voyage recommends for retrieval.
"""
from __future__ import annotations

import time

import settings

MAX_TEXTS_PER_CALL = 128
MAX_CHARS_PER_CALL = 300_000  # about 75-100k tokens, under the 120k-token cap of voyage-4-large
MAX_CHARS_PER_TEXT = 100_000  # far below the 32k-token context; longer texts are truncated by the API

_client = None


def client():
    global _client
    if _client is None:
        if not settings.VOYAGE_API_KEY:
            raise SystemExit("VOYAGE_API_KEY is not set. Put it in .env (see .env.example).")
        import voyageai

        _client = voyageai.Client(api_key=settings.VOYAGE_API_KEY, max_retries=3)
    return _client


def _embed(texts: list[str], input_type: str) -> list[list[float]]:
    delay = 2.0
    for attempt in range(6):
        try:
            res = client().embed(
                [t[:MAX_CHARS_PER_TEXT] for t in texts],
                model=settings.VOYAGE_MODEL,
                input_type=input_type,
                output_dimension=settings.VOYAGE_DIMENSION,
                truncation=True,
            )
            return res.embeddings
        except Exception as e:  # rate limits and transient network errors
            if attempt == 5:
                raise
            print(f"  voyage error ({type(e).__name__}: {e}); retrying in {delay:.0f}s")
            time.sleep(delay)
            delay *= 2
    raise RuntimeError("unreachable")


def embed_documents(texts: list[str], progress: bool = True) -> list[list[float]]:
    out: list[list[float]] = []
    batch: list[str] = []
    chars = 0
    for t in texts:
        if batch and (len(batch) >= MAX_TEXTS_PER_CALL or chars + len(t) > MAX_CHARS_PER_CALL):
            out.extend(_embed(batch, "document"))
            if progress:
                print(f"  embedded {len(out)}/{len(texts)}")
            batch, chars = [], 0
        batch.append(t)
        chars += min(len(t), MAX_CHARS_PER_TEXT)
    if batch:
        out.extend(_embed(batch, "document"))
        if progress:
            print(f"  embedded {len(out)}/{len(texts)}")
    return out


def embed_query(text: str) -> list[float]:
    return _embed([text], "query")[0]
