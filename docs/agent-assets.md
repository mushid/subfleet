# A2: agent asset layer — skill / agent / hook (agent-assets)

> 中文文档: [zh/agent-assets.md](zh/agent-assets.md)
> 2026-07-12 · v1 · Status: implemented in this slice (`subfleet agent init` installer + three assets and one hook)
> Upstream: [journey.md](journey.md) split-of-labor rule · [bootstrap.md](bootstrap.md) (single source of content) ·
> [gate.md](gate.md) (the gate the hook consumes)
> User instruction (2026-07-12): "wrap the parts that need AI capability into skills/agents/hooks, use scripts for the rest".

## 1. Scoring: which work goes to whom

| Work | AI judgment? | Form |
|---|---|---|
| L0 regen / lint / drift / gate / sync / merge… | No, machine-decidable | CLI (existing) |
| Survey a repo and draft anchored cards (B2) | Yes | **agent** `kb-surveyor` (can fan out) |
| bootstrap orchestration (B0–B4) | Yes (incl. dispatch / organizing human review) | **skill** `kb-bootstrap` |
| Semantic audit (anchor alive, description mismatched — outside drift's honest boundary) | Yes | **skill** `kb-audit` |
| repo-domain operation flows (the driver's seat for update/open-task/merge) | Yes (preview interpretation / confirmation organizing) | **skill** `subfleet-ops` |
| Trigger the gate at commit time | No, a mechanical hook | **hook** script → calls `kb gate --staged --gate` |

## 2. Installer: `subfleet agent init [--apply]`

A new `agent` domain (future route/onboard navigation also belongs here). Installs into the workspace root:

```
.claude/agents/kb-surveyor.md            # repo-survey drafting subagent (single-source constraint = BOOTSTRAP.md B2)
.claude/skills/kb-bootstrap/SKILL.md     # B0–B4 orchestration: map → surveyor fan-out → distill → human review
.claude/skills/kb-audit/SKILL.md         # periodic semantic audit: re-derive assertions along anchors, emit a debt table, no unilateral card edits
.claude/skills/subfleet-ops/SKILL.md     # repo-domain operation flows: status/sync/task/merge, preview → confirm → apply
.claude/subfleet/kb-gate-precommit.sh    # git pre-commit sample (user installs it via ln -s themselves)
```

- Idempotent SKIP-EXISTS (an installed asset belongs to the user, editable, not overwritten); preview/`--apply` discipline unchanged.
- Root detection follows `find_kb_root` (federation first, single repo as fallback).
- Asset content ships with the package as string constants (following the kb/cmd_init.py template precedent, avoiding the
  package-data packaging pitfall).
- The hook is not installed for the user: `.git/hooks` and Claude Code settings.json are both user territory, so we provide the script +
  wiring instructions (including a PreToolUse snippet) and do not write the config for them.

## 2.5 Cross-host strategy (kb/decisions/0005)

Skills/agents are the steering wheel, the CLI is the drivetrain — the tool is used inside agent-CLI hosts like Claude Code / Codex CLI,
the scripts are not the primary interface. Cross-host works via three layers: the `.claude/` layout is loaded natively by Claude Code;
SKILL.md itself is plain markdown that any agent can read; the AGENTS.md marker block (consumed natively by hosts like Codex CLI)
carries a built-in playbook pointer that routes other hosts to the same set of skills too. A new capability's definition of done
includes skill coverage (or an explicit waiver stating why it is purely mechanical).

## 3. Asset content highlights

- **kb-surveyor** (agent): input = repo/module path + kb dir; five hard constraints (write only facts that were
  read / every assertion must carry a ⚓ anchor / emit draft cards / write read_when as a routing condition / ≤150 lines, split the card);
  output = draft cards + a "pending human review" list; tool surface Read/Grep/Glob/Bash (read-only) + Write
  (kb cards only).
- **kb-bootstrap** (skill): B0 inventory → B1 `subfleet kb map --apply` → B2 dispatch kb-surveyor in parallel per repo/module
  → B3 distillation triage (merge card / ADR / tombstone) → B4 organize human review (draft→active +
  INDEX registration); acceptance = lint + drift both zero warnings.
- **kb-audit** (skill): for each active card, re-derive every assertion along its anchors → triage into still-true / drifted / dead
  → emit a debt table and a suggested diff; **no unilateral card edits** (judgment belongs to humans).
- **kb-gate-precommit.sh**: `exec python3 -m subfleet kb gate --staged --gate`.

## 4. Acceptance (machine-decidable)

Preview does not write to disk; after apply all four files are present, and an idempotent rerun is all SKIP; SKILL.md/agents carry
name/description frontmatter; the hook script has the executable bit. After install, asset content does not conflict with the BOOTSTRAP.md
constraints (the same single source).

## 5. Deferred

Iterate prompt effectiveness after the pilot; route/onboard (task→repo routing, session context pack) enters the `agent` domain
in a second phase; automatic wiring of Claude Code hooks (settings marker block) to be revisited once conventions like update-config become clear.
