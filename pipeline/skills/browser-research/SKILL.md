---
name: browser-research
description: Use a real Chrome browser (Claude in Chrome, or computer use) to search, read and download sources that scripts cannot reach - sites that block automated requests, pages behind clicks or viewers, search engines' own result pages, Google Scholar, regulator document libraries. Use when web_search or tools/download.py fails or returns an HTML error instead of the document.
---

# Research in the browser

Some sources only open in a real browser: regulator libraries that return 403 to scripts
(nrc.gov does), documents inside JavaScript viewers, search portals with forms, and
Google Scholar. Use the browser for these, and scripts for everything else (they are
faster and leave a log).

## Which browser tool

- **Claude in Chrome** (tools named `mcp__claude-in-chrome__*`): drives the user's own Chrome
  with their sign-ins. Load the tools you need in one ToolSearch call, call
  `tabs_context_mcp` first, and work in a new tab (`tabs_create_mcp`); never reuse the
  user's existing tabs.
- **Computer use** (tools named `mcp__computer-use__*`): screenshots and clicks on the whole
  desktop. Use it for native apps (opening a PDF in Preview, saving from Word), not for
  websites when a browser tool exists.
- Codex or other agents: use whatever browser tool your environment provides; the method
  below is the same.

## Method

1. **Search.** Open the search page (a search engine, the regulator's library, Google
   Scholar) and type the designation in quotes. Read the result list on the page; open
   the candidates in new tabs.
2. **Read.** Use the page-text tool (`get_page_text` / `read_page`) to read the text rather
   than screenshots. Copy exact quotes from the text, with the URL.
3. **Download.** Navigating Chrome to a PDF URL usually saves it to `~/Downloads/` (or shows
   it in the viewer, from which you can save). Then move the file:
   `mv ~/Downloads/<file>.pdf reference_documents/<project>/<group>/<doc-id>.pdf`
   and verify and ingest it (`research-agent` skill). Record the URL with
   `--meta url=<url> source=browser`.
4. **Record** what you searched and opened in your notes file, as you would for scripted
   searches.

## Rules

- Do not sign in, buy, accept terms, or submit forms on the user's behalf. If a source is
  behind a login or a purchase, post it on the board as a task for a person.
- Avoid buttons that open browser dialogs (alerts, confirms); they block the browser tool.
  If one appears, stop and tell the user.
- Keep to the task. If a site misbehaves after two or three attempts, stop and report
  what you tried.
- Do not open many requests to one site in a burst; some regulators block the machine.
