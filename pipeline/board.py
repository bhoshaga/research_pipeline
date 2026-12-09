"""The shared research board: pipeline/board.md.

The board is a Markdown file that people and agents both read. Agents change it
only through this script, which locks the file, so several agents can work at once
without overwriting each other. People may edit it by hand when no agent is running.

Item format (everything under "## Items"):

    ### Q-0007 | open | P2 | question
    Title: Does Decree 146/2024 Section 16 bind a resistance standard?
    Created: 2026-12-09T10:00:00Z by owner
    Claimed-by:
    Parent: Q-0001
    Answer:
    Links:
    Detail:
      Free text, indented two spaces.
    History:
      2026-12-09T10:00:00Z owner: created

Kinds:    question (to research) | task (work to do) | finding (fact worth remembering)
          | challenge (skeptic's objection to another item)
Statuses: open -> claimed -> answered -> accepted | challenged (-> claimed ...) | closed
Priority: P1 (most urgent) .. P3
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import settings  # noqa: E402

KINDS = ["question", "task", "finding", "challenge"]
STATUSES = ["open", "claimed", "answered", "challenged", "accepted", "closed"]
PRIORITIES = ["P1", "P2", "P3"]
PREFIX = {"question": "Q", "task": "T", "finding": "F", "challenge": "X"}
STALE_HOURS = 6  # a claim older than this, with no update, may be taken over with --steal

ITEMS_MARK = "## Items"
FIELDS = ["Title", "Created", "Claimed-by", "Parent", "Answer", "Links"]


@dataclass
class Item:
    id: str
    status: str
    priority: str
    kind: str
    fields: dict = field(default_factory=dict)
    detail: list[str] = field(default_factory=list)
    history: list[str] = field(default_factory=list)

    @property
    def title(self) -> str:
        return self.fields.get("Title", "")

    def render(self) -> str:
        out = [f"### {self.id} | {self.status} | {self.priority} | {self.kind}"]
        for f in FIELDS:
            out.append(f"{f}: {self.fields.get(f, '')}".rstrip())
        out.append("Detail:")
        out.extend(f"  {line}".rstrip() for line in self.detail)
        out.append("History:")
        out.extend(f"  {line}" for line in self.history)
        return "\n".join(out)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- file I/O
def _lock():
    from filelock import FileLock

    return FileLock(str(settings.BOARD_FILE) + ".lock", timeout=60)


def parse(text: str) -> tuple[str, list[Item]]:
    if ITEMS_MARK not in text:
        return text.rstrip() + f"\n\n{ITEMS_MARK}\n", []
    head, body = text.split(ITEMS_MARK, 1)
    items: list[Item] = []
    cur: Item | None = None
    section = None
    for line in body.splitlines():
        m = re.match(r"^###\s+(\S+)\s*\|\s*(\w+)\s*\|\s*(P\d)\s*\|\s*(\w+)\s*$", line)
        if m:
            cur = Item(id=m.group(1), status=m.group(2), priority=m.group(3), kind=m.group(4))
            items.append(cur)
            section = None
            continue
        if cur is None:
            continue
        if line.startswith("Detail:"):
            section = "detail"
            continue
        if line.startswith("History:"):
            section = "history"
            continue
        fm = re.match(r"^([A-Za-z-]+):\s?(.*)$", line)
        if fm and fm.group(1) in FIELDS and not line.startswith("  "):
            cur.fields[fm.group(1)] = fm.group(2).strip()
            section = None
            continue
        if section == "detail" and (line.startswith("  ") or not line.strip()):
            cur.detail.append(line[2:] if line.startswith("  ") else "")
        elif section == "history" and line.startswith("  "):
            cur.history.append(line[2:])
    for it in items:
        while it.detail and not it.detail[-1].strip():
            it.detail.pop()
    return head + ITEMS_MARK + "\n", items


def render(head: str, items: list[Item]) -> str:
    return head + "\n" + "\n\n".join(i.render() for i in items) + ("\n" if items else "")


def load() -> tuple[str, list[Item]]:
    if not settings.BOARD_FILE.exists():
        raise SystemExit(f"{settings.BOARD_FILE} does not exist")
    return parse(settings.BOARD_FILE.read_text(encoding="utf8"))


def save(head: str, items: list[Item]) -> None:
    tmp = str(settings.BOARD_FILE) + ".tmp"
    with open(tmp, "w", encoding="utf8") as f:
        f.write(render(head, items))
    os.replace(tmp, settings.BOARD_FILE)


def get_item(item_id: str) -> Item | None:
    _, items = load()
    return next((i for i in items if i.id == item_id), None)


def _find(items: list[Item], item_id: str) -> Item:
    for i in items:
        if i.id == item_id:
            return i
    raise SystemExit(f"no board item {item_id}")


def _next_id(items: list[Item], kind: str) -> str:
    p = PREFIX[kind]
    nums = [int(i.id.split("-")[1]) for i in items if i.id.startswith(p + "-") and i.id.split("-")[1].isdigit()]
    return f"{p}-{(max(nums) + 1 if nums else 1):04d}"


def _claim_age_hours(it: Item) -> float:
    for h in reversed(it.history):
        m = re.match(r"^(\S+Z)\s", h)
        if m:
            t = dt.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
            return (dt.datetime.now(dt.timezone.utc) - t).total_seconds() / 3600
    return 1e9


# ---------------------------------------------------------------- commands
def cmd_list(a):
    _, items = load()
    for it in items:
        if a.status and it.status not in a.status:
            continue
        if a.kind and it.kind not in a.kind:
            continue
        if a.mine and it.fields.get("Claimed-by") != a.mine:
            continue
        who = f"  [{it.fields.get('Claimed-by')}]" if it.fields.get("Claimed-by") else ""
        print(f"{it.id:<7} {it.status:<10} {it.priority} {it.kind:<9} {it.title}{who}")


def cmd_show(a):
    _, items = load()
    print(_find(items, a.id).render())


def cmd_add(a):
    with _lock():
        head, items = load()
        it = Item(id=_next_id(items, a.kind), status="open", priority=a.priority, kind=a.kind)
        it.fields = {"Title": " ".join(a.title.split()), "Created": f"{now()} by {a.by}", "Claimed-by": "",
                     "Parent": a.parent or "", "Answer": "", "Links": " ".join(a.links or [])}
        it.detail = (a.detail or "").splitlines()
        it.history = [f"{now()} {a.by}: created"]
        if a.parent:
            _find(items, a.parent)
        items.append(it)
        save(head, items)
    print(it.id)


def _claim(it: Item, by: str, steal: bool):
    owner = it.fields.get("Claimed-by")
    if it.status in ("accepted", "closed"):
        raise SystemExit(f"{it.id} is {it.status}")
    if owner and owner != by:
        if not steal or _claim_age_hours(it) < STALE_HOURS:
            raise SystemExit(f"{it.id} is claimed by {owner}. Pick another item "
                             f"(or --steal if it has been idle for more than {STALE_HOURS} h).")
    it.fields["Claimed-by"] = by
    it.status = "claimed"
    it.history.append(f"{now()} {by}: claimed")


def cmd_claim(a):
    with _lock():
        head, items = load()
        it = _find(items, a.id)
        _claim(it, a.by, a.steal)
        save(head, items)
    print(it.render())


def cmd_next(a):
    """Claim the most urgent open (or challenged) item of the given kinds, oldest first."""
    with _lock():
        head, items = load()
        wanted = [i for i in items if i.kind in a.kind and i.status in a.status and not i.fields.get("Claimed-by")]
        if not wanted:
            print("nothing to claim")
            return
        wanted.sort(key=lambda i: (i.priority, items.index(i)))
        it = wanted[0]
        _claim(it, a.by, False)
        save(head, items)
    print(it.render())


def cmd_release(a):
    with _lock():
        head, items = load()
        it = _find(items, a.id)
        it.fields["Claimed-by"] = ""
        it.status = "open" if not it.fields.get("Answer") else "answered"
        it.history.append(f"{now()} {a.by}: released" + (f" ({a.note})" if a.note else ""))
        save(head, items)
    print(f"{it.id} released")


def cmd_answer(a):
    with _lock():
        head, items = load()
        it = _find(items, a.id)
        it.fields["Answer"] = " ".join(a.text.split())
        if a.links:
            it.fields["Links"] = " ".join(dict.fromkeys((it.fields.get("Links", "").split()) + a.links))
        it.status = "answered"
        it.fields["Claimed-by"] = ""
        it.history.append(f"{now()} {a.by}: answered")
        save(head, items)
    print(f"{it.id} answered")


def cmd_challenge(a):
    with _lock():
        head, items = load()
        target = _find(items, a.id)
        x = Item(id=_next_id(items, "challenge"), status="open", priority=a.priority, kind="challenge")
        x.fields = {"Title": " ".join(a.title.split()), "Created": f"{now()} by {a.by}", "Claimed-by": "",
                    "Parent": target.id, "Answer": "", "Links": " ".join(a.links or [])}
        x.detail = (a.detail or "").splitlines()
        x.history = [f"{now()} {a.by}: created against {target.id}"]
        items.append(x)
        if target.status not in ("closed",):
            target.status = "challenged"
            target.history.append(f"{now()} {a.by}: challenged by {x.id}")
        save(head, items)
    print(x.id)


def cmd_set(a):
    with _lock():
        head, items = load()
        it = _find(items, a.id)
        if a.status:
            it.status = a.status
            if a.status in ("accepted", "closed", "open"):
                it.fields["Claimed-by"] = ""
        if a.priority:
            it.priority = a.priority
        it.history.append(f"{now()} {a.by}: " + ", ".join(
            x for x in [f"status {a.status}" if a.status else "", f"priority {a.priority}" if a.priority else "",
                        a.note or ""] if x))
        save(head, items)
    print(it.render())


def cmd_note(a):
    with _lock():
        head, items = load()
        it = _find(items, a.id)
        it.history.append(f"{now()} {a.by}: {' '.join(a.text.split())}")
        if a.links:
            it.fields["Links"] = " ".join(dict.fromkeys((it.fields.get("Links", "").split()) + a.links))
        save(head, items)
    print(f"noted on {it.id}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="python pipeline/board.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("list")
    sp.add_argument("--status", nargs="*", choices=STATUSES)
    sp.add_argument("--kind", nargs="*", choices=KINDS)
    sp.add_argument("--mine", metavar="AGENT_ID")
    sp.set_defaults(fn=cmd_list)

    sp = sub.add_parser("show")
    sp.add_argument("id")
    sp.set_defaults(fn=cmd_show)

    sp = sub.add_parser("add", help="add a question, task or finding")
    sp.add_argument("--kind", required=True, choices=[k for k in KINDS if k != "challenge"])
    sp.add_argument("--title", required=True, help="one line")
    sp.add_argument("--detail", help="context, scope, what a good answer contains")
    sp.add_argument("--priority", default="P2", choices=PRIORITIES)
    sp.add_argument("--parent")
    sp.add_argument("--links", nargs="*", help="notes files, graph ids (C-..., doc ids), URLs")
    sp.add_argument("--by", required=True)
    sp.set_defaults(fn=cmd_add)

    sp = sub.add_parser("claim", help="take an item (one agent per item)")
    sp.add_argument("id")
    sp.add_argument("--by", required=True)
    sp.add_argument("--steal", action="store_true", help=f"take over a claim idle for more than {STALE_HOURS} h")
    sp.set_defaults(fn=cmd_claim)

    sp = sub.add_parser("next", help="claim the most urgent unclaimed item of these kinds")
    sp.add_argument("--kind", nargs="+", default=["question"], choices=KINDS)
    sp.add_argument("--status", nargs="+", default=["open", "challenged"], choices=STATUSES)
    sp.add_argument("--by", required=True)
    sp.set_defaults(fn=cmd_next)

    sp = sub.add_parser("release", help="give an item back without answering it")
    sp.add_argument("id")
    sp.add_argument("--note")
    sp.add_argument("--by", required=True)
    sp.set_defaults(fn=cmd_release)

    sp = sub.add_parser("answer", help="post the answer (a short paragraph; details go in the notes file)")
    sp.add_argument("id")
    sp.add_argument("--text", required=True)
    sp.add_argument("--links", nargs="*", help="pipeline/notes/<ID>.md, claim ids C-..., etc.")
    sp.add_argument("--by", required=True)
    sp.set_defaults(fn=cmd_answer)

    sp = sub.add_parser("challenge", help="object to an item (skeptic); reopens it as 'challenged'")
    sp.add_argument("id")
    sp.add_argument("--title", required=True)
    sp.add_argument("--detail")
    sp.add_argument("--priority", default="P1", choices=PRIORITIES)
    sp.add_argument("--links", nargs="*")
    sp.add_argument("--by", required=True)
    sp.set_defaults(fn=cmd_challenge)

    sp = sub.add_parser("set", help="change status or priority")
    sp.add_argument("id")
    sp.add_argument("--status", choices=STATUSES)
    sp.add_argument("--priority", choices=PRIORITIES)
    sp.add_argument("--note")
    sp.add_argument("--by", required=True)
    sp.set_defaults(fn=cmd_set)

    sp = sub.add_parser("note", help="append a progress note to an item's history")
    sp.add_argument("id")
    sp.add_argument("--text", required=True)
    sp.add_argument("--links", nargs="*")
    sp.add_argument("--by", required=True)
    sp.set_defaults(fn=cmd_note)

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
