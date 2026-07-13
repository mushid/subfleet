# K4: maintenance gate — write check over the anchor coverage domain (gate)

> 中文文档: [zh/gate.md](zh/gate.md)
> 2026-07-12 · v1 · Status: implemented in this slice (gate core); waiver registry and federation task hook deferred
> Upstream: [journey.md](journey.md) step 5
> Maps to the journey: the write side of "maintain knowledge-base docs" — lint/drift handle rot in the existing stock, gate handles missed updates on increments.

## 1. Design

```
subfleet kb gate (--paths a,b,c | --staged) [--gate] [--root <path>] [--dir <kb>]
```

- **Change-set collection**: `--paths` (root-relative paths, comma-separated) is supplied by the caller — under federation, collecting the cross-repo
  diff belongs to the orchestrator (to be wired into the task finish hook later), while the gate core stays a pure set decision;
  `--staged` is a single-repo convenience (`git diff --cached --name-only`; under federation it only looks at the root repo's staging area).
- **Decision (pure set logic, machine-decidable)**: scan the anchors of draft + active cards —
  anchor path ∈ change set AND the card file itself ∉ change set → `STALE-CARD` (card, matched anchor, changed file).
  A card changed together with the code = duty done, let it pass; superseded cards do not participate.
- **Dual mode**: default is **reminder** — report the debt table, exit 0; `--gate` is a **hard gate** —
  exit 1 if there is any debt. Hooking it onto pre-commit / CI / the archive flow is the user's choice of attachment point.
- **Honest boundary**: the gate proves "the card did not move when an anchored file was changed", but cannot prove "the card content was changed correctly" —
  semantic audit still relies on a periodic agent (kb-audit, see [agent-assets.md](agent-assets.md)).

## 2. Not doing (deferred)

1. Explicit waiver registry (`--waive <reason>` persisted + waiver-rate metric) — wait for the K3 pilot to surface real waiver scenarios.
2. Directory-level coverage domain (whether anchor `a/b.py` covers the whole `a/` directory) — v1 only judges exact anchor-file hits.
3. L0 regeneration hook (post-commit runs `kb map --apply`) — the hook is a user install item,
   BOOTSTRAP.md gives guidance and that is enough; we don't install it for them.

## 3. Acceptance (sandbox/single repo, machine-decidable)

Change an anchored file without changing the card → reminder mode exit 0 with STALE-CARD; `--gate` exit 1.
Card and code changed together → pass. Change touches no anchor → zero findings. `--staged` works in a single repo.
