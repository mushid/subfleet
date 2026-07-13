"""`subfleet repo merge <id>` — topological cross-repo merge (kb/arch/modules/repo-cmds.md).

- Order: manifest layers sorted by layer_order (unlisted layers last, ties by repo name).
- Idempotent resume: task branch tip already an ancestor of the declared branch →
  MERGED-ALREADY skip. No checkpoint file; after a human resolves a sub-repo
  conflict (finishing with git commit), rerunning the same command continues.
- Sub-repo conflict: stop at the current repo (report the conflicted file list),
  mark the rest PENDING, exit 1.
- gitlink: ancestor-relation conflicts fast-forward via git merge-ort's built-in
  behavior (verified 2026-07-11); non-ancestor divergence stays conflicted,
  reporting both sides' sha for a human to arbitrate.
- Parent close-out: checkout mode merges the parent task branch into --into;
  worktree mode commits the gitlink bump directly. Writes preview by default,
  --apply executes.
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import EXIT_ENV
from .gitops import (
    err_line,
    GitOpsError, current_branch, git, git_version, gitmodules_entries, head_sha,
    is_dirty, is_git_repo,
)
from .manifest import (
    ManifestError, WorkspaceNotFound, declared_branch, find_workspace_root,
    load_manifest,
)
from .report import Report, emit
from .taskstate import TaskStateError, load_task

FAIL_TAGS = {"CONFLICT", "CONFLICT-PARENT", "BLOCKED-DIRTY", "MERGE-FAILED",
             "CLOSE-FAILED"}

# gitlink ancestor fast-forward is delegated to merge-ort, the default strategy only since 2.34 (kb/decisions/0003)
MIN_MERGE_GIT = (2, 34)


def _layer_rank(manifest, path: str) -> tuple:
    repo = manifest.by_path().get(path)
    layer = repo.layer if repo else ""
    order = manifest.layer_order
    rank = order.index(layer) if layer in order else len(order)
    return (rank, path)


def _declared(gitmodules: dict, manifest, path: str) -> str:
    return declared_branch(gitmodules, manifest, path)


def _tip(repo: Path, branch: str) -> str:
    r = git(repo, "rev-parse", f"refs/heads/{branch}")
    return r.out if r.ok else ""


def _conflicted_files(repo: Path) -> list:
    r = git(repo, "diff", "--name-only", "--diff-filter=U")
    return r.out.splitlines() if r.ok and r.out else []


def _merge_child(report: Report, repo: Path, name: str, task_branch: str,
                 declared: str, apply: bool) -> str:
    """returns 'merged' | 'pending' | 'stop'."""
    tip = _tip(repo, task_branch)
    if not tip:
        report.add("NO-TASK-BRANCH", name, f"{task_branch} missing (already finished?)")
        return "merged"
    if git(repo, "merge-base", "--is-ancestor", tip, declared).code == 0:
        report.add("MERGED-ALREADY", name)
        return "merged"
    if is_dirty(repo):
        report.add("BLOCKED-DIRTY", name, "uncommitted changes in main checkout (possibly mid-conflict)")
        return "stop"
    if not apply:
        report.add("WOULD-MERGE", name, f"{task_branch} → {declared}")
        return "merged"  # preview mode keeps showing the downstream plan
    if current_branch(repo) != declared:
        co = git(repo, "checkout", declared)
        if not co.ok:
            report.add("MERGE-FAILED", name, err_line(co))
            return "stop"
    mr = git(repo, "merge", "--no-ff", task_branch,
             "-m", f"merge {task_branch} into {declared}")
    if mr.ok:
        report.add("MERGED", name, f"{task_branch} → {declared} @ {head_sha(repo)[:7]}")
        return "merged"
    files = _conflicted_files(repo)
    report.add("CONFLICT", name,
               f"conflicted files: {', '.join(files) or '(see git status)'}; "
               f"resolve in this repo, git commit, then rerun this command to continue")
    return "stop"


def _close_parent(report: Report, root: Path, rec, into: str,
                  apply: bool) -> None:
    """parent close-out (unified across both modes): one gitlink bump commit on the --into branch.

    - gitlink changes caused by sub-repo merges are expected dirt, not blocking;
      only "non-task" dirt blocks.
    - preview predicts changes from the task branch tip (the real close-out sha is
      a merge commit; preview only judges whether it would change).
    - the checkout-mode parent task branch is only a working-period parking spot,
      cleaned up by finish after close-out.
    """
    task_paths = {r.path for r in rec.repos}
    st = git(root, "status", "--porcelain")
    other = []
    for line in (st.out.splitlines() if st.ok else []):
        parts = line.split(None, 1)   # ["XY", "path"]; the space in XY is absorbed by split
        if len(parts) != 2:
            continue
        p = parts[1].split(" -> ")[-1].strip().strip('"').rstrip("/")
        if p not in task_paths:
            other.append(p)
    if other:
        report.add("BLOCKED-DIRTY", "(parent)",
                   f"parent has non-task uncommitted changes: {', '.join(other[:5])}")
        return

    into_exists = git(root, "show-ref", "--verify", "-q",
                      f"refs/heads/{into}").code == 0
    base_ref = into if into_exists else "HEAD"
    changed = []
    for r in rec.repos:
        child = root / r.path
        if not is_git_repo(child):
            continue
        rr = git(root, "rev-parse", f"{base_ref}:{r.path}")
        recorded = rr.out if rr.ok else ""
        target = head_sha(child) if apply else \
            (_tip(child, rec.branch) or head_sha(child))
        if recorded != target:
            changed.append((r.path, recorded[:7] if recorded else "new", target[:7]))
    if not changed:
        report.add("CLOSE-NOOP", "(parent)", f"no gitlink changes relative to {into}")
        return
    lines = [f"{p}: {a}..{b}" for p, a, b in changed]
    if not apply:
        report.add("WOULD-CLOSE", "(parent)", f"→ {into}: " + "; ".join(lines))
        return
    if current_branch(root) != into:
        co = git(root, "checkout", into)
        if not co.ok:
            report.add("CLOSE-FAILED", "(parent)",
                       err_line(co))
            return
    ad = git(root, "add", "--", *[p for p, _, _ in changed])
    cm = git(root, "commit",
             "-m", f"merge({rec.id}): bump gitlinks → {into}\n\n" +
             "\n".join(f"- {l}" for l in lines)) if ad.ok else ad
    if not cm.ok:
        report.add("CLOSE-FAILED", "(parent)",
                   err_line(cm))
        return
    report.add("CLOSED", "(parent)", f"→ {into}: " + "; ".join(lines))


def run(args) -> int:
    try:
        root = find_workspace_root(args.root)
        ver = git_version(root)
        manifest = load_manifest(root)
        gitmodules = gitmodules_entries(root)
        rec = load_task(root, args.id)
    except (WorkspaceNotFound, ManifestError, GitOpsError, TaskStateError) as e:
        print(f"subfleet repo merge: {e}", file=sys.stderr)
        return EXIT_ENV
    if ver < MIN_MERGE_GIT:
        print(f"subfleet repo merge: requires git >= {MIN_MERGE_GIT[0]}.{MIN_MERGE_GIT[1]} "
              f"(gitlink ancestor fast-forward relies on the merge-ort default strategy; "
              f"current {ver[0]}.{ver[1]}; see kb/decisions/0003)", file=sys.stderr)
        return EXIT_ENV

    apply = getattr(args, "apply", False)
    into = args.into or str(
        (manifest.raw.get("branch_policy") or {}).get("default_branch", "master"))
    mode = "apply" if apply else "preview"
    report = Report(title=f"repo merge {rec.id} ({mode}) @ {root}")

    ordered = sorted(rec.repos, key=lambda r: _layer_rank(manifest, r.path))
    stopped = False
    for r in ordered:
        if stopped:
            report.add("PENDING", r.name, "queued after the conflicted repo; rerun to continue")
            continue
        repo = root / r.path
        if not is_git_repo(repo):
            report.add("MERGE-FAILED", r.name, f"{r.path} not cloned")
            stopped = True
            continue
        declared = _declared(gitmodules, manifest, r.path)
        result = _merge_child(report, repo, r.name, rec.branch, declared, apply)
        if result == "stop":
            stopped = True

    if not stopped:
        _close_parent(report, root, rec, into, apply)
    return emit(report, FAIL_TAGS, args.json)
