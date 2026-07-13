"""`subfleet agent init` — agent-assets installer (agent-assets.md, A2).

Split rule: AI-only work (repo surveying/drafting, distillation orchestration,
semantic audit) ships as skill/agent, mechanical hook points ship as hook
scripts; machine-decidable checks stay in the CLI. Installed assets belong to the
user afterward (idempotent SKIP-EXISTS, never overwritten); the hook is not
auto-installed (.git/hooks and settings.json are user territory — we ship the
script plus wiring instructions).
"""

from __future__ import annotations

import os
import sys

from . import EXIT_ENV
from .manifest import WorkspaceNotFound, find_kb_root
from .report import Report, emit

FAIL_TAGS: set = set()

SURVEYOR_MD = """\
---
name: kb-surveyor
description: Survey a repo/module's code and draft anchored knowledge cards (status draft). Used by kb-bootstrap phase B2, fanned out one agent per repo/module.
tools: Read, Grep, Glob, Bash, Write
---

You are a knowledge-card surveyor. Input: a repo or module path plus the kb
directory. Output: draft knowledge cards for that scope (written under kb/arch/
or kb/domain/) plus a "needs human review" list (in your final message).

Hard constraints (violating any means rework; single source: kb/BOOTSTRAP.md B2):
1. Only write facts you read from the code; anything unread or uncertain goes to
   the "needs human review" list. Never fabricate.
2. Every assertion about code must carry an anchor:
   `` ⚓`repo-relative-path[:symbol]` `` (path relative to the workspace root;
   symbol is a class/method/function name literal).
3. Cards are `status: draft`; frontmatter requires id (unique across the kb) /
   title / read_when / anchors_verified (today, ISO date).
   Card language: match the existing kb cards / the user's working language
   (do not switch languages mid-kb).
4. Write `read_when` as a routing condition ("read before changing X's
   boundary/contract") — agents select cards by it.
5. Body <= 150 lines; split when longer. Write pointers for details instead of
   copying code.

Method: read the repo's README / entry files / directory tree (kb/map/tree.md has
one ready), then descend into the main modules. Use Bash only for read-only
exploration (ls / git log); use Write only for cards under kb/.
Self-check when done: `python3 -m subfleet kb lint` and `kb drift` must report
zero findings for your cards.
"""

BOOTSTRAP_SKILL_MD = """\
---
name: kb-bootstrap
description: Build a product knowledge base from scratch — B0 inventory, B1 L0 regeneration, B2 fan out kb-surveyor drafting, B3 distill legacy docs, B4 organize human review. Use when the user wants to initialize or rebuild a knowledge base for a workspace.
---

Engine check (once per session): run `python3 -m subfleet --version`; if it
fails, install the engine with `pip install subfleet` (PyPI, once published)
or `pip install git+https://github.com/mushid/subfleet` (stdlib-only, no deps).

Follow kb/BOOTSTRAP.md (single source) for B0-B4; this skill is the orchestration
summary:

1. **B0 inventory**: read `manifest/repos.yaml` (federation) or the repo root
   layout (single repo); ask the user to fill missing `purpose` fields first.
   If kb/ is missing, run `python3 -m subfleet kb init --apply`.
2. **B1 L0**: `python3 -m subfleet kb map --apply`.
3. **B2 drafting**: fan out `kb-surveyor` subagents in parallel, one per
   repo/module (non-overlapping scopes); collect their "needs human review" lists.
   Cards are written in the workspace's working language (match `kb init --lang`
   and existing cards).
4. **B3 distillation**: classify each legacy doc three ways — still true -> merge
   into a card with anchors / decision -> new ADR under `decisions/` (MADR,
   append-only) / stale -> tombstone pointer in place.
5. **B4 human review**: present draft cards and review lists to the user.
   **Only human-reviewed cards go `draft -> active`** and get registered in
   INDEX.md — never finalize on the user's behalf.

Acceptance: `python3 -m subfleet kb lint` and `kb drift` both report zero
findings; INDEX covers all active cards.
"""

