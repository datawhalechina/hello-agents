# 技术设计文档陪读助手

基于 HelloAgents 的命令行 demo，帮助开发者理解技术设计文档中的问题背景、方案推导、关键决策、取舍和待确认事项。回答会被要求附上对应标题和简短原文依据，方便读者核对。

## 功能

- 读取 Markdown 技术设计文档并生成结构化导读。
- 按“问题或约束 → 设计选择 → 预期结果”梳理方案逻辑。
- 标记文档没有解释的决策依据和风险信息。
- 在同一会话中围绕当前文档继续提问。

## 技术方案

- 使用 HelloAgents `SimpleAgent` 处理导读和后续问题。
- 使用一份系统提示词约束助手区分文档事实、推断和信息缺口。
- 将当前文档作为每轮问题的上下文，第一版不引入外部搜索、向量数据库或长期记忆。

## 快速开始

需要 Python 3.10 或更新版本，以及可供 HelloAgents 使用的 LLM 配置。

```bash
cd Co-creation-projects/zerolbsony-DesignDocCompanion
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

HelloAgents 需要模型名称、API 密钥和服务地址。本项目不在代码中保存密钥。

在项目目录创建 `.env` 文件（可从示例复制），并填入模型服务提供的真实配置。程序会从项目目录显式加载此文件：

```bash
cp .env.example .env
```

`.env` 至少需要包含 `LLM_MODEL_ID`、`LLM_API_KEY` 和 `LLM_BASE_URL`。例如，使用 OpenAI 兼容服务时：

```dotenv
LLM_MODEL_ID=你的模型名称
LLM_API_KEY=你的真实API密钥
LLM_BASE_URL=https://你的模型服务地址/v1
```

请将示例值替换成所选服务商提供的值。`.env` 含有密钥，不要提交到 Git。
每轮请求都会将完整文档发送到这里配置的模型服务，请确认文档内容符合该服务的数据处理要求。

```bash
python main.py sample_design.md
```

也可以将自己的 Markdown 文档路径作为参数。助手生成导读后，可输入问题继续追问，输入 `q` 退出。

## 示例问题

- 为什么方案选择消息队列？文档有解释队列选型吗？
- 文档中哪些问题可能导致重复发送？依据是什么？
- API 和 Worker 的职责边界是什么？
- 还有哪些设计细节需要在评审前补充？

## 如何验证

可使用 `sample_design.md` 检查导读是否覆盖异步发送动机、幂等处理、重试策略、失败状态及文档明确承认的队列恢复缺口。追问“为什么选择某个具体队列”时，助手应说明文档没有给出队列选型依据，而不是自行编造。

安装依赖后，运行以下测试检查提示词和 Agent 加载。样例测试会读取 `sample_design.md`，创建真实的 `SimpleAgent`，用模拟响应替代模型调用，无需 API 密钥。

```bash
python -m unittest
```

## 当前限制

- 目前通过终端读取本地 Markdown 文件，不含网页上传界面。
- 文档全文作为每轮请求上下文，超长文档可能超出模型上下文限制。
- 原文引句由模型生成，读者仍需回到文档核实。
- 当前版本没有跨文档记忆、仓库集成或自动化评估集。

## 作者

zerolbsony
