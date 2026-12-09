"""Turn a source file into an ordered list of text blocks.

Supported inputs: .pdf (text layer), .docx, .md / .markdown, .txt.
Each block knows its PDF page (1-based; None for non-paged formats) and whether
it looks like a heading. Scanned PDFs have no text layer: their empty pages are
reported so you can OCR the file first (see vector_db/README.md).
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

# A heading usually starts with a section designation. The patterns cover the
# forms seen in codes, standards and laws: "9.2.1", "R26.4.1", "D.3.6",
# "CC-3421", "NB2.5", "§ 16", "Section 3.4", "Article 6", "Annex 14", "Table 5".
SECTION_RE = re.compile(
    r"""^\s*(
        §\s*\d+[a-z]?(?:\s*\(\d+\))*                                   # § 16, § 145(2)
      | (?:Section|Article|Clause|Annex|Appendix|Chapter|Part|Subpart|Subsection|Článek|Čl\.|Příloha)
            \s+[A-Z]{0,3}[-\d.]*\d[A-Za-z]?(?:\(\d+\))?                 # Section 3.4, Annex 14
      | (?:Table|Figure|Fig\.)\s+[A-Z]{0,3}[-\d.]*\d[-\w.]*                # Table CC-3230-1
      | [A-Z]{1,4}-\d{3,5}(?:\.\d+)*                                     # CC-3421, NCA-4134.17
      | [A-Z]{1,3}\d+(?:\.\d+)+                                          # NB2.5, D2.1
      | R?\d{1,3}(?:\.\d{1,3}){1,5}                                     # 9.2.1, R26.4.1
      | [A-Z](?:\.\d{1,3}){1,4}                                          # D.3.6
      | \d{1,3}(?=\s+[A-Z][a-z])                                         # 16 Basis of design
    )(?=[\s.:)]|$)""",
    re.X,
)

PDF_EMPTY_PAGE_CHARS = 20

STANDALONE_SECTION = re.compile(r"\s*(§\s*\d+[a-z]?|(?:Článek|Čl\.|Article)\s*\d+[a-z]?)\s*")


@dataclass
class Block:
    text: str
    page: int | None = None
    is_heading: bool = False
    section: str | None = None  # the designation when the block is a heading
    level: int = 0  # heading depth (1 = top); 0 for body text


@dataclass
class Extracted:
    blocks: list[Block]
    pages: int | None = None
    empty_pages: list[int] = field(default_factory=list)
    title: str | None = None
    structured: bool = False  # headings come from styles/markup (.docx, .md), not from numbering


def section_of(text: str) -> str | None:
    m = SECTION_RE.match(text)
    if not m:
        return None
    sec = re.sub(r"\s+", " ", m.group(1)).strip().rstrip(".")
    return sec


def inline_section(text: str) -> str | None:
    """A designation at the start of a body paragraph, as in codes that run the clause
    number into its text ("9.2.1 Required strength U shall ..."). Only unambiguous
    forms count: dotted numbers, lettered designations such as CC-3421, and §."""
    sec = section_of(text.split("\n", 1)[0])
    if not sec:
        return None
    if re.match(r"^R?\d+(\.\d+)+$", sec) or re.match(r"^[A-Z]{1,4}-\d", sec) \
            or re.match(r"^[A-Z]{1,3}\d+(\.\d+)+$", sec) or re.match(r"^[A-Z](\.\d+)+$", sec) or sec.startswith("§"):
        return sec
    return None


def heading_level(section: str | None, default: int = 1) -> int:
    if not section:
        return default
    core = re.sub(r"^(Section|Article|Clause|Annex|Appendix|Chapter|Part|Subpart|Subsection|Článek|Čl\.|Příloha|§)\s*", "", section)
    return 1 + core.count(".") if "." in core else default


def _looks_like_heading(text: str, bold: bool, size: float, body_size: float) -> tuple[bool, str | None]:
    one_line = " ".join(text.split())
    if len(one_line) > 160 or len(one_line) < 2:
        return False, None
    sec = section_of(one_line)
    bigger = size >= body_size + 1.0
    if sec and (bold or bigger or len(one_line) <= 100):
        # Avoid treating numbered list items or table rows full of numbers as headings.
        words = one_line.split()
        if len(words) >= 2 and sum(w.replace(".", "").isdigit() for w in words) > len(words) / 2:
            return False, None
        return True, sec
    if (bold or bigger) and len(one_line) <= 90 and not one_line.endswith((".", ",", ";")):
        return True, None
    return False, None


def extract_pdf(path: Path) -> Extracted:
    import pymupdf as fitz

    doc = fitz.open(path)
    pages_raw = []
    sizes: Counter = Counter()
    for pno, page in enumerate(doc, start=1):
        d = page.get_text("dict", sort=True)
        page_blocks = []
        for b in d.get("blocks", []):
            if b.get("type") != 0:
                continue
            lines_txt, bold_chars, total_chars, size_sum = [], 0, 0, 0.0
            for line in b.get("lines", []):
                spans = line.get("spans", [])
                t = "".join(s.get("text", "") for s in spans)
                if t.strip():
                    lines_txt.append(t)
                for s in spans:
                    n = len(s.get("text", "").strip())
                    total_chars += n
                    size_sum += s.get("size", 0) * n
                    if s.get("flags", 0) & 16:
                        bold_chars += n
            text = "\n".join(lines_txt).strip()
            if not text:
                continue
            size = size_sum / total_chars if total_chars else 0
            sizes[round(size)] += total_chars
            page_blocks.append((text, bold_chars >= 0.6 * max(total_chars, 1), size))
        pages_raw.append(page_blocks)
    body_size = sizes.most_common(1)[0][0] if sizes else 10

    blocks: list[Block] = []
    empty = []
    for pno, page_blocks in enumerate(pages_raw, start=1):
        if sum(len(t) for t, _, _ in page_blocks) < PDF_EMPTY_PAGE_CHARS:
            empty.append(pno)
        for text, bold, size in page_blocks:
            is_h, sec = _looks_like_heading(text, bold, size, body_size)
            # Running headers/footers are short and repeat on most pages; they are
            # filtered later by the chunker's repeat check.
            blocks.append(Block(text=text, page=pno, is_heading=is_h, section=sec,
                                level=heading_level(sec) if is_h else 0))
    title = (doc.metadata or {}).get("title") or None
    return Extracted(blocks=blocks, pages=len(doc), empty_pages=empty, title=title)


def extract_docx(path: Path) -> Extracted:
    import docx  # python-docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    d = docx.Document(str(path))
    blocks: list[Block] = []
    for child in d.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = Paragraph(child, d)
            text = p.text.strip()
            if not text:
                continue
            style = (p.style.name if p.style is not None else "") or ""
            m = re.match(r"Heading\s*(\d)", style)
            if m or style.lower() == "title":
                level = int(m.group(1)) if m else 1
                blocks.append(Block(text=text, is_heading=True, section=section_of(text), level=level))
            else:
                blocks.append(Block(text=text))
        elif tag == "tbl":
            t = Table(child, d)
            rows = []
            for r in t.rows:
                cells = []
                for c in r.cells:
                    ct = " ".join(c.text.split())
                    if not cells or cells[-1] != ct:  # merged cells repeat their text
                        cells.append(ct)
                rows.append("| " + " | ".join(cells) + " |")
            if rows:
                blocks.append(Block(text="\n".join(rows)))
    title = d.core_properties.title or None
    return Extracted(blocks=blocks, title=title, structured=True)


def extract_markdown(path: Path) -> Extracted:
    text = path.read_text(encoding="utf8", errors="replace")
    blocks: list[Block] = []
    para: list[str] = []
    page = None

    def flush():
        if para:
            t = "\n".join(para).strip()
            if t and STANDALONE_SECTION.fullmatch(t):
                # "§ 16" or "Article 6" on a line of its own: the law's real structure
                blocks.append(Block(text=t, page=page, is_heading=True, section=section_of(t), level=1))
            elif t:
                blocks.append(Block(text=t, page=page))
            para.clear()

    for line in text.splitlines():
        # Page markers written by PDF-to-markdown converters, e.g. "<!-- page 12 -->" or "{12}------"
        pm = re.match(r"^\s*(?:<!--\s*page\s*(\d+)\s*-->|\{(\d+)\}-{3,})\s*$", line, re.I)
        if pm:
            flush()
            page = int(pm.group(1) or pm.group(2))
            continue
        hm = re.match(r"^(#{1,6})\s+(.*)$", line)
        if hm:
            flush()
            ht = hm.group(2).strip().strip("*").strip()
            blocks.append(Block(text=ht, page=page, is_heading=True, section=section_of(ht), level=len(hm.group(1))))
            continue
        if not line.strip():
            flush()
            continue
        para.append(line)
    flush()
    first_h = next((b.text for b in blocks if b.is_heading), None)
    return Extracted(blocks=blocks, title=first_h, structured=True)


def extract_text(path: Path) -> Extracted:
    text = path.read_text(encoding="utf8", errors="replace")
    blocks = []
    for chunk in re.split(r"\n\s*\n", text):
        t = chunk.strip()
        if not t:
            continue
        sec = section_of(t) if len(t) <= 160 and "\n" not in t else None
        blocks.append(Block(text=t, is_heading=bool(sec), section=sec, level=heading_level(sec) if sec else 0))
    return Extracted(blocks=blocks)


def extract_html(path: Path) -> Extracted:
    """Saved web pages: visible text, with h1-h6 as headings. Scripts, styles and navigation are dropped."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        SKIP = {"script", "style", "noscript", "nav", "header", "footer", "svg", "form"}
        BLOCK = {"p", "div", "li", "tr", "br", "section", "article", "table", "ul", "ol", "dd", "dt", "pre", "blockquote"}

        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.blocks: list[Block] = []
            self.buf: list[str] = []
            self.skip = 0
            self.heading: int | None = None
            self.title: str | None = None
            self.in_title = False

        def flush(self):
            t = " ".join("".join(self.buf).split())
            self.buf = []
            if t:
                if self.heading:
                    self.blocks.append(Block(text=t, is_heading=True, section=section_of(t), level=self.heading))
                else:
                    self.blocks.append(Block(text=t))

        def handle_starttag(self, tag, attrs):
            if tag in self.SKIP:
                self.skip += 1
            elif tag == "title":
                self.in_title = True
            elif re.fullmatch(r"h[1-6]", tag):
                self.flush()
                self.heading = int(tag[1])
            elif tag in self.BLOCK:
                self.flush()
            elif tag in ("td", "th"):
                self.buf.append(" | ")

        def handle_endtag(self, tag):
            if tag in self.SKIP and self.skip:
                self.skip -= 1
            elif tag == "title":
                self.in_title = False
            elif re.fullmatch(r"h[1-6]", tag):
                self.flush()
                self.heading = None
            elif tag in self.BLOCK:
                self.flush()

        def handle_data(self, data):
            if self.in_title:
                self.title = (self.title or "") + data.strip()
            elif not self.skip:
                self.buf.append(data)

    p = P()
    p.feed(path.read_text(encoding="utf8", errors="replace"))
    p.flush()
    return Extracted(blocks=p.blocks, title=p.title)


EXTRACTORS = {
    ".html": extract_html,
    ".htm": extract_html,
    ".pdf": extract_pdf,
    ".docx": extract_docx,
    ".md": extract_markdown,
    ".markdown": extract_markdown,
    ".txt": extract_text,
}


def extract(path: str | Path) -> Extracted:
    p = Path(path)
    fn = EXTRACTORS.get(p.suffix.lower())
    if fn is None:
        raise ValueError(f"unsupported file type {p.suffix!r} (supported: {', '.join(sorted(EXTRACTORS))})")
    return fn(p)
