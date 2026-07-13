"""CLI wiring tests: python3 -m subfleet end to end (subprocess level, verifies the §5 exit-code convention)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.sandbox import make_sandbox

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _cli(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "subfleet", *args],
        cwd=str(cwd), capture_output=True, text=True, timeout=120,
        env={"PYTHONPATH": str(PROJECT_ROOT / "src"), "PATH": __import__("os").environ["PATH"],
             "HOME": __import__("os").environ.get("HOME", "/tmp")},
    )


class TestCli(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.mkdtemp(prefix="subfleet-cli-")
        cls.sb = make_sandbox(Path(cls._td))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._td, ignore_errors=True)

    def test_version(self):
        p = _cli("--version", cwd=PROJECT_ROOT)
        self.assertEqual(p.returncode, 0)
        self.assertIn("subfleet", p.stdout)

    def test_repo_drift_in_sandbox(self):
        p = _cli("repo", "drift", cwd=self.sb.ws)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("repo drift @", p.stdout)

    def test_repo_status_native(self):
        p = _cli("repo", "status", cwd=self.sb.ws)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("modules/core", p.stdout)

    def test_kb_lint_without_kb_exits_2(self):
        p = _cli("kb", "lint", cwd=self.sb.ws)
        self.assertEqual(p.returncode, 2)
        self.assertIn("subfleet kb init", p.stderr)

    def test_root_flag_after_subcommand(self):
        p = _cli("repo", "drift", "--root", str(self.sb.ws), cwd=PROJECT_ROOT)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_outside_workspace_exits_2(self):
        with tempfile.TemporaryDirectory() as td:
            p = _cli("repo", "drift", cwd=Path(td))
            self.assertEqual(p.returncode, 2)

    def test_repo_init_preview(self):
        p = _cli("repo", "init", cwd=self.sb.ws)     # sandbox already has a manifest → idempotent skip
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("SKIP-EXISTS", p.stdout)


if __name__ == "__main__":
    unittest.main()
