"""Neo4j access for the research graph.

Every node carries the extra label :Node and a globally unique `id`, so any node
can be found by id alone. Chunk ids are the Qdrant point ids, which is how a
vector hit is expanded into its graph context (see `context`).

Evidence strings accepted wherever a source is needed:
  chunk:<chunk_id>            a chunk of an ingested document (best: exact text, page, section)
  doc:<doc_id>[@p<page>]      a whole ingested document, optionally a PDF page
  url:<https://...>           a web page (becomes a Document of kind "web")
  <node id>                   an existing Provision, Document or Claim
"""
from __future__ import annotations

import atexit
import datetime as dt
import hashlib
import json
import re
import uuid

import settings

from .schema import CLAIM_STATUSES, CONFIDENCE, CONSTRAINTS, DOCUMENT_KINDS, ENTITY_KINDS, LABELS, RELATIONSHIPS

_driver = None


# ---------------------------------------------------------------- connection
def driver():
    global _driver
    if _driver is None:
        if not settings.graph_configured():
            raise SystemExit("Neo4j is not configured. Set NEO4J_URI and NEO4J_PASSWORD in .env (see .env.example).")
        from neo4j import GraphDatabase

        _driver = GraphDatabase.driver(settings.NEO4J_URI, auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
                                       notifications_min_severity="OFF")
        atexit.register(_driver.close)
    return _driver


def write(query: str, **params):
    with driver().session(database=settings.NEO4J_DATABASE) as s:
        return s.execute_write(lambda tx: [r.data() for r in tx.run(query, **params)])


def read(query: str, **params):
    with driver().session(database=settings.NEO4J_DATABASE) as s:
        return s.execute_read(lambda tx: [r.data() for r in tx.run(query, **params)])


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slug(text: str) -> str:
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9]+", "-", text.lower())).strip("-")[:80]


def init() -> None:
    for q in CONSTRAINTS:
        write(q)


# ---------------------------------------------------------------- nodes
def upsert_node(label: str, node_id: str, props: dict, by: str | None = None) -> str:
    if label not in LABELS:
        raise SystemExit(f"unknown label {label!r}; allowed: {', '.join(LABELS)}")
    props = {k: v for k, v in props.items() if v is not None}
    write(
        f"MERGE (n:Node {{id: $id}}) ON CREATE SET n.created_at = $ts, n.created_by = $by "
        f"SET n:{label}, n += $props, n.updated_at = $ts",
        id=node_id, props=props, ts=now(), by=by or "unknown",
    )
    return node_id


def get_node(node_id: str) -> dict | None:
    rows = read("MATCH (n:Node {id: $id}) RETURN n, labels(n) AS labels", id=node_id)
    if not rows:
        return None
    node = rows[0]["n"]
    node["_labels"] = [x for x in rows[0]["labels"] if x != "Node"]
    return node


def add_document(doc_id: str, title: str | None = None, kind: str | None = None, by: str | None = None, **extra) -> str:
    if kind and kind not in DOCUMENT_KINDS:
        raise SystemExit(f"unknown document kind {kind!r}; allowed: {', '.join(DOCUMENT_KINDS)}")
    return upsert_node("Document", doc_id, {"title": title, "kind": kind, **extra}, by)


def add_entity(name: str, kind: str, by: str | None = None, summary: str | None = None, node_id: str | None = None) -> str:
    if kind not in ENTITY_KINDS:
        raise SystemExit(f"unknown entity kind {kind!r}; allowed: {', '.join(ENTITY_KINDS)}")
    nid = node_id or f"entity:{kind}:{slug(name)}"
    return upsert_node("Entity", nid, {"name": name, "kind": kind, "summary": summary}, by)


