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

## First-run onboarding (instructions for the lead agent)

Before starting research, read `AGENTS.md` and check whether this workspace is ready.
Inspect the existing `.venv`, configured setting names, service connectivity, board and
local inputs without displaying secrets. File existence alone does not prove setup.
Reuse working configuration and complete only the missing steps below; do not restart
onboarding, replace databases or ask for information the user has already supplied.

### 1. Ask for missing access and the research brief

Bundle the missing questions into one short message, then continue setup work that
does not depend on the answers:

- Ask the user to enable browser/computer-use tools in the host and grant access to
  Chrome. Verify that you can open and read a harmless page in a new tab. If those
  tools are unavailable, give the user the setup links below and ask them to perform
  the browser steps; record that browser access remains manual.
- Ask what question to answer, for whom, the scope and relevant date or code editions,
  the output format, and where any existing inputs or sources are. Use the current
  request and supplied files to fill in what is already known.
- Ask whether to reuse existing Qdrant and Neo4j services or set up new cloud/local
  instances. Prefer Qdrant Cloud or a server for concurrent subagents; embedded local
  Qdrant works when vector commands are serialized. Neo4j is required for this
  pipeline's sourced-claim and review workflow.

Check whether native subagent tools and built-in web search are available. Use those
capabilities when present; disclose a sequential or manual fallback when needed.
Do not launch extra agent CLIs to provide them.

### 2. Prepare Python and local configuration

Use Python 3.10 or newer. From the repository root, create `.venv` only if absent,
then install the repository's dependencies into it:

```bash
python3 --version
python3 -m venv .venv                  # only if .venv does not already exist
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

Use `.venv/bin/python` for subsequent commands so a new shell still uses the right
environment. If `.env` is absent, copy `.env.example` to `.env`; otherwise fill only
missing settings. Never overwrite working credentials or print `.env`. Ask the user
to enter credentials locally into `.env` or through the host's secure credential
workflow, never into chat, board items, notes or commits.

Once dependencies are installed, read the board with
`.venv/bin/python pipeline/board.py list` and add/claim a setup task if work remains.
Record progress there and in its local notes file, without credential values.

### 3. Open the required service pages in Chrome

Open only the pages needed for missing configuration. Let the user complete sign-in,
account creation, verification, acceptance of terms and any billing decisions. Reuse
existing accounts and instances; do not buy a plan or enable billing on their behalf.

| Service | Needed for | Setup page and settings |
|---|---|---|
| **Voyage AI** | document and query embeddings | [Voyage dashboard](https://dash.voyageai.com/): set `VOYAGE_API_KEY`; retain the configured model and dimension |
| **Qdrant** | vector storage and search | [Qdrant Cloud](https://cloud.qdrant.io/): set `QDRANT_URL` and `QDRANT_API_KEY`. A local server is another option; embedded local mode needs no account and leaves `QDRANT_URL` empty |
| **Neo4j** | sourced claims, relationships and review status | [Neo4j Aura](https://console.neo4j.io/): set `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` and `NEO4J_DATABASE`. For local Neo4j, use `docker compose -f graph/docker-compose.yml up -d` and settings matching that service |
| **Tavily** | web search when the host has no built-in web search | [Tavily dashboard](https://app.tavily.com/): set `TAVILY_API_KEY`; skip this account when built-in search is available |

For local Neo4j, verify Docker and Compose are installed first. Install **Node.js 18+**
and run `npm install` in `tools/scribd_dl/` only if Scribd downloads are needed.
OCR is needed only for scanned sources. Word/PDF production tools depend on the
requested deliverable; the local Dukovany report-build scripts use Microsoft Word
on macOS for the table of contents and PDF export.

### 4. Verify readiness with small checks

Run the checks rather than assuming that configured keys work. Keep source collections
and model dimensions unchanged. Use one small request for each service check before
starting bulk ingestion.

```bash
.venv/bin/python -m vector_db info
.venv/bin/python -m graph init         # initial constraints/indexes; safe to rerun
.venv/bin/python -m graph stats
.venv/bin/python pipeline/board.py list
```

`vector_db info` checks vector access but does not call Voyage. Verify embeddings
separately without printing a key or the embedding itself:

```bash
.venv/bin/python - <<'PY'
import settings
from vector_db.embedder import embed_query
assert len(embed_query("Research pipeline setup check")) == settings.VOYAGE_DIMENSION
print("Voyage embedding check passed")
PY
```

Verify the downloader and text extraction with this small public Federal Register PDF:

```bash
.venv/bin/python tools/download.py \
  https://www.govinfo.gov/content/pkg/FR-2021-02-22/pdf/2021-03466.pdf \
  --to reference_documents/_onboarding --name download-check.pdf
.venv/bin/python -m vector_db ingest reference_documents/_onboarding/download-check.pdf --dry-run --show 1
```

Confirm that the dry run produces nonempty text chunks; a skipped/scanned message
is not a pass even if the command exits successfully. This PDF is a setup fixture,
not research evidence; do not ingest it into the research collection.
Also run one search through the host's built-in web tool, or
`.venv/bin/python tools/web_search.py search "site:w3.org PDF" --max-results 1` if
using Tavily, and verify that a result can be opened. Check browser downloads too if
the project needs sources that block scripted downloads.

Report each check as passed, blocked or skipped with a reason: Python dependencies,
browser access, downloads/extraction, vector storage, embeddings, graph and web search.
An empty database is normal for a fresh project. If a required service fails, name
the missing setting or failing service without exposing its value, help resolve it,
and rerun that check. Do not call the workspace ready while required checks are blocked.

### 5. Move from setup into research

Confirm the brief and deliverable, create `input_documents/<project>/`,
`reference_documents/<project>/` and `pipeline/output/<deliverable>/` as needed, and
identify any source-access gaps. Record the readiness result and close the setup task
through `board.py`. Then add the research questions, delegate distinct board items,
and follow the research, synthesis, skeptic and writer roles below. On the first real
source, verify ingestion, retrieval and graph registration before indexing the rest.

## Start a research request

Once onboarding passes, continue the user's current research request. For a new request,
the user can give the lead agent a brief such as:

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
