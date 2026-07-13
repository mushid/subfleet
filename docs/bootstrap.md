# K3: knowledge-base bootstrap — explore & summarize (bootstrap)

> 中文文档: [zh/bootstrap.md](zh/bootstrap.md)
> 2026-07-12 · v1 · Status: implemented (machine side kb map + BOOTSTRAP.md ships with kb init);
> surveyor prompt effectiveness pending pilot iteration in a real workspace
> Upstream: [journey.md](journey.md) steps 3 & 4 · split-of-labor decision kb/decisions/0004
> Maps to the journey: "explore the workspace's related code repos → summarize knowledge-base docs".

## 1. Split-of-labor rule (follows journey.md §1)

- **The Python CLI does only the machine-decidable part**: L0 regeneration (`kb map`), structural validation (lint), anchor liveness
  (drift). stdlib-only, embeds no LLM calls.
- **Exploration and summarization are the agent's job**: performed by following the `kb/BOOTSTRAP.md` operations manual that ships with the repo
  (surveyor fan-out drafts anchored cards → legacy distillation → human review). The tool provides assets and acceptance checkers,
  not an orchestrator.

## 2. Machine side: `subfleet kb map` (L0 regeneration)

```
subfleet kb map [--apply] [--depth N] [--root <path>] [--dir <kb>]
```

- Outputs (all land in `kb/map/`, carry a `generated` header, **fully overwritten on regeneration** — this is
  the machine end of "whatever the machine can regenerate is never hand-written"):
  - `repos.md`: manifest projection table (name/purpose/layer/workspace/entry).
    A plain single repo (no manifest) skips this file.
  - `tree.md`: directory tree. Federation = two levels under each manifest repo root (default `--depth 2`);
    plain single repo = two levels under the repo root. Ignores `.git`/`.subfleet`/hidden dirs and the kb dir itself.
- Idempotent: same input, same output; a rerun produces no diff. Preview by default / `--apply` writes to disk.
- Root detection follows P2's `find_kb_root` (federation first, single repo as fallback).
- What it does not do: api-inventory / db-schema and other language-specific inventories — language neutrality is a red line;
  such deep L0 is optionally supplemented by external engines like graphify/deepwiki-open, whose outputs also land in `map/`.

## 3. Agent side: `kb/BOOTSTRAP.md` (operations manual shipped with kb init)

`kb init` newly generates `kb/BOOTSTRAP.md` (skipped if it already exists, user-editable), whose content = the B0–B4 steps
+ a surveyor prompt template:

- **B0 inventory**: read manifest/repos.md, confirm the repo list and grouping; fill in `purpose` for any repo missing it first.
- **B1 L0**: run `subfleet kb map --apply`; optional external-engine outputs land in `map/`.
- **B2 draft** (surveyor fan-out, one agent per repo/module): key points of the prompt template —
  write only facts read from the code; every code assertion must carry a `⚓path[:symbol]` anchor; produce
  `status: draft` cards + a mandatory `read_when`; body ≤150 lines, split the card if over; write anything uncertain onto
  a "pending human review" list, do not fabricate.
- **B3 distillation**: triage each legacy doc into three — still true → merge into a card and add anchors / decision →
  new ADR under `decisions/` / stale → in-place tombstone pointer.
- **B4 human review**: review only judgment calls (how boundaries are drawn, read_when wording); facts are self-proven by anchors;
  after review flip `draft → active` and register in INDEX.md.
- **Acceptance**: `subfleet kb lint` + `subfleet kb drift` both zero warnings, INDEX routing covers all active cards.

## 4. Acceptance (this slice, machine-decidable)

- Sandbox: after `kb map --apply`, `repos.md` row count = number of manifest repos; a rerun produces no diff (idempotent);
  a plain single repo has no `repos.md`, only `tree.md`.
- `kb init` produces `BOOTSTRAP.md`, and lint/drift are unaffected by map/ (map is not a card).

## 5. Open items (not blocking implementation)

1. Surveyor prompt effectiveness (draft quality) must be iterated after a pilot in a real workspace — the template ships with
   kb init first, its content version evolving with the card format.
2. The `--depth` ceiling and the output volume of very large repos (tens of thousands of directories) — observe at the default 2 first.
3. The relationship between A1b (.claude/skills template) and BOOTSTRAP.md: BOOTSTRAP.md is the single source of content,
   the skill is only a thin-shell pointer — decide whether a shell is needed after the K3 pilot.
