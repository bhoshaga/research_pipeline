# graph

The project's knowledge graph in Neo4j. The vector database finds passages; the graph
records what the team has learned from them and how things relate: which guide endorses
which code edition, which clause modifies which, which claim answers which question, and
which claim was challenged and why. Every fact carries the source and the exact quote it
rests on. Commands: `python -m graph <command>` from the project root.

## Setup

Neo4j Aura (free tier): create an instance at console.neo4j.io and put its URI, user and
password in `.env`:

```
NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=...
```

Or locally with Docker: `docker compose -f graph/docker-compose.yml up -d` (change the
password in the file first), then `NEO4J_URI=bolt://localhost:7687`. The browser UI at
http://localhost:7474 (or Aura's console) shows the graph.

Then, once: `python -m graph init`. If documents were ingested before Neo4j was set up:
`python -m graph sync-docs`.

## Model

`python -m graph schema` prints it; the source of truth is `graph/schema.py`.

| Label | id | Created by |
|---|---|---|
| `Document` | vector_db doc_id, or `web:<hash>` | `vector_db ingest`, `add-doc`, `url:` evidence |
| `Chunk` | Qdrant chunk_id | `vector_db ingest` |
| `Provision` | `<doc_id>#<ref>` | `add-provision` |
| `Entity` | `entity:<kind>:<slug>` | `add-entity` |
| `Claim` | `C-xxxxxxxx` | `add-claim`, `challenge` |
| `Question` | board id | `add-claim --question` |

All nodes also carry the label `Node` with a unique `id`, so any node is found by id.

Relationships are a fixed list (see `schema.py` for meanings):

- documents: `AMENDS, SUPERSEDES, ENDORSES, ADOPTS, IMPLEMENTS, REFERENCES`
- provisions: `REQUIRES, PERMITS, PROHIBITS, EXCLUDES, MODIFIES, APPLIES_TO, COUNTERPART_OF,
  EQUIVALENT_TO, STRICTER_THAN, LESS_STRICT_THAN, CONFLICTS_WITH`
- claims: `SUPPORTED_BY, CONTRADICTED_BY, ABOUT, ANSWERS, DEPENDS_ON, DERIVED_FROM, CHALLENGES`
- structure: `PART_OF, EVIDENCED_BY, ISSUED_BY`
- anything else: `RELATED_TO` with a `label` property

Relationships between documents and between provisions need `--evidence` and `--quote`.
Claims need at least one `--support` and `--quote`. Everything records `created_by`
(`--by <agent id>`) and time; claims keep a `history` of status changes.

Claim statuses: `proposed` (new) -> `accepted` | `challenged` | `refuted` | `superseded`.

## Why a fixed vocabulary

Qdrant's GraphRAG tutorial (qdrant.tech/documentation/examples/graphrag-qdrant-neo4j) builds
the graph by letting an LLM extract free-form relationships from every paragraph, and lists
the cost: inconsistent relation names, errors that propagate, no control over the ontology.
Here agents add nodes deliberately, from a closed vocabulary, each with its quote. The link
between the two databases is the same as in the tutorial: the `Chunk` node's id is the
Qdrant point id, so a vector hit leads straight to its graph context.

## Commands

```bash
python -m graph init | schema | stats | sync-docs
python -m graph add-doc --id <id> --title "..." --kind code --issuer ACI --edition 2013 --url ...
python -m graph add-entity --name "SÚJB" --kind organization --summary "Czech nuclear regulator"
python -m graph add-provision --doc <doc_id> --ref "9.2.1" --title "..." --summary "..." --chunk <chunk_id>
python -m graph link <src> <REL> <dst> --evidence chunk:<id> --quote "..." [--prop conditions="..."]
python -m graph add-claim --statement "..." --support chunk:<id> --quote "..." --about <ids> --question Q-0001 --confidence high
python -m graph status <claim> accepted|challenged|refuted|superseded --note "..."
python -m graph challenge <claim> --statement "..." --support chunk:<id> --quote "..."
python -m graph show <id>
python -m graph neighbors <id> --depth 2
python -m graph find "text"
python -m graph context "question text" [--doc ...]       # vector search + graph around the hits
python -m graph cypher "MATCH (c:Claim {status:'accepted'}) RETURN c.id, c.statement"
python -m graph export --out graph_export.json
```

Every write command takes `--by <agent id>`.

## Useful Cypher

```cypher
// open challenges and what they challenge
MATCH (x:Claim {kind:'challenge'})-[:CHALLENGES]->(c) RETURN x.id, x.statement, c.id, c.statement, c.status

// everything known about one clause
MATCH (p:Provision {id:'aci-349-13#9.2.1'})-[r]-(n) RETURN type(r), n.id, coalesce(n.statement, n.title, n.ref)

// claims answering a question, with their quotes
MATCH (c:Claim)-[:ANSWERS]->(:Question {id:'Q-0001'}) OPTIONAL MATCH (c)-[s:SUPPORTED_BY]->(x)
RETURN c.id, c.status, c.statement, x.id, s.quote

// U.S. vs EN provisions compared
MATCH (a:Provision)-[r:STRICTER_THAN|LESS_STRICT_THAN|EQUIVALENT_TO|COUNTERPART_OF]->(b:Provision)
RETURN a.id, type(r), b.id, r.conditions, r.quotes
```
