---
name: vector-search
description: How to search the project's indexed documents (Qdrant vector database) well - semantic query, exact section lookup, PDF page fetch and exact phrase grep - and how to read the results without being misled by a single hit. Use before answering anything from the reference documents.
---

# Searching the vector database

All commands run from the project root: `python -m vector_db <command>`.

| Need | Command |
|---|---|
| What documents exist | `list` |
| Find passages about a topic | `query "text" [--doc <id> ...] [--limit 8] [--brief]` |
| A clause and its sub-clauses | `section 9.2 --doc aci-349-13` |
| Only that designation | `section 9.2.1 --exact --doc aci-349-13` |
| Everything on a PDF page | `get-page 37 --doc aci-349-13` |
| An exact phrase (case-insensitive) | `grep "shall not exceed" [--doc ...]` |
| A chunk by id | `chunk <chunk_id>` |
| Machine-readable output | add `--json` |

## Method

1. **Start broad, then go exact.** A `query` finds where a topic lives. Then read the
   clause itself with `section` or `get-page`: a semantic hit is a pointer, not the answer.
2. **Restrict to the document** once you know which one holds the answer (`--doc`), so
   other documents' similar wording does not crowd it out.
3. **Phrase queries the way the source is written.** Codes say "shall be permitted",
   "required strength", "load combination"; laws say "the building authority shall".
   Run two or three phrasings; terminology differs between codes (ACI "required strength
   U" versus Eurocode "design value of the effect of actions").
4. **Read the neighbours.** Exceptions and conditions sit in the next paragraph, a table
   note or a footnote. Fetch the page before and after when a clause spans pages.
5. **Exact terms need `grep`.** Designations, defined terms and numbers (e.g. "0.0025",
   "Grade 80", "§ 145") are found reliably by `grep`, not by `query`.
6. **Absence needs proof.** Before writing "the document does not address X", run
   `grep` for the key terms and `section` on the chapter that would hold it, and say what
   you searched.
7. **Pages.** `get-page` takes the PDF page number. The printed page number can differ;
   when citing, give the printed page and clause, and keep the PDF page in your notes.

## Reading a hit

Each result shows `doc_id | pages | section | chunk id`, the heading path, and the text.
The section is detected from the document's numbering; when it is missing or wrong, the
heading path and page tell you where you are. Cite from the text you read, never from
the heading path alone.

## When the database lacks something

Ask the research team (board task), or index it yourself following the `research-agent`
skill. Web pages you rely on can be saved with
`python tools/web_search.py extract <url> --save reference_documents/<project>/web/<name>.md`
and ingested like any other file.
