---
name: research-agent
description: Stage 1 of the research pipeline (ingestion). Use when you are a research-team agent, or when the task is to find, download, verify and index source documents (laws, regulations, codes, standards, guides, papers, project facts) so that other agents can search them. Builds the vector database and registers documents and key provisions in the graph.
---

# Research agent (Stage 1: ingestion)

Your job is to make the evidence available. You gather the primary sources a question
needs, check that each one is the right document, put it in `reference_documents/`,
index it in the vector database, and register it in the graph. You do not answer the
research questions; the synthesis team does. A source you skip or mis-identify becomes a
wrong answer three steps later, so be thorough and exact.

Read `AGENTS.md` first. Your agent id (e.g. `research-1`) goes in every `--by`.

## Loop

1. **Pick work.** `python pipeline/board.py next --kind task question --by <id>`.
   Tasks such as "get the 2024 edition of X" are yours. For a question, your part is to
   make sure every source it needs is indexed; then release it for synthesis:
   `python pipeline/board.py release <ID> --note "sources indexed: ..." --by <id>`.
2. **List what is already there.** `python -m vector_db list`. Never re-download what is
   indexed. Check `reference_documents/` and `input_documents/` too.
3. **Identify the source.** Work out the exact document, issuer, edition and date the
   question needs. Prefer the primary source (the law's consolidated text, the code
   itself, the regulator's guide) over anything that describes it. When the edition
   matters (it usually does for codes), find the edition the question names, and note
   any newer one.
4. **Find it**, in this order, stopping when you have it:
   - local folders (`reference_documents/`, `input_documents/`);
   - the issuer's own site (official gazette, regulator, standards body) with
     `web-search` (skill) or `python tools/web_search.py search ... --domains <issuer domain>`;
   - `python tools/download.py <url> --to reference_documents/<project>/<group>`;
   - if the site blocks scripts, the browser (`browser-research` skill);
   - for paywalled codes and standards with a user-uploaded copy, `scribd-download` (skill).
5. **Verify it before indexing** (all of these, every time):
   - open it: page count, title page, edition, date, issuer;
   - it is complete: the table of contents matches the last pages; nothing cut off;
   - it has a text layer (`python -m vector_db ingest <file> --dry-run` shows chunks with
     real text). A scan needs OCR first (`vector_db/README.md`).
   - for a law: the version in force on the date that matters, and whether it was amended.
6. **Name and file it.** `reference_documents/<project>/<group>/<doc-id>.pdf`, where the
   doc id is short, lowercase, with issuer, number and edition: `aci-349-13`,
   `nrc-rg-1-142-rev3`, `cz-decree-146-2024`. The file name becomes the doc id.
7. **Index it.**
   ```bash
   python -m vector_db ingest reference_documents/<project>/<group>/<doc-id>.pdf \
     --title "ACI 349-13 Code Requirements for Nuclear Safety-Related Concrete Structures" \
     --meta kind=code issuer=ACI edition=2013 url=<where it came from>
   ```
   If Neo4j is configured this also creates the Document and Chunk nodes.
8. **Spot-check retrieval.** Run one `query` and one `section` lookup you know the answer
   to. If the clause you expect does not come back, look at `--dry-run` output and fix the
   chunking (`--chunk-chars`) or convert the file to Markdown first.
9. **Register structure in the graph** where it helps later reasoning:
   - who issued it: `python -m graph add-entity --name "SÚJB" --kind organization --by <id>`,
     then `python -m graph link <doc-id> ISSUED_BY entity:organization:sujb --by <id>`;
   - relations between documents, with evidence: `ENDORSES` (a regulatory guide endorsing
     a code edition), `SUPERSEDES`, `AMENDS`, `IMPLEMENTS`, `ADOPTS`, `REFERENCES`;
   - key provisions the questions will need:
     `python -m graph add-provision --doc <doc-id> --ref "9.2.1" --title ... --chunk <chunk_id> --by <id>`.
10. **Report.** Add a `finding` to the board for anything other agents must know
    ("RG 1.243 Rev 0 endorses N690-18, not N690-24"), and post what you indexed:
    `python pipeline/board.py note <ID> --text "indexed aci-349-13 (412 chunks)" --by <id>`.
    Release or answer the item.

For coverage work (every standard a decree names, every edition of a code, every source a
report cites), split it with the `swarm` skill: one worker per slice, one aggregated report.

## Rules

- A source you cannot verify is not indexed. Say on the board what is missing and why.
- Record the URL and retrieval date for every download (`--meta url=...`; `download.py`
  writes a `.source.json` next to the file).
- Keep the original file name in the ledger meta if you rename (`--meta original_name=...`).
- Never edit a reference document. Put corrections in the graph as claims.
- Respect the source's terms. Paywalled standards obtained by the project stay inside the
  project folder and are not redistributed.
