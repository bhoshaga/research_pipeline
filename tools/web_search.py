"""Web search and page extraction with Tavily, for agents without a built-in web tool.

  python tools/web_search.py search "query" [--max-results 8] [--domains example.gov] [--exact]
  python tools/web_search.py extract URL [URL ...] [--save pipeline/notes/web/<name>.md]

Every call is appended to pipeline/notes/web_log.jsonl (time, agent, query or URLs,
result URLs), so the research trail records what was searched.
Results are source text only: read them, do not treat a snippet as the source.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import settings  # noqa: E402


def _client():
    if not settings.TAVILY_API_KEY:
        raise SystemExit("TAVILY_API_KEY is not set. Put it in .env (see .env.example).")
    from tavily import TavilyClient

    return TavilyClient(api_key=settings.TAVILY_API_KEY)


def _log(entry: dict) -> None:
    settings.WEB_LOG.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "agent": os.getenv("AGENT_ID", "unknown"), **entry}
    with open(settings.WEB_LOG, "a", encoding="utf8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def cmd_search(a):
    kw = dict(query=a.query, max_results=a.max_results, search_depth=a.depth, topic=a.topic)
    if a.domains:
        kw["include_domains"] = a.domains
    if a.exclude:
        kw["exclude_domains"] = a.exclude
    if a.time_range:
        kw["time_range"] = a.time_range
    if a.exact:
        kw["exact_match"] = True
    if a.raw:
        kw["include_raw_content"] = "markdown"
    res = _client().search(**kw)
    results = res.get("results", [])
    _log({"op": "search", "query": a.query, "urls": [r.get("url") for r in results]})
    if a.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return
    for i, r in enumerate(results, 1):
        print(f"[{i}] {r.get('title')}\n    {r.get('url')}")
        date = r.get("published_date")
        if date:
            print(f"    published: {date}")
        print("    " + (r.get("content") or "").strip().replace("\n", "\n    "))
        if a.raw and r.get("raw_content"):
            print("    --- page ---\n    " + r["raw_content"][:20000].replace("\n", "\n    "))
        print()


def cmd_extract(a):
    res = _client().extract(urls=a.urls, extract_depth=a.depth, format="markdown")
    ok = res.get("results", [])
    failed = res.get("failed_results", [])
    _log({"op": "extract", "urls": a.urls, "ok": [r.get("url") for r in ok], "failed": failed})
    parts = []
    for r in ok:
        parts.append(f"# Source: {r.get('url')}\n\nRetrieved: {dt.date.today().isoformat()}\n\n{r.get('raw_content', '')}\n")
    text = "\n---\n\n".join(parts)
    if a.save:
        out = Path(a.save)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf8")
        print(f"saved {len(ok)} page(s) to {out}")
    else:
        print(text)
    for f in failed:
        print(f"FAILED: {f}", file=sys.stderr)


def main(argv=None):
    p = argparse.ArgumentParser(prog="python tools/web_search.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("search")
    sp.add_argument("query")
    sp.add_argument("--max-results", type=int, default=8)
    sp.add_argument("--depth", default="advanced", choices=["basic", "advanced", "fast", "ultra-fast"])
    sp.add_argument("--topic", default="general", choices=["general", "news", "finance"])
    sp.add_argument("--domains", nargs="*", help="only these domains, e.g. nrc.gov sujb.gov.cz")
    sp.add_argument("--exclude", nargs="*")
    sp.add_argument("--time-range", choices=["day", "week", "month", "year"])
    sp.add_argument("--exact", action="store_true", help="results must contain the quoted phrase(s) exactly")
    sp.add_argument("--raw", action="store_true", help="include each result's full page text")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_search)
    sp = sub.add_parser("extract", help="full text of web pages")
    sp.add_argument("urls", nargs="+")
    sp.add_argument("--depth", default="advanced", choices=["basic", "advanced"])
    sp.add_argument("--save", help="write the pages to this Markdown file (then it can be ingested)")
    sp.set_defaults(fn=cmd_extract)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
