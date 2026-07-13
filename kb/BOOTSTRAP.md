# 知识库 bootstrap 手册（B0–B4，agent 按此执行）

> 分工铁律：CLI 只做机器可判的（map/lint/drift）；探索与总结由 agent 按本手册跑。
> 设计出处：subfleet docs/bootstrap.md。

## B0 盘点
读 `manifest/repos.yaml`（联邦）或仓根结构（单仓），确认范围；缺 purpose 的仓先补。

## B1 L0 再生
`subfleet kb map --apply` 产 `map/repos.md` + `map/tree.md`；深 L0（接口/表清单）
可选外部引擎，产物同落 `map/`（generated，禁手改）。

## B2 起草（surveyor fan-out，每仓/每模块一个 agent）

Prompt 硬约束（逐条有效）：
1. 只写从代码里读到的事实，读不到的进「待人审」清单，不编造；
2. 每条指涉代码的断言必须带锚：`` ⚓`repo-relative-path[:symbol]` ``；
3. 产出 `status: draft` 卡，frontmatter 必填 id/title/read_when/anchors_verified；
4. `read_when` 写成路由条件（「改 X 的边界/契约前先读」）；
5. 正文 ≤150 行超拆卡；细节走指针不复制代码。

## B3 历史蒸馏
存量文档逐篇三分：仍为真 → 并卡补锚 / 决策 → `decisions/` 新 ADR（MADR、只增
不改）/ 过时 → 原地墓碑指针。

## B4 人审
只审判断（边界划分、read_when 措辞），事实由锚点自证；审过的卡 `draft → active`
并登记 INDEX.md。

## 验收
`subfleet kb lint` 与 `subfleet kb drift` 双零告警；INDEX 覆盖全部 active 卡。
