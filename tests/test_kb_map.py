"""K3 `kb map` tests: L0 regeneration (bootstrap.md §2, sandbox + plain single repo)."""

from __future__ import annotations

import argparse
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet.kb.cmd_init import run as init_run
from subfleet.kb.cmd_map import run as map_run
from tests.sandbox import _configure_user, _git, make_sandbox


def _run(fn, root, **kw):
    base = dict(root=root, json=False, dir=None, apply=False, depth=2)
    base.update(kw)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = fn(argparse.Namespace(**base))
    return code, buf.getvalue()


class TestKbMapFederation(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-map-")
        self.sb = make_sandbox(Path(self._td))
        self.ws = str(self.sb.ws)
        _run(init_run, self.ws, apply=True)
        self.map_dir = self.sb.ws / "kb" / "map"

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def test_preview_then_apply_then_idempotent(self):
        code, out = _run(map_run, self.ws)           # preview writes nothing
        self.assertEqual(code, 0, out)
        self.assertIn("WOULD-WRITE", out)
        self.assertFalse((self.map_dir / "repos.md").exists())

        code, out = _run(map_run, self.ws, apply=True)
        self.assertEqual(code, 0, out)
        repos = (self.map_dir / "repos.md").read_text(encoding="utf-8")
        self.assertIn("generated", repos)
        for name in ("core", "svc-a", "svc-b"):      # table rows = manifest repo count
            self.assertIn(f"| {name} |", repos)
        tree = (self.map_dir / "tree.md").read_text(encoding="utf-8")
        self.assertIn("## core", tree)

        before = repos + tree
        code, out = _run(map_run, self.ws, apply=True)   # idempotent: rerun has no diff
        self.assertEqual(code, 0, out)
        self.assertIn("UNCHANGED", out)
        after = (self.map_dir / "repos.md").read_text(encoding="utf-8") + \
            (self.map_dir / "tree.md").read_text(encoding="utf-8")
        self.assertEqual(before, after)


class TestKbMapPlainRepo(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-map-plain-")
        self.repo = Path(self._td) / "plain"
        self.repo.mkdir(parents=True)
        _git(self.repo, "init")
        _configure_user(self.repo)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "main.py").write_text("pass\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def test_plain_repo_tree_only(self):
        code, out = _run(map_run, str(self.repo), apply=True)
        self.assertEqual(code, 0, out)
        map_dir = self.repo / "kb" / "map"
        self.assertFalse((map_dir / "repos.md").exists())   # no manifest concept
        tree = (map_dir / "tree.md").read_text(encoding="utf-8")
        self.assertIn("src/", tree)
        self.assertNotIn("kb/", tree)                       # does not scan kb itself


if __name__ == "__main__":
    unittest.main()