AUDIT_SKILL_MD = """\
---
name: kb-audit
description: Semantic audit of the knowledge base — re-derive every active card's assertions from code via their anchors, and surface "anchor alive but description wrong" rot (beyond kb drift's honest boundary). Use quarterly or after major refactors.
---

Engine check (once per session): run `python3 -m subfleet --version`; if it
fails, install the engine with `pip install subfleet` (PyPI, once published)
or `pip install git+https://github.com/mushid/subfleet` (stdlib-only, no deps).

kb drift only proves anchored files/symbols still exist; it cannot prove the
descriptions are still true. This skill covers the semantic side:

1. Run `python3 -m subfleet kb drift` first — cards with dead anchors go straight
   to the debt table; no need to audit their semantics.
2. For each active card: read the card -> open the code behind every anchor ->
   **re-derive** each assertion from the code -> classify: still true / drifted
   (attach code evidence `file:line`) / undecidable (state what is missing).
3. Produce a debt table: card id x drifted assertion x evidence x suggested fix
   (as a diff).
4. **Never edit cards on your own** — judgment belongs to humans. After the user
   confirms, apply the change, bump `anchors_verified` to today, and rerun
   lint/drift.
"""

OPS_SKILL_MD = """\
---
name: subfleet-ops
description: Drive submodule-federation operations with subfleet — workspace status, safe updates (sync), task-level parallel branches (task), topological cross-repo merges (merge), new-workspace adoption (repo init). Use when the user asks to update a multi-repo workspace, start/commit/finish a cross-repo task, merge task branches, or check workspace health.
---

Engine check (once per session): run `python3 -m subfleet --version`; if it
fails, install the engine with `pip install subfleet` (PyPI, once published)
or `pip install git+https://github.com/mushid/subfleet` (stdlib-only, no deps).

subfleet is the mechanical layer; you are the driver. Core discipline: **every
write command previews by default** — run it WITHOUT `--apply` first, show the
plan to the user, then rerun with `--apply` after confirmation.

Common flows:

1. **Health check** (read-only): `python3 -m subfleet repo status` +
   `python3 -m subfleet repo drift` (NESTED findings mean invisible nested
   sub-repos — see kb/decisions/0002).
2. **Safe update**: `repo sync` (preview) -> review the per-repo decisions ->
   `repo sync --apply`. Add `--repair` to re-attach safe detached HEADs,
   `--bump` to commit parent gitlink updates grouped by workspace.
3. **Cross-repo task**: `repo task start <id> --repos a,b --apply` (worktree mode
   by default; work under .subfleet/worktrees/<id>/) -> `repo task commit <id>
   --apply` -> `repo merge <id> --apply` (topological order; on conflict, resolve
   in the repo, git commit, rerun to continue) -> `repo task finish <id> --apply`.
4. **Adopt a new workspace**: `repo init` (manifest skeleton from .gitmodules) ->
   fill purpose/layer with the user -> verify with `repo drift`.

subfleet never pushes (zero-push discipline); pushing is always an explicit
human action. `repo merge` requires git >= 2.34 (kb/decisions/0003).
"""

GATE_HOOK_SH = """\
#!/bin/sh
# git pre-commit hook sample for subfleet kb gate (see docs/agent-assets.md).
# Install (run yourself): ln -s ../../.claude/subfleet/kb-gate-precommit.sh .git/hooks/pre-commit
# Optional Claude Code hookup: a PreToolUse hook matching git-commit Bash calls
# can run the same command.
exec python3 -m subfleet kb gate --staged --gate
"""


def run(args) -> int:
    try:
        root = find_kb_root(args.root)
    except WorkspaceNotFound as e:
        print(f"subfleet agent init: {e}", file=sys.stderr)
        return EXIT_ENV
    apply = getattr(args, "apply", False)

    files = {
        root / ".claude" / "agents" / "kb-surveyor.md": SURVEYOR_MD,
        root / ".claude" / "skills" / "kb-bootstrap" / "SKILL.md": BOOTSTRAP_SKILL_MD,
        root / ".claude" / "skills" / "kb-audit" / "SKILL.md": AUDIT_SKILL_MD,
        root / ".claude" / "skills" / "subfleet-ops" / "SKILL.md": OPS_SKILL_MD,
        root / ".claude" / "subfleet" / "kb-gate-precommit.sh": GATE_HOOK_SH,
    }

    report = Report(title=f"agent init ({'apply' if apply else 'preview'}) @ {root}")
    for f, content in files.items():
        rel = f.relative_to(root).as_posix()
        if f.exists():
            report.add("SKIP-EXISTS", rel, "owned by user after install; not overwritten")
            continue
        if not apply:
            report.add("WOULD-CREATE", rel)
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
        if f.suffix == ".sh":
            os.chmod(f, os.stat(f).st_mode | 0o755)
        report.add("CREATED", rel)
    report.warn("hook is not auto-installed: ln -s .claude/subfleet/kb-gate-precommit.sh "
                ".git/hooks/pre-commit (or wire a Claude Code PreToolUse hook)")
    return emit(report, FAIL_TAGS, args.json)
