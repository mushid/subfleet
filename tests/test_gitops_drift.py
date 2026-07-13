"""gitops helper + `repo drift` command tests (on the sandbox)."""

from __future__ import annotations

import argparse
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet import EXIT_ENV
from subfleet.cmd_drift import run as drift_run
from subfleet.gitops import (
    GitOpsError, current_branch, git, gitmodules_entries, is_dirty, is_git_repo,
)
from tests.sandbox import make_sandbox


def _args(root: str, full: bool = False, as_json: bool = False):
    return argparse.Namespace(root=root, json=as_json, full=full)


def _run_drift(root: str, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = drift_run(_args(root, **kw))
    return code, buf.getvalue()


class SandboxCase(unittest.TestCase):
    """the whole TestCase shares one sandbox (~1s to build); destructive cases rebuild their own."""

    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.mkdtemp(prefix="subfleet-sb-")
        cls.sb = make_sandbox(Path(cls._td))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._td, ignore_errors=True)


class TestGitops(SandboxCase):
    def test_gitmodules_entries(self):
        entries = gitmodules_entries(self.sb.ws)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries["modules/core"]["path"], "modules/core")
        self.assertEqual(entries["modules/core"]["branch"], "master")

    def test_repo_state_helpers(self):
        core = self.sb.repo("core")
        self.assertTrue(is_git_repo(core))
        self.assertEqual(current_branch(core), "master")
        self.assertFalse(is_dirty(core))
        (core / "junk.txt").write_text("x", encoding="utf-8")
        try:
            self.assertTrue(is_dirty(core))
        finally:
            (core / "junk.txt").unlink()

    def test_push_forbidden_and_whitelist(self):
        with self.assertRaises(GitOpsError):
            git(self.sb.ws, "push", "origin", "master")
        with self.assertRaises(GitOpsError):
            git(self.sb.ws, "gc")

    def test_unsafe_gitmodules_path_rejected(self):
        # Security: an escaping path in .gitmodules must not become a target dir
        gm = self.sb.ws / ".gitmodules"
        backup = gm.read_text(encoding="utf-8")
        gm.write_text(backup + '[submodule "evil"]\n\tpath = ../victim\n'
                               '\turl = ../evil.git\n', encoding="utf-8")
        try:
            with self.assertRaises(GitOpsError):
                gitmodules_entries(self.sb.ws)
        finally:
            gm.write_text(backup, encoding="utf-8")

    def test_git_version_parse(self):
        from subfleet.gitops import git_version, parse_git_version
        self.assertEqual(parse_git_version("git version 2.39.5"), (2, 39))
        self.assertEqual(parse_git_version("git version 2.20.1 (Apple Git-117)"),
                         (2, 20))
        with self.assertRaises(GitOpsError):
            parse_git_version("not a version")
        # sandbox precondition: local git must be >= 2.34 (merge tests rely on the merge-ort default strategy)
        self.assertGreaterEqual(git_version(self.sb.ws), (2, 34))


class TestDrift(SandboxCase):
    def test_clean_sandbox_exits_zero(self):
        code, out = _run_drift(str(self.sb.ws))
        self.assertEqual(code, 0, out)
        self.assertIn("[OK", out)
        self.assertIn("0 findings", out)

    def test_entry_missing(self):
        readme = self.sb.repo("core") / "README.md"
        backup = readme.read_text(encoding="utf-8")
        readme.unlink()
        try:
            code, out = _run_drift(str(self.sb.ws))
            self.assertEqual(code, 1)
            self.assertIn("ENTRY-MISSING", out)
        finally:
            readme.write_text(backup, encoding="utf-8")

    def test_manifest_gitmodules_divergence(self):
        mpath = self.sb.ws / "manifest" / "repos.yaml"
        original = mpath.read_text(encoding="utf-8")
        try:
            # erase svc-b from the manifest → NOT-IN-MANIFEST; register a ghost repo → NOT-IN-GITMODULES
            mutated = original.replace(
                """\
  - name: svc-b
    purpose: service B
    workspace: modules
""", """\
  - name: ghost
    purpose: ghost repo
    workspace: modules
""").replace("local_path: modules/svc-b", "local_path: modules/ghost")
            mpath.write_text(mutated, encoding="utf-8")
            code, out = _run_drift(str(self.sb.ws))
            self.assertEqual(code, 1)
            self.assertIn("NOT-IN-MANIFEST", out)   # svc-b missing from the manifest
            self.assertIn("NOT-IN-GITMODULES", out)  # ghost has no real entity
        finally:
            mpath.write_text(original, encoding="utf-8")

    def test_branch_mismatch(self):
        mpath = self.sb.ws / "manifest" / "repos.yaml"
        original = mpath.read_text(encoding="utf-8")
        try:
            mpath.write_text(original.replace(
                "    branch: master\n    layer: business\n    deployable: true\n",
                "    branch: develop\n    layer: business\n    deployable: true\n", 1),
                encoding="utf-8")
            code, out = _run_drift(str(self.sb.ws))
            self.assertEqual(code, 1)
            self.assertIn("BRANCH-MISMATCH", out)
        finally:
            mpath.write_text(original, encoding="utf-8")

    def test_json_output(self):
        import json
        code, out = _run_drift(str(self.sb.ws), as_json=True)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["findings"], 0)
        self.assertEqual(len(data["items"]), 3)

    def test_bad_root_exits_env(self):
        with tempfile.TemporaryDirectory() as td:
            code = drift_run(_args(td))
            self.assertEqual(code, EXIT_ENV)

    def test_nested_gitmodules_detected(self):
        # P1: sub-repo with its own .gitmodules → NESTED (fail), outside the single-level federation model (kb/decisions/0002)
        gm = self.sb.repo("core") / ".gitmodules"
        gm.write_text('[submodule "inner"]\n\tpath = inner\n'
                      '\turl = ../inner.git\n', encoding="utf-8")
        try:
            code, out = _run_drift(str(self.sb.ws))
            self.assertEqual(code, 1)
            self.assertIn("NESTED", out)
            self.assertIn("1 sub-repo", out)   # nested sub-repo count
        finally:
            gm.unlink()


if __name__ == "__main__":
    unittest.main()
