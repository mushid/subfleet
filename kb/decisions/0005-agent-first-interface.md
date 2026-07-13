# 0005 agent-first interface——skill/agent 驱动 CLI，脚本非主界面

- 状态：accepted（2026-07-12，用户定调）

## 背景

这套工具最终在 Claude Code、Codex CLI 等 agent CLI 宿主内使用——用户对宿主说
"更新工作区 / 建知识库"，而不是手敲脚本。若以脚本为主要界面，等于把判读预览、
组织确认、编排 fan-out 这些 agent 擅长的事推回给人。

## 决策

skill/agent 是方向盘，Python CLI 是传动轴：

- 每个能力域必须有 agent 入口：repo 域 → `subfleet-ops` skill；kb 域 →
  `kb-bootstrap` / `kb-audit` skill + `kb-surveyor` agent；挂点 → hook 脚本。
- 跨宿主策略：SKILL.md 是纯 markdown 任何 agent 可读；`.claude/` 布局被
  Claude Code 原生加载；AGENTS.md 标记块（Codex CLI 等原生消费）内置
  playbook 指针指向 skills——一套资产，多宿主入场。
- README 等对外叙事以 agent 用法领衔，CLI 退居机械层参考（兼作 CI 接口）。

## 后果

- 新命令/新能力的完成定义包含 skill 覆盖（或显式豁免说明为何纯机械）。
- CLI 保持无交互、退出码明确、`--json` 可解析——主要调用方是 agent 和 CI。
- 与 0004（CLI 零 LLM）互补：0004 管"CLI 里不放智能"，本条管"智能坐驾驶位"。
