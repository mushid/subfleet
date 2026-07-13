# 知识库路由（INDEX）

> agent 入口：按「什么问题读哪张卡」路由。每张 active 卡必须在此登记（kb lint 校验）。

| 问题域 | 读哪张卡 |
|---|---|
| 初次进仓 / 新增命令 / 分层与安全纪律 | arch/system.md |
| 新增 git 调用 / 白名单 / 超时 / 路径安全 | arch/modules/gitops.md |
| manifest schema / 根探测链 / YAML 解析 / 分支解析 | arch/modules/manifest.md |
| repo 命令行为（init/sync/task/merge/drift/status） | arch/modules/repo-cmds.md |
| 卡格式 / 锚点语法 / lint 规则 / gate 判定 | arch/modules/kb-cmds.md |
| 为什么默认预览 / 单层联邦 / git 2.34 / CLI 零 LLM / agent-first / plugin-first | decisions/0001–0006 |

## 目录约定

- `map/` —— L0 机器再生层（generated，禁手改）
- `arch/` —— L1 锚定人写架构卡（每条代码断言带 ⚓ 锚点）
- `domain/` —— L1 业务域卡
- `decisions/` —— L2 ADR（只增不改，MADR 兼容，NNNN-slug.md）
- `glossary.md` —— 术语单源
