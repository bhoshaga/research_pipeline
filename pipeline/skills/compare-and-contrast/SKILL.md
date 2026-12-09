---
name: compare-and-contrast
description: Thinking framework for comparing two codes, editions, legal routes, values or design approaches, and for explaining why a requirement is what it is - first-principles reduction, the "question every requirement" algorithm, like-for-like normalization, sensitivity and the case for the other side. Use whenever a question asks which is stricter, whether two things are equivalent, why a rule exists, or what would change an answer.
---

# Compare and contrast

Comparisons go wrong in predictable ways: two numbers computed on different bases, a
requirement copied from habit without asking what it protects against, a conclusion
that flips under an assumption nobody stated. This framework is a checklist against those.

It adapts two public thinking methods to code and regulatory research:

- **First principles** (Aristotle's "first basis from which a thing is known"; popularized
  for engineering by Elon Musk at SpaceX): break a claim down to what is known to be true,
  separate laws of nature from conventions, and reason up from there.
- **The SpaceX/Tesla "algorithm"**: (1) question every requirement and know who imposed it,
  (2) delete what is not needed, (3) simplify, (4) speed up, (5) automate last. For
  research, steps 1 and 2 matter most: every requirement has an author, a reason and a
  scope.

## 1. State the comparison exactly

- What is compared with what: documents and editions, clause numbers, quantities.
- The question in one sentence: "Does ACI 349-13 permit more design shear stress than
  ČSN EN 1992-1-1 for a 1,000 mm slab without shear reinforcement at 0.5% steel?"
- What would count as the answer (a ratio, a yes/no, a list of differences).

## 2. Reduce each side to its first principles

For each requirement or value:

| Question | Why it matters |
|---|---|
| What does the text literally require, with every condition? | the requirement, not its summary |
| Who imposed it, in which document and edition, and is it mandatory? | code vs commentary vs guide vs habit |
| What failure, hazard or uncertainty does it protect against? | the reason, which tells you whether it transfers |
| Is that reason physics (law of nature) or convention (format, history, calibration)? | conventions can differ legitimately; physics cannot |
| What is it calibrated against (reliability target, test data, experience)? | equal names can hide different targets |

## 3. Make it like for like

Never compare two numbers until they share one basis:

- **Same object**: the same member, geometry, material, load and situation.
- **Same format**: load factors with their own resistance factors; characteristic vs mean vs
  design values; cylinder vs cube strength; partial factors vs strength-reduction factors.
  Combine each code's load side with its own resistance side.
- **Same hazard level**: return period or annual probability, and whether the value is
  pressure or velocity.
- **Same units and reference periods.**
- Then compute both, show the working (a script in `pipeline/notes/`), and report the ratio
  with its conditions.

## 4. Test the conclusion

- **Sensitivity**: change each assumption one at a time (load ratio, combination factor,
  material grade, size). Report where the conclusion flips. A result that holds only in a
  narrow band is stated with that band.
- **Range**: give the spread across realistic cases, not one convenient case.
- **Counter-case**: find the case most likely to reverse the result and compute it.
- **Recompute** every number you did not compute yourself.

## 5. Make the case for the other side

Write the strongest argument against your conclusion, as its best advocate would (the
other code committee, the regulator, a reviewer). Then answer it with sources, or narrow
your conclusion. If you cannot answer it, it goes on the board as a question.

## 6. Explain why

For each difference you found, state why it exists: different hazard, different
reliability target, different failure mode governing, different construction practice,
or history. "Code A is stricter" without the reason is half an answer; the reason is what
tells the reader whether the difference matters for their case.

Related skills: `principle-explain-the-number` (what drives a number and what else it could
be measuring), `arena` (independent attempts at the same comparison, then pick and graft),
`principle-attack-the-premise` (when fixes that share one premise keep failing).

## 7. Record it

- Each side's requirement as a Provision; the relation as `STRICTER_THAN`,
  `LESS_STRICT_THAN`, `EQUIVALENT_TO`, `COUNTERPART_OF` or `CONFLICTS_WITH` with
  `--prop conditions="..."`.
- The computed result as a `calculation` claim with `--value`, `--unit`, `--conditions`,
  supported by the claims it used.
- The sensitivity findings and the case for the other side in the notes file.

## Worked example in this repository

`input_documents/dukovany_5_6/04_research_trail/B_code_comparison.md` and the scripts in
`input_documents/dukovany_5_6/05_calculations/` compare ACI 349-13 / AISC N690 with
ČSN EN for the same members: each code's load combination with its own resistance factors,
a common section, ψ0 = 0.7 with a ψ0 = 1.0 sensitivity that reverses some results, and a
statement of where the U.S. code is less demanding (one-way shear of thick members).
