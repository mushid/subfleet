"""G1 `repo init` tests: .gitmodules → manifest skeleton bootstrap (kb/arch/modules/repo-cmds.md, sandbox)."""

from __future__ import annotations

import argparse
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet import EXIT_ENV
from subfleet.cmd_init import run as init_run
from subfleet.manifest import MANIFEST_RELPATH, load_manifest
from tests.sandbox import make_sandbox


def _run(root, apply=False, name=None):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = init_run(argparse.Namespace(root=root, json=False,
                                           apply=apply, name=name))
    return code, buf.getvalue()


class TestRepoInit(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-init-")
        self.sb = make_sandbox(Path(self._td))
        self.ws = str(self.sb.ws)
        self.manifest = self.sb.ws / MANIFEST_RELPATH

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def test_preview_then_apply_regenerates(self):
        self.manifest.unlink()                       # new-user scenario: only .gitmodules
        code, out = _run(self.ws)                    # preview writes nothing
        self.assertEqual(code, 0, out)
        self.assertIn("WOULD-CREATE", out)
        self.assertFalse(self.manifest.exists())

        code, out = _run(self.ws, apply=True)
        self.assertEqual(code, 0, out)
        m = load_manifest(self.sb.ws)                # generated output passes the parser (fail-closed cross-check)
        self.assertEqual([r.name for r in m.repos], ["core", "svc-a", "svc-b"])
        self.assertEqual(m.repos[0].local_path, "modules/core")
        self.assertEqual(m.repos[0].branch, "master")
        self.assertEqual(m.repos[0].workspace, "modules")

        from subfleet.cmd_drift import run as drift_run
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = drift_run(argparse.Namespace(root=self.ws, json=False,
                                                full=False))
        self.assertEqual(code, 0, buf.getvalue())    # drift is clean right after bootstrap

    def test_existing_manifest_untouched(self):
        original = self.manifest.read_text(encoding="utf-8")
        code, out = _run(self.ws, apply=True)
        self.assertEqual(code, 0)
        self.assertIn("SKIP-EXISTS", out)
        self.assertEqual(self.manifest.read_text(encoding="utf-8"), original)

    def test_no_gitmodules_exits_env(self):
        with tempfile.TemporaryDirectory() as td:
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code, _ = _run(td)
            self.assertEqual(code, EXIT_ENV)


if __name__ == "__main__":
    unittest.main()
