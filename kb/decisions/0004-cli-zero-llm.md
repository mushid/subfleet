# 0004 CLI 零 LLM——AI 的活走随仓 agent 资产

- 状态：accepted（2026-07-12）

## 背景

工具链里既有机器可判的活（lint/drift/gate/合并排序），也有必须 AI 判断的活
（探仓起草、历史蒸馏、语义审计）。把 LLM 调用内嵌进 CLI 会破坏 stdlib-only、
离线可测、零凭证三个性质，且 agent 生态（skill/hook 惯例）演进比工具快。

## 决策

CLI 永不调用 LLM。AI 判断的活封装为随仓分发的资产：kb-surveyor（agent）、
kb-bootstrap / kb-audit（skill），机械挂点给 hook 脚本（`agent init` 安装，
装后归用户）。约束单源在 kb/BOOTSTRAP.md，agent 定义引用不复制。

## 后果

- 工具可在无网络、无 API key 环境完整测试（全套件离线可跑）。
- prompt 实效的迭代独立于工具发版；换 agent 生态只重写资产层。
