---
name: principle-explain-the-number
description: "Apply before you compute, and before you trust, report, or act on a number: a ratio between two codes, a capacity, a load factor, a percentage difference. Find what drives it, and rule out that it measures something other than what you think."
---

# Explain the Number

Adapted from Lauren Tan's pstack (`principle-explain-the-number`) for code
comparisons and calculated results instead of performance measurements.

- **Write the decision before you compute.** Name the result that would change the conclusion, and how close to it the number is allowed to be. If a small change in an assumption moves the number past that line, say so.
- **Ask "why not double?"** Name the term that drives the result (the load factor, the resistance factor, the size effect, the material value), from the calculation itself, not a guess from reading the code.
- **List what else the number could be measuring** (a different safety format on each side, characteristic versus design values, a different edition, a load case that does not govern, a member outside the clause's scope, a unit or reference-period mismatch) and rule out each one with evidence.
- **Keep the inputs, the assumptions, and the sensitivity with the number.**

See the `compare-and-contrast` skill for the like-for-like method.
