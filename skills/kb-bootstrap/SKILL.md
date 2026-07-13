---
name: kb-bootstrap
description: Build a product knowledge base from scratch — B0 inventory, B1 L0 regeneration, B2 fan out kb-surveyor drafting, B3 distill legacy docs, B4 organize human review. Use when the user wants to initialize or rebuild a knowledge base for a workspace.
---

Engine check (once per session): run `python3 -m subfleet --version`; if it
fails, install the engine with `pip install subfleet` (PyPI, once published)
or `pip install git+https://github.com/mushid/subfleet` (stdlib-only, no deps).

Follow kb/BOOTSTRAP.md (single source) for B0-B4; this skill is the orchestration
summary:

1. **B0 inventory**: read `manifest/repos.yaml` (federation) or the repo root
   layout (single repo); ask the user to fill missing `purpose` fields first.
   If kb/ is missing, run `python3 -m subfleet kb init --apply`.
2. **B1 L0**: `python3 -m subfleet kb map --apply`.
3. **B2 drafting**: fan out `kb-surveyor` subagents in parallel, one per
   repo/module (non-overlapping scopes); collect their "needs human review" lists.
   Cards are written in the workspace's working language (match `kb init --lang`
   and existing cards).
4. **B3 distillation**: classify each legacy doc three ways — still true -> merge
   into a card with anchors / decision -> new ADR under `decisions/` (MADR,
   append-only) / stale -> tombstone pointer in place.
5. **B4 human review**: present draft cards and review lists to the user.
   **Only human-reviewed cards go `draft -> active`** and get registered in
   INDEX.md — never finalize on the user's behalf.

Acceptance: `python3 -m subfleet kb lint` and `kb drift` both report zero
findings; INDEX covers all active cards.
