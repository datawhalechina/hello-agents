# enderealP1g-StudyReviewAgent

> 基于 HelloAgents 的智能学习与技术周报复盘助手：自动扫描本地学习/项目仓库，结合上下文工程与三智能体反思协作，生成可核验的阶段复盘报告与下阶段进阶计划。

## 项目简介

长期做技术学习打卡或项目迭代时，笔记、代码脚本与 Git 提交往往散落在不同目录中，写周报和做阶段复盘既耗时又容易遗漏薄弱环节。

`StudyReviewAgent` 针对这一痛点，将 HelloAgents 课程的核心模块串联为一个可直接运行的端到端工作流：

- **自动证据采集**：通过自定义 `RepoScannerTool` 扫描目录结构、Markdown 章节标题、代码文件与近期 Git 提交，避免大模型凭空编造。
- **预算可控的上下文组装**：通过 `ContextBuilder`（GSSC 流水线）将仓库证据和历史复盘笔记打包为结构化上下文，防止长仓库全量塞入导致上下文腐蚀。
- **三智能体协作 + Reflection 反思**：由 `AnalyzerAgent` 盘点成果、`ReviewerAgent` 对照原始证据核查遗漏与薄弱点、`PlannerAgent` 产出可量化验收的下阶段计划。
- **跨周期记忆沉淀**：通过 `NoteTool` 自动将复盘结论持久化为 Markdown 笔记，供后续周期增量对照。

## 系统架构

```mermaid
flowchart LR
    Repo["本地学习/项目仓库"] --> Scanner["RepoScannerTool (自定义 Tool)"]
    Notes["历史复盘笔记 (NoteTool)"] --> CB["ContextBuilder (GSSC 预算控制)"]
    Scanner --> CB
    CB --> Analyzer["AnalyzerAgent<br/>产出盘点与技术梳理"]
    Analyzer --> Reviewer["ReviewerAgent (Reflection)<br/>证据一致性核查与短板识别"]
    CB -. "原始证据核对" .-> Reviewer
    Reviewer --> Planner["PlannerAgent<br/>下阶段可执行计划与验收标准"]
    Planner --> Report["Markdown 复盘报告"]
    Reviewer --> SaveNote["NoteTool 持久化归档"]
```

## 核心功能

- [x] **跨平台仓库扫描工具（`RepoScannerTool`）**：继承 `hello_agents.tools.base.Tool`，兼容 Windows / macOS / Linux，自动过滤 `.git`、`venv`、`node_modules` 与敏感 `.env` 文件。
- [x] **GSSC 上下文构建**：利用 `ContextBuilder` + `ContextPacket` 统一管理仓库状态、Git 日志与历史复盘摘要。
- [x] **多智能体反思流水线**：`AnalyzerAgent` → `ReviewerAgent`（Reflection） → `PlannerAgent` 三阶段接力。
- [x] **离线校验与 CLI 运行**：支持 `--dry-run` 离线冒烟测试，以及自定义 `--repo`、`--notes-dir`、`--output`、`--env-file`。

## 技术栈

- **框架**：`hello-agents >= 0.2.9`（`HelloAgentsLLM`、`SimpleAgent`、`Tool`、`ContextBuilder`、`NoteTool`）
- **范式**：多智能体流水线协作 + Reflection 反思核验 + 上下文工程（GSSC）
- **模型兼容**：任意 OpenAI 兼容接口（实测使用 ModelScope `Qwen/Qwen3.5-27B`）

## 快速开始

### 环境要求

- Python 3.10+

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置环境变量

```bash
cp .env.example .env
# 在 .env 中填入你的 LLM_MODEL_ID、LLM_API_KEY、LLM_BASE_URL
```

### 运行项目

```bash
# 1. 离线冒烟测试（不消耗 LLM Token，验证扫描器、ContextBuilder 与 NoteTool）
python study_review_agent.py --repo /path/to/your/repo --dry-run

# 2. 完整运行（生成多智能体复盘报告）
python study_review_agent.py --repo /path/to/your/repo --output sample_review_report.md
```

## 使用示例

以本人 17 天实战打卡仓库 `hello-agents-learningHub` 为输入运行后的完整实测报告见 [sample_review_report.md](./sample_review_report.md)。

## 项目亮点

- **零外部平台依赖**：仅需任意 OpenAI 兼容大模型 API 即可跑通全链路，不依赖 Unix Shell 命令或额外云数据库。
- **防幻觉反思闭环**：`ReviewerAgent` 在审阅初稿时同步接收原始仓库扫描证据，直接约束模型不虚构不存在的文件与指标。
- **规范的工程结构**：直接按 `Hello-Agents/Co-creation-projects` 目录规范组织，可直接复制到共创目录提交 PR。

## 未来计划

- [ ] 支持按时间区间（如近 7 天 `git log --since="7 days ago"`）增量生成周报。
- [ ] 增加自定义 MCP Server 封装，使 `RepoScannerTool` 可被任意 MCP 客户端调用。
- [ ] 支持导出带统计图表的 HTML 复盘看板。

## 许可证

MIT License

## 作者

- GitHub: [@enderealP1g](https://github.com/enderealP1g)
