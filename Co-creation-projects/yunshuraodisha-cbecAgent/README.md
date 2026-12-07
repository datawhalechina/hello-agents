# 电商达人开发 Agent

> 基于 HelloAgents 的多智能体业务核心、文件驱动的 Python 任务服务，以及 DeepSeek Harness（DSH）前端。

## 项目状态

V1 已经实现并通过离线验证，包含：

- HelloAgents 多智能体团队；
- 达人发现、资料提取、规则筛选、Excel/CSV 导出；
- 英文合作邮件 dry-run；
- 任务检查点、暂停、恢复、全局停止；
- REST 与 MCP 服务；
- DSH 官方 bundle 插件；
- 自动化测试、Notebook 和评估报告。

真实 Instagram 浏览器/API 连接器仍是待核验的占位实现。V1 不发送真实邮件。DSH 插件已安装到当前 Desktop profile，Host 与 MCP 行均为 `active`，但面板尚未进行浏览器视觉验收。


## 中文快速开始

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 完整离线演示
python scripts/run_demo.py

# 运行测试
pytest

# 启动本地 REST + MCP 服务
python scripts/run_service.py
```

DSH 插件使用说明见 [DSH 插件说明](<dsh_bundle/README.md>)。

## 项目能做什么

1. 从合成样例中发现美国女装/女性穿搭 Instagram 候选人。
2. 提取公开资料字段，并记录成功、缺失、失败等状态。
3. 按配置执行筛选、用户名去重、风险标记和人工审核清单。
4. 导出 `influencers.xlsx`、`influencers.csv` 及审计文件。
5. 根据已验证的结构化资料生成个性化英文合作邮件。
6. 只记录 dry-run 结果，不发送真实邮件。
7. 支持任务检查点、暂停、恢复、全局停止和报告。
8. 通过本地 Python API、MCP 工具和 DSH 侧栏面板操作同一套业务。

## 系统架构

```text
DSH 界面 / 聊天
  -> DSH 插件（Host Adapter + Client 面板 + MCP Client）
  -> 本地 Python 服务（FastAPI + MCP）
  -> HelloAgents 协调者与专职 Agent
  -> 确定性工具与连接器
  -> Excel / CSV / JSON / Markdown 文件
```

DSH 只通过官方 bundle/plugin 扩展点接入，**不 fork、不修改 DSH 核心**。Python 的 JSON 任务状态是业务状态的唯一事实来源，DSH Job 不作为业务数据库。

## 安全与数据规则

- 不编造达人数据、指标、邮箱或活动事实。
- 一次达人发现任务只使用一种访问模式：`browser` 或 `official_api`。
- 单个字段最多重试三次，之后记录失败状态。
- 邮箱只做格式检测，不代表邮箱真实存在或可以送达。
- V1 不发送真实邮件。
- 不绕过登录、验证码、指纹识别、速率限制或平台访问控制。
- 不提交密钥、Cookie、Token、真实个人数据或运行输出。

## 环境要求

- Python 3.10+（开发使用 Python 3.12）
- Node.js 24.9+（仅验证/构建 DSH 插件时需要）
- Git

## 安装与配置

```bash
python -m venv .venv
# Windows 系统
.venv\Scripts\activate
# macOS/Linux 系统
source .venv/bin/activate

pip install -r requirements.txt
```

复制环境变量样例：

```bash
cp .env.example .env
```

根据需要修改 `.env`，不要提交该文件。

## 运行测试

```bash
pytest
```

## 启动本地服务

```bash
python scripts/run_service.py
```

默认绑定 `127.0.0.1:8765`：

- REST：`/api/v1`
- MCP：`/mcp`

## 离线演示

```bash
python scripts/run_demo.py
```

演示会生成：

- 达人发现 Excel/CSV 和审计文件；
- 邮件 dry-run 结果；
- Agent 协作记录；
- 评估指标。

输出位于 `output/demo/`，默认不进入 Git。

## 交互式 Notebook

```bash
jupyter lab main.ipynb
```

根目录 [main.ipynb](<main.ipynb>) 是课程提交入口；`notebooks/main.ipynb` 是同内容开发副本。

不安装 Jupyter 时，可执行轻量验证：

```bash
python scripts/validate_notebook.py
```

## DSH 集成

`dsh_bundle/` 包含：

- 调用 Python REST API 的 Host Adapter；
- 注册在 `sidebar.panellist` 与 `main` 的 Client 面板；
- 连接 `http://127.0.0.1:8765/mcp` 的 MCP Client；
- 中英文界面资源与原创图标。

安装和配置见 [DSH 插件说明](<dsh_bundle/README.md>)。

## 技术栈

- HelloAgents 1.0.1：多智能体与工具注册。
- Python 3.12、Pydantic、PyYAML：业务模型与配置。
- FastAPI、MCP：本地 REST 与 MCP 服务。
- openpyxl、pandas：Excel/CSV 数据处理。
- DSH 0.2.2-rc.5：官方 bundle/plugin 前端。
- pytest：自动化测试。

## 项目亮点

- 多智能体与确定性工具分层，Agent 不随意修改筛选规则。
- 文件驱动状态机，无业务数据库。
- 显式字段状态，禁止虚构缺失数据。
- DSH 官方扩展点接入，不 fork 核心。
- 完整离线演示，无平台密钥也可复现。

## 性能评估

评估结果见 [评估报告](<docs/EVALUATION.md>)。当前合成数据集上精确率、召回率、F1 和准确率均为 1.0；该结果只说明流水线正确，不代表真实场景泛化能力。

## 未来计划

- 核验并实现官方 Instagram API 连接器。
- 实现经审查的本地浏览器连接器。
- 在确认服务商规则后增加真实邮件发送。
- 将 DSH 面板迁移到专用类型化 Remote 服务，避免命令日志记录业务数据。
- 增加提示注入测试与浏览器视觉验收。

## 贡献指南

1. 先阅读 [项目规范](<AGENTS.md>) 和 [架构契约](<docs/ARCHITECTURE.md>)。
2. 新建功能分支。
3. 修改代码或中文文档。
4. 运行 `pytest`、离线演示和 DSH 插件验证。
5. 提交 PR，说明修改原因、验证结果和兼容性影响。

## 作者

- Git 作者：`zhangss`
- GitHub 用户名：待手动填写
- 联系邮箱：`a3290058735@163.com`

## 许可证

项目代码采用 MIT 许可证，见 [LICENSE](<LICENSE>)；中文说明见 [中文许可证说明](<LICENSE.zh.md>)。

## 致谢

- [Hello-Agents](https://github.com/datawhalechina/hello-agents)
- [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness)
