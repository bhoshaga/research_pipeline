# tools

| Tool | Use | Needs |
|---|---|---|
| `web_search.py` | web search and full-page extraction through Tavily; every call logged to `pipeline/notes/web_log.jsonl` | `TAVILY_API_KEY` |
| `download.py` | download a document into `reference_documents/`, refusing HTML error pages served instead of the file; writes a `.source.json` with URL, time and sha256 | nothing |
| `scribd_dl/` | download a document uploaded to scribd.com or slideshare.net as a PDF | Node.js 18+, `npm install` once |

Agents with their own web search tools use those first (`pipeline/skills/web-search`).
Sites that block scripts are handled in the browser (`pipeline/skills/browser-research`).

## web_search.py

```bash
python tools/web_search.py search "Regulatory Guide 1.243" --domains nrc.gov --max-results 8
python tools/web_search.py search "\"Annex 14\" vyhláška 146/2024" --exact
python tools/web_search.py search "Dukovany construction licence application" --topic news --time-range month
python tools/web_search.py extract https://www.sujb.gov.cz/... --save reference_documents/dukovany_5_6/web/sujb_page.md
```

Set `AGENT_ID` in the environment to have it recorded in the log. Each lead agent or
subagent should use its own id, matching the `--by` id it uses on the board.

## download.py

```bash
python tools/download.py https://www.govinfo.gov/content/pkg/FR-2021-02-22/pdf/2021-03466.pdf \
    --to reference_documents/dukovany_5_6/nrc --name fr-2021-03466.pdf
```

If the server returns 403 or an HTML page instead of the PDF, the script stops and says
so; open the URL with the browser instead.

## scribd_dl

A copy of the open-source scribd-dl (github.com/rkwyu/scribd-dl; see its `LICENSE` and
`README.md`), with a faster fetcher that takes the original page images
(`src/service/ScribdDirectFetcher.js`) and falls back to the original print-to-PDF method.

```bash
cd tools/scribd_dl
npm install                       # once
node run.js "https://www.scribd.com/document/<id>/<slug>"
```

Output goes to `tools/scribd_dl/output/`. Verify every file before using it
(`pipeline/skills/scribd-download`).
