"""A2 `agent init` tests: skill/agent/hook asset installer (agent-assets.md)."""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet.cmd_agent import run as agent_run
from tests.sandbox import _configure_user, _git

ASSETS = (
    ".claude/agents/kb-surveyor.md",
    ".claude/skills/kb-bootstrap/SKILL.md",
    ".claude/skills/kb-audit/SKILL.md",
    ".claude/skills/subfleet-ops/SKILL.md",
    ".claude/subfleet/kb-gate-precommit.sh",
)


def _run(root, apply=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = agent_run(argparse.Namespace(root=root, json=False, apply=apply))
    return code, buf.getvalue()


class TestAgentInit(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-agent-")
        self.repo = Path(self._td) / "plain"
        self.repo.mkdir(parents=True)
        _git(self.repo, "init")
        _configure_user(self.repo)

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def test_preview_then_apply_then_idempotent(self):
        code, out = _run(str(self.repo))             # preview writes nothing
        self.assertEqual(code, 0, out)
        self.assertIn("WOULD-CREATE", out)
        self.assertFalse((self.repo / ".claude").exists())

        code, out = _run(str(self.repo), apply=True)
        self.assertEqual(code, 0, out)
        for rel in ASSETS:
            self.assertTrue((self.repo / rel).is_file(), rel)

        code, out = _run(str(self.repo), apply=True)     # idempotent: owned by user after install
        self.assertEqual(code, 0, out)
        self.assertNotIn("CREATED", out.replace("SKIP-EXISTS", ""))

    def test_asset_frontmatter_and_constraints(self):
        _run(str(self.repo), apply=True)
        surveyor = (self.repo / ASSETS[0]).read_text(encoding="utf-8")
        self.assertTrue(surveyor.startswith("---\n"))
        self.assertIn("name: kb-surveyor", surveyor)
        self.assertIn("description:", surveyor)
        self.assertIn("⚓", surveyor)                     # anchor hard constraint present
        for rel in (ASSETS[1], ASSETS[2], ASSETS[3]):
            text = (self.repo / rel).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), rel)
            self.assertIn("description:", text)
        self.assertIn("subfleet kb map", (self.repo / ASSETS[1]).read_text(encoding="utf-8"))

    def test_hook_script_executable(self):
        _run(str(self.repo), apply=True)
        hook = self.repo / ASSETS[4]
        self.assertTrue(os.access(hook, os.X_OK))
        self.assertIn("kb gate --staged --gate",
                      hook.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
