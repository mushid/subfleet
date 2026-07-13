"""R2 `repo task` tests: worktree parallel isolation / checkout three-branch / finish deletion guard (sandbox)."""

from __future__ import annotations

import argparse
import contextlib
import io
import subprocess
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet.cmd_task import run as task_run
from subfleet.gitops import current_branch, git, head_sha
from tests.sandbox import make_sandbox


def _args(root: str, action: str, task_id=None, **kw):
    base = dict(root=root, json=False, action=action, id=task_id,
                repos=None, checkout=False, message=None, apply=False)
    base.update(kw)
    return argparse.Namespace(**base)


def _run(root: str, action: str, task_id=None, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = task_run(_args(root, action, task_id, **kw))
    return code, buf.getvalue()


class TestTask(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-task-")
        self.sb = make_sandbox(Path(self._td))
        self.ws = str(self.sb.ws)

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def _wt(self, task_id: str, name: str) -> Path:
        return self.sb.ws / ".subfleet" / "worktrees" / task_id / name

    def test_worktree_parallel_isolation(self):
        # two tasks in parallel: T-1 touches svc-a+svc-b, T-2 touches svc-a+core, no collision
        code, out = _run(self.ws, "start", "T-1", repos="svc-a,svc-b")
        self.assertIn("WOULD-START", out)          # preview does not act
        self.assertFalse(self._wt("T-1", "svc-a").exists())

        code, out = _run(self.ws, "start", "T-1", repos="svc-a,svc-b", apply=True)
        self.assertEqual(code, 0, out)
        code, out = _run(self.ws, "start", "T-2", repos="svc-a,core", apply=True)
        self.assertEqual(code, 0, out)

        # all main checkouts stay put
        for name in ("core", "svc-a", "svc-b"):
            self.assertEqual(current_branch(self.sb.repo(name)), "master")

        # commit inside the T-1 worktree; neither T-2 nor the main checkout sees it
        wt1 = self._wt("T-1", "svc-a")
        (wt1 / "t1.txt").write_text("t1", encoding="utf-8")
        code, out = _run(self.ws, "commit", "T-1", message="T-1 work", apply=True)
        self.assertEqual(code, 0, out)
        self.assertIn("COMMITTED", out)
        self.assertIn("DEFERRED", out)              # worktree mode leaves the parent alone
        self.assertFalse((self._wt("T-2", "svc-a") / "t1.txt").exists())
        self.assertFalse((self.sb.repo("svc-a") / "t1.txt").exists())

        # status reflects being ahead of the baseline
        code, out = _run(self.ws, "status", "T-1")
        self.assertIn("+1 ahead of baseline", out)

    def test_start_rejects_existing_branch_and_unknown_repo(self):
        _run(self.ws, "start", "T-1", repos="svc-a", apply=True)
        code, out = _run(self.ws, "start", "T-1", repos="svc-a", apply=True)
        self.assertEqual(code, 1)
        self.assertIn("TASK-EXISTS", out)
        code, out = _run(self.ws, "start", "T-9", repos="nope", apply=True)
        self.assertEqual(code, 1)
        self.assertIn("BAD-REPOS", out)

    def test_checkout_mode_three_branch_commit(self):
        code, out = _run(self.ws, "start", "T-3", repos="svc-b",
                         checkout=True, apply=True)
        self.assertEqual(code, 0, out)
        svc = self.sb.repo("svc-b")
        self.assertEqual(current_branch(svc), "task/T-3")
        self.assertEqual(current_branch(self.sb.ws), "task/T-3")

        (svc / "feature.txt").write_text("f", encoding="utf-8")
        code, out = _run(self.ws, "commit", "T-3", message="feat: f", apply=True)
        self.assertEqual(code, 0, out)
        # both the sub-repo commit and the parent gitlink commit land on the task branch
        self.assertIn("COMMITTED", out)
        parent_log = git(self.sb.ws, "log", "-1", "--format=%s").out
        self.assertEqual(parent_log, "task(T-3): bump gitlinks")
        recorded = git(self.sb.ws, "rev-parse", "HEAD:modules/svc-b").out
        self.assertEqual(recorded, head_sha(svc))

    def test_finish_blocked_until_merged(self):
        _run(self.ws, "start", "T-4", repos="svc-a", apply=True)
        wt = self._wt("T-4", "svc-a")
        (wt / "x.txt").write_text("x", encoding="utf-8")
        _run(self.ws, "commit", "T-4", message="x", apply=True)

        code, out = _run(self.ws, "finish", "T-4", apply=True)
        self.assertEqual(code, 1)
        self.assertIn("FINISH-BLOCKED", out)
        self.assertTrue(wt.exists())                # not deleted

        # after manually merging the task branch into master, finish is allowed
        svc = self.sb.repo("svc-a")
        git(svc, "merge", "--no-ff", "task/T-4", "-m", "merge T-4")
        code, out = _run(self.ws, "finish", "T-4", apply=True)
        self.assertEqual(code, 0, out)
        self.assertIn("FINISHED", out)
        self.assertFalse(wt.exists())
        self.assertNotEqual(
            git(svc, "show-ref", "--verify", "-q", "refs/heads/task/T-4").code, 0)

    def test_status_lists_all_tasks(self):
        _run(self.ws, "start", "A-1", repos="core", apply=True)
        _run(self.ws, "start", "A-2", repos="svc-a", apply=True)
        code, out = _run(self.ws, "status")
        self.assertIn("A-1/core", out)
        self.assertIn("A-2/svc-a", out)



class TestManifestBranchFallback(unittest.TestCase):
    """Branch declared only in the manifest: task/merge must fall back to it."""

    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-bf-")
        self.sb = make_sandbox(Path(self._td))
        self.ws = str(self.sb.ws)
        # svc-a's branch disappears from .gitmodules, stays in the manifest
        subprocess.run(["git", "config", "-f", str(self.sb.ws / ".gitmodules"),
                        "--unset", "submodule.modules/svc-a.branch"],
                       cwd=self.ws, check=True)
        subprocess.run(["git", "commit", "-aqm", "drop svc-a branch decl"],
                       cwd=self.ws, check=True)

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def test_finish_resolves_branch_via_manifest(self):
        from subfleet.cmd_merge import run as merge_run
        _run(self.ws, "start", "T-BF", repos="svc-a", apply=True)
        wt = self.sb.ws / ".subfleet" / "worktrees" / "T-BF" / "svc-a"
        (wt / "bf.txt").write_text("x", encoding="utf-8")
        _run(self.ws, "commit", "T-BF", message="bf", apply=True)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = merge_run(argparse.Namespace(root=self.ws, json=False,
                                                id="T-BF", into=None, apply=True))
        self.assertEqual(code, 0, buf.getvalue())
        code, out = _run(self.ws, "finish", "T-BF", apply=True)
        self.assertEqual(code, 0, out)               # 曾因空分支被 FINISH-BLOCKED
        self.assertNotIn("FINISH-BLOCKED", out)


if __name__ == "__main__":
    unittest.main()
