"""Command line for the vector database.

Run from the project root:  python -m vector_db <command> ...
See vector_db/README.md for every command with examples.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import settings

from . import ledger
from .chunker import chunk_blocks, embed_text
from .extract import EXTRACTORS, extract


# ---------------------------------------------------------------- helpers
def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _files(paths: list[str], recursive: bool) -> list[Path]:
    out = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            it = path.rglob("*") if recursive else path.glob("*")
            out.extend(sorted(x for x in it if x.is_file() and x.suffix.lower() in EXTRACTORS))
        elif path.is_file():
            out.append(path)
        else:
            print(f"not found: {p}", file=sys.stderr)
    return out


def _pages(payload: dict) -> str:
    a, b = payload.get("page_start"), payload.get("page_end")
    if a is None:
        return "no page"
    return f"p. {a}" if a == b else f"pp. {a}-{b}"


def _print_record(i: int, payload: dict, score: float | None, brief: bool) -> None:
    head = f"[{i}]"
    if score is not None:
        head += f" score {score:.3f} |"
    sec = payload.get("section_number")
    head += f" {payload['doc_id']} | {_pages(payload)}"
    if sec:
        head += f" | {sec}"
    head += f" | chunk {payload['chunk_id']}"
    print(head)
    if payload.get("heading_path"):
        print(f"    under: {payload['heading_path']}")
    text = payload.get("content", "")
    if brief and len(text) > 500:
        text = text[:500] + " ..."
    print("    " + text.replace("\n", "\n    "))
    print()


def _emit(records, scores=None, as_json=False, brief=False) -> None:
    if as_json:
        out = []
        for i, r in enumerate(records):
            item = dict(r.payload)
            if scores is not None:
                item["score"] = scores[i]
            out.append(item)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return
    if not records:
        print("no results")
    for i, r in enumerate(records, 1):
        _print_record(i, r.payload, scores[i - 1] if scores is not None else None, brief)


# ---------------------------------------------------------------- commands
def cmd_ingest(a) -> None:
    from qdrant_client import models

    from . import embedder, store

    files = _files(a.paths, a.recursive)
    if not files:
        raise SystemExit("no supported files found")
    if a.doc_id and len(files) > 1:
        raise SystemExit("--doc-id only works with a single file")
    meta = dict(kv.split("=", 1) for kv in (a.meta or []))
    led = ledger.load()
    per_folder: dict = {}
    for f in files:
        per_folder.setdefault(f.parent, []).append(f)
    for path in files:
        if a.doc_id:
            doc_id = a.doc_id
        elif a.id_from == "folder":
            folder = ledger.slug(path.parent.name)
            doc_id = folder if len(per_folder[path.parent]) == 1 else f"{folder}-{ledger.slug(path.stem)}"
        else:
            doc_id = ledger.slug(path.stem)
        sha = _sha256(path)
        prev = led.get(doc_id, {})
        if prev.get("sha256") == sha and not a.force and not a.dry_run:
            print(f"skip {doc_id}: already ingested from the same file (use --force to redo)")
            continue
        if prev and prev.get("sha256") != sha and prev.get("source_path") != ledger.rel(path) and not a.force:
            print(f"skip {doc_id}: that doc_id already holds {prev.get('source_path')}. "
                  f"Pass --doc-id to pick another id, or --force to replace it.")
            continue
        print(f"== {path.name} -> {doc_id}")
        ex = extract(path)
        if ex.pages and ex.empty_pages:
            share = len(ex.empty_pages) / ex.pages
            print(f"  {len(ex.empty_pages)} of {ex.pages} pages have no text layer "
                  f"(first: {ex.empty_pages[:10]})")
            if share > 0.5 and not a.allow_scanned:
                print("  skipped: this looks like a scanned PDF. OCR it first (see vector_db/README.md), "
                      "or pass --allow-scanned to index only the pages that have text.")
                continue
        title = a.title or prev.get("title") or ex.title or path.stem
        chunks = chunk_blocks(ex, target_chars=a.chunk_chars, max_chars=max(a.chunk_chars * 5 // 3, a.chunk_chars + 500))
        print(f"  {len(ex.blocks)} blocks -> {len(chunks)} chunks; title: {title}")
        if a.dry_run:
            for c in chunks[: a.show]:
                print(f"  --- chunk {c.index} | {c.page_start}-{c.page_end} | sections {c.sections} | {c.heading_path}")
                print("  " + c.text[:600].replace("\n", "\n  "))
            continue
        if not chunks:
            print("  nothing to index")
            continue
        vectors = embedder.embed_documents([embed_text(c, title) for c in chunks])
        store.ensure_collection()
        store.delete_doc(doc_id)
        src = ledger.rel(path)
        points = []
        for c, v in zip(chunks, vectors):
            pid = store.point_id(doc_id, c.index)
            points.append(models.PointStruct(id=pid, vector=v, payload={
                "chunk_id": pid, "doc_id": doc_id, "title": title, "chunk_index": c.index,
                "page_start": c.page_start, "page_end": c.page_end,
                "section_number": c.section_number, "sections": c.sections,
                "section_prefixes": c.section_prefixes, "heading_path": c.heading_path,
                "content": c.text, "source_path": src,
            }))
        store.upsert(points)
        entry = {
            **prev, **meta,
            "title": title, "source_path": src, "sha256": sha, "file_type": path.suffix.lower().lstrip("."),
            "pages": ex.pages, "pages_without_text": ex.empty_pages, "chunks": len(chunks),
            "embedding_model": settings.VOYAGE_MODEL, "dimension": settings.VOYAGE_DIMENSION,
            "collection": settings.QDRANT_COLLECTION, "ingested_at": _now(),
        }
        led[doc_id] = entry
        ledger.save(led)
        print(f"  indexed {len(points)} chunks")
        if settings.graph_configured() and not a.no_graph:
            try:
                from graph import store as gstore

                gstore.register_document(doc_id, entry, points)
                print("  registered Document and Chunk nodes in Neo4j")
            except Exception as e:  # the vector index is still complete
                print(f"  warning: graph registration failed ({type(e).__name__}: {e}); "
                      f"rerun later with: python -m graph sync-docs")


def cmd_list(a) -> None:
    led = ledger.load()
    if a.json:
        print(json.dumps(led, indent=2, ensure_ascii=False))
        return
    if not led:
        print("no documents ingested yet")
        return
    w = max(len(k) for k in led)
    for doc_id, e in led.items():
        pages = e.get("pages") or "-"
        print(f"{doc_id:<{w}}  {e.get('chunks', 0):>5} chunks  {str(pages):>5} pages  {e.get('title', '')}")
    print(f"\n{len(led)} documents")


def cmd_info(a) -> None:
    from . import store

    print("vector database:", store.describe())
    print("embedding model:", settings.VOYAGE_MODEL, f"({settings.VOYAGE_DIMENSION} dims)")
    print("points:", store.count())
    print("ledger:", ledger.rel(settings.DOC_LEDGER), f"({len(ledger.load())} documents)")
    print("graph:", "configured" if settings.graph_configured() else "not configured (NEO4J_URI empty)")


def cmd_query(a) -> None:
    from . import embedder, store

    hits = store.search(embedder.embed_query(a.text), doc_ids=a.doc, limit=a.limit)
    hits = [h for h in hits if h.score >= a.min_score]
    _emit(hits, [h.score for h in hits], a.json, a.brief)


def cmd_page(a) -> None:
    from . import store

    _emit(store.page_chunks(a.doc, a.page), as_json=a.json, brief=a.brief)


def cmd_section(a) -> None:
    from . import store

    _emit(store.section_chunks(a.section, a.doc, a.exact)[: a.limit], as_json=a.json, brief=a.brief)


def cmd_grep(a) -> None:
    from . import store

    _emit(store.grep(a.phrase, a.doc, a.limit), as_json=a.json, brief=a.brief)


def cmd_chunk(a) -> None:
    from . import store

    _emit(store.get(a.chunk_ids), as_json=a.json)


def cmd_delete(a) -> None:
    from . import store

    store.delete_doc(a.doc)
    led = ledger.load()
    led.pop(a.doc, None)
    ledger.save(led)
    print(f"deleted {a.doc} from the vector database and the ledger")


# ---------------------------------------------------------------- parser
def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m vector_db", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def out_flags(sp):
        sp.add_argument("--json", action="store_true", help="machine-readable output")
        sp.add_argument("--brief", action="store_true", help="truncate each chunk to 500 characters")

    sp = sub.add_parser("ingest", help="chunk, embed and index files (.pdf .docx .md .txt .html) or folders")
    sp.add_argument("paths", nargs="+")
    sp.add_argument("--doc-id", help="id for a single file (default: slug of the file name)")
    sp.add_argument("--id-from", choices=["file", "folder"], default="file",
                    help="derive doc ids from file names (default) or from the folder each file is in "
                         "(folder-file when a folder holds several files)")
    sp.add_argument("--title", help="document title (default: PDF metadata title or file name)")
    sp.add_argument("--meta", nargs="*", metavar="KEY=VALUE",
                    help="extra ledger fields, e.g. kind=code issuer=ACI edition=2013 url=https://...")
    sp.add_argument("--recursive", "-r", action="store_true", help="walk sub-folders")
    sp.add_argument("--force", action="store_true", help="re-ingest even if the file is unchanged")
    sp.add_argument("--chunk-chars", type=int, default=1800, help="target chunk size in characters")
    sp.add_argument("--allow-scanned", action="store_true", help="index a mostly scanned PDF anyway")
    sp.add_argument("--no-graph", action="store_true", help="do not register Document/Chunk nodes in Neo4j")
    sp.add_argument("--dry-run", action="store_true", help="extract and chunk only; print chunks, embed nothing")
    sp.add_argument("--show", type=int, default=5, help="chunks to print with --dry-run")
    sp.set_defaults(fn=cmd_ingest)

    sp = sub.add_parser("list", help="documents in the ledger")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_list)

    sp = sub.add_parser("info", help="where the database is and how many points it holds")
    sp.set_defaults(fn=cmd_info)

    sp = sub.add_parser("query", help="semantic search")
    sp.add_argument("text")
    sp.add_argument("--doc", nargs="*", help="restrict to these doc_ids")
    sp.add_argument("--limit", type=int, default=8)
    sp.add_argument("--min-score", type=float, default=0.0)
    out_flags(sp)
    sp.set_defaults(fn=cmd_query)

    sp = sub.add_parser("get-page", help="every chunk on a PDF page (PDF page number, not the printed one)")
    sp.add_argument("page", type=int)
    sp.add_argument("--doc", required=True)
    out_flags(sp)
    sp.set_defaults(fn=cmd_page)

    sp = sub.add_parser("section", help="chunks under a section designation, e.g. 9.2 or CC-3421")
    sp.add_argument("section")
    sp.add_argument("--doc", nargs="*")
    sp.add_argument("--exact", action="store_true", help="only that designation, not its sub-sections")
    sp.add_argument("--limit", type=int, default=50)
    out_flags(sp)
    sp.set_defaults(fn=cmd_section)

    sp = sub.add_parser("grep", help="exact phrase search in chunk text (case-insensitive)")
    sp.add_argument("phrase")
    sp.add_argument("--doc", nargs="*")
    sp.add_argument("--limit", type=int, default=20)
    out_flags(sp)
    sp.set_defaults(fn=cmd_grep)

    sp = sub.add_parser("chunk", help="fetch chunks by chunk_id")
    sp.add_argument("chunk_ids", nargs="+")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_chunk)

    sp = sub.add_parser("delete", help="remove a document from the database and the ledger")
    sp.add_argument("--doc", required=True)
    sp.set_defaults(fn=cmd_delete)

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
