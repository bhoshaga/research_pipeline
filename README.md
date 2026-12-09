# Research Pipeline

A workspace for document-heavy research led by an agent you are already running, such
as Claude Code or Codex. Give that agent a research request; it uses these tools and
skills, delegates to its native subagents when useful, checks the evidence and delivers
the report. Every fact the agents establish is stored with the source text it rests on.

The repository provides the research workflow, shared work tracking and evidence storage.
Agent execution, subagent creation, models and permissions belong to the host you use.
There is no agent launcher or separate agent runtime to start.

It was set up to continue the **Dukovany Units 5 and 6** work: the technical justification
for designing the safety-related Nuclear Island structures of the KHNP APR1000 units in
the Czech Republic to U.S. nuclear codes (ACI 349, AISC N690, ASME Section III Division 2)
within Czech law. That project's documents are local data, excluded from the public
repository. Supply your own inputs and sources to use the same workflow for another
research question.

```
                     reference_documents/            input_documents/
                     (PDFs, laws, codes)             (scope, reviews, previous report)
                              |                               |
  Stage 1  RESEARCH  ---------+---> vector_db (Qdrant + Voyage embeddings)
           find, verify,             |        ^
           download, index           |        | same chunk ids
                                     v        |
  Stage 2  SYNTHESIS  <------> graph (Neo4j): documents, provisions, entities,
           answer questions          sourced claims and their relationships
           record facts              ^
                                     |
  Stage 3  SKEPTIC   ---- checks claims at the source, challenges or accepts
                                     |
  Stage 4  WRITER    ---- writes the report from accepted results -> pipeline/output/

           all stages coordinate through pipeline/board.md (questions, tasks, findings, challenges)
```

## Layout

| Folder | What it is | README |
|---|---|---|
| `vector_db/` | PDF/Word/Markdown/HTML -> chunks -> Voyage embeddings -> Qdrant; search CLI | [vector_db/README.md](vector_db/README.md) |
| `graph/` | Neo4j knowledge graph with a fixed vocabulary and evidence rules; GraphRAG retrieval | [graph/README.md](graph/README.md) |
| `pipeline/` | the board, role skills, tool skills (including skills adapted from pstack), local notes and output | [pipeline/README.md](pipeline/README.md) |
| `tools/` | web search (Tavily), document downloader, scribd-dl | [tools/README.md](tools/README.md) |
| `reference_documents/` | local source documents to index and cite; excluded from Git | |
| `input_documents/` | local scope, reviewer documents, previous reports and supporting files; excluded from Git | |
| `AGENTS.md` | the rules every agent reads first (`CLAUDE.md` points to it) | |

## Setup

### 1. Python

Python 3.10 or newer.

```bash
cd research_pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Accounts and keys

```bash
cp .env.example .env
```

Then fill in `.env`:

| Service | What for | How |
|---|---|---|
| **Voyage AI** | embeddings (`voyage-4-large`) | dash.voyageai.com -> API key -> `VOYAGE_API_KEY` |
| **Qdrant** | vector database | cloud.qdrant.io -> free cluster -> `QDRANT_URL`, `QDRANT_API_KEY`. Or leave `QDRANT_URL` empty to use an embedded local database on disk (no account) |
| **Neo4j** | knowledge graph | console.neo4j.io -> free AuraDB instance -> `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`. Or run it locally: `docker compose -f graph/docker-compose.yml up -d` |
| **Tavily** | web search, for agents without a built-in web tool | app.tavily.com -> `TAVILY_API_KEY` |

### 3. Optional tools

- **Node.js 18+** for `tools/scribd_dl` (`cd tools/scribd_dl && npm install`).
- **Microsoft Word (macOS)** if using the local Dukovany report-build scripts to update
  the table of contents and export PDF. Those scripts are part of the local project inputs.
- Your existing **Claude Code** or **Codex** session with access to this folder and its
  shell tools. Use the host's native subagents when available.

### 4. Check

```bash
python -m vector_db info
python -m graph init        # once, creates constraints and the full-text index
python -m graph stats
python pipeline/board.py list
```

## Start a research request

After setup, open this folder in your agent host and give the lead agent a request such as:

```text
Read AGENTS.md and use this workspace to research which edition of AISC N690 the
NRC currently endorses and with which exceptions. Use your native subagents for
source collection, synthesis and independent skeptical review where useful.
Track the work on the board, record claims with source quotes, resolve challenges,
and deliver a cited memo in pipeline/output/n690_edition_memo/.
```

The lead agent reads the brief, creates and assigns board items, passes the appropriate
role skill to each subagent, and integrates their work. Research, synthesis, skeptic
and writer are roles, not a fixed number of agents or separate terminal sessions.
Independent questions can progress in parallel; writing follows evidence review.
If subagents are unavailable, the lead agent performs the roles sequentially and
reports that independent agent review was not performed.

Put project inputs in `input_documents/<project>/` and sources in
`reference_documents/<project>/`; create those folders as needed. The lead agent can
index sources with `python -m vector_db ingest reference_documents/<project>/ -r`.
Read [pipeline/README.md](pipeline/README.md) for delegation and handoff details.
Skills can be read directly by path, so automatic skill discovery is optional.

## How the pieces fit

- **Vector database** finds text. Each chunk has a stable `chunk_id` (also its Qdrant
  point id), its document, pages and section number.
- **Graph** remembers what the text means and how it relates. A `Chunk` node has the same
  id as the vector point, so a vector search can be expanded into everything the team has
  recorded about those passages (`python -m graph context "..."`). This follows Qdrant's
  "GraphRAG with Qdrant and Neo4j" pattern, with one difference: agents add nodes and edges
  deliberately, from a fixed vocabulary, each with its source quote, instead of an LLM
  extracting a free-form graph from every paragraph.
- **Board** is the work queue and the short answers. **Notes** hold the working detail.
  **Output** holds the deliverables.
- **Lead agent** owns the full request and coordinates its native subagents through
  the board and files. Give workers distinct items and writable files. For concurrent
  vector access use Qdrant Cloud or a Qdrant server; serialize vector commands when
  using embedded local Qdrant.

## Security

- `.env` holds your keys and is ignored by Git. Never commit it.
- `reference_documents/` and `input_documents/` stay local, including paid standards
  and client material. They are not distributed with this repository.
- `pipeline/notes/`, `pipeline/output/`, the document ledger and local databases are
  excluded from Git. They may contain source excerpts or project information; review
  them separately before sharing. The shared board is versioned, so keep secrets and
  restricted source text out of it.
