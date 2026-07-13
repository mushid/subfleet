> 中文版 · English canonical: [../bootstrap.md](../bootstrap.md)

# K3：知识库 bootstrap——探索与总结（bootstrap）

> 2026-07-12 · v1 · 状态：已实施（机器侧 kb map + BOOTSTRAP.md 随 kb init 分发）；
> surveyor prompt 实效待真实工作区试点迭代
> 上游：[journey.md](journey.md) 步骤③④ · 分工决策 kb/decisions/0004
> 对应旅程："探索工作空间的相关代码仓库 → 总结知识库文档"。

## 1. 分工铁律（沿 journey.md §1）

- **Python CLI 只做机器可判的**：L0 再生（`kb map`）、结构校验（lint）、锚点存活
  （drift）。stdlib-only，不内嵌任何 LLM 调用。
- **探索与总结是 agent 的活**：按随仓分发的 `kb/BOOTSTRAP.md` 操作手册执行
  （surveyor fan-out 起草带锚卡 → 历史蒸馏 → 人审）。工具给资产和验收器，
  不给编排器。

## 2. 机器侧：`subfleet kb map`（L0 再生）

```
subfleet kb map [--apply] [--depth N] [--root <path>] [--dir <kb>]
```

- 产物（全部落 `kb/map/`，带 `generated` 标头，**全量覆盖再生**——这就是
  "机器能再生的绝不手写"的机器端）：
  - `repos.md`：manifest 投影表（name/purpose/layer/workspace/entry）。
    普通单仓（无 manifest）跳过此件。
  - `tree.md`：目录树。联邦 = 每个 manifest 仓根下两级（默认 `--depth 2`）；
    普通单仓 = 仓根两级。忽略 `.git`/`.subfleet`/隐藏目录与 kb 目录自身。
- 幂等：同输入同输出；重跑无 diff。预览默认 / `--apply` 落盘。
- 根探测沿 P2 的 `find_kb_root`（联邦优先，单仓兜底）。
- 不做的：api-inventory / db-schema 等语言相关清单——语言无关是红线；
  这类深 L0 由 graphify/deepwiki-open 等外部引擎可选补充，其产物同样落 `map/`。

## 3. agent 侧：`kb/BOOTSTRAP.md`（随 kb init 分发的操作手册）

`kb init` 新增生成 `kb/BOOTSTRAP.md`（已存在跳过，用户可改），内容 = B0–B4 步骤
+ surveyor prompt 模板：

- **B0 盘点**：读 manifest/repos.md，确认仓清单与分组；缺 `purpose` 的仓先补。
- **B1 L0**：跑 `subfleet kb map --apply`；可选外部引擎产物落 `map/`。
- **B2 起草**（surveyor fan-out，每仓/每模块一个 agent）：prompt 模板要点——
  只写从代码里读到的事实；每条代码断言必须带 `⚓path[:symbol]` 锚；产出
  `status: draft` 卡 + `read_when` 必填；正文 ≤150 行超拆卡；不确定的写
  「待人审」清单不编造。
- **B3 蒸馏**：存量文档逐篇三分——仍为真 → 并入卡并补锚 / 决策 → `decisions/`
  新 ADR / 过时 → 原地墓碑指针。
- **B4 人审**：只审判断（边界划分、read_when 措辞），事实由锚点自证；
  审完 `draft → active` 并登记 INDEX.md。
- **验收**：`subfleet kb lint` + `subfleet kb drift` 双零告警，INDEX 路由覆盖全部 active 卡。

## 4. 验收（本片，机器可判）

- 沙盘：`kb map --apply` 后 `repos.md` 表行数 = manifest 仓数；重跑无 diff（幂等）；
  普通单仓无 `repos.md` 只有 `tree.md`。
- `kb init` 产出 `BOOTSTRAP.md`，且 lint/drift 不受 map/ 影响（map 非卡）。

## 5. 未决（不阻塞实施）

1. surveyor prompt 的实效（起草质量）要在真实工作区试点后迭代——模板先随
   kb init 分发，内容版本随卡格式演进。
2. `--depth` 上限与超大仓（万级目录）的输出体积——先按默认 2 观察。
3. A1b（.claude/skills 模板）与 BOOTSTRAP.md 的关系：BOOTSTRAP.md 是内容单源，
   skill 只是薄壳指针——等 K3 试点后再定是否要壳。
