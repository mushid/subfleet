# End-to-end journey: from empty repos to a living knowledge base (journey)

> 中文文档: [zh/journey.md](zh/journey.md)
> 2026-07-12 · v1 · Status: journey settled (user-dictated), A1 form pending confirmation, K3/K4 pending design
> Architecture & decision background: kb/ (arch cards + decisions ADRs, this repo self-hosts)
> Journey verbatim (user, 2026-07-12): "provide some workspace tools, skills, and other info → define the workspace → explore the workspace's related code repos → summarize knowledge-base docs → maintain knowledge-base docs".
> This is the complete user story for a general-purpose tool: anyone — human or agent — handed a multi-repo workspace who walks these five steps ends up with a navigable, rot-resistant workspace.

## 1. Five steps × capability mapping

| # | Journey step | Capability | Status | Slice |
|---|---|---|---|---|
| 1 | Provide tools/skills/info | Agent entry point: AGENTS.md entry section (subfleet command family + kb routing pointer + manifest location) | ✅ A1a (kb init maintains a marker block) | Landed |
| 2 | Define the workspace | `repo init` (manifest skeleton) → human fills purpose/layer → `repo drift` validation (incl. NESTED) | ✅ G1+P1 | Landed |
| 3 | Explore related code repos | B0 inventory + B1 L0 (`kb map`) + surveyor agent fan-out repo survey | Half: `kb map` ✅, surveyor pilot pending | K3 |
| 4 | Summarize knowledge-base docs | B2 draft anchored L1 cards + B3 legacy distillation (merge cards / ADR / tombstone) + B4 human review | Half: BOOTSTRAP.md manual ships with init ✅, pilot pending | K3 |
| 5 | Maintain knowledge-base docs | kb lint (six rules) + kb drift (anchor liveness) + kb gate (write gate, dual-mode, [gate.md](gate.md)) | ✅ machine side (waiver registry deferred) | Landed |

The split between the tool side and the agent side (kb/decisions/0004): **the Python CLI does only the machine-decidable part**
(collector, lint, drift, gate); exploration and summarization are performed by agents following prompt/skill assets,
and those assets ship with the repo — the tool embeds no LLM calls and stays stdlib-only.

## 2. A1: agent entry point (2026-07-12 confirmed A1a goes first, in progress)

- **A1a AGENTS.md compatibility section** (delivered in this slice): `kb init` maintains a marker block inside the root AGENTS.md,
  adopting the de-facto standard (landscape §4), and never touches user content outside the block.
  - Markers: `<!-- subfleet:begin -->` … `<!-- subfleet:end -->`; upsert semantics — no file →
    build the whole thing; file exists but no block → append at the tail; block present → replace in place; content identical → skip (idempotent).
  - Content is generated dynamically: kb routing entry (honors `--dir`) + command cheatsheet + global discipline; the manifest line
    is emitted only when `manifest/repos.yaml` exists (after P2, kb can run in a plain single repo, which has no
    manifest concept).
  - Preview/`--apply` discipline unchanged; AGENTS.md is a user file, so upsert happens only inside the marker block.
- **A1b → A2 agent asset layer** (2026-07-12 landed): `subfleet agent init` installs
  kb-surveyor (agent) / kb-bootstrap, kb-audit (skills) / gate pre-commit hook script;
  the scoring rule and asset content are detailed in [agent-assets.md](agent-assets.md).

## 3. K3 / K4 (landed, each with its own detailed design)

- K3 explore & summarize: [bootstrap.md](bootstrap.md) (kb map L0 regeneration + BOOTSTRAP manual).
- K4 maintenance gate: [gate.md](gate.md) (dual-mode write check; deferred items such as the waiver registry are in its §2).