def add_provision(doc_id: str, ref: str, title: str | None = None, summary: str | None = None,
                  chunk_ids: list[str] | None = None, parent: str | None = None, by: str | None = None) -> str:
    if not get_node(doc_id):
        ensure_document_from_ledger(doc_id)
    pid = f"{doc_id}#{ref}"
    upsert_node("Provision", pid, {"doc_id": doc_id, "ref": ref, "title": title, "summary": summary}, by)
    link(pid, "PART_OF", parent or doc_id, by=by)
    for cid in chunk_ids or []:
        ensure_chunk(cid)
        link(pid, "EVIDENCED_BY", cid, by=by)
    return pid


def ensure_document_from_ledger(doc_id: str) -> None:
    from vector_db import ledger

    e = ledger.load().get(doc_id)
    if e is None:
        raise SystemExit(f"document {doc_id!r} is neither in the graph nor in the vector_db ledger. "
                         f"Ingest it first, or create it with: python -m graph add-doc --id {doc_id} --title ...")
    add_document(doc_id, e.get("title"), e.get("kind"), by="ledger", source_path=e.get("source_path"),
                 url=e.get("url"), issuer=e.get("issuer"), edition=e.get("edition"))


def ensure_chunk(chunk_id: str) -> str:
    if get_node(chunk_id):
        return chunk_id
    from vector_db import store

    recs = store.get([chunk_id])
    if not recs:
        raise SystemExit(f"chunk {chunk_id} is not in the vector database")
    p = recs[0].payload
    if not get_node(p["doc_id"]):
        ensure_document_from_ledger(p["doc_id"])
    _write_chunks(p["doc_id"], [p])
    return chunk_id


def _chunk_row(p: dict) -> dict:
    return {
        "id": p["chunk_id"], "doc_id": p["doc_id"], "chunk_index": p["chunk_index"],
        "page_start": p.get("page_start"), "page_end": p.get("page_end"),
        "section_number": p.get("section_number"), "heading_path": p.get("heading_path"),
        "preview": (p.get("content") or "")[:300],
        "sha": hashlib.sha1((p.get("content") or "").encode()).hexdigest(),
    }


def _write_chunks(doc_id: str, payloads: list[dict]) -> list[dict]:
    """Merge Chunk nodes. Returns chunks whose text changed although a claim or provision cites them."""
    rows = [_chunk_row(p) for p in payloads]
    changed = read(
        "UNWIND $rows AS r MATCH (c:Chunk {id: r.id}) WHERE c.sha <> r.sha "
        "AND EXISTS { MATCH (c)<-[:SUPPORTED_BY|CONTRADICTED_BY|EVIDENCED_BY]-() } "
        "RETURN c.id AS id, c.doc_id AS doc_id, c.chunk_index AS chunk_index", rows=rows)
    for i in range(0, len(rows), 500):
        write(
            "UNWIND $rows AS r MERGE (c:Node {id: r.id}) SET c:Chunk, c += r, c.updated_at = $ts "
            "WITH c, r MATCH (d:Node {id: r.doc_id}) MERGE (c)-[:PART_OF]->(d)",
            rows=rows[i:i + 500], ts=now())
    return changed


def register_document(doc_id: str, entry: dict, points) -> None:
    """Called by `python -m vector_db ingest`: Document node plus one Chunk node per point."""
    add_document(doc_id, entry.get("title"), entry.get("kind"), by="ingest", source_path=entry.get("source_path"),
                 url=entry.get("url"), issuer=entry.get("issuer"), edition=entry.get("edition"))
    payloads = [p.payload for p in points]
    changed = _write_chunks(doc_id, payloads)
    orphans = read(
        "MATCH (c:Chunk {doc_id: $doc}) WHERE c.chunk_index >= $n RETURN count(c) AS n", doc=doc_id, n=len(payloads))
    write("MATCH (c:Chunk {doc_id: $doc}) WHERE c.chunk_index >= $n "
          "AND NOT EXISTS { MATCH (c)<-[:SUPPORTED_BY|CONTRADICTED_BY|EVIDENCED_BY]-() } DETACH DELETE c",
          doc=doc_id, n=len(payloads))
    if changed or (orphans and orphans[0]["n"]):
        print(f"  WARNING: re-ingest changed chunks that the graph cites as evidence: "
              f"{[c['id'] for c in changed]}. Re-check the claims on them (python -m graph show <chunk_id>).")


