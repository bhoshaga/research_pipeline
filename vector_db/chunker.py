"""Split extracted blocks into retrieval chunks.

Rules:
- A heading starts a new chunk when the current chunk already has real content,
  so chunks follow the document's own sections.
- A chunk grows to about `target_chars` and never past `max_chars`; a block longer
  than `max_chars` is split at sentence boundaries.
- Each chunk records its pages, the section designations it covers and the
  heading path above it. The heading path is prepended to the text that is
  embedded (not to the stored text), which helps retrieval of short clauses.
- Running headers and footers (short lines repeated on many pages) and bare
  page numbers are dropped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .extract import Block, Extracted, heading_level, inline_section


@dataclass
class Chunk:
    index: int
    text: str
    page_start: int | None
    page_end: int | None
    sections: list[str] = field(default_factory=list)
    heading_path: str = ""

    @property
    def section_number(self) -> str | None:
        return self.sections[0] if self.sections else None

    @property
    def section_prefixes(self) -> list[str]:
        """Every ancestor designation, so '9.2.1' is found by an exact lookup of '9', '9.2' or '9.2.1'."""
        out: list[str] = []
        for s in self.sections:
            m = re.match(r"^(.*?)(R?[A-Z]{0,4}-?\d+(?:\.\d+)*)$", s)
            if m and "." in m.group(2):
                head, core = m.group(1), m.group(2)
                parts = core.split(".")
                for i in range(1, len(parts) + 1):
                    out.append(head + ".".join(parts[:i]))
            out.append(s)
        return sorted(set(out))


def _drop_repeats(blocks: list[Block], pages: int | None) -> list[Block]:
    if not pages or pages < 4:
        return [b for b in blocks if not re.fullmatch(r"\s*\d{1,4}\s*", b.text)]
    seen_pages: dict[str, set] = {}
    for b in blocks:
        key = re.sub(r"\d+", "#", b.text.strip())
        if len(key) <= 120:
            seen_pages.setdefault(key, set()).add(b.page)
    repeated = {k for k, v in seen_pages.items() if len(v) >= max(3, 0.3 * pages)}
    out = []
    for b in blocks:
        if re.fullmatch(r"\s*(page\s*)?\d{1,4}(\s*of\s*\d+)?\s*", b.text, re.I):
            continue
        if re.sub(r"\d+", "#", b.text.strip()) in repeated:
            continue
        out.append(b)
    return out


def _split_long(text: str, max_chars: int) -> list[str]:
    sentences = re.split(r"(?<=[.;:!?])\s+(?=[A-Z0-9(§„\"'])", text)
    parts, cur = [], ""
    for s in sentences:
        while len(s) > max_chars:  # a single run-on "sentence" (tables, lists)
            cut = s.rfind("\n", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            if cur:
                parts.append(cur)
                cur = ""
            parts.append(s[:cut])
            s = s[cut:].lstrip()
        if len(cur) + len(s) + 1 > max_chars and cur:
            parts.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        parts.append(cur)
    return parts


def chunk_blocks(ex: Extracted, target_chars: int = 1800, max_chars: int = 3000, min_chars: int = 400) -> list[Chunk]:
    blocks = _drop_repeats(ex.blocks, ex.pages)
    # Documents with real headings (.docx styles, markdown #) define their own structure;
    # numbers at the start of their paragraphs are usually quotations, not clauses.
    use_inline = not (ex.structured and any(b.is_heading for b in ex.blocks))
    chunks: list[Chunk] = []
    stack: list[tuple[int, str, str | None]] = []  # (level, text, section)

    cur_parts: list[str] = []
    cur_pages: list[int] = []
    cur_sections: list[str] = []
    cur_path = ""

    def path_now() -> str:
        return " > ".join(" ".join(t.split())[:80] for _, t, _ in stack)

    def nearest_section() -> str | None:
        for _, _, s in reversed(stack):
            if s:
                return s
        return None

    def flush():
        nonlocal cur_parts, cur_pages, cur_sections, cur_path
        text = "\n\n".join(cur_parts).strip()
        if text:
            pages = [p for p in cur_pages if p is not None]
            chunks.append(Chunk(index=len(chunks), text=text,
                                page_start=min(pages) if pages else None,
                                page_end=max(pages) if pages else None,
                                sections=list(dict.fromkeys(cur_sections)),
                                heading_path=cur_path))
        cur_parts, cur_pages, cur_sections = [], [], []
        cur_path = path_now()
        sec = nearest_section()
        if sec:
            cur_sections.append(sec)

    for b in blocks:
        if b.is_heading:
            lvl = b.level or 1
            while stack and stack[-1][0] >= lvl:
                stack.pop()
            stack.append((lvl, b.text, b.section))
            if sum(len(p) for p in cur_parts) >= min_chars:
                flush()
            if not cur_parts:
                cur_path = path_now()
            if b.section:
                cur_sections.append(b.section)
            elif not cur_sections and nearest_section():
                cur_sections.append(nearest_section())
        else:
            sec = inline_section(b.text) if use_inline else None
            if sec:
                # A clause whose number runs into its text: a soft section boundary.
                lvl = heading_level(sec)
                while stack and stack[-1][0] >= lvl:
                    stack.pop()
                stack.append((lvl, sec, sec))
                if sum(len(p) for p in cur_parts) >= min_chars:
                    flush()
                if not cur_parts:
                    cur_path = path_now()
                cur_sections.append(sec)
        pieces = [b.text] if len(b.text) <= max_chars else _split_long(b.text, max_chars)
        for piece in pieces:
            size = sum(len(p) for p in cur_parts)
            if cur_parts and (size + len(piece) > max_chars or size >= target_chars):
                flush()
            if not cur_parts and not cur_path:
                cur_path = path_now()
            cur_parts.append(piece)
            cur_pages.append(b.page)
    flush()
    return chunks


def embed_text(chunk: Chunk, title: str) -> str:
    """The text sent to the embedding model: document title and heading path, then the chunk."""
    head = title
    if chunk.heading_path:
        head += " | " + chunk.heading_path
    return f"{head}\n\n{chunk.text}"
