"""Command line for the research graph (Neo4j).

Run from the project root:  python -m graph <command> ...
See graph/README.md for the ontology and examples.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import store
from .schema import CLAIM_STATUSES, CONFIDENCE, DOCUMENT_KINDS, ENTITY_KINDS, LABELS, RELATIONSHIPS


def _props(kvs: list[str] | None) -> dict:
    out = {}
    for kv in kvs or []:
        if "=" not in kv:
            raise SystemExit(f"--prop needs key=value, got {kv!r}")
        k, v = kv.split("=", 1)
        out[k] = v
    return out


def _by(a) -> str:
    return a.by or "unknown"


def cmd_init(a):
    store.init()
    print("constraints and indexes created")


def cmd_schema(a):
    print("Node labels:")
    for k, v in LABELS.items():
        print(f"  {k:<10} {v}")
    print("\nRelationships (* = needs --evidence and --quote):")
    for k, (meaning, ev) in RELATIONSHIPS.items():
        print(f"  {k:<17}{'*' if ev else ' '} {meaning}")
    print(f"\nClaim statuses: {', '.join(CLAIM_STATUSES)}")
    print(f"Confidence: {', '.join(CONFIDENCE)}")
    print(f"Entity kinds: {', '.join(ENTITY_KINDS)}")
    print(f"Document kinds: {', '.join(DOCUMENT_KINDS)}")


def cmd_sync_docs(a):
    from vector_db import ledger
    from vector_db import store as vstore
    from qdrant_client import models

    led = ledger.load()
    for doc_id, e in led.items():
        recs = vstore.scroll(vstore.doc_filter([doc_id]))
        store.register_document(doc_id, e, [models.Record(id=r.id, payload=r.payload) for r in recs])
        print(f"{doc_id}: {len(recs)} chunks")


def cmd_add_doc(a):
    extra = _props(a.prop)
    print(store.add_document(a.id, a.title, a.kind, by=_by(a), url=a.url, issuer=a.issuer, edition=a.edition, **extra))


def cmd_add_entity(a):
    print(store.add_entity(a.name, a.kind, by=_by(a), summary=a.summary, node_id=a.id))


def cmd_add_provision(a):
    print(store.add_provision(a.doc, a.ref, a.title, a.summary, a.chunk, a.parent, by=_by(a)))


def cmd_link(a):
    store.link(a.src, a.rel, a.dst, evidence=a.evidence, quote=a.quote, note=a.note,
               confidence=a.confidence, by=_by(a), props=_props(a.prop))
    print(f"{a.src} -[{a.rel}]-> {a.dst}")


def cmd_add_claim(a):
    print(store.add_claim(a.statement, a.support, a.quote, about=a.about, question=a.question,
                          confidence=a.confidence, by=_by(a), kind=a.kind, value=a.value, unit=a.unit,
                          conditions=a.conditions, source_title=a.source_title))


def cmd_status(a):
    store.set_status(a.claim, a.status, _by(a), a.note)
    print(f"{a.claim} -> {a.status}")


def cmd_challenge(a):
    print(store.challenge(a.target, a.statement, a.support, a.quote, _by(a), a.confidence, not a.no_contradict))


def cmd_show(a):
    data = store.show(a.id)
    if a.json:
        print(store.dumps(data))
        return
    n = data["node"]
    print(f"{n['id']}  [{', '.join(n.pop('_labels'))}]")
    for k, v in sorted(n.items()):
        if k != "id":
            print(f"  {k}: {v}")
    for title, edges, arrow in (("outgoing", data["out"], "->"), ("incoming", data["in"], "<-")):
        if edges:
            print(f"\n{title}:")
        for e in edges:
            props = {k: v for k, v in e["props"].items()
                     if k in ("quote", "quotes", "evidence", "page", "label", "note", "confidence") and v not in ([], None, "")}
            text = (e["text"] or "")[:100].replace("\n", " ")
            print(f"  {arrow} {e['rel']:<16} {e['id']} [{e['label']}] {text}")
            if props:
                print(f"     {json.dumps(props, ensure_ascii=False)[:400]}")


def cmd_neighbors(a):
    for r in store.neighbors(a.id, a.depth, a.limit):
        print(f"{r['src']} -[{r['rel']}]-> {r['dst']}  {(r['dst_text'] or '')[:90]}")


def cmd_find(a):
    for r in store.find(a.text, a.limit):
        st = f" ({r['status']})" if r.get("status") else ""
        print(f"{r['score']:.2f}  {r['id']} [{r['label']}]{st}  {(r['text'] or '')[:120]}")


def cmd_cypher(a):
    params = json.loads(a.params) if a.params else {}
    print(store.dumps(store.run_read(a.query, params)))


def cmd_context(a):
    """Hybrid retrieval, as in Qdrant's GraphRAG guide: vector search, then the graph around the hits."""
    from vector_db import embedder
    from vector_db import store as vstore

    hits = vstore.search(embedder.embed_query(a.text), doc_ids=a.doc, limit=a.limit)
    ctx = store.context([h.payload["chunk_id"] for h in hits]) if hits else []
    by_chunk: dict[str, list] = {}
    for row in ctx:
        if row["node"]:
            by_chunk.setdefault(row["chunk_id"], []).append(row)
    if a.json:
        print(store.dumps([{"score": h.score, **h.payload, "graph": by_chunk.get(h.payload["chunk_id"], [])} for h in hits]))
        return
    for i, h in enumerate(hits, 1):
        p = h.payload
        pages = f"p. {p['page_start']}" if p.get("page_start") == p.get("page_end") else f"pp. {p.get('page_start')}-{p.get('page_end')}"
        print(f"[{i}] score {h.score:.3f} | {p['doc_id']} | {pages} | {p.get('section_number') or ''} | chunk {p['chunk_id']}")
        text = p.get("content", "")
        print("    " + (text[:700] + (" ..." if len(text) > 700 else "")).replace("\n", "\n    "))
        for row in by_chunk.get(p["chunk_id"], []):
            st = f" ({row['status']})" if row.get("status") else ""
            print(f"    graph: {row['label']} {row['node']}{st} via {row['via']}: {(row['text'] or '')[:160]}")
            for l in row["links"]:
                if l.get("other"):
                    arrow = "->" if l["dir"] == "out" else "<-"
                    ost = f" ({l['other_status']})" if l.get("other_status") else ""
                    print(f"       {arrow} {l['rel']} {l['other']}{ost}: {(l['other_text'] or '')[:120]}")
        print()


