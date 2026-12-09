---
name: interrogate
description: "Use for \"interrogate\", \"adversarial review\", \"multi-model review\", \"challenge this\", \"stress test this answer\", \"find blind spots\", or \"tear this apart\". Adversaries try to break an answer, claim, comparison or report section, and only findings proven against the sources survive."
---

# Interrogate

Adapted from Lauren Tan's pstack (`interrogate` skill) for document research:
a finding is proven by the source text or a recomputation instead of a code run.

Adversaries try to break an answer or a claim. A finding survives only when the sources or a rerun calculation prove it. Report the findings. Do not apply fixes; the synthesis team fixes, the skeptic records the verdict.

## Frame

The scope is what the user or the board item names: an answered board item with its notes file and claims, a set of graph claims, or a report section. State the intent with the `in-your-own-words` skill: what the answer claims and what question it answers. Ask when the intent is unclear.

## Fan out

Spawn two to four adversaries in one message, from different model families when you have them. Give each its own output file (`pipeline/notes/interrogate/<scope-slug>/adversary-<n>.md`), the scope, the intent, and this brief:

> Break this answer. Prove each finding against the sources: quote the clause that contradicts or limits it (with chunk id or URL and page), show the edition or date that makes it inapplicable, or rerun the calculation and show the different result. Report each finding with a title, the exact evidence (quote and locator, or the command and its output), and what the answer would have to say instead. Leave out anything you did not prove. That covers style, wording, and risks that depend on facts nobody has checked. No findings is a valid result.

## Verify

Verify each finding yourself: open the cited chunk or page and confirm the quote, rerun the command. Keep a finding when the evidence is there and it breaks the answer's claim or its conditions. Drop the rest. Merge findings that share a root cause.

Adversaries find different failures, so the verdict keeps every verified finding, not one adversary's list.

## Output

- **Intent**: the restatement.
- **Findings**: for each verified finding, the evidence, how it breaks the answer, and the adversaries that found it. Say "no verified findings" when none survive.
- **Dropped**: for each adversary, the count of dropped findings and why.

The skeptic then records each verified finding as a challenge (`python -m graph challenge ...` and `python pipeline/board.py challenge ...`), or accepts the item when nothing survived.
