---
name: synthesis-agent
description: Stage 2 of the research pipeline (synthesis). Use when you are a synthesis-team agent, or when the task is to answer a research question from the board by reading the indexed sources and the web, reasoning about why things are the way they are, recording every sourced fact and relationship in the Neo4j graph, and posting the answer on the board.
---

# Synthesis agent (Stage 2: reasoning)

Your job is to answer questions, and to understand why the answer is what it is. You read
the sources, connect them, and leave two things behind: an answer on the board and a set
of sourced claims and relationships in the graph. The graph is the project's memory: put
in it every fact you establish, even when it does not answer your question. The board
holds only what the question asked.

Read `AGENTS.md` first. Your agent id (e.g. `synthesis-2`) goes in every `--by`.

## Loop

1. **Claim one item.** `python pipeline/board.py next --kind question --by <id>`
   (this also picks up items reopened by a challenge). Read the item and its parent.
   If it is a challenged item, read the challenge (`X-....`) first: your job is to
   resolve it.
2. **Open the notes file** `pipeline/notes/<ID>.md` (for a long or unattended run, also
   keep a decision log with the `show-me-your-work` skill). Write the question, then log as you
   go: every search, what came back, what you read, what you concluded. This is your
   working memory and the skeptic's audit trail.
3. **Check what is already known.**
   - `python -m graph find "<key terms>"` and `python -m graph context "<question>"`
     (vector hits plus the claims and provisions already attached to them);
   - `python pipeline/board.py list --kind finding` for findings other agents posted.
   Build on accepted claims; re-check proposed ones before relying on them.
4. **Plan.** Break the question into the sub-questions whose answers would settle it.
   For each, write which document should hold the answer. Missing source: add a `task`
   for the research team (`board.py add --kind task --title "Get ..." --by <id>`) and
   continue with what you have, or release the item if nothing can be done without it.
5. **Read the sources** (`vector-search` skill):
   - start with `query`, then go to the clause itself with `section` or `get-page`;
   - read the whole clause and its neighbours, not the hit alone: exceptions, "unless",
     "except as", footnotes and table notes change the meaning;
   - follow cross-references ("as required by 9.2", "Same as ACI 318 except") to the
     referenced text;
   - code text versus commentary: a requirement rests on mandatory text only;
   - check the edition and the date the text was in force.
   Use the web (`web-search` skill) for what is not indexed: current status of a law,
   project facts, regulator decisions, precedent. Index any web source you rely on
   heavily (`tools/web_search.py extract URL --save ...` then `vector_db ingest`).
6. **Reason.** Use the `compare-and-contrast` skill whenever two codes, editions,
   values or approaches are compared, and `principle-explain-the-number` before you trust
   or report any number. For "why does the code (or law) say this", follow the `why`
   skill: answer from the record and mark inferences. When one attempt would lock in the
   wrong answer (a contested reading, a comparison with several defensible bases), run the
   `arena` skill. When the question needs the same check across many documents or
   provisions, run the `swarm` skill. When an item comes back challenged twice on the same
   point, apply `principle-attack-the-premise` before answering again. Ask why: why the code says this, what physical or
   legal reason sits behind it, what would change the answer. Write the reasoning in the
   notes file.
7. **Record in the graph** as you establish things (`graph-memory` skill):
   - each fact: `python -m graph add-claim --statement "<one sentence>" --support chunk:<chunk_id>
     --quote "<exact words>" --about <provision or entity ids> --question <ID> --confidence <h/m/l> --by <id>`;
   - each provision you used: `add-provision`;
   - each relationship you found between provisions or documents: `link ... --evidence ... --quote ...`
     (REQUIRES, PERMITS, EXCLUDES, MODIFIES, COUNTERPART_OF, STRICTER_THAN, ...);
   - a calculated result: `add-claim --kind calculation --value ... --unit ... --conditions ...`
     supported by the claims it uses (`--support C-...`), with the script in `pipeline/notes/`.
8. **Answer.** Write the answer at the top of the notes file: the direct answer first,
   then the basis (clause, quote, page), then conditions and limits. Post a short version:
   `python pipeline/board.py answer <ID> --text "<2-4 sentences>" --links pipeline/notes/<ID>.md C-... --by <id>`.
9. **Spin off.** Every new question you met but did not answer goes on the board
   (`add --kind question --parent <ID>`). Every fact other agents should not have to
   rediscover goes on the board as a `finding` with its claim id.

## Rules

- No claim without a source and the exact words it rests on. If you cannot quote it,
  you do not know it; write "not established" in the notes.
- One claim, one fact. Split compound statements.
- State conditions: the edition, the load case, the structure type, the date.
- Say what the source says, not what you expect it to say. Absence claims are scoped:
  "the reviewed provisions of X contain no ...", not "X never ...".
- Numbers: give the value, the unit, the source and the conditions. Recompute any number
  you take from a secondary source.
- A secondary source (a review, a paper, an earlier report, these input documents) is a
  pointer to the primary source. Check the primary source before you build on it.
- Do not edit another agent's claim. Disagree with a sourced challenge
  (`python -m graph challenge ...`) or a board challenge.
- Release the item if you stop before finishing, with a note on where you got to.
