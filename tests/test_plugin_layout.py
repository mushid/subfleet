"""Plugin layout tests: repo root doubles as a Claude Code plugin (ADR 0006).

Single source = constants in subfleet/cmd_agent.py; the root skills/ and
agents/ files are generated copies that must stay byte-equal (drift-guarded
here, in this tool's own spirit).
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from subfleet import __version__
from subfleet.cmd_agent import (
    AUDIT_SKILL_MD, BOOTSTRAP_SKILL_MD, GATE_HOOK_SH, OPS_SKILL_MD, SURVEYOR_MD,
)

ROOT = Path(__file__).resolve().parent.parent


class TestPluginLayout(unittest.TestCase):
    def test_plugin_manifest(self):
        data = json.loads((ROOT / ".claude-plugin" / "plugin.json")
                          .read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "subfleet")
        self.assertEqual(data["version"], __version__)

    def test_marketplace_manifest(self):
        data = json.loads((ROOT / ".claude-plugin" / "marketplace.json")
                          .read_text(encoding="utf-8"))
        self.assertEqual(data["plugins"][0]["name"], "subfleet")
        self.assertEqual(data["plugins"][0]["source"], "./")
        self.assertIn("name", data["owner"])

    def test_root_assets_match_constants(self):
        pairs = [
            ("skills/subfleet-ops/SKILL.md", OPS_SKILL_MD),
            ("skills/kb-bootstrap/SKILL.md", BOOTSTRAP_SKILL_MD),
            ("skills/kb-audit/SKILL.md", AUDIT_SKILL_MD),
            ("agents/kb-surveyor.md", SURVEYOR_MD),
            ("hooks/kb-gate-precommit.sh", GATE_HOOK_SH),
        ]
        for rel, const in pairs:
            f = ROOT / rel
            self.assertTrue(f.is_file(), rel)
            self.assertEqual(f.read_text(encoding="utf-8"), const,
                             f"{rel} drifted from its constant "
                             "(regenerate from subfleet/cmd_agent.py)")

    def test_skills_carry_engine_bootstrap(self):
        for const in (OPS_SKILL_MD, BOOTSTRAP_SKILL_MD, AUDIT_SKILL_MD):
            self.assertIn("pip install subfleet", const)


if __name__ == "__main__":
    unittest.main()
