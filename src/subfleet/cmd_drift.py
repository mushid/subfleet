"""`subfleet repo drift` — manifest ↔ reality consistency check.

This command runs subfleet's own cross-checks (manifest↔.gitmodules + increment
field existence); with `--full` it additionally delegates to the workspace's own
scripts/workspace-drift.py (runs only if present; delegation, not logic copy).
Read-only, no writes.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from . import EXIT_ENV
from .gitops import GitOpsError, gitmodules_entries, is_git_repo
from .manifest import Manifest, ManifestError, WorkspaceNotFound, find_workspace_root, load_manifest
from .report import Report, emit

FAIL_TAGS = {
    "NOT-IN-MANIFEST",     # in .gitmodules, absent from manifest
    "NOT-IN-GITMODULES",   # in manifest, absent from .gitmodules
    "BRANCH-MISMATCH",     # branch declarations differ between the two
    "ENTRY-MISSING",       # file pointed to by manifest.entry does not exist
    "DOC-MISSING",         # knowledge card pointed to by manifest.docs does not exist
    "NESTED",              # sub-repo has its own .gitmodules (outside single-level federation, kb/decisions/0002)
    "DELEGATE-FAILED",     # --full delegated script returned non-zero
}
INFO_TAGS = {"OK", "NOT-CLONED", "DELEGATE-OK"}


def _check_pair(report: Report, manifest: Manifest, gitmodules: dict) -> None:
    gm_by_path = {v.get("path", ""): (name, v) for name, v in gitmodules.items()}
    mf_by_path = manifest.by_path()

    for path, (gm_name, gm) in sorted(gm_by_path.items()):
        if path not in mf_by_path:
            report.add("NOT-IN-MANIFEST", gm_name,
                       f".gitmodules declares {path}; not registered in manifest")
    for path, repo in sorted(mf_by_path.items()):
        if path not in gm_by_path:
            report.add("NOT-IN-GITMODULES", repo.name,
                       f"manifest registers {path}; no such submodule in .gitmodules")
            continue
        _, gm = gm_by_path[path]
        gm_branch = gm.get("branch", "")
        if repo.branch and gm_branch and repo.branch != gm_branch:
            report.add("BRANCH-MISMATCH", repo.name,
                       f"manifest={repo.branch} .gitmodules={gm_branch}")
            continue
        report.add("OK", repo.name)


def _check_increments(report: Report, manifest: Manifest) -> None:
    for repo in manifest.repos:
        repo_dir = manifest.root / repo.local_path
        if repo.entry:
            if not is_git_repo(repo_dir):
                report.add("NOT-CLONED", repo.name,
                           f"{repo.local_path} not cloned; entry unchecked")
            elif not (repo_dir / repo.entry).is_file():
                report.add("ENTRY-MISSING", repo.name,
                           f"{repo.local_path}/{repo.entry} missing")
        for key, card in sorted(repo.docs.items()):
            if not (manifest.root / str(card)).is_file():
                report.add("DOC-MISSING", repo.name, f"docs.{key} -> {card} missing")


def _check_nested(report: Report, manifest: Manifest) -> None:
    """sub-repo with its own .gitmodules → its nested sub-repos are invisible to subfleet; report fail-visible."""
    for repo in manifest.repos:
        repo_dir = manifest.root / repo.local_path
        if not is_git_repo(repo_dir) or not (repo_dir / ".gitmodules").is_file():
            continue
        try:
            detail = f"{len(gitmodules_entries(repo_dir))} sub-repo(s) invisible to subfleet"
        except GitOpsError:
            detail = "its .gitmodules cannot be parsed"
        report.add("NESTED", repo.name,
                   f"{repo.local_path} has its own .gitmodules ({detail}); "
                   "outside the single-level federation model, consider flattening (kb/decisions/0002)")


def _delegate_full(report: Report, root: Path) -> None:
    script = root / "scripts" / "workspace-drift.py"
    if not script.is_file():
        report.warn(f"--full given but {script} missing; skipping delegation")
        return
    p = subprocess.run([sys.executable, str(script), "--quiet"],
                       cwd=str(root), capture_output=True, text=True, timeout=120)
    tag = "DELEGATE-OK" if p.returncode == 0 else "DELEGATE-FAILED"
    tail = (p.stdout or p.stderr).strip().splitlines()[-1:] or [""]
    report.add(tag, "workspace-drift.py", tail[0])


def run(args) -> int:
    try:
        root = find_workspace_root(args.root)
        manifest = load_manifest(root)
        gitmodules = gitmodules_entries(root)
    except (WorkspaceNotFound, ManifestError, GitOpsError) as e:
        print(f"subfleet repo drift: {e}", file=sys.stderr)
        return EXIT_ENV

    report = Report(title=f"repo drift @ {root}")
    for w in manifest.warnings:
        report.warn(w)
    _check_pair(report, manifest, gitmodules)
    _check_increments(report, manifest)
    _check_nested(report, manifest)
    if getattr(args, "full", False):
        _delegate_full(report, root)
    return emit(report, FAIL_TAGS, args.json)
