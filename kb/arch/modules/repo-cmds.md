---
id: arch-mod-repo-cmds
title: repo 命令族——init/status/sync/task/merge/drift
read_when: 改 repo 域命令行为、加报告 tag、调整决策树前先读
owner: mushid
status: active
anchors_verified: 2026-07-13
---
## 摘要

六命令共守：根级 .gitmodules 是"存在什么"的 ground truth（sync/status/drift
迭代它；task/merge 的仓集来自 manifest/任务登记，声明分支经统一解析器带
manifest 兜底 ⚓`src/subfleet/manifest.py:declared_branch`）；manifest 提供
分组/层级；报告 tag 决定退出码。

## init（收养入口）

.gitmodules → manifest 骨架；生成文本先过自家解析器再落盘（对拍）
⚓`src/subfleet/cmd_init.py:_render`；已存在 → SKIP-EXISTS 不覆盖不合并。

## sync（安全更新）

逐仓决策树见模块 docstring ⚓`src/subfleet/cmd_sync.py`。要点：游离归位仅当 HEAD 被
origin/声明分支覆盖 ⚓`src/subfleet/cmd_sync.py:_covered_by_remote`（不丢提交）；
分叉只报告不代决策；`--bump` 按 workspace 分组产父仓 gitlink 提交
⚓`src/subfleet/cmd_sync.py:_bump`，message 固定 `chore(sync): bump <group> gitlinks`。

## task（任务级并行）

- 双模式：worktree（默认，主检出不动，gitlink 收口推迟到 merge）/ checkout
  （两级提交：子仓 → 父仓 gitlink；manifest 的 `aggregate` 字段只解析、
  尚无命令消费）⚓`src/subfleet/cmd_task.py`
- start 前置校验全过才动手（分支不存在、已克隆、checkout 模式要求干净）；
  baseline = 父仓 HEAD 记录的 gitlink ⚓`src/subfleet/cmd_task.py:_start`
- finish 防误删：任务分支尖端必须已是声明分支祖先 ⚓`src/subfleet/cmd_task.py:_finish`
- 登记文件 .subfleet/tasks/<id>.yaml 本机状态，经 .git/info/exclude 排除
  （不碰用户 tracked 的 .gitignore）⚓`src/subfleet/taskstate.py:ensure_excluded`

## merge（拓扑序合并）

- 顺序 = layer_order 秩，同层按路径 ⚓`src/subfleet/cmd_merge.py:_layer_rank`
- 幂等续跑无断点文件：tip 已是声明分支祖先 → MERGED-ALREADY 跳过
  ⚓`src/subfleet/cmd_merge.py:_merge_child`；冲突人解后重跑同一命令即续跑
- 版本门 git ≥ 2.34 ⚓`src/subfleet/cmd_merge.py:MIN_MERGE_GIT`（decisions/0003）
- 父仓收口只挡「任务外」的脏 ⚓`src/subfleet/cmd_merge.py:_close_parent`

## drift / status

drift：manifest↔.gitmodules 对照 ⚓`src/subfleet/cmd_drift.py:_check_pair` +
增量字段存在性 + 嵌套检测 ⚓`src/subfleet/cmd_drift.py:_check_nested`（decisions/0002）。
status 只读不 fetch、不产生失败退出 ⚓`src/subfleet/cmd_status.py`。
