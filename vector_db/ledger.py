"""The document ledger: vector_db/documents.json, one entry per ingested document.

It is the list of what is in the vector database and where each file came from.
Agents read it (`python -m vector_db list`) before searching, to pick doc_ids.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

import settings


def load() -> dict:
    if settings.DOC_LEDGER.exists():
        return json.loads(settings.DOC_LEDGER.read_text(encoding="utf8"))
    return {}


def save(data: dict) -> None:
    settings.DOC_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=settings.DOC_LEDGER.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf8") as f:
        json.dump(dict(sorted(data.items())), f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, settings.DOC_LEDGER)


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)[:80] or "doc"


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(settings.ROOT))
    except ValueError:
        return str(path.resolve())
