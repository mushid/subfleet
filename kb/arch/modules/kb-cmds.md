---
id: arch-mod-kb-cmds
title: kb 命令族与卡格式——init/map/lint/drift/gate
read_when: 改知识卡格式、锚点语法、lint 规则、gate 判定前先读
owner: mushid
status: active
anchors_verified: 2026-07-13
---
## 摘要

纯 md 知识库的机器侧：卡解析单源在 ⚓`src/subfleet/kb/card.py`，五命令消费它。

## 卡格式（card.py 单源）

- 卡 = arch/ 与 domain/ 下的 .md ⚓`src/subfleet/kb/card.py:CARD_DIRS`（README/TEMPLATE
  除外；decisions/ 是 ADR 走命名校验 ⚓`src/subfleet/kb/card.py:ADR_NAME_RE`）
- frontmatter 必填 ⚓`src/subfleet/kb/card.py:REQUIRED_FIELDS`；正文上限
  ⚓`src/subfleet/kb/card.py:BODY_LIMIT` 行
- 锚点语法 ⚓`src/subfleet/kb/card.py:ANCHOR_RE`；锚符后未跟反引号形式计入
  bad_anchor_count（lint E-ANCHOR 消费）

## 命令

- **init**：骨架幂等生成（`--lang zh|en`，默认 zh——产物中文、门面英文）+
  AGENTS.md 标记块 upsert ⚓`src/subfleet/kb/cmd_init.py:_upsert_agents`
  （块外用户内容零触碰）+ BOOTSTRAP 手册
- **map**：L0 全量覆盖再生（manifest 投影 + 目录树），带 generated 标头
  ⚓`src/subfleet/kb/cmd_map.py:GEN_HEADER`；语言无关红线——不做 api/db 清单
- **lint**：E-PARSE 加六规则（E-FRONTMATTER/E-DUP-ID/E-TOO-LONG/E-ANCHOR/
  E-SUPERSEDE/E-INDEX；W-ADR-NAME 仅警告）⚓`src/subfleet/kb/cmd_lint.py`；
  E-INDEX 只约束 active 卡
- **drift**：两级锚点存活（path 存在 + symbol 字面量 grep），superseded 不扫
  ⚓`src/subfleet/kb/cmd_drift.py`；诚实边界——证不了"描述还对"（kb-audit 补语义面）
- **gate**：纯集合判定——变更命中锚点且卡未同改 → STALE-CARD；双模
  （默认提醒 exit 0 / --gate exit 1）⚓`src/subfleet/kb/cmd_gate.py:_changed_paths`

## agent 资产（cmd_agent）

`agent init` 安装 kb-surveyor / kb-bootstrap / kb-audit / subfleet-ops + gate
挂点脚本 ⚓`src/subfleet/cmd_agent.py:SURVEYOR_MD`；装后归用户（SKIP-EXISTS
不覆盖），hook 不代装（decisions/0004）。仓根同时是 Claude Code 插件，携带
同一套资产、测试强制字节一致（decisions/0006）。
