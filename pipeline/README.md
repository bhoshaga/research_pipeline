# pipeline

The research workflow and shared state for a lead agent and its native subagents.
Start with a research request in your existing Claude Code or Codex session. The lead
agent owns the work through delivery; this folder supplies the board and skills.

| Stage | Role | Skill | Reads | Writes |
|---|---|---|---|---|
| 1 Ingestion | research | `skills/research-agent` | board tasks, the web | `reference_documents/`, vector DB, Document/Provision nodes |
| 2 Synthesis | synthesis | `skills/synthesis-agent` | board questions, vector DB, web, graph | claims and relationships, notes, board answers and findings |
| 3 Challenge | skeptic | `skills/skeptic-agent` | answered items, claims, sources | accept / challenge / refute, new questions |
| 4 Writing | writer | `skills/writer-agent` | accepted answers and claims | `output/` |

These are roles to assign as needed, not agent processes to launch. One agent may
perform several roles in sequence; use a separate skeptic for independent review.

Tool skills used by all roles: `vector-search`, `graph-memory`, `web-search`,
`scribd-download`, `browser-research`, `compare-and-contrast`.

## Skills adapted from pstack

Lauren Tan's pstack (github.com/cursor/plugins, `pstack/`, taken at commit e8c120c,
9 Dec 2026) is a set of skills for
rigorous agent work on code. These 13 apply to document research; the rest (bug, feature,
refactor and PR playbooks, TypeScript, tests, formal verification, Cursor setup) do not.

| Skill | Used by | Changed for this project |
|---|---|---|
| `arena` | synthesis, writer | candidates are answers or sections; model choice from the host; candidates write to `notes/arena/` |
| `interrogate` | skeptic | findings proven by quotes or recomputation, not code runs |
| `swarm` | research, synthesis | slices are documents, provisions, sub-questions |
| `why` | synthesis | the record is commentary, regulator and legislative documents, not commits |
| `show-me-your-work` | any long run | evidence pointers are chunk, claim and board ids; Claude Code transcript path |
| `principle-explain-the-number` | synthesis, skeptic | for code comparisons and calculated results, not benchmarks |
| `principle-prove-it-works` | all | unchanged |
| `principle-attack-the-premise` | synthesis, skeptic | unchanged |
| `unslop` | writer | unchanged |
| `in-your-own-words` | interrogate | unchanged |
| `sharpen`, `reframe`, `bro` | the person (type `/sharpen` etc.) | unchanged |

## The board

`board.md` is the shared work list. Agents change it only with `board.py` (it locks the
file). Item kinds: `question`, `task`, `finding`, `challenge`. Statuses: `open`, `claimed`,
`answered`, `challenged`, `accepted`, `closed`. See the top of `board.md` for the format
and `python pipeline/board.py -h` for the commands.

What belongs where:

| Board | Graph | Notes (`notes/<ID>.md`) |
|---|---|---|
| the question, a short answer, findings others need, challenges | every sourced fact and relationship, even if no question asked for it | the working file: searches, reading, reasoning, open ends |

## Delegating from the lead agent

Use the host's native subagent tools. A delegation brief should include:

```text
Project root: <absolute path to research_pipeline>
Read AGENTS.md and pipeline/skills/synthesis-agent/SKILL.md.
Agent id: synthesis-1; use it for every --by.
Board item: Q-0001; claim this specific item before working on it.
Scope: answer only the question and conditions recorded on that item.
Write: pipeline/notes/Q-0001.md, sourced graph claims and the board answer.
Return: the answer, source and claim ids, notes path and unresolved gaps.
```

The lead agent creates distinct items for independent work and keeps its own item
separate. Each worker claims its assigned item; do not hold an item while asking
another agent to claim it. Release unfinished work with a note so it can be resumed.
The lead agent reads the returned evidence, follows up on gaps and routes results
through skeptical review before using them in the final report.

Board locking prevents simultaneous claims on one item. Notes and output have no such
lock: assign distinct files to workers and one writer to each deliverable. For concurrent
vector access use Qdrant Cloud or a Qdrant server; with embedded local Qdrant, serialize
all vector database commands across agents.

If native subagents are unavailable, the lead agent performs the roles sequentially
and records that no independent agent review occurred. Do not start additional agent
CLIs or build a launcher. Models, sessions and permissions are managed by the host.

## A typical cycle

1. The lead agent reads the brief and board, defines the deliverable, and adds missing
   questions and tasks (`board.py add`). A person may also add questions directly.
2. The research role verifies and indexes missing sources. Independent source tasks
   may be delegated in parallel, subject to the vector database access rule above.
3. The synthesis role answers questions and records sourced claims and relationships.
4. The skeptic role checks answered items at the source; accepted ones can support the
   report, and challenged ones return to synthesis with a specific objection.
5. The writer drafts from accepted results in `output/`; the skeptic reviews the draft.
   The lead agent integrates the results and delivers the report with unresolved limits.

## Folders

- `notes/`: one file per item (`Q-0001.md`), plus `web_log.jsonl` (every Tavily call).
- `output/`: deliverables, one folder each (`output/<name>/outline.md`, `<name>.md`, `.docx`).
- `skills/`: the skills. `.claude/skills` at the project root links here for Claude Code.
  Any agent can read them directly by path.

Notes and output are local research data excluded from the public repository; the
board is versioned. Keep restricted source excerpts in local notes and evidence storage.
