"""manifest layer: workspace root location + fail-closed parse/validation of manifest/repos.yaml.

The parser is a restricted YAML subset (fail-closed parsing approach borrowed from
an internal tool, reimplemented independently):
- Supported: full-line comments, blank lines, `key: value` scalars, `key:` opening
  a nested block, block-style lists (scalar items / map items), two inline special
  cases `{}` / `[]` (used by children_overrides in the real repos.yaml).
- Rejected (fail-closed, raises ManifestError on sight): tab indentation, flow style
  (non-empty `{...}` / `[...]` forms), anchors/aliases (& *), multiline scalars
  (| >), a `key:` with neither value nor child block.
- Inline comments unsupported: values kept verbatim (repos.yaml uses no inline comments).
"""

from __future__ import annotations

import os
import re

from .gitops import is_unsafe_relpath
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

WORKSPACE_MARKERS = (".gitmodules", "manifest/repos.yaml")
MANIFEST_RELPATH = "manifest/repos.yaml"

_INT_RE = re.compile(r"^-?\d+$")


class ManifestError(Exception):
    """manifest parse/validation error (→ exit 2)."""

    def __init__(self, msg: str, line: Optional[int] = None):
        self.line = line
        super().__init__(f"line {line}: {msg}" if line else msg)


class WorkspaceNotFound(Exception):
    """workspace root not found (→ exit 2)."""


# ---------------------------------------------------------------------------
# workspace root location (kb/arch/modules/manifest.md: explicit --root → SUBFLEET_ROOT → dual-marker upward search from cwd)
# ---------------------------------------------------------------------------

def _has_markers(path: Path) -> bool:
    return all((path / m).exists() for m in WORKSPACE_MARKERS)


def find_workspace_root(explicit: Optional[str] = None) -> Path:
    if explicit:
        p = Path(explicit).resolve()
        if not _has_markers(p):
            raise WorkspaceNotFound(
                f"--root {p} is not a workspace root (missing {' or '.join(WORKSPACE_MARKERS)})")
        return p
    env = os.environ.get("SUBFLEET_ROOT")
    if env:
        p = Path(env).resolve()
        if not _has_markers(p):
            raise WorkspaceNotFound(
                f"SUBFLEET_ROOT={p} is not a workspace root (missing {' or '.join(WORKSPACE_MARKERS)})")
        return p
    cur = Path.cwd().resolve()
    for cand in (cur, *cur.parents):
        if _has_markers(cand):
            return cand
    raise WorkspaceNotFound(
        f"no directory containing both {' and '.join(WORKSPACE_MARKERS)} found walking up from {cur}; "
        "use --root or SUBFLEET_ROOT")


def find_kb_root(explicit: Optional[str] = None) -> Path:
    """root location for the kb command family (kb/arch/modules/manifest.md): federation workspace first, plain git repo as fallback.

    Difference from find_workspace_root: --root / SUBFLEET_ROOT relaxed to any
    existing directory (kb does not depend on the manifest); without an explicit
    value, first search up by the dual markers (a federation kb lives at the
    workspace root, so running inside a sub-repo still resolves there), then fall
    back to the git repo root containing cwd.
    """
    if explicit:
        p = Path(explicit).resolve()
        if not p.is_dir():
            raise WorkspaceNotFound(f"--root {p} is not an existing directory")
        return p
    env = os.environ.get("SUBFLEET_ROOT")
    if env:
        p = Path(env).resolve()
        if not p.is_dir():
            raise WorkspaceNotFound(f"SUBFLEET_ROOT={p} is not an existing directory")
        return p
    cur = Path.cwd().resolve()
    for cand in (cur, *cur.parents):
        if _has_markers(cand):
            return cand
    from .gitops import GitOpsError, git   # intra-domain reference, no cycle (gitops does not depend on this module)
    try:
        r = git(cur, "rev-parse", "--show-toplevel")
    except GitOpsError as e:
        raise WorkspaceNotFound(str(e)) from e
    if r.ok and r.out:
        return Path(r.out).resolve()
    raise WorkspaceNotFound(
        f"no workspace markers walking up from {cur}, and not inside a git repo; use --root")


# ---------------------------------------------------------------------------
# restricted YAML subset parsing
# ---------------------------------------------------------------------------

