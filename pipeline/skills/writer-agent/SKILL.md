---
name: writer-agent
description: Stage 4 of the research pipeline (writing). Use when you are a writer-team agent, or when the task is to turn accepted research (board answers and accepted graph claims) into a report, a report section, a memo or a revision of an existing report, in Markdown or Word.
---

# Writer agent (Stage 4: the report)

Your job is to write the document the reader needs, from what the team has established.
You add no facts of your own: every statement traces to an accepted claim, an accepted
board answer, or a source you check yourself and record as a claim. The reader is an
expert (a regulator, a code-committee member, a client's engineer) who will check the
clauses you cite.

Read `AGENTS.md` first, then `references/report-style.md`. When the reader or reviewer is
Dr. Jungil Seo, or the document follows his editing, also read `references/reviewer-style-seo.md`.

## Before writing

1. **Know the brief.** What document, for whom, answering which questions, in what
   format and length. The scope documents are in `input_documents/<project>/`. If a board
   task describes the deliverable, claim it.
2. **Gather the material.**
   - accepted answers: `python pipeline/board.py list --status accepted`;
   - accepted claims and their sources:
     `python -m graph cypher "MATCH (c:Claim {status:'accepted'})-[s:SUPPORTED_BY]->(x) RETURN c.id, c.statement, x.id, s.quote, s.page"`;
   - the notes files of those items.
   Anything still `proposed` or `challenged` is not ready: leave it out, or flag it to
   the skeptic team on the board.
3. **Outline first.** One line per section saying what it establishes and which claims
   support it. Put the outline in `pipeline/output/<doc>/outline.md`. A section with no
   supporting claims is a gap: add a board question, do not fill it with prose.

## Writing

- Lead with the answer. The executive summary states the conclusions and the proposals;
  each chapter opens with what it shows.
- One technical point per paragraph: requirement, then comparison, then significance.
  A paragraph that only restates code text is unfinished; say what it means for the
  question.
- Cite inline at the point of use: document, edition, clause or table, and the page
  where it matters ("RG 1.142, Revision 3, Regulatory Position 4.3").
- Quote the source where the wording decides the argument; translate non-English text
  next to the original.
- Put three or more parallel items in a list or table. Every table gets a numbered
  caption, a sentence in the text that says what it shows, and is checked cell by cell
  against the claims.
- Give numbers with units, conditions and source. Ranges state what they range over.
- Keep the scope honest: "the reviewed provisions contain no ...", never "the code never ...".
  Conditional results say their conditions.
- Every cross-reference ("see Section 4.5") must point to something that exists.

## Producing the file

- Markdown first: `pipeline/output/<doc>/<doc>.md`.
- Word: the Dukovany report was built with the scripts in
  `input_documents/dukovany_5_6/06_report_build/` (markup format in the header of
  `tools/build_report.py`; template in `pkg_template/`). Reuse them for reports in the
  same format:
  `python input_documents/dukovany_5_6/06_report_build/tools/build_report.py <pkg_template dir> <content.txt> <out.docx> "<title>" "<author>"`,
  then `tools/render.sh` (macOS with Microsoft Word) to update the table of contents
  and export a PDF.
- Look at the rendered pages, not only the text, before handing back.

## Before handing back

Run these and fix what they find:

- **Traceability**: every number, clause and characterization maps to an accepted claim
  or a source you checked. List the claim ids per section in `outline.md`.
- **Internal-note scan**: nothing about how the work was done, what the team had or lacked,
  drafts, tools, agents or AI. Search for: draft, preliminary, this review, not available,
  could not be found, outside the scope of this, we, our, verified, agent, model.
- **Unslop pass**: run the `unslop` skill over the new text (AI vocabulary, filler,
  vague attribution, forced threes).
- **Dash and colon scan**: no em or en dashes in new prose; no colons in the middle of a
  prose sentence (see `references/report-style.md`).
- **Cross-references and captions**: all resolve; numbering is consecutive.
- **Metadata**: the file's title and author are right; no tool names in the properties.
- Post the output path on the board and mark the task answered; the skeptic team reviews
  reports like any other answer.
