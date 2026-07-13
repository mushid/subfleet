# Contributing to subfleet

## Dev setup

Zero dependencies by design (stdlib-only, Python ≥ 3.9; git ≥ 2.20, merge tests
need ≥ 2.34). From a clone:

```bash
python3 -m unittest discover -s tests -t .   # full suite (git sandboxes, offline)
PYTHONPATH=src python3 -m subfleet --version # run the engine without installing
```

## House rules (enforced by tests and ADRs — read kb/ first)

- **Read kb/INDEX.md before changing code** — anchored architecture cards route
  "which question reads which card"; ADRs in kb/decisions/ are append-only.
- **Zero third-party dependencies** in `src/` (kb/decisions/0004). The CLI never
  calls an LLM; judgment work ships as agent assets.
- **Write commands preview by default**; `--apply` executes; nothing ever pushes
  (kb/decisions/0001).
- **TDD**: a change lands with a failing-first test. Suite must stay green.
- **Skill coverage**: a new capability ships with an agent entry or an explicit
  exemption (kb/decisions/0005). Skill/agent text lives as constants in
  `src/subfleet/cmd_agent.py`; the root `skills/ agents/ hooks/` copies are
  generated and byte-checked by tests/test_plugin_layout.py.
- **kb gate**: if you touch a file anchored by a card, update the card in the
  same change (`PYTHONPATH=src python3 -m subfleet kb gate --staged --gate`).

## Releasing (maintainers)

Build only from a fresh clone/archive — never from a working tree with old
`build/` artifacts. CI's package job enforces wheel purity.
