"""R1 `repo sync` tests: decision-tree states + --repair + --bump (sandbox)."""

from __future__ import annotations

import argparse
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet.cmd_sync import run as sync_run
from subfleet.gitops import current_branch, git, head_sha
from tests.sandbox import commit_in_remote, make_sandbox


def _args(root: str, **kw):
    base = dict(root=root, json=False, repair=False, bump=False,
                apply=False, group=None)
    base.update(kw)
    return argparse.Namespace(**base)


def _run(root: str, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = sync_run(_args(root, **kw))
    return code, buf.getvalue()


class TestSync(unittest.TestCase):
    """each case gets its own sandbox (sync cases mutate shared state, so no sharing)."""

    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-sync-")
        self.sb = make_sandbox(Path(self._td))

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def test_all_ok_when_fresh(self):
        code, out = _run(str(self.sb.ws))
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("[OK"), 3)

    def test_behind_preview_then_apply(self):
        new_sha = commit_in_remote(self.sb, "svc-a", "f.txt", "x", "feat: x")
        code, out = _run(str(self.sb.ws))
        self.assertEqual(code, 0)
        self.assertIn("WOULD-UPDATE", out)
        # preview does not change the worktree
        self.assertNotEqual(head_sha(self.sb.repo("svc-a")), new_sha)

        code, out = _run(str(self.sb.ws), apply=True)
        self.assertEqual(code, 0, out)
        self.assertIn("UPDATED", out)
        self.assertEqual(head_sha(self.sb.repo("svc-a")), new_sha)

    def test_dirty_skipped(self):
        (self.sb.repo("svc-b") / "wip.txt").write_text("x", encoding="utf-8")
        code, out = _run(str(self.sb.ws), apply=True)
        self.assertEqual(code, 0)
        self.assertIn("DIRTY", out)
        self.assertIn("svc-b", out)

    def test_detached_repairable(self):
        core = self.sb.repo("core")
        git(core, "checkout", "--detach")
        self.assertEqual(current_branch(core), "")

        code, out = _run(str(self.sb.ws))          # no --repair
        self.assertIn("DETACHED", out)
        code, out = _run(str(self.sb.ws), repair=True)  # preview
        self.assertIn("WOULD-REPAIR", out)
        self.assertEqual(current_branch(core), "")

        code, out = _run(str(self.sb.ws), repair=True, apply=True)
        self.assertEqual(code, 0, out)
        self.assertIn("REPAIRED", out)
        self.assertEqual(current_branch(core), "master")

    def test_detached_with_local_commit_not_repaired(self):
        core = self.sb.repo("core")
        git(core, "checkout", "--detach")
        (core / "local.txt").write_text("x", encoding="utf-8")
        git(core, "add", "local.txt")
        git(core, "commit", "-m", "local only")
        local_sha = head_sha(core)

        code, out = _run(str(self.sb.ws), repair=True, apply=True)
        self.assertEqual(code, 0)
        self.assertIn("DETACHED-DIVERGED", out)
        self.assertEqual(head_sha(core), local_sha)  # local commit not lost

    def test_on_other_branch_untouched(self):
        svc = self.sb.repo("svc-a")
        git(svc, "checkout", "-b", "task/T-1")
        code, out = _run(str(self.sb.ws), apply=True)
        self.assertEqual(code, 0)
        self.assertIn("ON-OTHER-BRANCH", out)
        self.assertEqual(current_branch(svc), "task/T-1")

    def test_bump_preview_and_apply(self):
        commit_in_remote(self.sb, "svc-a", "f.txt", "x", "feat: x")
        _run(str(self.sb.ws), apply=True)  # sub-repo updated, parent gitlink goes dirty

        code, out = _run(str(self.sb.ws), bump=True)
        self.assertEqual(code, 0)
        self.assertIn("WOULD-BUMP", out)

        code, out = _run(str(self.sb.ws), bump=True, apply=True)
        self.assertEqual(code, 0, out)
        self.assertIn("BUMPED", out)
        # gitlink recorded in the parent HEAD == sub-repo HEAD
        recorded = git(self.sb.ws, "rev-parse", "HEAD:modules/svc-a").out
        self.assertEqual(recorded, head_sha(self.sb.repo("svc-a")))
        log = git(self.sb.ws, "log", "-1", "--format=%s").out
        self.assertIn("bump modules gitlinks", log)

    def test_bump_noop_when_clean(self):
        code, out = _run(str(self.sb.ws), bump=True, apply=True)
        self.assertEqual(code, 0)
        self.assertIn("BUMP-NOOP", out)

    def test_group_filter(self):
        code, out = _run(str(self.sb.ws), group="modules")
        self.assertEqual(out.count("[OK"), 3)
        code, out = _run(str(self.sb.ws), group="nonexistent")
        self.assertIn("no matching submodules", out)


if __name__ == "__main__":
    unittest.main()
