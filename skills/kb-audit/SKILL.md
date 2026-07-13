---
name: kb-audit
description: Semantic audit of the knowledge base — re-derive every active card's assertions from code via their anchors, and surface "anchor alive but description wrong" rot (beyond kb drift's honest boundary). Use quarterly or after major refactors.
---

Engine check (once per session): run `python3 -m subfleet --version`; if it
fails, install the engine with `pip install subfleet` (PyPI, once published)
or `pip install git+https://github.com/mushid/subfleet` (stdlib-only, no deps).

kb drift only proves anchored files/symbols still exist; it cannot prove the
descriptions are still true. This skill covers the semantic side:

1. Run `python3 -m subfleet kb drift` first — cards with dead anchors go straight
   to the debt table; no need to audit their semantics.
2. For each active card: read the card -> open the code behind every anchor ->
   **re-derive** each assertion from the code -> classify: still true / drifted
   (attach code evidence `file:line`) / undecidable (state what is missing).
3. Produce a debt table: card id x drifted assertion x evidence x suggested fix
   (as a diff).
4. **Never edit cards on your own** — judgment belongs to humans. After the user
   confirms, apply the change, bump `anchors_verified` to today, and rerun
   lint/drift.