def ensure_question(qid: str, text: str | None = None) -> str:
    if text is None:
        try:
            from pipeline import board

            item = board.get_item(qid)
            text = item.title if item else None
        except Exception:
            text = None
    return upsert_node("Question", qid, {"text": text}, by="board")


# ---------------------------------------------------------------- evidence
def resolve_evidence(ev: str, by: str | None = None, source_title: str | None = None) -> tuple[str, dict]:
    """Return (node id, edge props) for an evidence string."""
    if ev.startswith("chunk:"):
        cid = ev[len("chunk:"):]
        ensure_chunk(cid)
        return cid, {}
    if ev.startswith("doc:"):
        m = re.match(r"doc:([^@]+)(?:@p(\d+))?$", ev)
        if not m:
            raise SystemExit(f"bad evidence {ev!r}; use doc:<doc_id> or doc:<doc_id>@p<page>")
        doc_id = m.group(1)
        if not get_node(doc_id):
            ensure_document_from_ledger(doc_id)
        return doc_id, ({"page": int(m.group(2))} if m.group(2) else {})
    if ev.startswith("url:"):
        url = ev[len("url:"):]
        wid = "web:" + hashlib.sha1(url.encode()).hexdigest()[:12]
        add_document(wid, source_title or url, "web", by=by, url=url)
        return wid, {}
    if get_node(ev):
        return ev, {}
    raise SystemExit(f"evidence {ev!r} is not chunk:/doc:/url: and no node has that id")


# ---------------------------------------------------------------- relationships
def link(src: str, rel: str, dst: str, evidence: list[str] | None = None, quote: str | None = None,
         note: str | None = None, confidence: str | None = None, by: str | None = None,
         props: dict | None = None) -> None:
    if rel not in RELATIONSHIPS:
        raise SystemExit(f"unknown relationship {rel!r}; allowed: {', '.join(RELATIONSHIPS)}")
    needs_evidence = RELATIONSHIPS[rel][1]
    if needs_evidence and not evidence:
        raise SystemExit(f"{rel} needs --evidence (chunk:<id>, doc:<id>@p<page> or url:<url>) and a --quote")
    if rel == "RELATED_TO" and not (props or {}).get("label"):
        raise SystemExit("RELATED_TO needs --prop label=<name of the relation>")
    if confidence and confidence not in CONFIDENCE:
        raise SystemExit(f"confidence must be one of {CONFIDENCE}")
    for nid in (src, dst):
        if not get_node(nid):
            raise SystemExit(f"no node with id {nid!r}")
    ev_list = []
    for ev in evidence or []:
        node_id, extra = resolve_evidence(ev, by)
        ev_list.append(ev + (f" p.{extra['page']}" if extra.get("page") else ""))
    write(
        f"MATCH (a:Node {{id: $src}}), (b:Node {{id: $dst}}) "
        f"MERGE (a)-[r:{rel}]->(b) "
        f"ON CREATE SET r.created_at = $ts, r.created_by = $by, r.evidence = [], r.quotes = [] "
        f"SET r.updated_at = $ts, r.evidence = r.evidence + $ev, "
        f"r.quotes = r.quotes + CASE WHEN $quote IS NULL THEN [] ELSE [$quote] END, r += $props "
        f"FOREACH (_ IN CASE WHEN $note IS NULL THEN [] ELSE [1] END | SET r.note = $note) "
        f"FOREACH (_ IN CASE WHEN $conf IS NULL THEN [] ELSE [1] END | SET r.confidence = $conf)",
        src=src, dst=dst, ts=now(), by=by or "unknown", ev=ev_list, quote=quote, note=note, conf=confidence,
        props=props or {},
    )


