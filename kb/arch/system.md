---
id: arch-system
title: 系统架构
read_when: 初次进仓、新增命令、改分层或安全纪律前先读
owner: mushid
status: active
anchors_verified: 2026-07-13
---
## 摘要

stdlib-only 的 Python CLI（零第三方依赖，Python ≥ 3.9），三个命令域：
`repo`（submodule 联邦运维）、`kb`（纯 md 知识库防腐）、`agent`
（skill/agent/hook 资产安装）。argparse 分发 ⚓`src/subfleet/__main__.py:build_parser`。

## 分层（上层只调下层）

- CLI 解析：⚓`src/subfleet/__main__.py`
- 命令编排（每命令一模块，副作用唯一发起点）：`cmd_sync/cmd_task/cmd_merge/
  cmd_status/cmd_drift/cmd_init/cmd_agent` 与 `kb/cmd_*`
- 领域层（纯函数为主）：⚓`src/subfleet/manifest.py` ⚓`src/subfleet/gitops.py`
  ⚓`src/subfleet/taskstate.py` ⚓`src/subfleet/kb/card.py`
- 输出统一走 ⚓`src/subfleet/report.py:Report`（人读文本 / --json 双渲染），
  退出码由各命令传入的 fail_tags 集合判定 ⚓`src/subfleet/report.py:exit_code`

## 安全纪律（全域）

- 写命令默认预览，`--apply` 才动手（decisions/0001）
- git 子命令白名单，push 永久禁止 ⚓`src/subfleet/gitops.py:_ALLOWED`
- manifest 解析 fail-closed：不认识的构型 → exit 2 ⚓`src/subfleet/manifest.py:parse_restricted_yaml`

## 根探测双轨

- repo 域：双标记（.gitmodules + manifest/repos.yaml）⚓`src/subfleet/manifest.py:find_workspace_root`
- kb/agent 域：联邦优先、git 仓根兜底（普通单仓可用）⚓`src/subfleet/manifest.py:find_kb_root`
- 例外：`repo init` 单标记探根（manifest 尚不存在）⚓`src/subfleet/cmd_init.py:_find_gitmodules_root`

## 退出码

0 正常 / 1 有发现 / 2 环境或用法错 ⚓`src/subfleet/__init__.py:EXIT_ENV`

## 指针

- 模块细节 → arch/modules/*.md；决策链 → decisions/
