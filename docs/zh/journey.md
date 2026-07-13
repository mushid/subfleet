> 中文版 · English canonical: [../journey.md](../journey.md)

# 端到端旅程：从空仓到活的知识库（journey）

> 2026-07-12 · v1 · 状态：旅程已定（用户口述），A1 待确认形态，K3/K4 待设计
> 架构与决策背景：kb/（arch 卡 + decisions ADR，本仓自举）
> 旅程原文（用户 2026-07-12）："提供工作空间的一些工具和 skill 等信息 → 把工作空间
> 定义好 → 探索工作空间的相关代码仓库 → 总结知识库文档 → 维护知识库文档"。
> 这是通用工具的完整用户故事：任何拿到一个多仓工作区的人/agent，走完这五步，
> 得到一个可导航、可防腐的工作空间。

## 1. 五步 × 能力映射

| # | 旅程步骤 | 对应能力 | 现状 | 切片 |
|---|---|---|---|---|
| 1 | 提供工具/skill 等信息 | agent 进场入口：AGENTS.md 入口段（subfleet 命令族 + kb 路由指针 + manifest 位置） | ✅ A1a（kb init 维护标记块） | 已落地 |
| 2 | 把工作空间定义好 | `repo init`（manifest 骨架）→ 人补 purpose/layer → `repo drift` 校验（含 NESTED） | ✅ G1+P1 | 已落地 |
| 3 | 探索相关代码仓库 | B0 盘点 + B1 L0（`kb map`）+ surveyor agent fan-out 探仓 | 半：`kb map` ✅，surveyor 试点待跑 | K3 |
| 4 | 总结知识库文档 | B2 起草带锚 L1 卡 + B3 历史蒸馏（并卡/ADR/墓碑）+ B4 人审 | 半：BOOTSTRAP.md 手册随 init 分发 ✅，试点待跑 | K3 |
| 5 | 维护知识库文档 | kb lint（六规则）+ kb drift（锚点存活）+ kb gate（写入门，双模，[gate.md](gate.md)） | ✅ 机器侧（豁免登记后置） | 已落地 |

工具侧与 agent 侧的分工（kb/decisions/0004）：**Python CLI 只做机器可判的部分**
（collector、lint、drift、门）；探索与总结由 agent 按 prompt/skill 资产执行，
资产随仓分发——工具不内嵌任何 LLM 调用，保持 stdlib-only。

## 2. A1：agent 进场入口〔2026-07-12 确认 A1a 先行，实施中〕

- **A1a AGENTS.md 兼容段**（本片交付）：`kb init` 在根 AGENTS.md 里维护一个标记块，
  接事实标准（landscape §四），块外用户内容永不触碰。
  - 标记：`<!-- subfleet:begin -->` … `<!-- subfleet:end -->`；upsert 语义——无文件 →
    整建；有文件无块 → 尾部追加；有块 → 原位替换；内容一致 → 跳过（幂等）。
  - 内容动态生成：kb 路由入口（尊重 `--dir`）+ 命令速查 + 全局纪律；manifest 行
    仅在 `manifest/repos.yaml` 存在时输出（P2 后 kb 可在普通单仓运行，普通仓无
    manifest 概念）。
  - 预览/`--apply` 纪律不变；AGENTS.md 是用户文件，upsert 只发生在标记块内。
- **A1b → A2 agent 资产层**〔2026-07-12 落地〕：`subfleet agent init` 安装
  kb-surveyor（agent）/ kb-bootstrap、kb-audit（skill）/ gate pre-commit 挂点脚本，
  判分铁律与内容详见 [agent-assets.md](agent-assets.md)。

## 3. K3 / K4（已落地，详设计各自成文）

- K3 探索与总结：[bootstrap.md](bootstrap.md)（kb map L0 再生 + BOOTSTRAP 手册）。
- K4 维护门：[gate.md](gate.md)（双模写入检查；豁免登记等后置项见其 §2）。
