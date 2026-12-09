---
name: show-me-your-work
description: "Keep a reviewable decision trail for long-running or unattended work: a TSV log with one row per decision (what, why, evidence, result). Use for /show-me-your-work, long or unattended research runs, swarms and arenas, or work a person reviews after stepping away."
---

# Show me your work

Adapted from Lauren Tan's pstack (`show-me-your-work` skill): evidence pointers
are this project's chunk ids, claim ids, board ids and notes files, and the transcript audit uses Claude Code's
session files.

Keep one canonical log.

## The format

A single TSV file, one row per decision. Cells stay single-line. Evidence is a pointer, not prose.

Copy `references/decision-log-template.tsv` (the header row) to start a clean log. Columns:

- **ts.** ISO8601 timestamp.
- **phase.** The phase or workstream.
- **decision.** What was chosen or done, one line.
- **why.** The reason in plain words. If a principle drove it, say it plainly, not as a jargon tag.
- **evidence.** A pointer that proves it: `chunk:<id>`, a claim id `C-...`, a board id, `pipeline/notes/<ID>.md`, a URL, a `file:line`, or a command and its output file. Never a paragraph.
- **result.** The outcome or predicate state: `quote verified`, `claim accepted`, `challenged X-0003`, `INCONCLUSIVE`, `open`.

An example, plain-spoken so a reviewer reads it at a glance.

```
ts	phase	decision	why	evidence	result
2026-12-09T09:02:00Z	frame	listed every standard Annex 14 assigns to Section 16 before comparing anything	wanted the full set before judging which ones bind	chunk:6c4dfc69-2e2c-5b55-a24a-a1e47ac54305	23 items, no resistance standard
2026-12-09T09:40:00Z	sources	used the 2023 ASME III-2 instead of the 2019 the question named	2019 copy not available; checked the clauses compared did not change	pipeline/notes/Q-0004.md	open, flagged on the board
2026-12-09T11:15:00Z	compare	compared shear with each code's own load and resistance factors	mixing factors across codes gives a number neither code calibrated	pipeline/notes/Q-0006_calc.py	ACI 33% to 77% higher
2026-12-09T12:30:00Z	review	threw out a swarm worker's table because it cited no chunks	checked the sources instead of trusting its summary	pipeline/notes/swarm/annex14/w3.md	respawned, second run cited all rows
```

## Logging a row

Write each entry the way you'd tell a teammate what you did. Plain words, concrete actions, no AI speak or abstract jargon (the `unslop` skill applies to log text too).

Use the helper `scripts/log.sh <logfile> <phase> <decision> <why> <evidence> <result>`. It stamps `ts`, writes the header on first use, strips stray tabs/newlines, and prefixes any cell starting with `=`, `+`, `-`, or `@` with a single quote. A bare `printf` appending a row works too, but mind those same bytes if cells come from generated or user-supplied text.

Log decision points and checkpoints, not every action: a fork chosen, a unit completed with its verification result, a pivot or revert with its trigger, a blocker surfaced, a source substituted. For loop runs, one row per iteration. Skip the trivial and self-evident.

A run is one agent conversation, including its later turns and any summary of it. A pickup, a replacement agent, or a new chat starts a new run. When a run adds to a log that already has rows, its first row has phase `start`, and so does its first row after another run's `start` row. So a run that comes back to a log in a later turn first reads the log's last rows to see whether another run wrote since. A `start` row names the `ts` range of the rows before it that this run did not write, and its evidence names this run, such as its agent id. Use phase `start` for nothing else.

## Where it lives

`pipeline/notes/<ID>.decisions.tsv` for one board item, or `pipeline/notes/<task-slug>.decisions.tsv` for a run that spans several. Link it from the board item (`board.py note <ID> --links ...`).

## Rules

- Append-only. A wrong call gets a new row that supersedes it. Never edit or delete history.
- Prefer evidence produced by saved scripts and saved search output over hand-made one-offs.

## Audit the log against the transcript

At the end of the run, before handing back, check the log told the truth. Read this run's transcript: in Claude Code it is the newest `.jsonl` in `~/.claude/projects/<slug>/`, where the slug is the project path with each `/` and `.` changed to `-`. Read only this project's folder; other folders hold unrelated private chats. Walk this run's rows against what actually happened. Each stretch of them begins at one of this run's `start` rows, or at the first row if this run created the log, and ends at the next `start` row of another run:

- Check that every row maps to a real decision or action.
- Check that each row's evidence resolves and shows what the row claims.
- A fork, pivot, or abandoned approach that shaped the work but isn't logged is a gap. Add it.

Correct the log, not the story. The audit never edits or removes a row, even an invented one. When a row records neither a real decision nor a real action, or its claim or evidence is wrong, add a row that supersedes it with what actually happened and a pointer that resolves.

## Cross-model review of the trail

Before handing back, have a subagent on another model family than the one that did the work (for example Codex for a Claude run) read the trail and the run's transcript, then flag what the user should pay attention to. Not a redo of the work, a scan for what's weak or risky. Self-review is not a substitute; when no other family is available, say so.

- Decisions logged with weak or absent evidence.
- Verification steps skipped or claimed without proof in the transcript.
- Choices that look risky in hindsight (a substituted source, a narrowed question, a dropped condition).
- Gaps the user would otherwise miss on a casual skim.

Every reply for a run that produced a trail ends with an "Attention" section. Lead with the reviewer's model on its own line (`reviewed by <model>`), then list each flag pointing to specific rows or moments. "No flags" is a valid value. The model name is not.

## Reviewing the trail

Read top to bottom, follow the evidence pointers, spot-check. `column -s$'\t' -t <file>.tsv` renders it in a terminal.

## Composing this skill

Other skills route their audit trail here instead of inventing one. Reference it by name and let it own the format. Don't restate the columns.
