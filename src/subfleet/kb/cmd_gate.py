"""`subfleet kb gate` — anchor-coverage write check (gate.md, K4). Read-only.

An anchored file in the change set whose card was not updated alongside →
STALE-CARD. Reminds by default (exit 0), --gate is a hard gate (exit 1). Honest
boundary: cannot prove "the card was updated correctly"; semantic rot is caught by
periodic audits.
"""

from __future__ import annotations

import sys

from .. import EXIT_ENV
from ..gitops import GitOpsError, git
from ..manifest import WorkspaceNotFound, find_kb_root
from ..report import Report, emit
from .card import CardError, find_card_files, parse_card


def _changed_paths(args, root):
    if getattr(args, "paths", None):
        return [p.strip() for p in args.paths.split(",") if p.strip()]
    if getattr(args, "staged", False):
        r = git(root, "diff", "--cached", "--name-only")
        if not r.ok:
            raise GitOpsError(f"git diff --cached failed: {r.err}")
        return r.out.splitlines() if r.out else []
    return None   # neither given → usage error


def run(args) -> int:
    try:
        root = find_kb_root(args.root)
        changed = _changed_paths(args, root)
    except (WorkspaceNotFound, GitOpsError) as e:
        print(f"subfleet kb gate: {e}", file=sys.stderr)
        return EXIT_ENV
    if changed is None:
        print("subfleet kb gate: requires --paths or --staged", file=sys.stderr)
        return EXIT_ENV
    kb = root / (getattr(args, "dir", None) or "kb")
    if not kb.is_dir():
        print(f"subfleet kb gate: {kb} missing (run `subfleet kb init` first)", file=sys.stderr)
        return EXIT_ENV

    changed_set = {p.lstrip("./") for p in changed}
    hard = getattr(args, "gate", False)
    report = Report(title=f"kb gate ({'gate' if hard else 'remind'}) @ {kb}")
    for f in find_card_files(kb):
        try:
            c = parse_card(kb, f)
        except CardError as e:
            report.add("E-PARSE", f.relative_to(kb).as_posix(), str(e))
            continue
        if c.status == "superseded":
            continue
        try:
            card_rel = f.relative_to(root).as_posix()
        except ValueError:
            card_rel = str(f)
        if card_rel in changed_set:
            continue                       # card changed alongside → duty done
        hits = sorted({a.path for a in c.anchors if a.path in changed_set})
        if hits:
            report.add("STALE-CARD", c.rel,
                       f"change hits anchors {', '.join(hits)}; "
                       "card not updated alongside (update the card or confirm no change needed)")
    if not changed_set:
        report.warn("empty change set")
    return emit(report, {"STALE-CARD", "E-PARSE"} if hard else {"E-PARSE"},
                args.json)
