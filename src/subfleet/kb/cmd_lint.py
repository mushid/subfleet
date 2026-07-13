"""`subfleet kb lint` — knowledge card structure checks (kb/arch/modules/kb-cmds.md, six rules). Read-only.

E-PARSE       card cannot be parsed (missing/broken frontmatter)
E-FRONTMATTER required field missing or invalid status
E-DUP-ID      duplicate id
E-TOO-LONG    body exceeds 150 lines
E-ANCHOR      ⚓ not followed by the `path[:symbol]` backtick form
E-SUPERSEDE   status=superseded but superseded_by missing / points to nonexistent
E-INDEX       active card not registered in INDEX.md
W-ADR-NAME    decisions/ file name does not match NNNN-slug.md (warning, not a failure)
"""

from __future__ import annotations

import sys

from .. import EXIT_ENV
from ..manifest import WorkspaceNotFound, find_kb_root
from ..report import Report, emit
from .card import (
    ADR_NAME_RE, BODY_LIMIT, VALID_STATUS, CardError,
    find_adr_files, find_card_files, parse_card,
)

FAIL_TAGS = {"E-PARSE", "E-FRONTMATTER", "E-DUP-ID", "E-TOO-LONG",
             "E-ANCHOR", "E-SUPERSEDE", "E-INDEX"}


def run(args) -> int:
    try:
        root = find_kb_root(args.root)
    except WorkspaceNotFound as e:
        print(f"subfleet kb lint: {e}", file=sys.stderr)
        return EXIT_ENV
    kb = root / (getattr(args, "dir", None) or "kb")
    if not kb.is_dir():
        print(f"subfleet kb lint: {kb} missing (run `subfleet kb init` first)", file=sys.stderr)
        return EXIT_ENV

    report = Report(title=f"kb lint @ {kb}")
    cards, ids = [], {}
    for f in find_card_files(kb):
        try:
            c = parse_card(kb, f)
        except CardError as e:
            report.add("E-PARSE", f.relative_to(kb).as_posix(), str(e))
            continue
        cards.append(c)

    for c in cards:
        missing = c.missing_fields()
        if missing:
            report.add("E-FRONTMATTER", c.rel, f"missing required fields: {', '.join(missing)}")
        elif c.status not in VALID_STATUS:
            report.add("E-FRONTMATTER", c.rel,
                       f"invalid status: {c.status} (must be {'/'.join(VALID_STATUS)})")
        if c.id:
            if c.id in ids:
                report.add("E-DUP-ID", c.rel, f"id {c.id!r} duplicates {ids[c.id]}")
            else:
                ids[c.id] = c.rel
        if c.body_lines > BODY_LIMIT:
            report.add("E-TOO-LONG", c.rel,
                       f"body {c.body_lines} lines > {BODY_LIMIT} (split the card)")
        if c.bad_anchor_count:
            report.add("E-ANCHOR", c.rel,
                       f"{c.bad_anchor_count} anchor(s) not in `path[:symbol]` backtick form")
        if c.status == "superseded":
            target = str(c.meta.get("superseded_by", "")).strip()
            if not target:
                report.add("E-SUPERSEDE", c.rel, "missing superseded_by")
            elif not (kb / target).is_file():
                report.add("E-SUPERSEDE", c.rel, f"superseded_by -> {target} missing")

    index = kb / "INDEX.md"
    index_text = index.read_text(encoding="utf-8") if index.is_file() else ""
    for c in cards:
        if c.status == "active" and c.rel not in index_text \
                and (not c.id or c.id not in index_text):
            report.add("E-INDEX", c.rel, "active card not registered in INDEX.md")

    for f in find_adr_files(kb):
        if not ADR_NAME_RE.match(f.name):
            report.warn(f"decisions/{f.name} does not match NNNN-slug.md naming")

    if not cards:
        report.warn("no knowledge cards found (arch/ and domain/ are empty)")
    return emit(report, FAIL_TAGS, args.json)
