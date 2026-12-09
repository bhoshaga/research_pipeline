# Research Board

The shared work list for every agent and person on the project. Read it before you
start; change it only with `python pipeline/board.py` (it locks the file, so agents
running at the same time do not overwrite each other).

What goes where:

- **Board**: questions to research, tasks, short answers, findings worth remembering,
  and challenges. One line of title, a short answer, links to the detail.
- **Graph (Neo4j)**: every sourced fact and relationship discovered along the way, even
  when it does not answer a board question (`python -m graph add-claim ...`).
- **Notes** (`pipeline/notes/<ID>.md`): the working file for one item: what was searched,
  what was read, the reasoning, the open ends.
- **Output** (`pipeline/output/`): reports written by the writer team.

Life of an item: `open` -> `claimed` (one agent) -> `answered` -> `accepted` by the
skeptic, or `challenged` (a challenge item `X-....` is created and the item goes back
into the queue) -> ... -> `closed`.

Commands:

```bash
python pipeline/board.py list --status open challenged
python pipeline/board.py next --kind question --by synthesis-1        # claim the most urgent
python pipeline/board.py add --kind question --priority P1 --title "..." --detail "..." --by owner
python pipeline/board.py answer Q-0001 --text "..." --links pipeline/notes/Q-0001.md C-1a2b3c4d --by synthesis-1
python pipeline/board.py challenge Q-0001 --title "..." --detail "..." --by skeptic-1
python pipeline/board.py set Q-0001 --status accepted --note "evidence checked" --by skeptic-1
```

Item format (written by the script; shown here only as an example):

```text
### Q-0001 | open | P1 | question
Title: Which Czech provision binds a structural design standard for nuclear installation structures?
Created: 2026-12-09T10:00:00Z by owner
Claimed-by:
Parent:
Answer:
Links:
Detail:
  Scope: Decree No. 146/2024 Coll. and the Building Act. A good answer names the
  section, quotes it in Czech and English, and says what it binds.
History:
  2026-12-09T10:00:00Z owner: created
```

## Items

### T-0001 | closed | P1 | task
Title: Clarify native subagent research workflow and publish reusable workspace
Created: 2026-12-09T11:39:29Z by codex-docs
Claimed-by:
Parent:
Answer: Clarified the lead-agent and native-subagent workflow, removed stale launcher instructions, and added public-data exclusions. Verified Python dependencies, compilation, CLI entry points, local vector info, staged links and secret scan. Created the public bhoshaga/research_pipeline repository and pushed main; GitHub confirms ownership, public visibility and the published commit. Live Neo4j, embedding and web research were not exercised because research services are not configured.
Links: README.md AGENTS.md pipeline/README.md
Detail:
  Update entry-point documentation to describe a lead agent using native subagents; remove stale launcher instructions. Verify CLI entry points, public-file exclusions, GitHub identity and remote publication. Research service calls and source ingestion are outside this documentation task.
History:
  2026-12-09T11:39:29Z codex-docs: created
  2026-12-09T11:39:29Z codex-docs: claimed
  2026-12-09T11:42:52Z codex-docs: Documentation updated for a lead agent using native subagents. Python dependencies installed in .venv; dependency, compile, CLI-help, empty local-vector info, public-file exclusions and staged Markdown-link checks passed. Gitleaks found no secrets. Existing third-party whitespace was left unchanged. Neo4j is not configured; live embeddings, web search and end-to-end research were not run. GitHub CLI authenticated as bhoshaga and destination name is available; public creation and push are next.
  2026-12-09T11:43:36Z codex-docs: answered
  2026-12-09T11:43:36Z codex-docs: status closed, Documentation and authorized public publication completed; local research data remains excluded.

### T-0002 | closed | P1 | task
Title: Document first-run onboarding before research
Created: 2026-12-09T11:44:41Z by codex-docs
Claimed-by:
Parent:
Answer: Added conditional first-run onboarding to the main README and linked it from AGENTS.md: ask for missing browser access and project details; prepare .venv and local settings; open required service dashboards; verify dependencies, downloads/extraction, vector access, embeddings, graph and web search; then start research. Tested the documented public PDF download and dry run (13 chunks), dependency and local-link checks. Live credentialed services and account setup were not exercised.
Links: README.md AGENTS.md
Detail:
  Add an agent-facing onboarding sequence in the main README: inspect existing configuration, ask for missing access and project details, assist browser service setup, install dependencies, verify downloads and service readiness, then start research. Preserve configured environments and keep credentials local.
History:
  2026-12-09T11:44:41Z codex-docs: created
  2026-12-09T11:44:41Z codex-docs: claimed
  2026-12-09T11:47:12Z codex-docs: answered
  2026-12-09T11:47:13Z codex-docs: status closed, Onboarding documentation and local checks complete; service checks are instructions for first-run setup.
