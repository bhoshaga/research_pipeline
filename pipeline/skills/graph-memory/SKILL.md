---
name: graph-memory
description: How to record and read the project's knowledge graph in Neo4j - documents, provisions, entities, sourced claims and the relationships between them - with the fixed vocabulary, evidence rules and the commands. Use whenever you establish a fact, relate two provisions or documents, or want to know what the team already knows.
---

# The knowledge graph

The graph holds what the team has learned, with the source of each piece. Vectors find
text; the graph remembers how things relate (this clause modifies that one, this guide
endorses that edition, this claim answers that question and was challenged by that one).
Commands: `python -m graph <command>`; `python -m graph schema` prints the vocabulary.

## Node types

| Label | What | id |
|---|---|---|
| Document | a source: law, code, guide, paper, report, web page | the vector_db doc_id; `web:<hash>` for URLs |
| Chunk | an indexed chunk (created at ingest) | the Qdrant chunk_id |
| Provision | a clause, section, article, table of a document | `<doc_id>#<ref>`, e.g. `aci-349-13#9.2.1` |
| Entity | organization, concept, material, structure, project, place, quantity | `entity:<kind>:<slug>` |
| Claim | a sourced statement: finding, calculation, definition, precedent, challenge | `C-xxxxxxxx` |
| Question | a board question | the board id, `Q-0007` |

## Relationships

Between documents (evidence required): `AMENDS`, `SUPERSEDES`, `ENDORSES`, `ADOPTS`,
`IMPLEMENTS`, `REFERENCES`.
Between provisions, or provision and entity (evidence required): `REQUIRES`, `PERMITS`,
`PROHIBITS`, `EXCLUDES`, `MODIFIES`, `APPLIES_TO`, `COUNTERPART_OF`, `EQUIVALENT_TO`,
`STRICTER_THAN`, `LESS_STRICT_THAN`, `CONFLICTS_WITH`, `REFERENCES`.
Claims: `SUPPORTED_BY`, `CONTRADICTED_BY` (to a Chunk, Document or Provision, with the
quote on the edge), `ABOUT`, `ANSWERS`, `DEPENDS_ON`, `DERIVED_FROM`, `CHALLENGES`.
Structure: `PART_OF`, `EVIDENCED_BY`, `ISSUED_BY`.
Anything else: `RELATED_TO` with `--prop label=<name>`; if you use the same label often,
ask on the board for it to become a real type (it is added in `graph/schema.py`).

## Evidence strings

`chunk:<chunk_id>` (best: exact text, page, section), `doc:<doc_id>@p<page>`,
`url:<https://...>` (becomes a web Document), or an existing node id.
Always pass `--quote` with the exact words the fact rests on.

## Recording

```bash
# a provision you will refer to
python -m graph add-provision --doc nrc-rg-1-142-rev3 --ref "C.4.3" --title "High-strength reinforcement" \
  --summary "Grade 75 and 80 bars not endorsed in general; adequacy may be shown by testing or analysis" \
  --chunk <chunk_id> --by synthesis-1

# a fact
python -m graph add-claim --statement "RG 1.142 Rev 3 does not generally endorse Grade 75 and 80 reinforcement for ACI 349-13 designs." \
  --support chunk:<chunk_id> --quote "This RG does not endorse, in general, the use of HS reinforcement (Grade 75 and 80)" \
  --about nrc-rg-1-142-rev3#C.4.3 --question Q-0003 --confidence high --by synthesis-1

# a relationship
python -m graph link nrc-rg-1-142-rev3#C.4.3 MODIFIES aci-349-13#3.5.3.1 \
  --evidence chunk:<chunk_id> --quote "..." --by synthesis-1

# a calculated result, derived from other claims
python -m graph add-claim --kind calculation --statement "..." --value 1.461 --unit "-" \
  --conditions "EN 1991-1-4 (4.2), K=0.2, n=0.5, p=1/3000" --support C-aaaa1111 C-bbbb2222 \
  --quote "cprob formula" "K = 0.2, n = 0.5 recommended" --by synthesis-1
```

## Reading

```bash
python -m graph find "endorse N690"                # full-text over titles, statements, refs
python -m graph show C-3d16615e                     # a node with every edge, quotes included
python -m graph neighbors aci-349-13#9.2.1 --depth 2
python -m graph context "accident pressure load factor"   # vector hits + their graph context
python -m graph cypher "MATCH (c:Claim {status:'challenged'}) RETURN c.id, c.statement"
python -m graph stats
```

## Rules

- Search before you add (`find`), so the same fact or provision is not created twice.
- One claim, one fact, one sentence that makes sense on its own (name the document and
  edition in it).
- Claims start `proposed`. Only the skeptic team sets `accepted`, `challenged` or `refuted`;
  `superseded` is for a claim replaced by a corrected one (link the new one with `DERIVED_FROM`).
- Never delete. Wrong things are refuted or superseded so the history stays readable.
- Put your agent id in every `--by`.
