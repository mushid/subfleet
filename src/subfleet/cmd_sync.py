"""`subfleet repo sync` — safe update (kb/arch/modules/repo-cmds.md).

Per-repo decision tree (iteration source = root-level submodules in .gitmodules;
manifest supplies grouping/filtering):

  not cloned            → MISSING (hint, does not run init for you)
  no declared branch    → NO-BRANCH (skip)
  dirty worktree        → DIRTY (skip)
  detached HEAD:
    no --repair         → DETACHED (skip, = current pull-all behavior)
    --repair and HEAD covered by origin/<declared> → re-attach declared branch then pull (REPAIRED)
    --repair but has local-only commits            → DETACHED-DIVERGED (no commit loss)
  on another branch     → ON-OTHER-BRANCH (skip, possibly a task branch)
  on the declared branch:
    up to date          → OK
    behind only         → ff pull (UPDATED)
    ahead only          → AHEAD (hint awaiting push/merge, skip)
    diverged            → DIVERGED (report ahead/behind counts, no auto decision)

Writes (checkout/pull/commit) preview by default (WOULD-*), --apply executes.
--bump: after sync, generate parent gitlink commits grouped by manifest workspace.
Exit code: only real failures (*-FAILED) → 1; all skips/hints → 0.
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import EXIT_ENV
from .gitops import (
    err_line,
    GitOpsError, current_branch, git, gitmodules_entries, head_sha,
    is_dirty, is_git_repo,
)
from .manifest import ManifestError, WorkspaceNotFound, find_workspace_root, load_manifest
from .report import Report, emit

FAIL_TAGS = {"FETCH-FAILED", "PULL-FAILED", "REPAIR-FAILED", "BUMP-FAILED"}


def _ahead_behind(repo: Path, declared: str) -> tuple:
    r = git(repo, "rev-list", "--left-right", "--count",
            f"{declared}...origin/{declared}")
    if not r.ok:
        raise GitOpsError(f"rev-list failed: {r.err}")
    ahead, behind = r.out.split()
    return int(ahead), int(behind)


def _covered_by_remote(repo: Path, sha: str, declared: str) -> bool:
    """whether HEAD is covered by origin/<declared> (equal or ancestor) → re-attach without commit loss."""
    r = git(repo, "merge-base", "--is-ancestor", sha, f"origin/{declared}")
    return r.code == 0


def _sync_one(report: Report, root: Path, path: str, declared: str,
              repair: bool, apply: bool) -> None:
    repo = root / path
    subject = path
    if not is_git_repo(repo):
        report.add("MISSING", subject, "not cloned (git submodule update --init)")
        return
    if not declared:
        report.add("NO-BRANCH", subject, "no branch declared in .gitmodules")
        return
    if is_dirty(repo):
        report.add("DIRTY", subject, "uncommitted changes in worktree")
        return

    fr = git(repo, "fetch", "origin")
    if not fr.ok:
        report.add("FETCH-FAILED", subject, err_line(fr))
        return

    branch = current_branch(repo)
    if not branch:  # detached HEAD
        sha = head_sha(repo)
        if not repair:
            report.add("DETACHED", subject, f"@ {sha[:7]} (--repair to re-attach)")
            return
        if not _covered_by_remote(repo, sha, declared):
            report.add("DETACHED-DIVERGED", subject,
                       f"@ {sha[:7]} has local-only commits; not auto re-attaching")
            return
        if not apply:
            report.add("WOULD-REPAIR", subject, f"checkout {declared} + ff pull")
            return
        co = git(repo, "checkout", declared)
        if not co.ok:
            report.add("REPAIR-FAILED", subject, err_line(co))
            return
        pr = git(repo, "pull", "--ff-only", "origin", declared)
        if not pr.ok:
            report.add("REPAIR-FAILED", subject, err_line(pr))
            return
        report.add("REPAIRED", subject, f"re-attached {declared} @ {head_sha(repo)[:7]}")
        return

    if branch != declared:
        report.add("ON-OTHER-BRANCH", subject, f"on {branch} (declared {declared}); leaving as is")
        return

    try:
        ahead, behind = _ahead_behind(repo, declared)
    except GitOpsError as e:
        report.add("FETCH-FAILED", subject, str(e))
        return
    if ahead == 0 and behind == 0:
        report.add("OK", subject)
    elif ahead == 0:
        if not apply:
            report.add("WOULD-UPDATE", subject, f"behind {behind}; ff pull")
            return
        old = head_sha(repo)[:7]
        pr = git(repo, "pull", "--ff-only", "origin", declared)
        if not pr.ok:
            report.add("PULL-FAILED", subject, err_line(pr))
            return
        report.add("UPDATED", subject, f"{old}..{head_sha(repo)[:7]}")
    elif behind == 0:
        report.add("AHEAD", subject, f"{ahead} commits ahead of remote (awaiting push/merge)")
    else:
        report.add("DIVERGED", subject, f"ahead {ahead} / behind {behind}; manual resolution needed")


# ---------------------------------------------------------------------------
# --bump: parent gitlink grouped commits
# ---------------------------------------------------------------------------

def _recorded_gitlink(root: Path, path: str) -> str:
    r = git(root, "rev-parse", f"HEAD:{path}")
    return r.out if r.ok else ""


def _bump(report: Report, root: Path, paths: list, groups: dict, apply: bool) -> None:
    changed: dict = {}  # group -> list[(path, from, to)]
    for path in paths:
        repo = root / path
        if not is_git_repo(repo):
            continue
        recorded = _recorded_gitlink(root, path)
        if not recorded:
            report.add("BUMP-SKIP-NEW", path, "gitlink not recorded in HEAD (new submodule?)")
            continue
        current = head_sha(repo)
        if recorded != current:
            changed.setdefault(groups.get(path, ""), []).append(
                (path, recorded[:7], current[:7]))
    if not changed:
        report.add("BUMP-NOOP", "(parent)", "no gitlink changes")
        return
    for group, items in sorted(changed.items()):
        label = group or "(ungrouped)"
        lines = [f"{p}: {a}..{b}" for p, a, b in items]
        if not apply:
            report.add("WOULD-BUMP", label, "; ".join(lines))
            continue
        add = git(root, "add", "--", *[p for p, _, _ in items])
        if not add.ok:
            report.add("BUMP-FAILED", label, add.err)
            continue
        msg = f"chore(sync): bump {label} gitlinks\n\n" + \
            "\n".join(f"- {l}" for l in lines)
        cm = git(root, "commit", "-m", msg)
        if not cm.ok:
            report.add("BUMP-FAILED", label, err_line(cm))
            continue
        report.add("BUMPED", label, "; ".join(lines))


# ---------------------------------------------------------------------------

def run(args) -> int:
    try:
        root = find_workspace_root(args.root)
        manifest = load_manifest(root)
        gitmodules = gitmodules_entries(root)
    except (WorkspaceNotFound, ManifestError, GitOpsError) as e:
        print(f"subfleet repo sync: {e}", file=sys.stderr)
        return EXIT_ENV

    mf_by_path = manifest.by_path()
    group_filter = getattr(args, "group", None)
    apply = getattr(args, "apply", False)
    repair = getattr(args, "repair", False)

    mode = "apply" if apply else "preview"
    report = Report(title=f"repo sync ({mode}) @ {root}")

    targets = []
    groups = {}
    for gm in sorted(gitmodules.values(), key=lambda v: v.get("path", "")):
        path = gm.get("path", "")
        mf = mf_by_path.get(path)
        ws = mf.workspace if mf else ""
        groups[path] = ws
        if group_filter and ws != group_filter:
            continue
        declared = gm.get("branch", "") or (mf.branch if mf else "")
        targets.append((path, declared))

    if not targets:
        report.warn(f"no matching submodules (--group {group_filter!r}?)")
    for path, declared in targets:
        _sync_one(report, root, path, declared, repair, apply)

    if getattr(args, "bump", False):
        _bump(report, root, [p for p, _ in targets], groups, apply)

    return emit(report, FAIL_TAGS, args.json)
