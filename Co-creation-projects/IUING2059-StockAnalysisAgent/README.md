# StockAnalysisAgent（多智能体 A 股学术研报系统）

> 基于 hello-agents 框架的多智能体协作 A 股客观研究报告生成系统。

## 📝 项目简介

本项目是一个专为**学术研究场景**设计的多智能体股票分析系统。针对通用大模型在金融领域容易产生幻觉、违规给出投资建议的问题，系统基于 **hello-agents 1.0.1** 的 `Tool` 体系，将两个专业子 Agent 封装为标准 Tool（`MarketDataTool`、`NewsSentimentTool`），由主控 `StockAnalysisMaster` 使用 `ThreadPoolExecutor(max_workers=2)` **并发调用两个工具**，汇总行情与舆情两份 JSON 数据后，通过 `HelloAgentsLLM` 生成一份结构固定、客观中立、无任何投资建议的学术研报。

**解决的问题**：
- 通用大模型直接问股票容易编造数据、给出"建议买入"等违规表述；
- 多数据源（行情 + 舆情）人工整合效率低、格式不统一；
- 传统单体脚本难以扩展新数据源。

**特色功能**：
- 一切皆为 Tool：行情采集、舆情分析均继承 hello-agents 的 `Tool` 基类，用 `ToolParameter` 声明入参、用 `ToolResponse` 统一返回状态与数据；主控只依赖工具的 `run(parameters)` 接口，新增数据源只需再实现一个 Tool 并提交到线程池；
- 双 Tool 并行：主控 `StockAnalysisMaster` 用线程池同时启动行情 Tool 与舆情 Tool；舆情 Tool 内部再保留 `ThreadPoolExecutor`（并发度 3）并发调用大模型分析多条新闻，并带限流退避；
- 防幻觉约束：System Prompt 中硬性禁止预测涨跌、禁止给出买卖建议、强制附免责声明；
- 缓存与降级：新闻数据按日缓存，支持 `default_limit` 降级，演示时不卡死。

**适用场景**：毕业设计、课程项目、金融 NLP 学术研究演示。

## ✨ 核心功能

- [x] **hello-agents 工具化封装**：`MarketDataTool`（`market_data_collector`）与 `NewsSentimentTool`（`news_sentiment_analyzer`）继承 hello-agents 的 `Tool`，用 `ToolParameter` 声明入参、用 `ToolResponse` 统一返回状态与数据；主控 `StockAnalysisMaster` 使用 `ThreadPoolExecutor(max_workers=2)` 并发调用两个工具，属于显式并行编排，不依赖模型自主调度。
- [x] **两级并发**：主控线程池负责"行情 Tool + 舆情 Tool"并行；舆情 Tool 内部再用 `ThreadPoolExecutor(max_workers=3)` 并行分析多条新闻，配合 `RateLimitError` 的 5s/10s/15s 递增退避。
- [x] **数据聚合与兼容**：兼容 Pydantic 对象与普通 Dict，统一序列化为标准 JSON 作为 Prompt 输入。
- [x] **防幻觉 Prompt 约束**：System Prompt 中设定"硬性约束"优先级，禁止预测股价、编造数据、给出买卖建议。
- [x] **缺失数据兜底**：子 Tool 抛错或数据缺失时，主控将该路数据置为"无数据"，报告对应模块必须如实标注"数据缺失"，严禁脑补。
- [x] **新闻日级缓存**：命中当日缓存直接从本地 JSON 读取，避免重复爬取与重复 LLM 调用。

## 🛠️ 技术栈

- **Python 3.10+**（实测环境 Python 3.12）
- **HelloAgents 1.0.1**：`HelloAgentsLLM`（主控 LLM 客户端）、`Tool` / `ToolParameter` / `ToolResponse` / `ToolErrorCode`（自定义工具封装）；`src/tools/registry_builder.py` 另提供 `ToolRegistry` 可选注册入口，便于后续接入支持原生工具调用的 Agent
- **编排方式**：显式并行编排（`ThreadPoolExecutor` 并发采集 → 汇总 JSON → 单次 LLM 生成）+ Prompt 层的 Plan-and-Solve 约束（模型在内部先规划数据是否齐备再撰写，不是自主调度循环）
- **数据与工具**：AkShare（行情 / 新闻）、httpx（舆情爬取，`trust_env=False` 绕过系统代理）、OpenAI 兼容的 LLM 接口；新闻单条分析使用 LangChain `ChatOpenAI`
- **数据校验**：Pydantic（子 Agent 结构化返回）
- **并发**：`concurrent.futures.ThreadPoolExecutor`
- **配置**：python-dotenv

