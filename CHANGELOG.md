# Changelog

## v0.12.0 — initial public release

- `subfleet repo`: safe operations for git submodule federations — `init`
  (manifest bootstrap), `status`/`drift` (health, incl. NESTED detection),
  `sync` (safe update + detached-HEAD repair + gitlink bumps), `task`
  (branch groups + worktree isolation), `merge` (topological, idempotent
  resume, requires git ≥ 2.34).
- `subfleet kb`: anchored markdown knowledge base for any git repo — `init`,
  `map` (L0 regeneration), `lint`, `drift` (anchor liveness), `gate`
  (write gate for anchored files).
- Ships as a Claude Code plugin (skills/agents/hooks auto-discovered);
  `subfleet agent init` installs workspace-local assets for other harnesses.
- Security: manifest/.gitmodules paths are refused if absolute, `~`, or
  workspace-escaping; the whole tool never pushes.
