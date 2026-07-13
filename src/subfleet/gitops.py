"""gitops layer: the only outlet for git commands. Whitelist + timeout + structured results; zero-push across the tool."""

from __future__ import annotations

import re
import subprocess
from pathlib import PurePosixPath
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# whitelist of allowed git subcommands (kb/arch/modules/gitops.md). push is permanently forbidden.
_ALLOWED = {
    "config", "status", "symbolic-ref", "rev-parse", "merge-base",
    "fetch", "pull", "checkout", "merge", "add", "commit", "worktree",
    "branch", "submodule", "diff", "log", "ls-files", "init", "clone",
    "remote", "show-ref", "for-each-ref", "rev-list", "update-index",
    "version",
}
_DEFAULT_TIMEOUT = 60
_NETWORK_TIMEOUT = 300  # fetch/pull/clone


class GitOpsError(Exception):
    pass


@dataclass
class GitResult:
    ok: bool
    code: int
    out: str
    err: str
    cmd: str


def git(cwd: Path, *args: str, timeout: Optional[int] = None) -> GitResult:
    if not args:
        raise GitOpsError("empty git command")
    sub = args[0]
    if sub == "push":
        raise GitOpsError("push is forbidden: subfleet never writes to remotes (zero-push discipline)")
    if sub not in _ALLOWED:
        raise GitOpsError(f"git subcommand not whitelisted: {sub}")
    if timeout is None:
        timeout = _NETWORK_TIMEOUT if sub in ("fetch", "pull", "clone") else _DEFAULT_TIMEOUT
    cmd = ["git", *args]
    try:
        p = subprocess.run(
            cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return GitResult(False, -1, "", f"timeout after {timeout}s", " ".join(cmd))
    except FileNotFoundError as e:
        raise GitOpsError(f"git unavailable: {e}") from e
    return GitResult(p.returncode == 0, p.returncode,
                     p.stdout.strip(), p.stderr.strip(), " ".join(cmd))


# ---------------------------------------------------------------------------
# read-only helpers
# ---------------------------------------------------------------------------

_VERSION_RE = re.compile(r"^git version (\d+)\.(\d+)")


def parse_git_version(s: str) -> tuple:
    """'git version 2.39.5 …' → (2, 39); raises GitOpsError on parse failure."""
    m = _VERSION_RE.match(s.strip())
    if not m:
        raise GitOpsError(f"cannot parse git version output: {s!r}")
    return (int(m.group(1)), int(m.group(2)))


def git_version(cwd: Path) -> tuple:
    r = git(cwd, "version")
    if not r.ok:
        raise GitOpsError(f"git version failed: {r.err}")
    return parse_git_version(r.out)


def gitmodules_entries(root: Path) -> dict:
    """parse .gitmodules → {name: {"path":…, "url":…, "branch":…}}.

    Parsed via `git config -f … --list`, not by hand-splitting the file format.
    """
    gm = root / ".gitmodules"
    if not gm.is_file():
        raise GitOpsError(f"missing {gm}")
    r = git(root, "config", "-f", str(gm), "--list")
    if not r.ok:
        raise GitOpsError(f"failed to parse .gitmodules: {r.err}")
    entries: dict = {}
    for line in r.out.splitlines():
        key, _, value = line.partition("=")
        if not key.startswith("submodule."):
            continue
        middle, _, attr = key[len("submodule."):].rpartition(".")
        if not middle or attr not in ("path", "url", "branch"):
            continue
        entries.setdefault(middle, {})[attr] = value
    for name, v in entries.items():
        p = v.get("path", "")
        if p and is_unsafe_relpath(p):
            raise GitOpsError(
                f"unsafe submodule path in .gitmodules ({name}): {p!r} — "
                "absolute or workspace-escaping paths are refused")
    return entries


def is_unsafe_relpath(path: str) -> bool:
    """True when a manifest/.gitmodules path could escape the workspace."""
    pp = PurePosixPath(path)
    return (not path or pp.is_absolute() or path.startswith("~")
            or ".." in pp.parts)


def is_git_repo(path: Path) -> bool:
    return (path / ".git").exists()  # directory or gitfile both count


def current_branch(repo: Path) -> str:
    """current branch name; returns empty string on detached HEAD."""
    r = git(repo, "symbolic-ref", "--short", "-q", "HEAD")
    return r.out if r.ok else ""


def head_sha(repo: Path) -> str:
    r = git(repo, "rev-parse", "HEAD")
    if not r.ok:
        raise GitOpsError(f"rev-parse HEAD failed @ {repo}: {r.err}")
    return r.out


def is_dirty(repo: Path) -> bool:
    r = git(repo, "status", "--porcelain")
    if not r.ok:
        raise GitOpsError(f"status failed @ {repo}: {r.err}")
    return bool(r.out)


def is_ancestor(repo: Path, maybe_ancestor: str, descendant: str) -> bool:
    r = git(repo, "merge-base", "--is-ancestor", maybe_ancestor, descendant)
    return r.code == 0


def err_line(r: GitResult) -> str:
    """pick the most informative line from stderr (prefer fatal:/error:, else first non-empty line)."""
    lines = [l.strip() for l in r.err.splitlines() if l.strip()]
    for l in lines:
        if l.startswith(("fatal:", "error:")):
            return l
    return lines[0] if lines else ""