## 🚀 快速开始

### 环境要求

- Python 3.10+（实测环境 Python 3.12）
- 可访问 AkShare 数据源与大模型 API 的网络环境
- 推荐在 PyCharm 或 Jupyter Notebook 中运行

### 安装依赖

`requirements.txt` 已锁定实测通过的核心版本（`hello-agents==1.0.1`、`langchain-openai==1.0.3`、`langchain-core==1.2.31`、`openai==1.109.1`）：

```bash
pip install -r requirements.txt
```

> 说明：新闻舆情模块（`src/agent/NewsSentimentAgent/news_tools/llm_analyzer.py`）直接依赖 `langchain-openai` 与 `langchain-core`，已补入 `requirements.txt`。`openai` 固定为 1.109.1 是因为 hello-agents 1.0.1 要求 `openai<1.110`，而 langchain-openai ≥1.1 要求 `openai>=2.20`，会与框架冲突。

### 配置 API 密钥

在项目根目录创建 `.env` 文件（可复制 `.env.example`）：

```bash
cp .env.example .env
```

填入 hello-agents 约定的配置项（主控 `HelloAgentsLLM` 与新闻模块的 `ChatOpenAI` 共用）：

```env
LLM_MODEL_ID=Qwen/Qwen2.5-7B-Instruct
LLM_API_KEY=sk-your-api-key-here
LLM_BASE_URL=https://api.siliconflow.cn/v1
```

### 运行项目

**方式一：Jupyter Notebook（主入口）**

```bash
cd Co-creation-projects/IUING2059-StockAnalysisAgent
jupyter lab
# 打开 main.ipynb，修改 target_stock 后运行全部单元格
```

**方式二：命令行直接调用主控**

```bash
cd Co-creation-projects/IUING2059-StockAnalysisAgent
python -c "from src.agent.master_agent import StockAnalysisMaster; print(StockAnalysisMaster().run('600519'))"
```

> 请在项目根目录 `IUING2059-StockAnalysisAgent/` 下运行，`.env` 与缓存目录（`./news_data_cache`、`./stock_data_cache`）均按当前目录解析。

## 📖 使用示例

`main.ipynb` 与命令行方式等价，核心代码只有三行：

```python
from src.agent.master_agent import StockAnalysisMaster

master = StockAnalysisMaster()          # 创建行情 Tool、舆情 Tool（default_limit=2）与 HelloAgentsLLM
report = master.run("600519")           # 线程池并发调用两个 Tool，再调用 LLM 生成研报
print(report)
```

**主控内部实际执行流程**（`src/agent/master_agent/master_agent.py`）：

1. `ThreadPoolExecutor(max_workers=2)` 同时提交 `market_tool.run({"stock_code": symbol})` 与 `news_tool.run({"stock_code": symbol})`；
2. `MarketDataTool` 调用 `StockDataAgent.run(symbol, dims=["quote", "valuation", "technical", "fundamental"])`，`NewsSentimentTool` 调用 `NewsSentimentAgent.run(symbol)`（其内部再并发分析新闻），两者均返回 `ToolResponse`；
3. 主控读取 `resp.status` 判断成功与否：成功则取 `resp.data`，失败则打印 `resp.error_info` 中的错误信息，并将该路数据置为"无数据"；
4. 将两份数据序列化为 JSON，交给 `build_master_user_prompt()` 拼装 Prompt，调用 `HelloAgentsLLM.invoke()` 生成最终研报。

**输出报告结构**（严格 6 大模块）：

1. 标的基础概况
2. 行情概览
3. 基本面与估值
4. 技术指标解读
5. 舆情分析总结（直接引用 Top 利好/利空）
6. 综合总结与风险提示 + 免责声明

*（注：子 Tool 数据采集失败时，对应模块显示"数据缺失/采集失败"。）*

## 🎯 项目亮点

