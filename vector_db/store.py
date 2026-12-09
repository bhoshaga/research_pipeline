"""Qdrant access: one collection, one point per chunk.

Point id: a UUID derived from (doc_id, chunk index), so re-ingesting a document
overwrites its points. The same id is stored in the payload as `chunk_id` and is
the `id` of the matching (:Chunk) node in Neo4j. That shared id is what links the
vector database and the graph (the pattern of Qdrant's "GraphRAG with Qdrant and
Neo4j" guide).

Payload fields: chunk_id, doc_id, title, chunk_index, page_start, page_end,
section_number, sections, section_prefixes, heading_path, content, source_path.
"""
from __future__ import annotations

import atexit
import uuid

from qdrant_client import QdrantClient, models

import settings

NAMESPACE = uuid.UUID("6f1c2a0e-5d4b-4c8e-9a51-7d2e0c3b9f10")

KEYWORD_FIELDS = ["doc_id", "section_number", "section_prefixes", "sections"]
INTEGER_FIELDS = ["page_start", "page_end", "chunk_index"]
TEXT_FIELDS = ["content"]

_client: QdrantClient | None = None


def point_id(doc_id: str, index: int) -> str:
    return str(uuid.uuid5(NAMESPACE, f"{doc_id}:{index}"))


def client() -> QdrantClient:
    global _client
    if _client is None:
        if settings.QDRANT_URL:
            _client = QdrantClient(url=settings.QDRANT_URL, api_key=settings.QDRANT_API_KEY or None, timeout=120)
        else:
            settings.QDRANT_LOCAL_PATH.mkdir(parents=True, exist_ok=True)
            _client = QdrantClient(path=str(settings.QDRANT_LOCAL_PATH))
        atexit.register(_client.close)  # close before interpreter shutdown (local mode holds a file lock)
    return _client


def describe() -> str:
    where = settings.QDRANT_URL or f"local embedded database at {settings.QDRANT_LOCAL_PATH}"
    return f"{where}, collection '{settings.QDRANT_COLLECTION}'"


def ensure_collection() -> None:
    c = client()
    name = settings.QDRANT_COLLECTION
    if c.collection_exists(name):
        info = c.get_collection(name)
        size = info.config.params.vectors.size  # type: ignore[union-attr]
        if size != settings.VOYAGE_DIMENSION:
            raise SystemExit(
                f"Collection '{name}' has vectors of size {size}, but VOYAGE_DIMENSION is "
                f"{settings.VOYAGE_DIMENSION}. Use another QDRANT_COLLECTION or the original dimension."
            )
        return
    c.create_collection(
        collection_name=name,
        vectors_config=models.VectorParams(size=settings.VOYAGE_DIMENSION, distance=models.Distance.COSINE),
    )
    if settings.QDRANT_URL:  # payload indexes have no effect in local mode
        for f in KEYWORD_FIELDS:
            c.create_payload_index(name, f, models.PayloadSchemaType.KEYWORD)
        for f in INTEGER_FIELDS:
            c.create_payload_index(name, f, models.PayloadSchemaType.INTEGER)
        for f in TEXT_FIELDS:
            c.create_payload_index(
                name, f,
                models.TextIndexParams(type=models.TextIndexType.TEXT, tokenizer=models.TokenizerType.WORD,
                                       lowercase=True, min_token_len=1),
            )


def upsert(points: list[models.PointStruct], batch: int = 64) -> None:
    for i in range(0, len(points), batch):
        client().upsert(settings.QDRANT_COLLECTION, points=points[i:i + batch], wait=True)


def delete_doc(doc_id: str) -> None:
    if not client().collection_exists(settings.QDRANT_COLLECTION):
        return
    client().delete(
        settings.QDRANT_COLLECTION,
        points_selector=models.FilterSelector(filter=doc_filter([doc_id])),
        wait=True,
    )


def doc_filter(doc_ids: list[str] | None, extra: list[models.Condition] | None = None) -> models.Filter | None:
    must: list[models.Condition] = list(extra or [])
    if doc_ids:
        must.append(models.FieldCondition(key="doc_id", match=models.MatchAny(any=doc_ids)))
    return models.Filter(must=must) if must else None


def search(vector: list[float], doc_ids: list[str] | None = None, limit: int = 8) -> list[models.ScoredPoint]:
    res = client().query_points(
        settings.QDRANT_COLLECTION, query=vector, query_filter=doc_filter(doc_ids),
        limit=limit, with_payload=True,
    )
    return res.points


def scroll(flt: models.Filter | None, limit: int = 10_000) -> list[models.Record]:
    out: list[models.Record] = []
    offset = None
    while True:
        recs, offset = client().scroll(
            settings.QDRANT_COLLECTION, scroll_filter=flt, limit=min(256, limit - len(out)),
            offset=offset, with_payload=True, with_vectors=False,
        )
        out.extend(recs)
        if offset is None or len(out) >= limit:
            return out


def page_chunks(doc_id: str, page: int) -> list[models.Record]:
    flt = doc_filter([doc_id], [
        models.FieldCondition(key="page_start", range=models.Range(lte=page)),
        models.FieldCondition(key="page_end", range=models.Range(gte=page)),
    ])
    return sorted(scroll(flt), key=lambda r: r.payload["chunk_index"])


def section_chunks(section: str, doc_ids: list[str] | None, exact: bool) -> list[models.Record]:
    key = "sections" if exact else "section_prefixes"
    flt = doc_filter(doc_ids, [models.FieldCondition(key=key, match=models.MatchValue(value=section))])
    return sorted(scroll(flt), key=lambda r: (r.payload["doc_id"], r.payload["chunk_index"]))


def grep(phrase: str, doc_ids: list[str] | None, limit: int) -> list[models.Record]:
    """Exact, case-insensitive phrase match on the chunk text.

    The server's full-text index narrows the candidates (all words present), then
    the phrase itself is checked here, so the result is exact in both modes.
    """
    words = phrase.split()
    extra = [models.FieldCondition(key="content", match=models.MatchText(text=w)) for w in words] if settings.QDRANT_URL else []
    needle = " ".join(words).lower()
    hits = []
    for r in scroll(doc_filter(doc_ids, extra), limit=100_000):
        if needle in " ".join(r.payload.get("content", "").split()).lower():
            hits.append(r)
            if len(hits) >= limit:
                break
    return sorted(hits, key=lambda r: (r.payload["doc_id"], r.payload["chunk_index"]))


def get(chunk_ids: list[str]) -> list[models.Record]:
    return client().retrieve(settings.QDRANT_COLLECTION, ids=chunk_ids, with_payload=True)


def count(doc_id: str | None = None) -> int:
    if not client().collection_exists(settings.QDRANT_COLLECTION):
        return 0
    return client().count(settings.QDRANT_COLLECTION, count_filter=doc_filter([doc_id] if doc_id else None), exact=True).count