def _scalar(value: str, lineno: int) -> Any:
    v = value.strip()
    if v == "{}":
        return {}
    if v == "[]":
        return []
    if v and v[0] in "{[&*|>":
        raise ManifestError(f"unsupported construct (flow/anchor/multiline scalar): {v!r}", lineno)
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if v == "true":
        return True
    if v == "false":
        return False
    if _INT_RE.match(v):
        return int(v)
    return v


def parse_restricted_yaml(text: str) -> dict:
    lines: list[tuple[int, int, str]] = []  # (lineno, indent, content)
    for lineno, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        head = raw[: len(raw) - len(raw.lstrip())]
        if "\t" in head:
            raise ManifestError("tab in indentation", lineno)
        lines.append((lineno, len(head), stripped))
    if not lines:
        return {}

    pos = 0

    def parse_block(parent_indent: int) -> Any:
        nonlocal pos
        blk_indent = lines[pos][1]
        if blk_indent <= parent_indent:
            raise ManifestError("expected nested block but indentation did not increase", lines[pos][0])
        is_list = lines[pos][2].startswith("- ") or lines[pos][2] == "-"
        return _parse_list(blk_indent) if is_list else _parse_map(blk_indent)

    def _parse_map(blk_indent: int) -> dict:
        nonlocal pos
        out: dict = {}
        while pos < len(lines):
            lineno, indent, content = lines[pos]
            if indent < blk_indent:
                break
            if indent > blk_indent:
                raise ManifestError("unexpected indentation increase", lineno)
            if content.startswith("- "):
                raise ManifestError("list item inside map block", lineno)
            if ":" not in content:
                raise ManifestError(f"expected 'key: value' or 'key:': {content!r}", lineno)
            key, _, rest = content.partition(":")
            key = _scalar(key, lineno)
            if not isinstance(key, str):
                key = str(key)
            if key in out:
                raise ManifestError(f"duplicate key: {key}", lineno)
            rest = rest.strip()
            pos += 1
            if rest:
                out[key] = _scalar(rest, lineno)
            else:
                if pos >= len(lines) or lines[pos][1] <= blk_indent:
                    raise ManifestError(f"key {key!r} has neither value nor nested block", lineno)
                out[key] = parse_block(blk_indent)
        return out

    def _parse_list(blk_indent: int) -> list:
        nonlocal pos
        out: list = []
        while pos < len(lines):
            lineno, indent, content = lines[pos]
            if indent < blk_indent:
                break
            if indent > blk_indent:
                raise ManifestError("unexpected indentation increase", lineno)
            if not (content.startswith("- ") or content == "-"):
                break  # non-list item at the same indent → hand back to the caller (which errors on the structure mismatch)
            body = content[2:].strip() if content.startswith("- ") else ""
            pos += 1
            if not body:
                raise ManifestError("empty list item", lineno)
            if ":" in body:
                # map item: first key/value inlined after '- ', continuation indent = blk_indent + 2
                key, _, rest = body.partition(":")
                item: dict = {}
                rest = rest.strip()
                if not rest:
                    raise ManifestError(f"list item first key {key!r} missing value", lineno)
                item[key.strip()] = _scalar(rest, lineno)
                item_indent = None
                while pos < len(lines):
                    l2, i2, c2 = lines[pos]
                    if i2 <= blk_indent:
                        break
                    if item_indent is None:
                        item_indent = i2
                    if i2 != item_indent:
                        raise ManifestError("inconsistent continuation indent in list item", l2)
                    if c2.startswith("- "):
                        raise ManifestError("nested list inside list item unsupported (use key: block)", l2)
                    if ":" not in c2:
                        raise ManifestError(f"expected 'key: value': {c2!r}", l2)
                    k2, _, r2 = c2.partition(":")
                    k2 = k2.strip()
                    if k2 in item:
                        raise ManifestError(f"duplicate key: {k2}", l2)
                    r2 = r2.strip()
                    pos += 1
                    if r2:
                        item[k2] = _scalar(r2, l2)
                    else:
                        if pos >= len(lines) or lines[pos][1] <= item_indent:
                            raise ManifestError(f"key {k2!r} has neither value nor nested block", l2)
                        item[k2] = parse_block(item_indent)
                out.append(item)
            else:
                out.append(_scalar(body, lineno))
        return out

    first_indent = lines[0][1]
    if lines[0][2].startswith("- "):
        result: Any = _parse_list(first_indent)
    else:
        result = _parse_map(first_indent)
    if pos != len(lines):
        raise ManifestError("unconsumed content (indentation structure mismatch)", lines[pos][0])
    if not isinstance(result, dict):
        raise ManifestError("manifest top level must be a map")
    return result