- **并行编排清晰可控**：两路数据采集互不依赖，由主控线程池并发执行；单路失败互不影响，主控分别捕获异常与错误状态后仍可继续生成报告。
- **Plan-and-Solve 提示词约束**：System / User Prompt 要求模型先在内部规划"数据是否齐备、是否存在 error_msg"，再按固定结构撰写。它属于提示词层面的两阶段约束，不改变主控的固定并行编排，只约束撰写阶段，用于降低复杂多源数据下的幻觉率。
- **绝对合规与防诱导**：通过硬性 Prompt 约束屏蔽"大概率上涨""建议关注"等煽动性词汇，完全符合毕业设计与学术研究要求。
- **工程化容错**：
  - 兼容 Pydantic 与 Dict 两种返回形态（`hasattr(obj, 'model_dump_json')`）；
  - 兼容 hello-agents 1.0.1 的 `ToolStatus` 枚举与 `error_info` 错误结构；
  - 舆情 Tool 内部并发度 3 + 限流递增退避；主控层两路线程池并发；
  - 新闻日级缓存 + `default_limit` 降级，演示零卡死。
- **依赖自洽**：`requirements.txt` 锁定实测通过的框架与 LangChain 组合，解决 `openai` 版本冲突，全新环境可按文档直接复现主入口。

## 📊 性能评估

基于历史真实运行日志（2026-10-27，600519 贵州茅台，Qwen2.5-7B-Instruct）：

| 阶段 | 耗时 |
| :--- | :--- |
| 舆情 Tool 内部并发分析（2 条新闻，并发度 3） | 3.49 秒 |
| 主 Agent 双 Tool 调度总耗时（含缓存命中） | 5.70 秒 |
| 主 LLM 撰写最终研报 | 24.60 秒 |
| **端到端总耗时** | **约 25 秒** |

- **准确率**：报告结构 6 大模块齐全率 100%（数据缺失时按规范降级）；
- **防幻觉指标**：报告中未出现任何预测涨跌、目标价或买卖建议表述；
- **响应时间**：单只股票全维度诊断通常 30 秒内完成，受 LLM 首字延迟影响较大（Qwen2.5-7B 在长 prompt 下约为 15~30 秒）。
- **提醒**：1.本测试因为模型限制，如果条件允许，建议采用更大的模型，目前的模型容易出现幻觉，存在“做主观定性和后市预测”和“变相预测”等问题，小模型“指令遵从能力”很弱，如果还是要用小模型，建议优化Prompt文件，加强约束。
            2.本模型中MarketDataCollectorAgent底层采用Akshare去爬取数据，目前封装了三个接口，首先访问东方财富的接口，第一次可能成功，后面可能风控，可以打一个补丁 pip install akshare-proxy-patch 然后去该补丁的网站充值获得 token，可能可以减少反爬虫的概率，如果不行，则会更换到腾讯的接口拿数据，最后是新浪接口，然后会存储在本地，同一天访问可以直接访问本地数据，如果对数据精度要求过高，可能会没有办法拿到精确数据，但是这样可以减少反爬虫概率。

## 🔮 未来计划

- [ ] **接入 MCP 服务**：将 `MarketDataTool` 与 `NewsSentimentTool` 改造为标准 MCP Server，实现跨语言、跨进程的灵活插拔（hello-agents 的 Tool 体系已为此铺路）。
- [ ] **RAG 检索增强**：针对财报长文本建立向量索引，辅助基本面深度问答。
- [ ] **异步化改造**：将主控与 Tool 内部的 `ThreadPoolExecutor` 升级为 `asyncio`，进一步提升高并发下的资源利用率。
- [ ] **字段语义对齐**：在 Tool 返回值中补齐 `trade_date`、`volume_change_pct`、`top_positive`、`top_negative` 等字段，减少主 Agent 二次推断，提升小模型输出稳定性。

## 🤝 贡献指南

欢迎提出 Issue 和 Pull Request！

## 📄 许可证

MIT License

## 👤 作者

- GitHub: [@IUING2059](https://github.com/IUING2059)
- Email: iuing2059@foxmail.com

## 🙏 致谢

感谢 Datawhale 社区和 Hello-Agents 项目提供的多智能体范式与框架支持。