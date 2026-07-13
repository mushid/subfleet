"""`subfleet repo status` — cross-repo status glance. Read-only, no fetch (use sync preview to judge behind-ness over the network).

Default local glance: per repo branch/detached, dirty, whether the gitlink drifts
relative to the parent.
--delegate: instead delegate to the workspace's own scripts/submodule-status.sh (usable only if present).
"""

from __future__ import annotations

import subprocess
import sys

from . import EXIT_ENV
from .gitops import (
    GitOpsError, current_branch, git, gitmodules_entries, head_sha,
    is_dirty, is_git_repo,
)
from .manifest import ManifestError, WorkspaceNotFound, find_workspace_root, load_manifest
from .report import Report, emit

FAIL_TAGS: set = set()   # status is a glance; never a failure exit


def run(args) -> int:
    try:
        root = find_workspace_root(args.root)
        manifest = load_manifest(root)
        gitmodules = gitmodules_entries(root)
    except (WorkspaceNotFound, ManifestError, GitOpsError) as e:
        print(f"subfleet repo status: {e}", file=sys.stderr)
        return EXIT_ENV

    if getattr(args, "delegate", False):
        script = root / "scripts" / "submodule-status.sh"
        if not script.is_file():
            print(f"subfleet repo status: {script} missing; drop --delegate to use the built-in view",
                  file=sys.stderr)
            return EXIT_ENV
        p = subprocess.run(["bash", str(script)], cwd=str(root), timeout=120)
        return p.returncode

    mf_by_path = manifest.by_path()
    report = Report(title=f"repo status @ {root}")
    for gm in sorted(gitmodules.values(), key=lambda v: v.get("path", "")):
        path = gm.get("path", "")
        repo = root / path
        if not is_git_repo(repo):
            report.add("MISSING", path, "not cloned")
            continue
        branch = current_branch(repo) or "(detached)"
        declared = gm.get("branch", "")
        notes = []
        if declared and branch not in (declared, "(detached)"):
            notes.append(f"declared {declared}")
        if is_dirty(repo):
            notes.append("uncommitted changes")
        rr = git(root, "rev-parse", f"HEAD:{path}")
        if rr.ok and rr.out != head_sha(repo):
            notes.append("gitlink pending close-out")
        mf = mf_by_path.get(path)
        ws = f"[{mf.workspace}] " if mf and mf.workspace else ""
        report.add("REPO", path, f"{ws}{branch}" +
                   (f" ({'; '.join(notes)})" if notes else ""))
    return emit(report, FAIL_TAGS, args.json)
