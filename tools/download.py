"""Download a document into reference_documents/ and check that it is what it claims to be.

  python tools/download.py URL --to reference_documents/<project>/<group> [--name doc-id.pdf]

Many sites answer a script with an HTML error or bot-check page instead of the PDF
(nrc.gov does this). The script refuses to save a file whose bytes do not match its
extension, and tells you to use the browser instead (pipeline/skills/browser-research).
A sidecar <name>.source.json records the URL and retrieval time.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Safari/605.1.15")
MAGIC = {".pdf": b"%PDF", ".docx": b"PK", ".xlsx": b"PK", ".zip": b"PK"}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("url")
    p.add_argument("--to", required=True, help="target folder, e.g. reference_documents/dukovany_5_6/nrc")
    p.add_argument("--name", help="file name to save as (default: from the URL)")
    a = p.parse_args(argv)

    r = requests.get(a.url, headers={"User-Agent": UA}, timeout=120, allow_redirects=True)
    if r.status_code != 200:
        raise SystemExit(f"HTTP {r.status_code} for {a.url}. If the page opens in a browser, the site blocks "
                         f"scripts: download it with the browser (pipeline/skills/browser-research).")
    name = a.name or unquote(Path(urlparse(r.url).path).name) or "download"
    name = re.sub(r"[^\w.\-]+", "_", name)
    ctype = r.headers.get("content-type", "")
    if "." not in name:
        name += ".pdf" if "pdf" in ctype else ".html"
    ext = Path(name).suffix.lower()
    magic = MAGIC.get(ext)
    if magic and not r.content.startswith(magic):
        head = r.content[:200].decode("utf8", "replace").replace("\n", " ")
        raise SystemExit(f"The server did not return a {ext} file (content-type {ctype!r}; starts with {head[:120]!r}). "
                         f"It probably blocks scripts: open the URL in the browser instead.")
    out_dir = Path(a.to)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / name
    out.write_bytes(r.content)
    meta = {"url": a.url, "final_url": r.url, "retrieved": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "bytes": len(r.content), "sha256": hashlib.sha256(r.content).hexdigest(), "content_type": ctype}
    out.with_suffix(out.suffix + ".source.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
    print(f"saved {out} ({len(r.content):,} bytes)")


if __name__ == "__main__":
    sys.exit(main())
