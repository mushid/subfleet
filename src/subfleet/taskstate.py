"""task registry (.subfleet/tasks/<id>.yaml) read/write. Local state, not committed
to git (written to .git/info/exclude, never touches the user's tracked .gitignore)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .manifest import ManifestError, parse_restricted_yaml


class TaskStateError(Exception):
    pass


@dataclass
class TaskRepo:
    name: str
    path: str
    baseline: str = ""   # gitlink sha recorded by the parent at start (falls back to sub-repo HEAD)


@dataclass
class TaskRecord:
    id: str
    branch: str
    mode: str = "worktree"          # worktree | checkout
    status: str = "active"          # active | finished
    created: str = ""
    repos: list = field(default_factory=list)   # list[TaskRepo]

    def repo_paths(self) -> list:
        return [r.path for r in self.repos]


def _tasks_dir(root: Path) -> Path:
    return root / ".subfleet" / "tasks"


def worktree_dir(root: Path, task_id: str) -> Path:
    return root / ".subfleet" / "worktrees" / task_id


def ensure_excluded(root: Path) -> None:
    """write .subfleet/ into the parent's .git/info/exclude (idempotent; local-only, not committed)."""
    info = root / ".git" / "info"
    if not info.is_dir():   # rare shapes where .git is a gitfile (parent is itself a submodule): skip
        return
    exclude = info / "exclude"
    line = ".subfleet/"
    existing = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
    if line not in existing.splitlines():
        exclude.write_text(existing.rstrip("\n") + ("\n" if existing else "")
                           + line + "\n", encoding="utf-8")


def task_file(root: Path, task_id: str) -> Path:
    return _tasks_dir(root) / f"{task_id}.yaml"


def load_task(root: Path, task_id: str) -> TaskRecord:
    f = task_file(root, task_id)
    if not f.is_file():
        raise TaskStateError(f"task {task_id} not found ({f})")
    try:
        data = parse_restricted_yaml(f.read_text(encoding="utf-8"))
    except ManifestError as e:
        raise TaskStateError(f"corrupt task file: {e}") from e
    repos = [TaskRepo(name=str(r.get("name", "")), path=str(r.get("path", "")),
                      baseline=str(r.get("baseline", "")))
             for r in data.get("repos", [])]
    return TaskRecord(id=str(data.get("id", task_id)),
                      branch=str(data.get("branch", "")),
                      mode=str(data.get("mode", "worktree")),
                      status=str(data.get("status", "active")),
                      created=str(data.get("created", "")),
                      repos=repos)


def save_task(root: Path, rec: TaskRecord) -> Path:
    d = _tasks_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    ensure_excluded(root)
    lines = [
        f"id: {rec.id}",
        f"branch: {rec.branch}",
        f"mode: {rec.mode}",
        f"status: {rec.status}",
        f"created: {rec.created or datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
        "repos:",
    ]
    for r in rec.repos:
        lines += [f"  - name: {r.name}",
                  f"    path: {r.path}",
                  f"    baseline: {r.baseline}"]
    f = task_file(root, rec.id)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f


def list_tasks(root: Path) -> list:
    d = _tasks_dir(root)
    if not d.is_dir():
        return []
    out = []
    for f in sorted(d.glob("*.yaml")):
        try:
            out.append(load_task(root, f.stem))
        except TaskStateError:
            continue
    return out
