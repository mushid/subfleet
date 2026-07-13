"""K4 `kb gate` tests: anchor-coverage write check (gate.md, plain single repo)."""

from __future__ import annotations

import argparse
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet.kb.cmd_gate import run as gate_run
from subfleet.kb.cmd_init import run as init_run
from tests.sandbox import _configure_user, _git

CARD = """\
---
id: arch-mod-main
title: main 模块
read_when: 改 main 入口前先读
owner: t
status: active
anchors_verified: 2026-07-12
---
- 入口文件 ⚓`src/main.py`
- 入口函数 ⚓`src/main.py:def entry`
"""

CARD_REL = "kb/arch/modules/main.md"


def _run(root, paths=None, staged=False, gate=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = gate_run(argparse.Namespace(
            root=root, json=False, dir=None,
            paths=paths, staged=staged, gate=gate))
    return code, buf.getvalue()


class TestKbGate(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-gate-")
        self.repo = Path(self._td) / "plain"
        self.repo.mkdir(parents=True)
        _git(self.repo, "init")
        _configure_user(self.repo)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "main.py").write_text(
            "def entry():\n    pass\n", encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            init_run(argparse.Namespace(root=str(self.repo), json=False,
                                        dir=None, apply=True))
        card = self.repo / CARD_REL
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_text(CARD, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def test_stale_card_remind_vs_gate(self):
        # anchored file changed, card untouched: remind mode reports the debt at exit 0, --gate exit 1
        code, out = _run(str(self.repo), paths="src/main.py")
        self.assertEqual(code, 0, out)
        self.assertIn("STALE-CARD", out)
        self.assertEqual(out.count("src/main.py"), 1)   # multiple anchor hits on the same path deduped
        code, out = _run(str(self.repo), paths="src/main.py", gate=True)
        self.assertEqual(code, 1)
        self.assertIn("STALE-CARD", out)

    def test_card_updated_together_passes(self):
        code, out = _run(str(self.repo), paths=f"src/main.py,{CARD_REL}",
                         gate=True)
        self.assertEqual(code, 0, out)
        self.assertNotIn("STALE-CARD", out)

    def test_unanchored_change_passes(self):
        code, out = _run(str(self.repo), paths="README.md", gate=True)
        self.assertEqual(code, 0, out)
        self.assertNotIn("STALE-CARD", out)

    def test_staged_collection(self):
        (self.repo / "src" / "main.py").write_text(
            "def entry():\n    return 1\n", encoding="utf-8")
        _git(self.repo, "add", "src/main.py")
        code, out = _run(str(self.repo), staged=True, gate=True)
        self.assertEqual(code, 1)
        self.assertIn("STALE-CARD", out)


if __name__ == "__main__":
    unittest.main()
