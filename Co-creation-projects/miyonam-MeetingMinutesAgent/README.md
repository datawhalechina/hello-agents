# MeetingMinutesAgent

> 把一段会议转写整理成结构化纪要，并提取、持久化、追踪行动项。

## 📝 项目简介

- 解决什么问题：会议转写长、信息分散，人工整理纪要耗时且容易漏行动项。
- 特色功能：Plan-and-Solve 拆议题、行动项四字段规范化、历史未完成项提醒、长文本 GSSC 压缩、对照原文的两阶段审核。
- 适用场景：个人或小团队的会议纪要整理（Demo 级 / MVP）。

## ✨ 核心功能

- [x] 读取会议转写，识别会议主题、日期与参会人
- [x] Plan-and-Solve 把转写拆成议题/讨论/决议
- [x] 生成 Markdown 纪要（议题摘要、决议、行动项表）
- [x] 行动项保存、按负责人/状态查询、状态更新
- [x] 第二次运行提醒上次未完成的行动项（排除当前会议）
- [x] 超长转写用 ContextBuilder（GSSC）压缩，保留关键决议
- [x] 两阶段审核：提取（Plan-and-Solve + LLM）→ 审核（SimpleAgent，对照原始转写）
- [x] 审核格式非法时返回「审核失败」，不会误判为通过
- [x] NoteTool 保存纪要笔记，供跨会话查看
- [x] 自定义 MCP server + MCPClient 客户端示例

## 🛠️ 技术栈

- Python 3.10+，hello-agents 0.2.9（`hello-agents[memory,protocols]`，锁定 0.2.x）
- 依赖锁定说明：1.x 已移除 NoteTool / MCPServer / MCPClient，必须用 0.2.x；`qdrant-client==1.15.1`（0.2.9 依赖已被 1.20 移除的 `SearchRequest`）；`huggingface_hub<1.0.0`（tools 导入 evaluation 需要）；fastmcp、python-dotenv 随 hello-agents 自动安装
- 第 4 章：Plan-and-Solve、Reflection
- 第 7 章：HelloAgentsLLM、SimpleAgent
- 第 8 章：MemoryTool（可选：`python main.py --use-memory-tool` 启用；默认本地 JSON 记忆）
- 第 9 章：ContextBuilder（GSSC）、NoteTool
- 第 10.1 / 10.2 / 10.5 章：MCP 设计理念、MCPClient（`mcp_client_demo.py`）、自定义 MCP server

## 🚀 快速开始

### 环境要求

- Python 3.10+
- 一个 OpenAI 兼容的 LLM（示例使用 DeepSeek）

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置API密钥

```bash
cp .env.example .env
# 编辑 .env，填写 LLM_MODEL_ID / LLM_API_KEY / LLM_BASE_URL
```

### 运行项目

```bash
python main.py
```

运行后生成：

- `outputs/minutes.md`：会议纪要 + 审核结果
- `data/action_items.json`：结构化行动项
- `notes/`：NoteTool 纪要笔记

### 可选：启用 MemoryTool（Qdrant）

```bash
python main.py --use-memory-tool
# 需要 .env 配置 QDRANT_URL / QDRANT_API_KEY / EMBED_*
# 未启用时使用本地 JSON 记忆
```

### 可选：MCP server / 客户端示例

```bash
# 启动 server（stdio）
python src/meeting_minutes/mcp_server.py

# 用 MCPClient 查询行动项（客户端会自动启动 server）
python src/meeting_minutes/mcp_client_demo.py --owner 张伟
```

## 📖 使用示例

```bash
$ python main.py
✅ 纪要已生成：outputs/minutes.md
审核：需修订（技术分享排期行动项缺少截止日期；...）
```

`outputs/minutes.md` 摘要：

```markdown
# 年末总结汇报会议 · 转写记录

## 议题摘要
### 1. 年度业绩回顾
全年销售额1,850万，完成目标92%...

## 决议
- 销售目标2,200万
- 研发预算15万
...

## 行动项
| 任务 | 负责人 | 截止 | 状态 |
| 华东区专项方案 | 张伟 | 2026-01-10 | 待确认 |
...
```

## 🎯 项目亮点

- 两阶段审核：提取阶段产出纪要，审核阶段用 SimpleAgent 对照原始转写检查遗漏/格式/缺失字段；格式非法时明确「审核失败」。
- 行动项完整闭环：抽取 → 规范化 → 持久化 → 查询/更新 → 下次会议未完成项提醒；同一会议重试覆盖旧记录（行动项、NoteTool 笔记、会议记忆），不会重复写入。
- 长文本可用：ContextBuilder 的 Gather-Select-Structure-Compress 保留关键决议。
- 课程内容落地：Plan-and-Solve、SimpleAgent、MemoryTool（可选）、ContextBuilder/NoteTool、自定义 MCP server 与 MCPClient 示例都在代码中实际使用。
- 会议元信息来自原文：日期与参会人从转写中提取，而不是用运行时间代替。

## 📊 性能评估

基于示例会议（`data/sample_meeting.md`，约 1,000 字）的单次演示，不是基准测试：

- 端到端一次运行约 20–40 秒（取决于 LLM 响应速度）。
- 会议元信息：日期 `2025-12-28`、参会人 5 人，均来自原始转写。
- 长文本压缩：默认 `--max-chars 3000` 下示例（997 字）不触发；用 `--max-chars 800 --max-tokens 200` 实测 997 字 → 182 字，销售目标/预算/不扩编等关键决议全部保留。
- 行动项抽取：6 条，负责人和截止日期与原转写一致；缺失字段标「待确认」。
- 审核 Agent 对照原文，能指出「技术分享缺截止」「状态未定义」等问题；非法审核格式会返回「审核失败」。
- 同一会议重复运行不会重复写入行动项（按 meeting_id 覆盖）；NoteTool 笔记与会议记忆也按同一会议覆盖。

## 🔮 未来计划

- [ ] 支持音频转写接入
- [ ] 多会议管理与简单 UI
- [ ] 行动项状态流转与提醒
- [ ] 更细的审核规则（按议题检查决议覆盖）

## 🤝 贡献指南

欢迎提出 Issue 和 Pull Request。

## 📄 许可证

MIT License

## 👤 作者

- GitHub: [@miyonam](https://github.com/miyonam)

## 🙏 致谢

感谢 Datawhale 社区和 Hello-Agents 项目！
