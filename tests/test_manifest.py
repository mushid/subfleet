"""manifest layer tests: restricted YAML parsing (incl. real repos.yaml constructs) + validation + root location."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from subfleet.manifest import (
    ManifestError, WorkspaceNotFound, find_workspace_root,
    load_manifest, parse_restricted_yaml,
)

# covers every construct in the real repos.yaml: comments, nested map, list map items,
# values with a colon (git@host:path), keys with `/`, values with `:` and `*`, bool, inline `{}`.
REPRESENTATIVE = """\
system_name: acme-workspace

branch_policy:
  default_branch: master
  allow_repo_override: true

# 注释行
workspaces:
  - name: acme-codespace
    purpose: 产品核心代码库

repositories:
  - name: acme-foundation
    purpose: 平台公共基础设施（认证、日志、缓存、Feign）
    workspace: acme-codespace
    git_url: git@git.example.com:ACME/acme-codespace/acme-foundation.git
    local_path: acme-codespace/acme-foundation
    branch: master
    layer: foundation
    deployable: false

track_policy:
  repos:
    acme-codespace/acme-foundation: pinned
    acme-codespace/acme-kms/api: highest:develop_ACME_V0.0.*
  children_overrides: {}
"""


class TestParser(unittest.TestCase):
    def test_representative_real_constructs(self):
        d = parse_restricted_yaml(REPRESENTATIVE)
        self.assertEqual(d["system_name"], "acme-workspace")
        self.assertIs(d["branch_policy"]["allow_repo_override"], True)
        self.assertEqual(d["workspaces"][0]["name"], "acme-codespace")
        repo = d["repositories"][0]
        self.assertEqual(repo["git_url"],
                         "git@git.example.com:ACME/acme-codespace/acme-foundation.git")
        self.assertIs(repo["deployable"], False)
        tp = d["track_policy"]["repos"]
        self.assertEqual(tp["acme-codespace/acme-foundation"], "pinned")
        self.assertEqual(tp["acme-codespace/acme-kms/api"],
                         "highest:develop_ACME_V0.0.*")
        self.assertEqual(d["track_policy"]["children_overrides"], {})

    def test_scalar_list(self):
        d = parse_restricted_yaml("layer_order:\n  - foundation\n  - business\n")
        self.assertEqual(d["layer_order"], ["foundation", "business"])

    def test_fail_closed(self):
        cases = {
            "flow map": "a: {x: 1}\n",
            "flow list": "a: [1, 2]\n",
            "anchor": "a: &x v\n",
            "alias": "a: *x\n",
            "multiline literal": "a: |\n  x\n",
            "multiline folded": "a: >\n  x\n",
            "tab indent": "a:\n\tb: 1\n",
            "empty key value": "a:\nb: 1\n",
            "duplicate key": "a: 1\na: 2\n",
        }
        for label, text in cases.items():
            with self.subTest(label):
                with self.assertRaises(ManifestError):
                    parse_restricted_yaml(text)

    def test_quoted_and_typed_scalars(self):
        d = parse_restricted_yaml('a: "quoted"\nb: 42\nc: -7\nd: v0.0.5\n')
        self.assertEqual(d, {"a": "quoted", "b": 42, "c": -7, "d": "v0.0.5"})


def _write_workspace(base: Path, manifest_body: str) -> Path:
    (base / ".gitmodules").write_text("", encoding="utf-8")
    (base / "manifest").mkdir()
    (base / "manifest" / "repos.yaml").write_text(manifest_body, encoding="utf-8")
    return base


MINI = """\
repositories:
  - name: a
    local_path: mods/a
    layer: business
layer_order:
  - foundation
"""


class TestLoadManifest(unittest.TestCase):
    def test_load_and_layer_warning(self):
        with tempfile.TemporaryDirectory() as td:
            root = _write_workspace(Path(td), MINI)
            m = load_manifest(root)
            self.assertEqual(m.repos[0].name, "a")
            self.assertEqual(len(m.warnings), 1)  # business not in layer_order

    def test_duplicate_path_rejected(self):
        body = ("repositories:\n"
                "  - name: a\n    local_path: p\n"
                "  - name: b\n    local_path: p\n")
        with tempfile.TemporaryDirectory() as td:
            root = _write_workspace(Path(td), body)
            with self.assertRaises(ManifestError):
                load_manifest(root)

    def test_missing_repositories(self):
        with tempfile.TemporaryDirectory() as td:
            root = _write_workspace(Path(td), "system_name: x\n")
            with self.assertRaises(ManifestError):
                load_manifest(root)


class TestFindRoot(unittest.TestCase):
    def test_explicit_and_env_and_ascend(self):
        with tempfile.TemporaryDirectory() as td:
            root = _write_workspace(Path(td).resolve(), MINI)
            deep = root / "x" / "y"
            deep.mkdir(parents=True)

            self.assertEqual(find_workspace_root(str(root)), root)
            with self.assertRaises(WorkspaceNotFound):
                find_workspace_root(str(deep))

            old_env, old_cwd = os.environ.get("SUBFLEET_ROOT"), os.getcwd()
            try:
                os.environ["SUBFLEET_ROOT"] = str(root)
                self.assertEqual(find_workspace_root(None), root)
                del os.environ["SUBFLEET_ROOT"]
                os.chdir(deep)
                self.assertEqual(find_workspace_root(None), root)
            finally:
                os.chdir(old_cwd)
                if old_env is None:
                    os.environ.pop("SUBFLEET_ROOT", None)
                else:
                    os.environ["SUBFLEET_ROOT"] = old_env



class TestPathTraversalRejected(unittest.TestCase):
    """Security: local_path must stay inside the workspace (fail-closed)."""

    BASE = """\
repositories:
  - name: x
    local_path: {path}
"""

    def _load(self, path):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "manifest").mkdir()
            (root / "manifest" / "repos.yaml").write_text(
                self.BASE.format(path=path), encoding="utf-8")
            return load_manifest(root)

    def test_parent_escape_rejected(self):
        with self.assertRaises(ManifestError):
            self._load("../victim")

    def test_nested_parent_escape_rejected(self):
        with self.assertRaises(ManifestError):
            self._load("a/../../victim")

    def test_absolute_path_rejected(self):
        with self.assertRaises(ManifestError):
            self._load("/tmp/victim")

    def test_home_expansion_rejected(self):
        with self.assertRaises(ManifestError):
            self._load("~/victim")


if __name__ == "__main__":
    unittest.main()