def _attach_support(claim_id: str, rel: str, evidence: list[str], quotes: list[str], by: str | None,
                    source_title: str | None = None) -> None:
    for i, ev in enumerate(evidence):
        node_id, extra = resolve_evidence(ev, by, source_title)
        q = quotes[i] if i < len(quotes) else (quotes[0] if len(quotes) == 1 else None)
        write(
            f"MATCH (c:Node {{id: $cid}}), (s:Node {{id: $sid}}) CREATE (c)-[r:{rel}]->(s) "
            f"SET r.quote = $quote, r.page = $page, r.evidence = $ev, r.created_by = $by, r.created_at = $ts",
            cid=claim_id, sid=node_id, quote=q, page=extra.get("page"), ev=ev, by=by or "unknown", ts=now())


def add_claim(statement: str, support: list[str], quotes: list[str], about: list[str] | None = None,
              question: str | None = None, confidence: str = "medium", by: str | None = None,
              kind: str = "finding", value: str | None = None, unit: str | None = None,
              conditions: str | None = None, source_title: str | None = None) -> str:
    if not support:
        raise SystemExit("a claim needs at least one --support (chunk:<id>, doc:<id>@p<page>, url:<url> or a node id)")
    if not quotes:
        raise SystemExit("a claim needs at least one --quote: the exact source words it rests on")
    if confidence not in CONFIDENCE:
        raise SystemExit(f"confidence must be one of {CONFIDENCE}")
    cid = "C-" + uuid.uuid4().hex[:8]
    upsert_node("Claim", cid, {"statement": statement, "status": "proposed", "confidence": confidence,
                                "kind": kind, "value": value, "unit": unit, "conditions": conditions,
                                "history": [f"{now()} {by or 'unknown'}: created ({confidence})"]}, by)
    _attach_support(cid, "SUPPORTED_BY", support, quotes, by, source_title)
    for a in about or []:
        link(cid, "ABOUT", a, by=by)
    if question:
        ensure_question(question)
        link(cid, "ANSWERS", question, by=by)
    return cid


def set_status(claim_id: str, status: str, by: str | None, note: str | None = None) -> None:
    if status not in CLAIM_STATUSES:
        raise SystemExit(f"status must be one of {CLAIM_STATUSES}")
    rows = write("MATCH (c:Claim {id: $id}) WITH c, c.status AS old SET c.status = $st, "
                 "c.history = coalesce(c.history, []) + [$entry] RETURN old",
                 id=claim_id, st=status, entry=f"{now()} {by or 'unknown'}: -> {status}" + (f" ({note})" if note else ""))
    if not rows:
        raise SystemExit(f"no claim {claim_id}")


def challenge(target: str, statement: str, support: list[str], quotes: list[str], by: str | None,
              confidence: str = "medium", contradicts: bool = True) -> str:
    if not get_node(target):
        raise SystemExit(f"no node {target}")
    cid = add_claim(statement, support, quotes, about=[target], confidence=confidence, by=by, kind="challenge")
    link(cid, "CHALLENGES", target, by=by)
    if contradicts:
        _attach_support(target, "CONTRADICTED_BY", support, quotes, by)
    if "Claim" in (get_node(target) or {}).get("_labels", []):
        set_status(target, "challenged", by, f"see {cid}")
    return cid


# ---------------------------------------------------------------- reading
def show(node_id: str) -> dict:
    node = get_node(node_id)
    if not node:
        raise SystemExit(f"no node {node_id}")
    out_edges = read("MATCH (n:Node {id: $id})-[r]->(m) RETURN type(r) AS rel, m.id AS id, "
                     "[x IN labels(m) WHERE x <> 'Node'][0] AS label, coalesce(m.title, m.name, m.statement, m.ref, m.text, m.preview) AS text, "
                     "properties(r) AS props ORDER BY rel", id=node_id)
    in_edges = read("MATCH (n:Node {id: $id})<-[r]-(m) RETURN type(r) AS rel, m.id AS id, "
                    "[x IN labels(m) WHERE x <> 'Node'][0] AS label, coalesce(m.title, m.name, m.statement, m.ref, m.text, m.preview) AS text, "
                    "properties(r) AS props ORDER BY rel LIMIT 200", id=node_id)
    return {"node": node, "out": out_edges, "in": in_edges}


