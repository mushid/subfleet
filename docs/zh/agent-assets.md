> 中文版 · English canonical: [../agent-assets.md](../agent-assets.md)

# A2：agent 资产层——skill / agent / hook（agent-assets）

> 2026-07-12 · v1 · 状态：随本片实施（`subfleet agent init` 安装器 + 三资产一挂点）
> 上游：[journey.md](journey.md) 分工铁律 · [bootstrap.md](bootstrap.md)（内容单源）·
> [gate.md](gate.md)（挂点消费的门）
> 用户指令（2026-07-12）："需要 AI 能力的部分封装出 skill/agent/hooks，其他部分用脚本"。

## 1. 判分：哪些活给谁

| 活 | AI 判断？ | 形态 |
|---|---|---|
| L0 再生 / lint / drift / gate / sync / merge… | 否，机器可判 | CLI（已有） |
| 探仓起草带锚卡（B2） | 是 | **agent** `kb-surveyor`（可 fan-out） |
| bootstrap 编排（B0–B4） | 是（含派发/人审组织） | **skill** `kb-bootstrap` |
| 语义审计（锚在、描述不符——drift 的诚实边界外） | 是 | **skill** `kb-audit` |
| repo 域操作流（更新/开任务/合并的驾驶位） | 是（预览判读/确认组织） | **skill** `subfleet-ops` |
| 提交时触发 gate | 否，机械挂点 | **hook** 脚本 → 调 `kb gate --staged --gate` |

## 2. 安装器：`subfleet agent init [--apply]`

新 `agent` 域（未来 route/onboard 导航也归此域）。往 workspace 根安装：

```
.claude/agents/kb-surveyor.md            # 探仓起草 subagent（约束单源=BOOTSTRAP.md B2）
.claude/skills/kb-bootstrap/SKILL.md     # B0–B4 编排：map → surveyor fan-out → 蒸馏 → 人审
.claude/skills/kb-audit/SKILL.md         # 周期语义审计：沿锚重推导断言，出欠账表不擅改卡
.claude/skills/subfleet-ops/SKILL.md     # repo 域操作流：status/sync/task/merge，预览→确认→apply
.claude/subfleet/kb-gate-precommit.sh    # git pre-commit 样例（用户自行 ln -s 安装）
```

- 幂等 SKIP-EXISTS（资产装后归用户，可改，不覆盖）；预览/`--apply` 纪律不变。
- 根探测沿 `find_kb_root`（联邦优先，单仓兜底）。
- 资产内容以字符串常量随包分发（沿 kb/cmd_init.py 模板先例，避免 package-data
  打包坑）。
- hook 不代装：`.git/hooks` 与 Claude Code settings.json 都是用户领地，给脚本 +
  接线说明（含 PreToolUse 片段），不代写配置。

## 2.5 跨宿主策略（kb/decisions/0005）

skill/agent 是方向盘，CLI 是传动轴——工具在 Claude Code / Codex CLI 等 agent CLI
宿主内被使用，脚本不是主界面。跨宿主靠三层：`.claude/` 布局被 Claude Code 原生
加载；SKILL.md 本身是纯 markdown，任何 agent 读得懂；AGENTS.md 标记块（Codex CLI
等原生消费）内置 playbook 指针把别的宿主也引到同一套 skills。新能力的完成定义
包含 skill 覆盖（或显式豁免说明为何纯机械）。

## 3. 资产内容要点

- **kb-surveyor**（agent）：输入 = 仓/模块路径 + kb 目录；硬约束五条（只写读到的
  事实 / 断言必带 ⚓ 锚 / draft 出卡 / read_when 写成路由条件 / ≤150 行拆卡）；
  产出 = draft 卡 + 「待人审」清单；工具面 Read/Grep/Glob/Bash（只读）+ Write
  （仅 kb 卡）。
- **kb-bootstrap**（skill）：B0 盘点 → B1 `subfleet kb map --apply` → B2 按仓/模块
  并行派 kb-surveyor → B3 蒸馏三分（并卡/ADR/墓碑）→ B4 人审组织（draft→active +
  INDEX 登记）；验收 = lint + drift 双零告警。
- **kb-audit**（skill）：逐 active 卡沿锚点重推导每条断言 → 仍为真/漂移/失效三分
  → 出欠账表与建议 diff；**不擅自改卡**（判断归人）。
- **kb-gate-precommit.sh**：`exec python3 -m subfleet kb gate --staged --gate`。

## 4. 验收（机器可判）

预览不落盘；apply 后四文件齐、幂等重跑全 SKIP；SKILL.md/agents 带
name/description frontmatter；hook 脚本可执行位。装后资产内容与 BOOTSTRAP.md
约束不冲突（同一单源）。

## 5. 后置

试点后迭代 prompt 实效；route/onboard（任务→仓路由、会话上下文包）进 `agent` 域
二期；Claude Code hooks 自动接线（settings 标记块）等 update-config 惯例明朗后再议。
