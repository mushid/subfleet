# subfleet

**Safe, agent-driven operations for git submodule federations** — and an
anchored, anti-rot markdown knowledge base that works in any repo.
Built for agent CLIs (Claude Code, Codex CLI): skills drive, a stdlib-only
Python engine executes. [中文文档 →](README.zh-CN.md)

## The problem

You have a parent repo pinning 10+ child repos by gitlink. Now every change is
a chore with sharp edges:

- `git submodule update` leaves children on **detached HEADs**; commits made
  there quietly go missing.
- One feature touching 3 repos means 3 commits **plus** a parent gitlink bump —
  someone always forgets the bump.
- Cross-repo merges must land in dependency order, and a half-done merge is
  hard to resume safely.
- And your architecture docs / CLAUDE.md describe last quarter's code.

## See it

```console
$ subfleet repo status          # read-only, no fetch
=== repo status @ ~/work/acme-ws ===
  [REPO] modules/core   [modules] master
  [REPO] modules/svc-a  [modules] (detached)
  [REPO] modules/svc-b  [modules] master (uncommitted changes)

$ subfleet repo sync --repair   # everything previews first
=== repo sync (preview) @ ~/work/acme-ws ===
  [WOULD-UPDATE] modules/core   behind 1; ff pull
  [WOULD-REPAIR] modules/svc-a  checkout master + ff pull
  [DIRTY       ] modules/svc-b  uncommitted changes in worktree

$ subfleet repo sync --repair --apply   # only now does anything change
```

Real output (paths shortened). Nothing is written without `--apply`, and the
tool **never pushes**.

## Install

**Claude Code** — this repo is a plugin; skills, agents and hooks load
automatically, the engine comes bundled:

```
/plugin marketplace add https://github.com/mushid/subfleet
/plugin install subfleet@subfleet
```

**Codex CLI / other harnesses / plain shell**:

```bash
pip install git+https://github.com/mushid/subfleet   # engine, stdlib-only
subfleet agent init --apply    # workspace-local skills/agents/hook + AGENTS.md entry
```

## Then just talk to your agent

| You say | What happens |
|---|---|
| "check my workspace health" | `subfleet-ops` runs `status` + `drift` (read-only) |
| "update all repos safely" | `sync` preview → shows you the plan → `--apply` on confirm |
| "start a cross-repo task for REQ-42" | task branch group + isolated worktrees per repo |
| "merge and finish REQ-42" | topological merge, conflict stop-and-resume, gitlink close-out |
| "bootstrap a knowledge base here" | `kb-bootstrap` fans out surveyor agents, you review drafts |
| "audit the kb" | `kb-audit` re-derives every card claim from the code |

Skills are plain markdown — any agent harness can read them; Codex CLI enters
via the AGENTS.md block that `kb init` maintains. Division of labor: what a
machine can judge lives in the CLI; judgment ships as agent assets
(kb/decisions/0004–0006).

## The knowledge-base half (works in any repo)

Cards are markdown with **anchors** pinning every claim to code:

```markdown
- Scan scheduling lives in the scheduler module ⚓`svc-a/src/ScanScheduleService.java`
```

- `kb drift` — is every anchored file/symbol still there? (CI-friendly)
- `kb gate --staged` — you changed an anchored file; did you update its card?
- `kb lint` — structure rules (unique ids, routing entry, 150-line cap)
- What machines can't judge (is the *description* still true?) goes to the
  `kb-audit` agent skill and human review — stated honestly, not oversold.

This repo's own `kb/` is built this way, with subfleet itself.

Language: generated artifacts (kb skeleton, BOOTSTRAP manual, AGENTS block —
and this repo's own kb) default to **Chinese**, the project's primary audience;
`kb init --lang en` switches. The GitHub-facing surface (this README, CLI
output, code, community files) stays English.

## Safety guarantees

1. **Preview by default** — every write command is inert without `--apply`.
2. **Zero push** — the engine cannot write to remotes, ever.
3. **Fail-closed parsing** — an unrecognized manifest construct exits 2 rather
   than half-running.
4. **No workspace escape** — absolute / `~` / `..` paths in manifests or
   .gitmodules are refused.
5. Destructive steps double-check: `task finish` refuses until branches are
   merged; `merge` requires git ≥ 2.34 (merge-ort) and says so plainly.

## CLI reference (the engine under the skills)

Python ≥ 3.9, zero dependencies; git ≥ 2.20 (`repo merge` needs ≥ 2.34).
Exit codes and `--json` are agent/CI friendly.

```bash
subfleet repo init [--apply]        # adopt: .gitmodules -> manifest skeleton
subfleet repo status                # cross-repo glance (read-only, no fetch)
subfleet repo drift                 # manifest vs reality (incl. nested-submodule detection)
subfleet repo sync [--repair] [--bump] [--apply]
subfleet repo task start T-1 --repos a,b [--checkout] --apply
subfleet repo task status|commit|finish T-1
subfleet repo merge T-1 [--into master] --apply

subfleet kb init --apply            # kb skeleton + AGENTS.md entry + BOOTSTRAP manual
subfleet kb map --apply             # regenerate L0 (manifest projection + tree)
subfleet kb lint / kb drift         # structure rules / anchor liveness
subfleet kb gate --staged [--gate]  # write gate for anchored files

subfleet agent init --apply         # install agent assets into a workspace

python3 -m unittest discover -s tests -t .    # test suite (offline, git sandboxes)
```

## When (not) to use it

| Your situation | Reach for |
|---|---|
| Existing submodule federation (10+ children) you cannot migrate | **subfleet repo** |
| Multi-repo via worktrees, no gitlink pinning needed | [git-worktree-superproject](https://github.com/timblaktu/git-worktree-superproject) |
| Free to restructure into one history | a monorepo |
| Any repo whose docs rot | **subfleet kb** (independent of the repo module) |

subfleet is not a general git-workflow replacement — it is a safety layer for
teams already committed to submodule federations, plus an anti-rot kb.

## Repo layout & docs

```
skills/ agents/ hooks/   what an agent can do (auto-discovered as a plugin)
kb/                      what an agent should know — anchored cards + ADRs
docs/ (+zh/)             design docs        src/subfleet/   the engine
```

Design docs: [journey](docs/journey.md) · [bootstrap](docs/bootstrap.md) ·
[gate](docs/gate.md) · [agent assets](docs/agent-assets.md). Architecture &
decisions: [kb/INDEX.md](kb/INDEX.md). First proving ground: an enterprise
Java federation (30+ children, formerly 3 levels deep); generality held by git
sandbox tests and this repo's self-bootstrapped kb. License: MIT.