# ---------------------------------------------------------------------------
# data model and validation
# ---------------------------------------------------------------------------

@dataclass
class RepoEntry:
    name: str
    local_path: str
    purpose: str = ""
    workspace: str = ""
    git_url: str = ""
    branch: str = ""
    layer: str = ""
    deployable: bool = False
    aggregate: bool = False
    entry: str = ""                       # subfleet increment: agent entry document
    routing: dict = field(default_factory=dict)   # subfleet increment: routing hints
    docs: dict = field(default_factory=dict)      # subfleet increment: knowledge card links
    extra: dict = field(default_factory=dict)     # unknown fields kept verbatim (forward compat)


_KNOWN_REPO_KEYS = {
    "name", "local_path", "purpose", "workspace", "git_url", "branch",
    "layer", "deployable", "aggregate", "entry", "routing", "docs",
}


@dataclass
class Manifest:
    root: Path
    system_name: str = ""
    layer_order: list = field(default_factory=list)   # subfleet increment, optional
    workspaces: list = field(default_factory=list)
    repos: list = field(default_factory=list)          # list[RepoEntry]
    raw: dict = field(default_factory=dict)            # full raw data (incl. track_policy etc.)
    warnings: list = field(default_factory=list)

    def by_path(self) -> dict:
        return {r.local_path: r for r in self.repos}


def load_manifest(root: Path) -> Manifest:
    mpath = root / MANIFEST_RELPATH
    if not mpath.is_file():
        raise ManifestError(f"missing {MANIFEST_RELPATH}")
    data = parse_restricted_yaml(mpath.read_text(encoding="utf-8"))

    repos_raw = data.get("repositories")
    if not isinstance(repos_raw, list) or not repos_raw:
        raise ManifestError("repositories must be a non-empty list")

    m = Manifest(
        root=root,
        system_name=str(data.get("system_name", "")),
        layer_order=list(data.get("layer_order", []) or []),
        workspaces=list(data.get("workspaces", []) or []),
        raw=data,
    )

    seen_names: set = set()
    seen_paths: set = set()
    for i, item in enumerate(repos_raw):
        if not isinstance(item, dict):
            raise ManifestError(f"repositories[{i}] is not a map")
        name = item.get("name")
        local_path = item.get("local_path")
        if not name or not local_path:
            raise ManifestError(f"repositories[{i}] missing name or local_path")
        if name in seen_names:
            raise ManifestError(f"duplicate repo name: {name}")
        if local_path in seen_paths:
            raise ManifestError(f"duplicate local_path: {local_path}")
        if is_unsafe_relpath(str(local_path)):
            raise ManifestError(
                f"unsafe local_path: {local_path!r} — absolute or "
                "workspace-escaping paths are refused")
        seen_names.add(name)
        seen_paths.add(local_path)
        entry = RepoEntry(
            name=str(name),
            local_path=str(local_path),
            purpose=str(item.get("purpose", "")),
            workspace=str(item.get("workspace", "")),
            git_url=str(item.get("git_url", "")),
            branch=str(item.get("branch", "")),
            layer=str(item.get("layer", "")),
            deployable=bool(item.get("deployable", False)),
            aggregate=bool(item.get("aggregate", False)),
            entry=str(item.get("entry", "")),
            routing=dict(item.get("routing", {}) or {}),
            docs=dict(item.get("docs", {}) or {}),
            extra={k: v for k, v in item.items() if k not in _KNOWN_REPO_KEYS},
        )
        if m.layer_order and entry.layer and entry.layer not in m.layer_order:
            m.warnings.append(
                f"{entry.name}: layer {entry.layer!r} not in layer_order (merges last)")
        m.repos.append(entry)
    return m


def declared_branch(gitmodules: dict, manifest, path: str) -> str:
    """Single source for a repo's declared branch (used by task/merge, which
    need a concrete target): .gitmodules -> manifest entry -> the manifest's
    branch_policy.default_branch -> "master". sync deliberately does NOT use
    the final fallback (its NO-BRANCH tag is a decision-tree outcome).
    """
    for v in gitmodules.values():
        if v.get("path") == path and v.get("branch"):
            return v["branch"]
    mf = manifest.by_path().get(path) if manifest else None
    if mf and mf.branch:
        return mf.branch
    default = ""
    if manifest:
        default = str((manifest.raw.get("branch_policy") or {}).get(
            "default_branch", ""))
    return default or "master"
