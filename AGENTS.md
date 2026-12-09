# Instructions for agents

Read this first. It applies to every agent in this repository (Claude Code, Codex or any
other), whether you are leading the work or acting as a subagent.

## What this project is

A research workspace for an agent you are already running, such as Claude Code or Codex.
The lead agent owns the user's research request through completion and uses its native
subagents when useful to find sources, reason over them, challenge results and write
reports. This repository supplies tools, skills, evidence storage and shared work tracking;
it does not launch agent processes or manage models, sessions or permissions.

It was set up to continue the Dukovany Units 5 and 6 work (the
justification for designing the safety-related Nuclear Island structures to U.S. nuclear
codes in the Czech licensing framework), and it works the same way for any
document-heavy research question.

## Where things are

| Path | What |
|---|---|
| `vector_db/` | the vector database: `python -m vector_db ...` (chunk, embed, search) |
| `graph/` | the knowledge graph in Neo4j: `python -m graph ...` |
| `pipeline/board.md` | the shared board of questions, tasks, findings and challenges |
| `pipeline/board.py` | the only way agents change the board |
| `pipeline/notes/` | one working file per board item: `pipeline/notes/<ID>.md` |
| `pipeline/output/` | reports and other deliverables |
| `pipeline/skills/` | the skills: read the one for your current role, and the tool skills it names |
| `tools/` | web search (Tavily), downloader, scribd-dl |
| `reference_documents/` | source documents (PDFs etc.) to index and cite |
| `input_documents/` | local project inputs: scope, reviewer documents, previous reports, research trails and scripts |

Project inputs, reference documents, working notes and generated reports stay local and
are excluded from the public repository. Supply the documents your research question needs.

## Research roles

These are roles for the lead agent or its subagents, not four separate services to start.
One agent may perform several roles in sequence. Use a separate skeptic when available
so the author does not accept its own research without independent review.

| Role | Skill | Does |
|---|---|---|
| research | `pipeline/skills/research-agent/SKILL.md` | Stage 1: find, verify, download and index sources |
| synthesis | `pipeline/skills/synthesis-agent/SKILL.md` | Stage 2: answer board questions, record sourced facts and relationships in the graph |
| skeptic | `pipeline/skills/skeptic-agent/SKILL.md` | Stage 3: check answers at the source, challenge or accept, ask what nobody asked |
| writer | `pipeline/skills/writer-agent/SKILL.md` | Stage 4: write the report from accepted results |

Tool skills: `vector-search`, `graph-memory`, `web-search`, `scribd-download`,
`browser-research`, `compare-and-contrast` (thinking framework for any comparison).

Skills adapted from Lauren Tan's pstack :
`arena` (several independent attempts, pick a base, graft the best of the rest),
`interrogate` (adversaries must prove each finding against the sources), `swarm`
(parallel coverage, one report), `why` (rationale from the record, inferences marked),
`show-me-your-work` (decision log), `principle-prove-it-works`,
`principle-attack-the-premise`, `principle-explain-the-number`, `unslop`, and the
user-typed commands `sharpen`, `reframe`, `in-your-own-words`, `bro`.

## Leading and delegating work

1. Read the user's brief, relevant local inputs and the board. Define the deliverable
   and what evidence and review will make it complete. Add missing questions and tasks
   through `board.py`; claim your own item before working on it.
2. Use your host's native subagent tools for independent questions, source collection
   or review. Give each subagent the project root, `AGENTS.md`, its role skill path,
   one distinct board item, a unique `--by` id and the expected result. Have it claim
   that item itself; do not delegate an item you or another agent still holds.
3. Keep your own coordination or writing item separate from delegated items. Each
   worker records evidence, notes and status on its item and returns the paths, claim
   ids, result and unresolved gaps. The board and files preserve work across sessions.
4. Review the returned evidence and route answered items to the skeptic role. Resolve
   challenges through synthesis, then write from accepted results and review the draft.
   The lead agent remains responsible for integrating the work and delivering it.
5. If native subagents are unavailable, perform the roles sequentially and disclose
   that the research did not receive independent agent review. Do not build a launcher
   or shell out to additional agent CLIs as a substitute.

Read role skills by their paths; automatic skill discovery is not required. Model,
session and permission choices belong to the host agent. With embedded local Qdrant,
serialize all vector database commands across agents; use Qdrant Cloud or a Qdrant
server for concurrent database access. Board locking does not lock notes or output,
so assign each worker distinct files and let one writer own each deliverable.

## Rules for everyone

1. **Use the board.** Claim an item before you work on it (`board.py next` or `claim`),
   one item at a time. Release it if you stop. Never work on an item another agent holds.
2. **Every fact has a source and a quote.** Facts go into the graph as claims with
   `--support` and `--quote`. If you cannot quote it, you do not know it yet.
3. **Primary sources decide.** The input documents, earlier reports, notes, board answers
   and anything written by an agent are pointers, not proof. Check the primary source
   (the law, the code, the regulator's text) before building on them.
4. **Code text, not commentary.** A requirement rests on mandatory text. Say which edition.
5. **Write as you go.** Log searches, reading and reasoning in `pipeline/notes/<ID>.md`.
   Someone else must be able to follow and repeat your work from it.
6. **Do not edit what you do not own.** Reference documents are never edited. Other
   agents' claims and answers are challenged, not rewritten.
7. **Say what you did not do.** If a step was skipped or a source could not be checked,
   write that on the board item, plainly.
8. **Secrets stay in `.env`.** Never print keys, never put them in notes or commits.

## Setup check

For a fresh or partially configured workspace, follow the first-run onboarding in
`README.md` before research. Reuse working configuration and ask only for missing setup.

```bash
python -m vector_db info     # database location, point count, graph configured?
python -m graph stats        # only if Neo4j is configured
python pipeline/board.py list
```

If a command fails because a key or service is missing, stop and say which one; the
setup is in `README.md`.