def neighbors(node_id: str, depth: int = 2, limit: int = 100) -> list[dict]:
    depth = max(1, min(depth, 4))
    return read(
        f"MATCH p = (n:Node {{id: $id}})-[*1..{depth}]-(m) WHERE NOT m:Chunk OR length(p) = 1 "
        f"UNWIND relationships(p) AS r WITH DISTINCT r "
        f"RETURN startNode(r).id AS src, type(r) AS rel, endNode(r).id AS dst, "
        f"coalesce(endNode(r).title, endNode(r).name, endNode(r).statement, endNode(r).ref, endNode(r).text) AS dst_text "
        f"LIMIT $limit", id=node_id, limit=limit)


def find(text: str, limit: int = 20) -> list[dict]:
    q = " ".join(re.sub(r'([+\-&|!(){}\[\]^"~*?:\\/])', r"\\\1", w) for w in text.split())
    return read(
        "CALL db.index.fulltext.queryNodes('node_text', $q) YIELD node, score "
        "RETURN node.id AS id, [x IN labels(node) WHERE x <> 'Node'][0] AS label, "
        "coalesce(node.title, node.name, node.statement, node.ref, node.text) AS text, node.status AS status, score "
        "LIMIT $limit", q=q, limit=limit)


def context(chunk_ids: list[str]) -> list[dict]:
    """Graph context of vector hits: claims and provisions that cite each chunk, and their neighbours."""
    return read(
        "UNWIND $ids AS cid MATCH (c:Chunk {id: cid}) "
        "OPTIONAL MATCH (c)<-[s:SUPPORTED_BY|CONTRADICTED_BY|EVIDENCED_BY]-(x) "
        "OPTIONAL MATCH (x)-[r]-(y) WHERE NOT y:Chunk AND type(r) <> 'PART_OF' "
        "RETURN cid AS chunk_id, x.id AS node, [l IN labels(x) WHERE l <> 'Node'][0] AS label, "
        "coalesce(x.statement, x.ref, x.title) AS text, x.status AS status, type(s) AS via, s.quote AS quote, "
        "collect(DISTINCT {rel: type(r), dir: CASE WHEN startNode(r) = x THEN 'out' ELSE 'in' END, "
        "other: y.id, other_text: coalesce(y.statement, y.title, y.name, y.ref, y.text), other_status: y.status}) AS links",
        ids=chunk_ids)


def stats() -> dict:
    labels = read("MATCH (n:Node) UNWIND [l IN labels(n) WHERE l <> 'Node'] AS l RETURN l AS label, count(*) AS n ORDER BY n DESC")
    rels = read("MATCH ()-[r]->() RETURN type(r) AS rel, count(*) AS n ORDER BY n DESC")
    claims = read("MATCH (c:Claim) RETURN c.status AS status, count(*) AS n ORDER BY n DESC")
    return {"labels": labels, "relationships": rels, "claims_by_status": claims}


def export() -> dict:
    nodes = read("MATCH (n:Node) WHERE NOT n:Chunk RETURN n, [l IN labels(n) WHERE l <> 'Node'] AS labels")
    edges = read("MATCH (a:Node)-[r]->(b:Node) WHERE type(r) <> 'PART_OF' OR NOT a:Chunk "
                 "RETURN a.id AS src, type(r) AS rel, b.id AS dst, properties(r) AS props")
    return {"exported_at": now(), "nodes": [{**r["n"], "_labels": r["labels"]} for r in nodes], "edges": edges}


def run_read(query: str, params: dict | None = None) -> list[dict]:
    return read(query, **(params or {}))


def dumps(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, default=str)
