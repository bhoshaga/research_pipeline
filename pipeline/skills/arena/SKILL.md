---
name: arena
description: "Spawn N parallel candidates at the same task, pick a base, graft the strongest parts of the losers into it. Use for /arena, 'arena this', 'throw it in the arena', or when one attempt at a non-trivial answer, comparison or report section would lock in the wrong shape."
---

# Arena

Adapted from Lauren Tan's pstack (`arena` skill) for document research:
candidates produce answers, comparisons or report sections instead of code, and model choice follows
this project instead of pstack's model rule.

Open a todo list with one entry per phase (Frame, Fan out, Cross-judge, Pick, Graft, Verify) before launching anything.

## Phase A: Frame

Every candidate gets the same prompt, so the prompt is the contract.

1. State the artifact each candidate is producing (an answer to board item `Q-....`, a code comparison, a report section).
2. Derive the rubric, 3-6 concrete gradeable criteria for what success looks like on *this* task. It is the picker's tool in Phase D. Candidates only see the task. For research, the rubric usually includes: every claim quoted from a primary source; edition and applicability checked; comparison on a like-for-like basis (`compare-and-contrast` skill); conditions stated; nothing left that the sources do not support.
3. Pick the runners: at least two, from different model families when you have them (for example Claude and Codex, or two Claude models). Repeat one model when the work is reading-bound rather than judgment-sensitive.
4. Give each candidate its own output file: `pipeline/notes/arena/<task-slug>/candidate-<n>.md`. Candidates read the shared sources but never write to the board or the graph; only the synthesized result is recorded.

## Phase B: Fan out

Spawn all N subagents in one message, each with the task, the board item and its notes file, its own output path, and instructions to produce the artifact and a short rationale naming the alternatives it considered and what it rejected. Each candidate cites chunk ids or URLs with quotes for every fact.

If a candidate produces no output, proceed with N-1 and note the dropout.

## Phase C: Cross-judge

After all Phase B candidates complete, spawn one read-only judge, from a different model family than yours when one is available. If you cannot, say that the vendor check did not run. While you read in Phase D, the judge scores each candidate, by path label, on each rubric criterion and recommends a base.

## Phase D: Pick a base

Read every candidate end to end before picking. Score each against the rubric criterion by criterion, not on holistic feel, and compare with the cross-judge when Phase C ran one. Agreement on the base confirms the pick. Disagreement means one of you is biased or the rubric was ambiguous. Read both rationales before deciding.

Pick the base that is best supported by the sources and easiest for the next reader to check. When two feel tied, prefer the one with fewer unsupported steps.

## Phase E: Graft

Walk each losing candidate once more for what is worth porting into the base, usually one or two things per candidate, not most of it: a source the base missed, a condition it left out, a counter-case. Fold each graft in by hand so the result stays coherent under one line of reasoning. Don't paste mechanically.

If the candidates converge on one answer, that is strong agreement. Note it and keep the consensus. No graft is needed. If they wildly diverge, Phase A was under-specified, or the sources genuinely support more than one reading. Reframe and re-run, or post the divergence on the board as a question, rather than averaging it.

## Phase F: Verify

Verify the synthesized artifact like any other output, per the `principle-prove-it-works` skill: open every cited chunk and confirm the quote, recompute every number. If verification finds a problem the arena missed, either Phase A was wrong (re-frame and re-run) or a candidate caught it and you missed the graft (go back to Phase E). Don't paper over it.

## Outputs

One synthesized artifact, with a short synthesis note alongside naming the base and why, the cross-judge's verdict or that Phase C skipped the judge, each graft with its source candidate, what was rejected and why, any convergence or dropouts, and the verification result. Then record the result through the normal team skill (claims in the graph, answer on the board).
