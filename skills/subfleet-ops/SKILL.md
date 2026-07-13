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
