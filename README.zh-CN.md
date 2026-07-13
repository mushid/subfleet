# subfleet（中文说明）

**Git submodule 联邦的安全、agent 驱动运维**——外加一个任何仓都能用的带锚
防腐 markdown 知识库。为 agent CLI（Claude Code、Codex CLI）而生：skill 掌舵，
stdlib-only 的 Python 引擎执行。[English →](README.md)

## 痛在哪

父仓用 gitlink 钉住 10+ 个子仓之后，每个改动都带刺：

- `git submodule update` 把子仓留在**游离 HEAD**上，在那里做的提交悄悄丢失；
- 一个功能动 3 个仓 = 3 个提交**再加**一次父仓 gitlink bump——总有人忘掉 bump；
- 跨仓合并必须按依赖序落地，合到一半很难安全续跑；
- 而你的架构文档 / CLAUDE.md 描述的还是上个季度的代码。

## 看效果

```console
$ subfleet repo status          # 只读，不 fetch
=== repo status @ ~/work/acme-ws ===
  [REPO] modules/core   [modules] master
  [REPO] modules/svc-a  [modules] (detached)
  [REPO] modules/svc-b  [modules] master (uncommitted changes)

$ subfleet repo sync --repair   # 一切先预览
=== repo sync (preview) @ ~/work/acme-ws ===
  [WOULD-UPDATE] modules/core   behind 1; ff pull
  [WOULD-REPAIR] modules/svc-a  checkout master + ff pull
  [DIRTY       ] modules/svc-b  uncommitted changes in worktree

$ subfleet repo sync --repair --apply   # 此刻才真正动手
```

真实输出（路径缩写）。没有 `--apply` 什么都不会改，且全工具**永不 push**。

## 安装

**Claude Code**——本仓即插件，skills/agents/hooks 自动加载、引擎随包：

```
/plugin marketplace add https://github.com/mushid/subfleet
/plugin install subfleet@subfleet
```

**Codex CLI 等其它宿主 / 纯命令行**：

```bash
pip install git+https://github.com/mushid/subfleet   # 引擎，stdlib-only
subfleet agent init --apply    # 工作区级 skill/agent/hook + AGENTS.md 入口
```

## 然后直接对 agent 说话

| 你说 | 发生什么 |
|---|---|
| "看看工作区健康度" | `subfleet-ops` 跑 `status` + `drift`（只读） |
| "安全更新所有仓" | `sync` 预览 → 给你看计划 → 确认后 `--apply` |
| "给 REQ-42 开跨仓任务" | 任务分支组 + 每仓独立 worktree |
| "合并并收掉 REQ-42" | 拓扑序合并、冲突停点续跑、gitlink 收口 |
| "给这里建知识库" | `kb-bootstrap` fan-out surveyor 起草，你审 draft |
| "审计一下知识库" | `kb-audit` 沿锚重推导每条断言 |

skill 是纯 markdown，任何宿主可读；Codex CLI 经 `kb init` 维护的 AGENTS.md 块
入场。分工：机器可判的在 CLI，判断类工作以 agent 资产随仓分发
（kb/decisions/0004–0006）。

## 知识库半边（任何仓可用）

卡片是带**锚点**的 markdown，每条断言钉在代码上：

```markdown
- 扫描调度归 scheduler 模块 ⚓`svc-a/src/ScanScheduleService.java`
```

- `kb drift`——锚过的文件/符号还在吗？（可进 CI）
- `kb gate --staged`——你改了被锚文件，卡同步更新了吗？
- `kb lint`——结构规则（id 唯一、路由登记、150 行上限）
- 机器判不了的（*描述*还对吗？）走 `kb-audit` skill 与人审——诚实声明，不超卖。

本仓自己的 `kb/` 就是用 subfleet 这样建的。

语言政策：**生成文档与知识产物默认中文**（kb 骨架、BOOTSTRAP 手册、AGENTS 块、
本仓 kb 本体）——面向主要受众；`kb init --lang en` 可切英文。GitHub 门面
（英文 README、CLI 输出、代码、社区文件）保持英文。

## 安全保证

1. **默认预览**——写命令没有 `--apply` 就是惰性的；
2. **零 push**——引擎从机制上不能写远端；
3. **fail-closed 解析**——manifest 出现不认识的构型宁可 exit 2 也不带病半跑；
4. **不出工作区**——manifest / .gitmodules 里的绝对路径、`~`、`..` 一律拒绝；
5. 破坏性步骤双保险：`task finish` 未合并即拒绝；`merge` 要求 git ≥ 2.34
   （merge-ort）并把话说明白。

## CLI 参考与其余

命令清单、目录布局、"何时（不）用它"决策表见英文 README（命令与输出均为英文）。
设计文档（中文版）：[journey](docs/zh/journey.md) · [bootstrap](docs/zh/bootstrap.md) ·
[gate](docs/zh/gate.md) · [agent-assets](docs/zh/agent-assets.md)。
架构与决策：[kb/INDEX.md](kb/INDEX.md)（中文单源，本仓自举）。
第一验证场：某企业级 Java 联邦（30+ 子仓、曾三层嵌套）。许可证 MIT。
