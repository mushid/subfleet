"""K1/K2 `kb init|lint|drift` tests (sandbox) + P2 plain single-repo root detection."""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from subfleet import EXIT_ENV
from subfleet.kb.cmd_drift import run as drift_run
from subfleet.kb.cmd_init import run as init_run
from subfleet.kb.cmd_lint import run as lint_run
from tests.sandbox import _configure_user, _git, make_sandbox

VALID_CARD = """\
---
id: arch-mod-core
title: core 模块概要设计
read_when: 改 core 模块的对外契约前先读
owner: t
status: active
anchors_verified: 2026-07-11
---
## 摘要

- core 的入口说明在 ⚓`modules/core/README.md`
- 标题符号锚 ⚓`modules/core/README.md:# core`
"""


def _run(fn, root, **kw):
    base = dict(root=root, json=False, dir=None, apply=False, lang=None)
    base.update(kw)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = fn(argparse.Namespace(**base))
    return code, buf.getvalue()


class TestKb(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-kb-")
        self.sb = make_sandbox(Path(self._td))
        self.ws = str(self.sb.ws)
        self.kb = self.sb.ws / "kb"

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def _init(self):
        return _run(init_run, self.ws, apply=True)

    def _write_card(self, rel: str, content: str):
        f = self.kb / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
        return f

    def _register_in_index(self, rel: str):
        idx = self.kb / "INDEX.md"
        idx.write_text(idx.read_text(encoding="utf-8") +
                       f"\n| x | {rel} |\n", encoding="utf-8")

    def test_init_idempotent(self):
        code, out = _run(init_run, self.ws)          # preview
        self.assertIn("WOULD-CREATE", out)
        self.assertFalse(self.kb.exists())
        code, out = self._init()
        self.assertEqual(code, 0)
        self.assertTrue((self.kb / "INDEX.md").is_file())
        self.assertTrue((self.kb / "decisions" / "README.md").is_file())
        self.assertTrue((self.kb / "BOOTSTRAP.md").is_file())   # K3 agent-side manual
        code, out = self._init()                     # idempotent
        self.assertNotIn("CREATED", out.replace("SKIP-EXISTS", ""))

    def test_init_lang_default_zh(self):
        # 语言政策：生成文档默认中文（GitHub 门面英文，实际产物中文）
        self._init()
        idx = (self.kb / "INDEX.md").read_text(encoding="utf-8")
        self.assertIn("知识库路由", idx)
        boot = (self.kb / "BOOTSTRAP.md").read_text(encoding="utf-8")
        self.assertIn("锚", boot)

    def test_init_lang_en(self):
        code, out = _run(init_run, self.ws, apply=True, lang="en")
        self.assertEqual(code, 0, out)
        idx = (self.kb / "INDEX.md").read_text(encoding="utf-8")
        self.assertIn("Knowledge Base Routing", idx)

    def test_lint_valid_card_passes(self):
        self._init()
        self._write_card("arch/modules/core.md", VALID_CARD)
        self._register_in_index("arch/modules/core.md")
        code, out = _run(lint_run, self.ws)
        self.assertEqual(code, 0, out)

    def test_lint_rules(self):
        self._init()
        # missing read_when
        self._write_card("arch/modules/bad1.md", VALID_CARD.replace(
            "read_when: 改 core 模块的对外契约前先读\n", "").replace(
            "id: arch-mod-core", "id: bad1"))
        # duplicate id
        self._write_card("arch/modules/dup-a.md",
                         VALID_CARD.replace("arch-mod-core", "dup"))
        self._write_card("arch/modules/dup-b.md",
                         VALID_CARD.replace("arch-mod-core", "dup"))
        # over-long body
        long_card = VALID_CARD.replace("id: arch-mod-core", "id: long") + \
            "\n".join(f"- 行 {i}" for i in range(160))
        self._write_card("arch/modules/long.md", long_card)
        # bad anchor syntax
        self._write_card("arch/modules/badanchor.md", VALID_CARD.replace(
            "id: arch-mod-core", "id: badanchor").replace(
            "⚓`modules/core/README.md`", "⚓modules/core/README.md"))
        # superseded missing link
        self._write_card("arch/modules/old.md", VALID_CARD.replace(
            "id: arch-mod-core", "id: old").replace(
            "status: active", "status: superseded"))
        # active cards not in INDEX (none of the above active cards are registered)
        code, out = _run(lint_run, self.ws)
        self.assertEqual(code, 1)
        for tag in ("E-FRONTMATTER", "E-DUP-ID", "E-TOO-LONG",
                    "E-ANCHOR", "E-SUPERSEDE", "E-INDEX"):
            self.assertIn(tag, out, f"缺 {tag}\n{out}")

    def test_drift_two_levels(self):
        self._init()
        self._write_card("arch/modules/core.md", VALID_CARD)
        self._register_in_index("arch/modules/core.md")
        code, out = _run(drift_run, self.ws)
        self.assertEqual(code, 0, out)
        self.assertIn("2/2", out)                    # liveness rate

        # path-level dead: rename an anchored file
        readme = self.sb.repo("core") / "README.md"
        readme.rename(readme.with_name("RENAMED.md"))
        code, out = _run(drift_run, self.ws)
        self.assertEqual(code, 1)
        self.assertIn("DEAD-PATH", out)
        readme.with_name("RENAMED.md").rename(readme)

        # symbol-level dead: the symbol disappears from the file
        readme.write_text("# renamed-title\n", encoding="utf-8")
        code, out = _run(drift_run, self.ws)
        self.assertEqual(code, 1)
        self.assertIn("DEAD-SYMBOL", out)

    def test_agents_md_block_created_and_idempotent(self):
        # A1a (journey.md §2): kb init maintains the AGENTS.md marker block
        code, out = self._init()
        self.assertEqual(code, 0, out)
        agents = self.sb.ws / "AGENTS.md"
        self.assertTrue(agents.is_file())
        text = agents.read_text(encoding="utf-8")
        self.assertIn("<!-- subfleet:begin", text)
        self.assertIn("kb/INDEX.md", text)
        self.assertIn("manifest/repos.yaml", text)   # sandbox has a manifest → this line is emitted
        # agent-first (kb/decisions/0005): the block must provide cross-host playbook pointers
        self.assertIn(".claude/skills/", text)
        code, out = self._init()                     # idempotent: no duplicate append
        self.assertEqual(code, 0, out)
        text2 = agents.read_text(encoding="utf-8")
        self.assertEqual(text2.count("<!-- subfleet:begin"), 1)
        self.assertEqual(text, text2)

    def test_agents_md_user_content_preserved(self):
        agents = self.sb.ws / "AGENTS.md"
        agents.write_text("# 我的工作区\n\n用户自己的说明。\n", encoding="utf-8")
        code, out = self._init()
        self.assertEqual(code, 0, out)
        text = agents.read_text(encoding="utf-8")
        self.assertIn("用户自己的说明。", text)       # content outside the block untouched
        self.assertIn("<!-- subfleet:begin", text)
        # block content stale → replace in place, not append again
        stale = text.replace("kb/INDEX.md", "kb/OLD.md")
        agents.write_text(stale, encoding="utf-8")
        code, out = self._init()
        self.assertEqual(code, 0, out)
        text2 = agents.read_text(encoding="utf-8")
        self.assertEqual(text2.count("<!-- subfleet:begin"), 1)
        self.assertIn("kb/INDEX.md", text2)
        self.assertIn("用户自己的说明。", text2)

    def test_agents_md_preview_untouched(self):
        code, out = _run(init_run, self.ws)          # preview
        self.assertEqual(code, 0, out)
        self.assertFalse((self.sb.ws / "AGENTS.md").exists())

    def test_superseded_cards_not_scanned(self):
        self._init()
        dead = VALID_CARD.replace("id: arch-mod-core", "id: dead").replace(
            "status: active", "status: superseded").replace(
            "modules/core/README.md", "modules/gone/NOPE.md")
        self._write_card("arch/modules/dead.md", dead + "superseded_by: arch/modules/core.md\n")
        # superseded card with a dead anchor is not reported (drift does not scan it)
        code, out = _run(drift_run, self.ws)
        self.assertEqual(code, 0, out)


PLAIN_CARD = """\
---
id: arch-mod-main
title: main 模块
read_when: 改 main 入口前先读
owner: t
status: active
anchors_verified: 2026-07-12
---
## 摘要

- 入口文件 ⚓`src/main.py`
- 入口函数 ⚓`src/main.py:def entry`
"""


class TestKbPlainRepo(unittest.TestCase):
    """P2 (kb/arch/modules/manifest.md root detection): kb command family works in a plain single git repo (no federation dual markers)."""

    def setUp(self):
        self._td = tempfile.mkdtemp(prefix="subfleet-kb-plain-")
        self.repo = Path(self._td) / "plain"
        self.repo.mkdir(parents=True)
        _git(self.repo, "init")
        _configure_user(self.repo)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "main.py").write_text(
            "def entry():\n    pass\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self._td, ignore_errors=True)

    def _card_and_index(self):
        f = self.repo / "kb" / "arch" / "modules" / "main.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(PLAIN_CARD, encoding="utf-8")
        idx = self.repo / "kb" / "INDEX.md"
        idx.write_text(idx.read_text(encoding="utf-8") +
                       "\n| x | arch/modules/main.md |\n", encoding="utf-8")

    def test_explicit_root_plain_repo(self):
        code, out = _run(init_run, str(self.repo), apply=True)
        self.assertEqual(code, 0, out)
        self._card_and_index()
        code, out = _run(lint_run, str(self.repo))
        self.assertEqual(code, 0, out)
        code, out = _run(drift_run, str(self.repo))
        self.assertEqual(code, 0, out)
        self.assertIn("2/2", out)                    # path anchor + symbol anchor both alive

    def test_cwd_fallback_git_toplevel(self):
        _run(init_run, str(self.repo), apply=True)
        self._card_and_index()
        old = os.getcwd()
        os.chdir(self.repo / "src")                  # run from a subdir → resolves to the repo root
        try:
            code, out = _run(drift_run, None)
            self.assertEqual(code, 0, out)
        finally:
            os.chdir(old)

    def test_non_git_dir_exits_env(self):
        bare = Path(self._td) / "nogit"
        bare.mkdir()
        old = os.getcwd()
        os.chdir(bare)
        try:
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code, _ = _run(drift_run, None)
            self.assertEqual(code, EXIT_ENV)
        finally:
            os.chdir(old)

    def test_explicit_root_must_exist(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            code, _ = _run(lint_run, str(self.repo / "missing"))
        self.assertEqual(code, EXIT_ENV)

    def test_agents_block_omits_manifest_in_plain_repo(self):
        # a plain single repo has no manifest concept → the entry section omits manifest (journey.md §2)
        code, out = _run(init_run, str(self.repo), apply=True)
        self.assertEqual(code, 0, out)
        text = (self.repo / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("<!-- subfleet:begin", text)
        self.assertNotIn("manifest/repos.yaml", text)


if __name__ == "__main__":
    unittest.main()
