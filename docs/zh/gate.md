> 中文版 · English canonical: [../gate.md](../gate.md)

# K4：维护门——锚点覆盖域写入检查（gate）

> 2026-07-12 · v1 · 状态：随本片实施（gate 核心）；豁免登记与联邦 task 挂点后置
> 上游：[journey.md](journey.md) 步骤⑤
> 对应旅程："维护知识库文档"的写入侧——lint/drift 管存量腐烂，gate 管增量漏更新。

## 1. 设计

```
subfleet kb gate (--paths a,b,c | --staged) [--gate] [--root <path>] [--dir <kb>]
```

- **变更集采集**：`--paths`（root 相对路径，逗号分隔）由调用方给——联邦下跨仓
  diff 的采集归编排方（task finish 挂点后续接），gate 核心保持纯集合判定；
  `--staged` 是单仓便利（`git diff --cached --name-only`，联邦下只看根仓暂存区）。
- **判定（纯集合逻辑，机器可判）**：扫 draft + active 卡的锚点——
  锚点 path ∈ 变更集 且 该卡文件自身 ∉ 变更集 → `STALE-CARD`（卡、命中锚、变更文件）。
  卡随代码一起改了 = 已尽责，放行；superseded 卡不参与。
- **双模**：默认**提醒**——报欠账表、exit 0；`--gate` **硬门**——
  有欠账 exit 1。挂 pre-commit / CI / 归档流程由用户选点。
- **诚实边界**：gate 证明"锚过的文件被改时卡没动"，证不了"卡内容改对了"——
  语义审计仍靠周期 agent（kb-audit，见 [agent-assets.md](agent-assets.md)）。

## 2. 不做（后置）

1. 显式豁免登记（`--waive <理由>` 落盘 + 豁免率度量）——等 K3 试点出真实豁免场景。
2. 目录级覆盖域（锚 `a/b.py` 是否覆盖 `a/` 整目录）——v1 只判锚点文件精确命中。
3. L0 再生挂点（post-commit 跑 `kb map --apply`）——hook 属用户安装项，
   BOOTSTRAP.md 给指引即可，不代装。

## 3. 验收（沙盘/单仓，机器可判）

改被锚文件不改卡 → 提醒模式 exit 0 有 STALE-CARD；`--gate` exit 1。
卡与代码同改 → 放行。变更不涉锚 → 零发现。`--staged` 在单仓可用。
