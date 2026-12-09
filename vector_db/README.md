# vector_db

Turns documents into searchable chunks: extract text, split it along the document's own
sections, embed each chunk with Voyage AI (`voyage-4-large`, 1024 dimensions), and store
it in Qdrant. Run every command from the project root: `python -m vector_db <command>`.

## Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `QDRANT_URL`, `QDRANT_API_KEY` | Qdrant Cloud cluster. Empty URL = embedded local database (no server) |
| `QDRANT_LOCAL_PATH` | where the local database lives (default `vector_db/.qdrant_local`) |
| `QDRANT_COLLECTION` | collection name (default `research_docs`) |
| `VOYAGE_API_KEY` | Voyage AI key |
| `VOYAGE_MODEL`, `VOYAGE_DIMENSION` | default `voyage-4-large`, `1024` (256, 512, 2048 also allowed) |

Local mode is fine for one person and a few thousand pages. It keeps everything in one
folder and allows only one process at a time; for several agents running together, use a
Qdrant Cloud cluster (or a Qdrant server: `docker run -p 6333:6333 qdrant/qdrant`, then
`QDRANT_URL=http://localhost:6333`).

## Commands

```bash
# index
python -m vector_db ingest <file or folder> [...] [-r] [--doc-id ID] [--title "..."] \
    [--meta kind=code issuer=ACI edition=2013 url=https://...] [--id-from folder] [--force]
python -m vector_db ingest <file> --dry-run --show 10      # preview chunks, embed nothing

# what is indexed
python -m vector_db list
python -m vector_db info

# search
python -m vector_db query "required strength for abnormal load combinations" --doc aci-349-13 --limit 8
python -m vector_db section 9.2 --doc aci-349-13          # 9.2 and every 9.2.x
python -m vector_db section 9.2.1 --exact --doc aci-349-13
python -m vector_db get-page 37 --doc aci-349-13           # PDF page number
python -m vector_db grep "Grade 75 and 80"                 # exact phrase, case-insensitive
python -m vector_db chunk <chunk_id> [<chunk_id> ...]
# add --json for machine-readable output, --brief to truncate long chunks

# remove
python -m vector_db delete --doc <doc_id>
```

## Supported files

| Type | How text is read | Pages |
|---|---|---|
| `.pdf` | PyMuPDF text layer; headings from numbering, bold and font size | yes |
| `.docx` | paragraphs, Heading styles, tables as `| a | b |` rows | no |
| `.md` | `#` headings; `<!-- page N -->` markers set the page | if marked |
| `.html` | visible text; `h1`-`h6` headings; scripts and navigation dropped | no |
| `.txt` | blank-line paragraphs | no |

**Scanned PDFs** have no text layer. `ingest` reports pages without text and skips a file
that is mostly scanned. OCR it first, for example with Marker
(`pip install marker-pdf`, then `marker_single file.pdf --output_format markdown`) and
ingest the Markdown, or with OCRmyPDF (`ocrmypdf in.pdf out.pdf`) and ingest the result.

## How chunking works

- Running headers, footers and page numbers (short lines repeated on many pages) are dropped.
- A heading starts a new chunk once the current one has real content (400+ characters),
  so chunks follow the document's sections. Chunks aim at 1,800 characters
  (`--chunk-chars`) and never exceed about 3,000; longer paragraphs split at sentences.
- Section numbers are detected in headings and at the start of clauses (`9.2.1`,
  `R26.4.1`, `CC-3421`, `NB2.5`, `D.3.6`, `§ 16`, `Section 3.4`, `Table CC-3230-1`).
  Each chunk stores the designations it covers (`sections`) and all their parents
  (`section_prefixes`), so `section 9.2` finds 9.2.1 exactly, without fuzzy matching.
- The embedded text is the document title and heading path, then the chunk; the stored
  text is the chunk alone.

## Ids and the ledger

- `doc_id`: slug of the file name (or of the folder with `--id-from folder`, or `--doc-id`).
- `chunk_id`: UUID derived from doc_id and chunk position. It is the Qdrant point id and
  the id of the `(:Chunk)` node in Neo4j. Re-ingesting the same file gives the same ids.
- `vector_db/documents.json` is the ledger: title, source path, sha256, pages, pages
  without text, chunk count, model, and any `--meta` fields. Re-ingest skips unchanged files.

If Neo4j is configured, `ingest` also creates the `Document` and `Chunk` nodes
(`--no-graph` to skip; `python -m graph sync-docs` to do it later).

## Payload fields (for custom Qdrant queries)

`chunk_id, doc_id, title, chunk_index, page_start, page_end, section_number, sections,
section_prefixes, heading_path, content, source_path`. On Qdrant Cloud, keyword indexes
exist on `doc_id, section_number, sections, section_prefixes`, integer indexes on the page
fields, and a full-text index on `content`.
