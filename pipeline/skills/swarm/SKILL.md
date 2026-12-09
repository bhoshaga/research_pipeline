---
name: swarm
description: "Fan out N parallel workers, drain them, and return one report. Use for /swarm, 'swarm this', or parallel coverage across documents, provisions or questions, races, and exploration."
---

# Swarm

Adapted from Lauren Tan's pstack (`swarm` skill) for document research:
slices are documents, provisions or sub-questions instead of commits and packages.

## Start

Open a todo list with one entry per phase before launching anything.

1. Frame
2. Fan out
3. Aggregate
4. Report

## Phase A: Frame

1. State the done predicate and the report the swarm must return. Example: "every standard listed in Annex 14 of Decree 146/2024 has a row: binding or not, its role in a U.S.-code design, and the quoted clause."
2. Choose the shape. Partition into slices (one worker per document, chapter, provision or sub-question), race N workers on identical briefs, or mix both. For a race or mixed shape, declare `first pass`, `rank all`, or `best-of` before spawning.
3. Pick the worker model for the job; use a different family for race arms when you have one.
4. Give each worker its own output file (`pipeline/notes/swarm/<task-slug>/<slice>.md`). Workers do not write to the board or the graph; the aggregator records the results. When workers check documents, each brief names the exact doc ids and sections, and the worker records what it searched.

## Phase B: Fan out

Spawn all N workers in one message. Every brief stands alone. Include the goal, scope, exact slice or race arm, how to verify (which commands, which sources), and what to report. Reports use `PASS`, `ISSUES`, or `BLOCKED` with evidence (quote plus chunk id or URL). A worker that finds problems reports `ISSUES` and lists every issue it can prove, not only the first.

If a worker drops out, proceed with N-1 and note it.

## Phase C: Aggregate

Read the results. Drop a result that does not record the sources and searches its brief names, and respawn that worker once. After a second miss, record a gap. A gap does not count as a pass. For coverage, every required slice needs a result. For a race, apply the selection rule declared up front. Do not paste raw worker dumps.

## Phase D: Report

Return one consolidated report with a result table, issue one-liners, gaps or dropouts, and the race rule when used. Record the facts it establishes in the graph and the summary on the board, through the normal team skill.
