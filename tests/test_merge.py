"""R3 `repo merge` tests: topological order / conflict stop and idempotent resume / parent close-out (sandbox)."""

from __future__ import annotations

import argparse
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet.cmd_merge import run as merge_run
from subfleet.cmd_task import run as task_run
from subfleet.gitops import current_branch, git, head_sha
from tests.sandbox import make_sandbox


def _ns(root, **kw):
    return argparse.Namespace(root=root, json=False, **kw)


def _merge(root, task_id, apply=False, into=None):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = merge_run(_ns(root, id=task_id, apply=apply, into=into))
    return code, buf.getvalue()


def _task(root, action, task_id=None, **kw):
    base = dict(action=action, id=task_id, repos=None, checkout=False,
                message=None, apply=True)
    base.update(kw)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = task_run(_ns(root, **base))
    return code, buf.getvalue()


class TestMerge(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-merge-")
        self.sb = make_sandbox(Path(self._td))
        self.ws = str(self.sb.ws)

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def _wt(self, task_id, name) -> Path:
        return self.sb.ws / ".subfleet" / "worktrees" / task_id / name

    def _work_and_commit(self, task_id, name, fname="w.txt"):
        (self._wt(task_id, name) / fname).write_text(task_id, encoding="utf-8")
        _task(self.ws, "commit", task_id, message=f"{task_id} in {name}")

    def test_topo_order_and_parent_close(self):
        # svc-a (business) and core (foundation) → core must merge first
        _task(self.ws, "start", "T-M", repos="svc-a,core")
        self._work_and_commit("T-M", "svc-a")
        self._work_and_commit("T-M", "core")

        code, out = _merge(self.ws, "T-M")           # preview
        self.assertEqual(code, 0, out)
        self.assertLess(out.index("core"), out.index("svc-a"))  # topological order
        self.assertIn("WOULD-CLOSE", out)

        code, out = _merge(self.ws, "T-M", apply=True)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("MERGED]"), 2)
        self.assertIn("CLOSED", out)
        # sub-repo master now contains the task commit; parent gitlink == sub-repo HEAD
        for name in ("core", "svc-a"):
            repo = self.sb.repo(name)
            self.assertEqual(current_branch(repo), "master")
            recorded = git(self.sb.ws, "rev-parse", f"HEAD:modules/{name}").out
            self.assertEqual(recorded, head_sha(repo))

        # idempotent rerun: all MERGED-ALREADY + close-out NOOP, exit 0
        code, out = _merge(self.ws, "T-M", apply=True)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("MERGED-ALREADY"), 2)
        self.assertIn("CLOSE-NOOP", out)

        # finish is allowed once merge is complete
        code, out = _task(self.ws, "finish", "T-M")
        self.assertEqual(code, 0, out)

    def test_conflict_stops_then_idempotent_continue(self):
        _task(self.ws, "start", "T-C", repos="svc-a,svc-b")
        self._work_and_commit("T-C", "svc-a", "clash.txt")
        self._work_and_commit("T-C", "svc-b")
        # create a same-file conflict on the master main checkout
        svc_a = self.sb.repo("svc-a")
        (svc_a / "clash.txt").write_text("master version", encoding="utf-8")
        git(svc_a, "add", "-A")
        git(svc_a, "commit", "-m", "master clash")

        code, out = _merge(self.ws, "T-C", apply=True)
        self.assertEqual(code, 1)
        self.assertIn("CONFLICT", out)
        self.assertIn("clash.txt", out)
        self.assertIn("PENDING", out)                # svc-b untouched
        tip_b = git(self.sb.repo("svc-b"), "rev-parse", "master").out

        # manually resolve the conflict and finish the merge commit
        (svc_a / "clash.txt").write_text("resolved", encoding="utf-8")
        git(svc_a, "add", "clash.txt")
        git(svc_a, "commit", "--no-edit")

        code, out = _merge(self.ws, "T-C", apply=True)   # rerun continues
        self.assertEqual(code, 0, out)
        self.assertIn("MERGED-ALREADY", out)             # svc-a (manually finished)
        self.assertIn("[MERGED", out)                    # svc-b merged this round
        self.assertNotEqual(git(self.sb.repo("svc-b"), "rev-parse", "master").out,
                            tip_b)

    def test_checkout_mode_parent_branch_merge(self):
        _task(self.ws, "start", "T-K", repos="svc-b", checkout=True)
        svc = self.sb.repo("svc-b")
        (svc / "k.txt").write_text("k", encoding="utf-8")
        _task(self.ws, "commit", "T-K", message="k")     # sub-repo + parent gitlink commit
        self.assertEqual(current_branch(self.sb.ws), "task/T-K")

        code, out = _merge(self.ws, "T-K", apply=True)
        self.assertEqual(code, 0, out)
        self.assertIn("CLOSED", out)
        self.assertEqual(current_branch(self.sb.ws), "master")
        recorded = git(self.sb.ws, "rev-parse", "HEAD:modules/svc-b").out
        self.assertEqual(recorded, head_sha(svc))

    def test_dirty_child_blocks(self):
        _task(self.ws, "start", "T-D", repos="svc-a")
        self._work_and_commit("T-D", "svc-a")
        (self.sb.repo("svc-a") / "dirty.txt").write_text("x", encoding="utf-8")
        code, out = _merge(self.ws, "T-D", apply=True)
        self.assertEqual(code, 1)
        self.assertIn("BLOCKED-DIRTY", out)

    def test_old_git_gated(self):
        # P3 (kb/decisions/0003): gitlink ancestor fast-forward is delegated to merge-ort
        # (default since 2.34); old git silently degrades → version gate exit 2
        from unittest import mock
        _task(self.ws, "start", "T-V", repos="svc-a")
        err = io.StringIO()
        with mock.patch("subfleet.cmd_merge.git_version", return_value=(2, 33)), \
                contextlib.redirect_stderr(err):
            code, _ = _merge(self.ws, "T-V")
        self.assertEqual(code, 2)
        self.assertIn("2.34", err.getvalue())


if __name__ == "__main__":
    unittest.main()
