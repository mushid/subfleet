"""`subfleet kb drift` — anchor liveness scan (kb/arch/modules/kb-cmds.md, K2). Read-only.

Two-level check (draft + active cards; superseded not scanned):
- path level: the ⚓ path (relative to the workspace root) file exists
- symbol level: the file text contains the symbol literal (plain-text match,
  language-agnostic; no AST)

Honest boundary: anchor validation proves "the anchor is still there", not "the
description is still true" — semantic rot is caught by periodic agent audits.
"""

from __future__ import annotations

import sys

from .. import EXIT_ENV
from ..manifest import WorkspaceNotFound, find_kb_root
from ..report import Report, emit
from .card import CardError, find_card_files, parse_card

FAIL_TAGS = {"DEAD-PATH", "DEAD-SYMBOL", "E-PARSE"}


def run(args) -> int:
    try:
        root = find_kb_root(args.root)
    except WorkspaceNotFound as e:
        print(f"subfleet kb drift: {e}", file=sys.stderr)
        return EXIT_ENV
    kb = root / (getattr(args, "dir", None) or "kb")
    if not kb.is_dir():
        print(f"subfleet kb drift: {kb} missing (run `subfleet kb init` first)", file=sys.stderr)
        return EXIT_ENV

    report = Report(title=f"kb drift @ {kb}")
    total_anchors = live = 0
    for f in find_card_files(kb):
        try:
            c = parse_card(kb, f)
        except CardError as e:
            report.add("E-PARSE", f.relative_to(kb).as_posix(), str(e))
            continue
        if c.status == "superseded":
            continue
        card_ok = True
        for a in c.anchors:
            total_anchors += 1
            target = root / a.path
            if not target.exists():
                report.add("DEAD-PATH", c.rel, f"⚓{a.raw} -> {a.path} missing")
                card_ok = False
                continue
            if a.symbol:
                try:
                    text = target.read_text(encoding="utf-8", errors="replace")
                except OSError as e:
                    report.add("DEAD-PATH", c.rel, f"⚓{a.raw} read failed: {e}")
                    card_ok = False
                    continue
                if a.symbol not in text:
                    report.add("DEAD-SYMBOL", c.rel,
                               f"⚓{a.raw} -> symbol {a.symbol!r} no longer in file")
                    card_ok = False
                    continue
            live += 1
        if card_ok and c.anchors:
            report.add("OK", c.rel, f"all {len(c.anchors)} anchors alive")

    if total_anchors:
        report.warn(f"anchor liveness {live}/{total_anchors}")
    else:
        report.warn("no anchors in kb (no cards yet, or assertions unanchored)")
    return emit(report, FAIL_TAGS, args.json)
