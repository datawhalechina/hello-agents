# ClinicalTriageAgent：生成与控制分离的临床智能分诊 Agent

> 基于 **ReAct 推理循环 + 否定感知症状账本 + 混合 RAG 溯源 + 多重临床安全护栏** 的轻量级门诊智能分诊系统，支持 **OpenAI 兼容大模型** 与 **离线确定性演示模式** 双轨运行。

## 📝 项目简介

在传统医疗导诊场景中，单纯依赖大模型自由生成往往存在三大风险：
1. **否定词误判**：将患者明确否认的症状（如“没有胸痛，但反复咳嗽”）当作阳性主诉；
2. **危急征象漏拦或幻觉**：面对胸痛、呼吸困难等红旗症状未能强制升级急诊，或在无依据时随意制造焦虑；
3. **科室与人群越界**：将儿童患者推荐至成人专科，或推荐无排班号源的科室。

**ClinicalTriageAgent** 采用**“生成与控制分离”**架构：让 LLM 负责语义理解与多步工具推理（ReAct），而将红旗拦截、否定词作用域判定、年龄/性别硬护栏、置信度校准与知识溯源全部收口到确定性控制层。

- 完整工程级参考实现（Java 21 + Spring Boot + LangChain4j + React 19 + HL7 FHIR R4）：[UniqueDevJing/CareNexus](https://github.com/UniqueDevJing/CareNexus)

## ✨ 核心功能

- [x] **否定感知症状账本（Negation-Aware Ledger）**：识别“没有/无/否认/不伴/排除”及“但/不过/却”转折作用域，区分阳性症状与阴性症状。
- [x] **危急征象红旗硬拦截（Red-Flag Guardrail）**：在 ReAct 推理前执行红旗规则匹配，命中高危组合时直接升级为 `EMERGENCY_GUIDANCE` 并锁定安全建议。
- [x] **受控只读工具中心（ToolCenter）**：提供 `symptom_tag_search`、`department_query`、`doctor_query`、`schedule_query`、`knowledge_retrieve` 五个只读工具，杜绝模型越权写库。
- [x] **混合 RRF 临床指南检索（Hybrid RAG）**：结合关键词与词频余弦相似度进行倒数排名融合（RRF），附带 `DECISION_SUPPORT_ONLY` 循证免责声明。
- [x] **人群与证据双校准（Verification & Guardrails）**：未满 14 周岁强制路由至儿科；缺少工具候选依据时自动封顶置信度（`0.45`）并转入人工复核（`NEEDS_REVIEW`）。

## 🛠️ 技术栈

- **HelloAgents 框架**：`hello-agents>=0.2.7`（`SimpleAgent`、`HelloAgentsLLM`、`ToolRegistry`、`Tool`、`ToolParameter`）
- **智能体范式**：ReAct（Reasoning + Acting）多轮只读工具调用
- **语言与运行环境**：Python 3.10+、Jupyter Notebook (`main.ipynb`)
- **离线演示兜底**：未配置 `LLM_API_KEY` / `OPENAI_API_KEY` 时自动启用本地确定性 ReAct 引擎
- **测试验证**：`pytest` / `verify_triage_agent.py`

## 🚀 快速开始

### 环境要求

- Python 3.10+

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置 API 密钥（可选）

```bash
cp .env.example .env
# 配置 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL_ID 后可运行 HelloAgents SimpleAgent 在线示例；
# 若暂不配置 API Key，场景 1~4 与校验测试仍可在离线确定性模式下完整运行。
```

### 运行项目

```bash
# 1. 运行自动化校验测试（任选其一）
pytest verify_triage_agent.py -v
python verify_triage_agent.py

# 2. 启动 Jupyter Notebook 交互式体验
jupyter lab
# 打开 main.ipynb 并依次运行所有单元格
```

## 📖 使用示例

### 方式一：离线确定性分诊引擎（无需 API Key）

```python
from triage_agent import ClinicalTriageAgent, PatientProfile

agent = ClinicalTriageAgent()
profile = PatientProfile(patient_id=1001, name="张先生", gender="M", age=32)

result = agent.triage(
    user_text="没有胸痛和呼吸困难，但咳嗽、低热三天，咽痛明显",
    profile=profile,
)
print(result.to_dict())
```

### 方式二：接入 `HelloAgents` 框架（`SimpleAgent` + `ToolRegistry`）

```python
from triage_agent import create_hello_agents_triage_agent

ha_agent = create_hello_agents_triage_agent()
reply = ha_agent.run("我今年32岁男性，没有胸痛，但咳嗽、低热三天，应该挂什么科？")
print(reply)
```

输出核心字段示例：

```json
{
  "status": "CONFIRMED",
  "episode_state": "TRIAGED",
  "department": "呼吸内科",
  "doctor": "林医生（副主任医师）",
  "urgency_level": "ROUTINE",
  "confidence": 0.84,
  "red_flag": false,
  "facts": {
    "positive": ["咳嗽", "低热", "咽痛"],
    "negative": ["胸痛", "呼吸困难"]
  }
}
```

## 🎯 项目亮点

- **零门槛可复现**：不依赖外部数据库或付费 Key 即可在 Notebook 中完整跑通 4 类典型临床分诊场景。
- **可观测推理轨迹**：完整记录每一步 `Thought -> Tool -> Observation` 证据链与护栏触发记录。
- **安全优先**：遵循“生成与控制分离”原则，确保关键医疗决策受规则与可验证数据约束。

## 🤝 贡献指南

欢迎通过 Issue 与 Pull Request 交流改进建议！

## 📄 许可证

MIT License

## 👤 作者

- GitHub: [@UniqueDevJing](https://github.com/UniqueDevJing)
- Email: `3573851322@qq.com`

## 🙏 致谢

感谢 Datawhale 社区和 Hello-Agents 项目提供优秀的开源共创平台！
