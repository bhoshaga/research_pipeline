---
name: scribd-download
description: Download a code, standard or report that exists as a user upload on scribd.com (or slideshare.net) with the bundled scribd-dl tool in tools/scribd_dl, then verify it before use. Use when a needed document is not in the local folders, not free from its issuer, and a Scribd copy may exist.
---

# Downloading from Scribd

`tools/scribd_dl` is a copy of the open-source scribd-dl (github.com/rkwyu/scribd-dl,
license in its folder) with a faster page fetcher added. It needs Node.js 18+.

## Setup (once)

```bash
cd tools/scribd_dl && npm install
```

## Find the URL

Search the web restricted to Scribd, with the designation and edition in quotes:
`python tools/web_search.py search "\"ASCE 43-19\"" --domains scribd.com`
(or your own web tool with `site:scribd.com`). Open the hit to confirm title, edition and
page count. URL forms that work: `https://www.scribd.com/document/<id>/<slug>`,
`https://www.scribd.com/doc/<id>/<slug>`, `https://www.scribd.com/embeds/<id>/...`, and
slideshare.net slideshow URLs.

## Run

```bash
cd tools/scribd_dl
node run.js "https://www.scribd.com/document/<id>/<slug>" > /tmp/scribd.log 2>&1; echo "rc=$?"; tail -20 /tmp/scribd.log
```

- Several URLs in one call are fine (three at a time). Run one `node run.js` at a time.
- `/i` before the URL forces the image-snapshot method; use it only if the default fails.
- Output: `tools/scribd_dl/output/<title>.pdf`. A 120-page document takes about 2 minutes.

## Verify before you use it

A Scribd file is somebody's upload. Check it:

1. Page count (`pdfinfo file.pdf` or open it) against the table of contents; the last
   page is the real end, not a cut-off.
2. Cover and copyright page: designation, edition, year.
3. Text layer: `python -m vector_db ingest <file> --dry-run`. If the pages have no text,
   the file is page images and needs OCR before indexing.
4. Find the clause you came for and read it in place.

Then move it into `reference_documents/<project>/<group>/<doc-id>.pdf` and ingest it
(`research-agent` skill), with `--meta source=scribd url=<scribd url>`.

## Citing

Cite the standard itself (designation, edition, clause, page), never Scribd. In the notes,
record "read from a Scribd copy, <path>".
