"""`subfleet repo task` — task-level parallelism (kb/arch/modules/repo-cmds.md).

Two modes:
- worktree (default): each sub-repo opens a linked worktree
  (.subfleet/worktrees/<id>/<name>), the main checkout stays put — multiple
  tasks/agents run in parallel without stepping on each other; parent gitlink
  close-out is deferred to merge.
- checkout: parent + sub-repo main checkouts all switch to task/<id>; on commit,
  the parent gitlink commit lands on the parent task branch (three-branch model,
  spec derived from internal three-branch commit practice).

Writes preview by default, --apply executes. finish first verifies "merged into
the declared branch" to prevent accidental deletion.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from . import EXIT_ENV
from .gitops import (
    err_line,
    GitOpsError, current_branch, git, gitmodules_entries, head_sha,
    is_dirty, is_git_repo,
)
from .manifest import (
    ManifestError, WorkspaceNotFound, declared_branch, find_workspace_root,
    load_manifest,
)
from .report import Report, emit
from .taskstate import (
    TaskRecord, TaskRepo, TaskStateError, list_tasks, load_task, save_task,
    task_file, worktree_dir,
)

FAIL_TAGS = {"START-FAILED", "COMMIT-FAILED", "FINISH-BLOCKED", "FINISH-FAILED",
             "BAD-REPOS", "TASK-EXISTS", "NOT-ON-TASK-BRANCH"}


def _branch_exists(repo: Path, branch: str) -> bool:
    return git(repo, "show-ref", "--verify", "-q", f"refs/heads/{branch}").code == 0


def _declared_branch(root: Path, manifest, path: str) -> str:
    return declared_branch(gitmodules_entries(root), manifest, path)


def _workdir(root: Path, rec: TaskRecord, r: TaskRepo) -> Path:
    """this repo's working directory from the task's viewpoint (worktree mode → worktree path)."""
    if rec.mode == "worktree":
        return worktree_dir(root, rec.id) / r.name
    return root / r.path


# ---------------------------------------------------------------------------
# start
# ---------------------------------------------------------------------------

def _resolve_repos(manifest, spec: str) -> list:
    wanted = [s.strip() for s in spec.split(",") if s.strip()]
    by_name = {r.name: r for r in manifest.repos}
    by_path = manifest.by_path()
    out, missing = [], []
    for w in wanted:
        r = by_name.get(w) or by_path.get(w)
        (out if r else missing).append(r or w)
    if missing:
        raise ManifestError(f"not in manifest: {', '.join(missing)}")
    return out


def _start(args, root: Path, manifest, report: Report) -> None:
    task_id, apply = args.id, args.apply
    branch = f"task/{task_id}"
    mode = "checkout" if args.checkout else "worktree"

    if task_file(root, task_id).exists():
        report.add("TASK-EXISTS", task_id, "task already registered (finish it to recreate)")
        return
    try:
        repos = _resolve_repos(manifest, args.repos or "")
    except ManifestError as e:
        report.add("BAD-REPOS", task_id, str(e))
        return
    if not repos:
        report.add("BAD-REPOS", task_id, "--repos must not be empty")
        return

    # pre-checks (act only if all pass, avoiding a half-done state)
    for r in repos:
        repo = root / r.local_path
        if not is_git_repo(repo):
            report.add("START-FAILED", r.name, f"{r.local_path} not cloned")
            return
        if _branch_exists(repo, branch):
            report.add("START-FAILED", r.name, f"{branch} already exists")
            return
        if mode == "checkout" and is_dirty(repo):
            report.add("START-FAILED", r.name, "checkout mode requires a clean worktree")
            return

    rec = TaskRecord(id=task_id, branch=branch, mode=mode)
    for r in repos:
        repo = root / r.local_path
        recorded = git(root, "rev-parse", f"HEAD:{r.local_path}")
        baseline = recorded.out if recorded.ok else head_sha(repo)
        rec.repos.append(TaskRepo(name=r.name, path=r.local_path, baseline=baseline))

    if not apply:
        for r in rec.repos:
            where = (f"worktree .subfleet/worktrees/{task_id}/{r.name}"
                     if mode == "worktree" else "switch main checkout")
            report.add("WOULD-START", r.name, f"create {branch} ({where})")
        if mode == "checkout":
            report.add("WOULD-START", "(parent)", f"create and switch parent to {branch}")
        return

    for r in rec.repos:
        repo = root / r.path
        declared = _declared_branch(root, manifest, r.path)
        if mode == "worktree":
            wt = worktree_dir(root, task_id) / r.name
            wt.parent.mkdir(parents=True, exist_ok=True)
            res = git(repo, "worktree", "add", str(wt), "-b", branch, declared)
        else:
            res = git(repo, "checkout", "-b", branch, declared)
        if not res.ok:
            report.add("START-FAILED", r.name,
                       err_line(res))
            return
        report.add("STARTED", r.name, f"{branch} @ {r.baseline[:7]}")

    if mode == "checkout":
        res = git(root, "checkout", "-b", branch)
        if not res.ok:
            report.add("START-FAILED", "(parent)",
                       err_line(res))
            return
        report.add("STARTED", "(parent)", branch)
    save_task(root, rec)


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------

def _status(args, root: Path, report: Report) -> None:
    if args.id:
        try:
            tasks = [load_task(root, args.id)]
        except TaskStateError as e:
            report.warn(str(e))
            return
    else:
        tasks = list_tasks(root)
        if not tasks:
            report.warn("no registered tasks")
            return
    for rec in tasks:
        for r in rec.repos:
            wd = _workdir(root, rec, r)
            if not wd.exists():
                report.add("GONE", f"{rec.id}/{r.name}", f"{wd} missing")
                continue
            repo = root / r.path
            cnt = git(repo, "rev-list", "--count",
                      f"{r.baseline}..refs/heads/{rec.branch}")
            ahead = cnt.out if cnt.ok else "?"
            dirty = "; uncommitted changes" if is_dirty(wd) else ""
            on = current_branch(wd)
            report.add("TASK", f"{rec.id}/{r.name}",
                       f"[{rec.mode}] {on or 'detached'} +{ahead} ahead of baseline{dirty}")


# ---------------------------------------------------------------------------
# commit
# ---------------------------------------------------------------------------

def _commit(args, root: Path, report: Report) -> None:
    try:
        rec = load_task(root, args.id)
    except TaskStateError as e:
        report.warn(str(e))
        return
    apply = args.apply
    message = args.message or f"{rec.id}: wip"

    for r in rec.repos:
        wd = _workdir(root, rec, r)
        if not wd.exists():
            report.add("GONE", r.name, f"{wd} missing")
            continue
        if current_branch(wd) != rec.branch:
            report.add("NOT-ON-TASK-BRANCH", r.name,
                       f"{wd} on {current_branch(wd) or 'detached'}")
            continue
        if not is_dirty(wd):
            report.add("CLEAN", r.name)
            continue
        if not apply:
            report.add("WOULD-COMMIT", r.name, f"add -A + commit \"{message}\"")
            continue
        ad = git(wd, "add", "-A")
        cm = git(wd, "commit", "-m", message) if ad.ok else ad
        if not cm.ok:
            report.add("COMMIT-FAILED", r.name,
                       err_line(cm))
            continue
        report.add("COMMITTED", r.name, f"@ {head_sha(wd)[:7]}")

    if rec.mode == "checkout":
        if current_branch(root) != rec.branch:
            report.add("NOT-ON-TASK-BRANCH", "(parent)",
                       f"parent on {current_branch(root) or 'detached'}")
            return
        changed = []
        for r in rec.repos:
            recorded = git(root, "rev-parse", f"HEAD:{r.path}")
            cur = head_sha(root / r.path)
            if not recorded.ok or recorded.out != cur:
                changed.append(r.path)
        if not changed:
            report.add("CLEAN", "(parent)", "no gitlink changes")
            return
        if not apply:
            report.add("WOULD-COMMIT", "(parent)", f"gitlink: {', '.join(changed)}")
            return
        ad = git(root, "add", "--", *changed)
        cm = git(root, "commit", "-m", f"task({rec.id}): bump gitlinks") if ad.ok else ad
        if not cm.ok:
            report.add("COMMIT-FAILED", "(parent)",
                       err_line(cm))
            return
        report.add("COMMITTED", "(parent)", f"gitlink: {', '.join(changed)}")
    else:
        report.add("DEFERRED", "(parent)", "worktree mode: gitlink close-out happens at merge")


# ---------------------------------------------------------------------------
# finish
# ---------------------------------------------------------------------------

def _finish(args, root: Path, manifest, report: Report) -> None:
    try:
        rec = load_task(root, args.id)
    except TaskStateError as e:
        report.warn(str(e))
        return
    apply = args.apply

    # pre-check: task branch tip is already contained in the declared branch (merged)
    blocked = False
    for r in rec.repos:
        repo = root / r.path
        declared = _declared_branch(root, manifest, r.path)
        if not _branch_exists(repo, rec.branch):
            continue  # already deleted
        tip = git(repo, "rev-parse", f"refs/heads/{rec.branch}").out
        merged = git(repo, "merge-base", "--is-ancestor", tip, declared).code == 0
        if not merged:
            report.add("FINISH-BLOCKED", r.name,
                       f"{rec.branch} not yet merged into {declared} (run subfleet repo merge first)")
            blocked = True
    if blocked:
        return

    if not apply:
        report.add("WOULD-FINISH", rec.id, "delete task branches + remove worktrees + mark finished")
        return

    for r in rec.repos:
        repo = root / r.path
        if rec.mode == "worktree":
            wt = worktree_dir(root, rec.id) / r.name
            if wt.exists():
                res = git(repo, "worktree", "remove", "--force", str(wt))
                if not res.ok:
                    report.add("FINISH-FAILED", r.name, res.err)
                    return
        else:
            if current_branch(repo) == rec.branch:
                declared = _declared_branch(root, manifest, r.path)
                git(repo, "checkout", declared)
        if _branch_exists(repo, rec.branch):
            res = git(repo, "branch", "-d", rec.branch)
            if not res.ok:
                report.add("FINISH-FAILED", r.name, err_line(res))
                return
        report.add("FINISHED", r.name)

    if rec.mode == "checkout" and current_branch(root) == rec.branch:
        git(root, "checkout", "-")  # back to the previous branch
    if rec.mode == "checkout" and _branch_exists(root, rec.branch):
        git(root, "branch", "-D", rec.branch)  # parent task branch (gitlink commits already closed out via merge)

    wt_root = worktree_dir(root, rec.id)
    if wt_root.exists():
        shutil.rmtree(wt_root, ignore_errors=True)
    rec.status = "finished"
    save_task(root, rec)
    report.add("FINISHED", rec.id, "task record marked finished")


# ---------------------------------------------------------------------------

def run(args) -> int:
    try:
        root = find_workspace_root(args.root)
        manifest = load_manifest(root)
    except (WorkspaceNotFound, ManifestError, GitOpsError) as e:
        print(f"subfleet repo task: {e}", file=sys.stderr)
        return EXIT_ENV

    mode = "apply" if getattr(args, "apply", False) else "preview"
    report = Report(title=f"repo task {args.action} ({mode}) @ {root}")
    try:
        if args.action == "start":
            _start(args, root, manifest, report)
        elif args.action == "status":
            _status(args, root, report)
        elif args.action == "commit":
            _commit(args, root, report)
        elif args.action == "finish":
            _finish(args, root, manifest, report)
    except GitOpsError as e:
        print(f"subfleet repo task: {e}", file=sys.stderr)
        return EXIT_ENV
    return emit(report, FAIL_TAGS, args.json)
