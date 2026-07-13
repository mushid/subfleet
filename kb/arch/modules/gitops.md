---
id: arch-mod-gitops
title: gitops——git 命令唯一出口
read_when: 要新增 git 子命令调用、改超时或白名单前先读
owner: mushid
status: active
anchors_verified: 2026-07-13
---
## 摘要

全工具所有 git 调用的唯一出口；编排层不得直接 subprocess 调 git。

## 约束

- 白名单 ⚓`src/subfleet/gitops.py:_ALLOWED`：不在集合内的子命令抛 GitOpsError；
  `push` 在白名单之前单独拦截（永久禁止，全工具零远端写）。
- 超时：默认 60s，fetch/pull/clone 300s ⚓`src/subfleet/gitops.py:_NETWORK_TIMEOUT`；
  超时不抛异常，返回 code=-1 的失败结果。
- 一切结果进结构化对象 ⚓`src/subfleet/gitops.py:GitResult`（ok/code/out/err/cmd），
  调用方自行判分支，不解析裸文本。

## 只读 helper

- ⚓`src/subfleet/gitops.py:gitmodules_entries`：经 `git config -f … --list` 解析
  .gitmodules，不手拆文件格式。
- ⚓`src/subfleet/gitops.py:current_branch`（symbolic-ref，游离返回空串）、
  ⚓`src/subfleet/gitops.py:is_ancestor`、⚓`src/subfleet/gitops.py:head_sha`、
  ⚓`src/subfleet/gitops.py:is_dirty`。
- ⚓`src/subfleet/gitops.py:parse_git_version` 纯函数可测；
  ⚓`src/subfleet/gitops.py:git_version` 供 merge 版本门（decisions/0003）。
- ⚓`src/subfleet/gitops.py:err_line`：从 stderr 挑最有信息量的一行（fatal:/error: 优先）。
- 路径安全 ⚓`src/subfleet/gitops.py:is_unsafe_relpath`：绝对路径 / `~` / `..` 越界
  一律拒绝，卡在两个咽喉（.gitmodules 条目与 manifest local_path）——fail-closed。
