---
id: arch-mod-manifest
title: manifest——根探测与 fail-closed 解析
read_when: 改 manifest schema、根探测链、YAML 解析器前先读
owner: mushid
status: active
anchors_verified: 2026-07-13
---
## 摘要

workspace 根定位 + `manifest/repos.yaml` 的受限 YAML 解析与校验，全部 fail-closed。

## 受限 YAML 子集

⚓`src/subfleet/manifest.py:parse_restricted_yaml`：支持标量/嵌套块/块式列表与
内联特例 `{}`/`[]`；**拒绝**（抛 ManifestError）tab 缩进、flow 风格、锚点别名、
多行标量、空悬 key。设计意图：宁可 exit 2 不带病运行。taskstate 与知识卡
frontmatter 复用同一解析器。

## 根探测

- 双标记 ⚓`src/subfleet/manifest.py:WORKSPACE_MARKERS`（.gitmodules + manifest/repos.yaml），
  链：显式 --root → SUBFLEET_ROOT → cwd 上溯 ⚓`src/subfleet/manifest.py:find_workspace_root`
- kb/agent 域兜底链 ⚓`src/subfleet/manifest.py:find_kb_root`：--root/SUBFLEET_ROOT
  放宽为任意已存在目录 → 双标记上溯 → `rev-parse --show-toplevel`（普通单仓）

## 数据模型

- ⚓`src/subfleet/manifest.py:RepoEntry`：name/local_path 必填且全库唯一；
  越界 local_path（绝对 / `~` / `..`）装载即拒绝；
  未知字段进 extra 原样保留（前向兼容，不报错）。
- layer 不在 layer_order 里 → warning 不失败（merge 时排最后）
  ⚓`src/subfleet/manifest.py:load_manifest`。
- 分支统一解析器 ⚓`src/subfleet/manifest.py:declared_branch`：gitmodules →
  manifest 条目 → branch_policy.default_branch → master（task/merge 消费；
  sync 刻意不吃兜底——其 NO-BRANCH 是决策树结果）。
