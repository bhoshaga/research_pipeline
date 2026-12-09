---
name: web-search
description: How to search the web and read web pages for the research - use your own built-in web search and page-reading tools if you have them, otherwise the Tavily script in tools/web_search.py - with query craft, source ranking and the rule that snippets are not sources. Use when a fact is not in the indexed documents, or to find where a source document can be obtained.
---

# Web search

## Which tool

1. **Your own web tools first.** If your environment gives you a web search tool and a
   page reader (for example an MCP web search, WebSearch/WebFetch, or a browser tool), use
   them.
2. **Otherwise Tavily**, through the script (needs `TAVILY_API_KEY` in `.env`):
   ```bash
   python tools/web_search.py search "Decree 146/2024 Annex 14 ČSN EN 1990" --max-results 8
   python tools/web_search.py search "\"Regulatory Guide 1.243\" N690-18" --exact
   python tools/web_search.py search "BN-JB-3.1" --domains sujb.gov.cz
   python tools/web_search.py extract https://example.gov/page            # full page text
   python tools/web_search.py extract URL --save reference_documents/<project>/web/<name>.md
   ```
   Every call is logged to `pipeline/notes/web_log.jsonl`.
3. **The browser** when a site blocks scripts, needs clicks, or serves the document only
   inside a viewer (`browser-research` skill).

## Query craft

- Search for the primary source by its designation: "Act No. 283/2021 Coll. § 145",
  "ML20141L613", "ACI CODE-349-23". Add the issuer's domain (`--domains nrc.gov`) once
  you know it.
- Search in the source's language too: Czech law in Czech ("vyhláška 146/2024 Sb. příloha 14"),
  Korean regulator notices in Korean.
- For a quoted phrase use quotes and `--exact`.
- For recent events use news topic or a time range (`--topic news --time-range month`).
- Run several phrasings in a row; record them in your notes file.

## Reading results

- **A snippet is not a source.** Open the page (`extract`) and read the passage in
  context before you cite it. State in your notes how many pages you opened.
- Rank sources: the issuer's own text (gazette, regulator, standards body) > official
  publications and decisions > peer-reviewed papers > trade press > everything else.
  A secondary source tells you where to look; confirm at the primary source.
- Record the URL, the page title, the date published or retrieved, and the exact quote.
  In the graph, the evidence is `url:<url>` with `--quote` and `--source-title`.
- Check dates: laws are amended, guides revised, project dates move. Prefer the latest
  official text and say which version you used.
- Pages you rely on more than once: save them with `extract --save` and ingest them into
  the vector database, so other agents can search them.