def cmd_stats(a):
    print(store.dumps(store.stats()))


def cmd_export(a):
    data = store.export()
    with open(a.out, "w", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    print(f"wrote {len(data['nodes'])} nodes and {len(data['edges'])} edges to {a.out}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m graph", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def by(sp):
        sp.add_argument("--by", help="your agent id, e.g. synthesis-2 (recorded on everything you write)")

    sp = sub.add_parser("init", help="create constraints and the full-text index (run once)")
    sp.set_defaults(fn=cmd_init)
    sp = sub.add_parser("schema", help="print the allowed labels, relationships and values")
    sp.set_defaults(fn=cmd_schema)
    sp = sub.add_parser("sync-docs", help="register every ingested document and its chunks")
    sp.set_defaults(fn=cmd_sync_docs)

    sp = sub.add_parser("add-doc", help="create or update a Document node")
    sp.add_argument("--id", required=True)
    sp.add_argument("--title")
    sp.add_argument("--kind", choices=DOCUMENT_KINDS)
    sp.add_argument("--url")
    sp.add_argument("--issuer")
    sp.add_argument("--edition")
    sp.add_argument("--prop", nargs="*", metavar="KEY=VALUE")
    by(sp)
    sp.set_defaults(fn=cmd_add_doc)

    sp = sub.add_parser("add-entity", help="create or update an Entity node")
    sp.add_argument("--name", required=True)
    sp.add_argument("--kind", required=True, choices=ENTITY_KINDS)
    sp.add_argument("--summary")
    sp.add_argument("--id", help="override the default id entity:<kind>:<slug>")
    by(sp)
    sp.set_defaults(fn=cmd_add_entity)

    sp = sub.add_parser("add-provision", help="create a Provision (clause/section/table) of a document")
    sp.add_argument("--doc", required=True, help="doc_id")
    sp.add_argument("--ref", required=True, help="designation as the document writes it, e.g. 9.2.1, § 16, Table 1")
    sp.add_argument("--title")
    sp.add_argument("--summary", help="one or two sentences, in your words, of what the provision says")
    sp.add_argument("--chunk", nargs="*", help="chunk_id(s) holding its text")
    sp.add_argument("--parent", help="parent Provision id (default: the document)")
    by(sp)
    sp.set_defaults(fn=cmd_add_provision)

    sp = sub.add_parser("link", help="relationship between two existing nodes")
    sp.add_argument("src")
    sp.add_argument("rel", choices=list(RELATIONSHIPS))
    sp.add_argument("dst")
    sp.add_argument("--evidence", nargs="*", help="chunk:<id> | doc:<id>@p<page> | url:<url>")
    sp.add_argument("--quote", help="the exact source words")
    sp.add_argument("--note")
    sp.add_argument("--confidence", choices=CONFIDENCE)
    sp.add_argument("--prop", nargs="*", metavar="KEY=VALUE", help="e.g. label=... for RELATED_TO, conditions=...")
    by(sp)
    sp.set_defaults(fn=cmd_link)

    sp = sub.add_parser("add-claim", help="record a sourced finding")
    sp.add_argument("--statement", required=True, help="one self-contained sentence")
    sp.add_argument("--support", nargs="+", required=True, help="chunk:<id> | doc:<id>@p<page> | url:<url> | node id")
    sp.add_argument("--quote", nargs="+", required=True, help="exact source words, one per --support (or one for all)")
    sp.add_argument("--about", nargs="*", help="node ids the claim concerns (Provisions, Entities, Documents)")
    sp.add_argument("--question", help="board id this claim answers, e.g. Q-0003")
    sp.add_argument("--confidence", default="medium", choices=CONFIDENCE)
    sp.add_argument("--kind", default="finding", choices=["finding", "calculation", "definition", "precedent"])
    sp.add_argument("--value")
    sp.add_argument("--unit")
    sp.add_argument("--conditions", help="where the claim holds, e.g. 'gravity combination, psi0 = 0.7'")
    sp.add_argument("--source-title", help="title for a url: source")
    by(sp)
    sp.set_defaults(fn=cmd_add_claim)

    sp = sub.add_parser("status", help="change a claim's status")
    sp.add_argument("claim")
    sp.add_argument("status", choices=CLAIM_STATUSES)
    sp.add_argument("--note")
    by(sp)
    sp.set_defaults(fn=cmd_status)

    sp = sub.add_parser("challenge", help="record a sourced challenge against a claim (skeptic)")
    sp.add_argument("target")
    sp.add_argument("--statement", required=True)
    sp.add_argument("--support", nargs="+", required=True)
    sp.add_argument("--quote", nargs="+", required=True)
    sp.add_argument("--confidence", default="medium", choices=CONFIDENCE)
    sp.add_argument("--no-contradict", action="store_true",
                    help="the challenge questions the reasoning; do not add CONTRADICTED_BY to the target")
    by(sp)
    sp.set_defaults(fn=cmd_challenge)

    sp = sub.add_parser("show", help="a node with all its relationships")
    sp.add_argument("id")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_show)

    sp = sub.add_parser("neighbors", help="relationships up to --depth hops away")
    sp.add_argument("id")
    sp.add_argument("--depth", type=int, default=2)
    sp.add_argument("--limit", type=int, default=100)
    sp.set_defaults(fn=cmd_neighbors)

    sp = sub.add_parser("find", help="full-text search over node titles, names, statements")
    sp.add_argument("text")
    sp.add_argument("--limit", type=int, default=20)
    sp.set_defaults(fn=cmd_find)

    sp = sub.add_parser("context", help="vector search plus the graph around each hit (GraphRAG retrieval)")
    sp.add_argument("text")
    sp.add_argument("--doc", nargs="*")
    sp.add_argument("--limit", type=int, default=6)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_context)

    sp = sub.add_parser("cypher", help="run a read-only Cypher query")
    sp.add_argument("query")
    sp.add_argument("--params", help='JSON object, e.g. \'{"id": "C-1234abcd"}\'')
    sp.set_defaults(fn=cmd_cypher)

    sp = sub.add_parser("stats", help="counts by label, relationship and claim status")
    sp.set_defaults(fn=cmd_stats)

    sp = sub.add_parser("export", help="dump the graph (without chunk nodes) to JSON")
    sp.add_argument("--out", default="graph_export.json")
    sp.set_defaults(fn=cmd_export)

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main(sys.argv[1:])
