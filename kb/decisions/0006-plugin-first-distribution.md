# 0006 以 Claude Code 插件形态发行——pip 是第二通道

- 状态：accepted（2026-07-12，用户定调："这还是像脚本工具，不像支持
  Claude/Codex 的 AI 工具"）

## 背景

pip 安装的 CLI 附带一些 markdown，读起来仍是脚本工具。在 Claude Code / Codex
生态里，AI 工具的原生形态是插件：一条安装命令，skills/agents 自动进宿主，
引擎随包。

## 决策

仓库根即插件根：

- `.claude-plugin/plugin.json` + `marketplace.json`（同仓自营单插件 marketplace，
  `source: "./"`）；根目录 `skills/` `agents/` `hooks/` 被 Claude Code 自动发现。
- 单源仍在 `src/subfleet/cmd_agent.py` 常量；根目录资产是生成拷贝，
  **测试强制字节一致**（tests/test_plugin_layout.py）——工具自己的防漂移纪律
  用在自己的分发层上。
- `subfleet agent init` 保留为其它宿主的工作区级通道（Codex CLI 经 AGENTS.md
  块入场；SKILL.md 是纯 markdown）。
- skill 用检测法自举引擎（`python3 -m subfleet --version` 失败则 pip 安装）——
  `${CLAUDE_PLUGIN_ROOT}` 在 skill 正文中的替换未获文档确认（2026-07-12 对
  插件官方文档核实），不依赖。

## 后果

- 安装故事：`/plugin marketplace add <repo>` → `/plugin install subfleet@subfleet`；
  pip 留给纯引擎/CI 用途。
- plugin.json 版本必须等于 `subfleet.__version__`（测试强制）。
- README 以插件安装领衔，CLI 记档为引擎。
