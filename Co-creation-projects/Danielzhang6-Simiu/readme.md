```markdown
# Simiu - 最小化脚本驱动仿真智能体

## 📝 项目简介

Simiu 是一个基于 `HelloAgents 0.2.x` 搭建的最小化仿真辅助智能体实践项目。本项目绕过脆弱的图形界面（GUI）点击，采用**纯脚本驱动**的方式，面向高校科研人员与工程技术人员，验证“执行仿真脚本 → 捕获终端报错与数值结果 → 输出结构化诊断与参数修改建议”的最小工程闭环。

当前版本为 `v0.1` 起步阶段，聚焦于 Python 编写的轻量级数值仿真算例，后续再逐步扩展至商业软件脚本接口（如 COMSOL LiveLink、PyAnsys）及自动化自修复循环。

### 项目目录

```text
Danielzhang6-simiu-agent/
├── README.md
├── requirements.txt
├── .gitignore                 # 忽略 .env 及大体积仿真结果文件
├── main.ipynb                 # 待开发，演示完整仿真诊断流程
├── data/                      # 轻量级仿真脚本与测试用例
├── outputs/
│   └── screenshots/           # 演示截图（大体积数据文件不提交）
└── src/
    ├── agents/                # 仿真诊断智能体实现
    ├── tools/                 # 脚本执行与结果检查工具
    └── utils/                 # 日志截断与公共辅助逻辑

```

## ✨ 核心功能

以下为最小化版本（MVP）计划实现的核心功能，当前处于开发准备阶段：

* **受控脚本执行**：通过工具调用在子进程中运行指定 Python 仿真脚本，内置超时保护（Timeout），自动捕获并截断终端标准输出（`stdout`）与报错日志（`stderr`）。
* **数值结果基础检查**：读取仿真生成的轻量级数据文件（如 `.csv` 或 `.npy`），自动提取极值、维度及 `NaN`/`Inf` 异常状态，为大模型提供确定性的硬数据。
* **结构化诊断报告**：结合脚本代码、运行日志与数值检查结果，输出包含报错原因定位与参数调整建议的 Markdown 报告。

## 🛠️ 技术栈

* **HelloAgents 0.2.x**：沿用教程中的 `SimpleAgent` 与 `ToolRegistry` 工具调用方式。
* **Python 标准库与科学计算基础库**：使用 `subprocess`、`pathlib`、`json` 实现脚本执行与文件处理，使用 `numpy` 完成基础数值结果检查。
* **大语言模型 API**：通过 `HelloAgentsLLM` 接入所选模型服务。
* **JupyterLab / Notebook**：展示完整工具调用链、诊断过程与实验记录。
* **python-dotenv**：加载本地 `.env` 中的模型配置。

后续根据实际测试结果评估多智能体分工、报错自动重试闭环（ReAct / 状态机）及 RAG 文献比对，当前尚未实现。

## 🚀 快速开始

### 环境要求

* Windows + PowerShell，建议使用 conda 管理环境。
* Python 3.12。
* 可用的模型服务地址、模型名称与 API 密钥。
* 本文档只准备开发环境；完整运行需先实现 `main.ipynb` 和相关工具。

### 安装依赖

已有 `helloagents` 环境时，直接激活，不要重复创建：

```powershell
conda activate helloagents
cd D:\zdl\CodeReviewAgent\hello-agents\Co-creation-projects\Danielzhang6-simiu-agent
python -m pip install -r requirements.txt

```

首次使用且尚未创建环境时，先执行：

```powershell
conda create -n helloagents python=3.12 pip -y
conda activate helloagents

```

依赖按教程保留 `hello-agents[all]`，并限定在 `0.2.x` 范围，避免自动升级到接口不同的 `1.x`。全量扩展包含较多依赖，实际安装兼容性仍需在目标环境验证；后续可按项目实际使用的功能精简。

### 配置 API 密钥与忽略规则

在当前项目目录手动创建 `.env` 文件，填写自己的模型服务信息：

```dotenv
LLM_MODEL_ID=your-model-id
LLM_API_KEY=your-api-key
LLM_BASE_URL=[https://your-provider.example/v1](https://your-provider.example/v1)
LLM_TIMEOUT=60

```

开发 Notebook 时，使用 `load_dotenv()` 加载配置。请勿将真实密钥或大体积仿真数据提交到 Git，建议在 `.gitignore` 中加入以下规则：

```gitignore
.env
*.csv
*.npy
*.vtu
*.mph
outputs/*.md

```

### 运行项目

```powershell
conda activate helloagents
jupyter lab

```

待 `main.ipynb` 实现后，打开它并选择 `helloagents` 对应的 Python 内核，按顺序运行单元格。也可在 VS Code 中打开 Notebook，并在右上角选择同一个内核。

## 📖 使用示例

以下为计划中的演示流程，相关文件尚未创建：

1. 在 `data/` 中准备待运行的轻量级仿真脚本（例如带数值不稳定隐患的一维瞬态热传导脚本 `sim_case_1d_heat.py`）。
2. 在 `data/test_cases.json` 中记录算例说明与预期排查出的问题。
3. 运行 `main.ipynb`，由 `SimpleAgent` 调用 `run_sim_script` 和 `inspect_result` 工具获取执行日志与数值特征。
4. 查看 `outputs/sim_report.md` 中生成的诊断报告。
5. 根据报告人工核实物理参数与数值设置，并决定是否修改脚本重跑。

预期报告结构：

```markdown
# 仿真分析报告
## 算例与参数概览
## 执行状态与报错诊断
## 关键数值结果（极值/稳定性/异常检查）
## 参数或脚本修改建议

```

模型生成的诊断与修改建议需要人工复核，不等同于经过严格数值验证的物理结论。

## 🎯 项目亮点

以下为设计目标，待开发与演示验证：

* **脚本驱动而非 GUI 操控**：通过命令行子进程与确定性脚本接口获取真实报错，避免视觉操控的高脆弱性。
* **硬数据辅助语义诊断**：先用确定性代码提取 `NaN`/发散/极值信息，再交给大模型分析，降低幻觉。
* **模块化扩展**：在 `src/tools/` 中逐步挂载日志压缩器、守恒校验脚本或外部求解器接口。
* **Notebook 透明记录**：完整保留输入参数、工具调用结果、模型输出与后续评测过程。

## 📊 性能评估

当前尚未开展评估，不提供未经测试的准确率或耗时数据。后续计划在固定仿真算例集上记录：

| 指标 | 评估方式 | 当前结果 |
| --- | --- | --- |
| 脚本执行成功率 | 工具正常拉起并捕获完整日志/结果的比例 | 待评估 |
| 报错定位准确性 | 将 Agent 诊断原因与人工标注的真实 Bug 逐项比对 | 待评估 |
| 响应时间 | 记录单次诊断的端到端耗时（区分脚本计算与模型推理） | 待评估 |
| 调用成本 | 在服务支持时记录模型 Token 用量与费用 | 待评估 |
| 报告完整性 | 检查参数概览、报错诊断、数值检查与修改建议是否齐全 | 待评估 |

## 🔮 未来计划

* [ ] 实现带超时保护的 `run_sim_script` 与数值异常检查工具 `inspect_result`。
* [ ] 完成 `SimpleAgent` 封装及 `main.ipynb` 演示流程。
* [ ] 准备 2~3 个典型物理仿真测试脚本（含语法错误与数值发散算例）。
* [ ] 处理脚本超时、空输出、超长日志截断、模型超时等异常。
* [ ] 建立固定测试集，记录真实评测数据。
* [ ] 评估“自动修改脚本并重跑”的自修复闭环，以及商业仿真软件脚本接口的接入。

## 🤝 贡献指南

欢迎通过 Issue 讨论需求，通过 Pull Request 提交改进。提交时请说明修改目的与验证方式，并同步更新依赖和文档。

根据项目规范，仓库总大小应不超过 **5 MB**；仿真过程中产生的大体积网格文件、场数据结果及演示视频请勿直接提交，必要时请使用外部资源链接。当前部分目录为空，Git 不会单独跟踪空文件夹；后续添加实际文件后，目录才会随提交保存。

## 📄 许可证

遵循本仓库的 [suspicious link removed]。

## 👤 作者

* GitHub：[@Danielzhang6](https://github.com/Danielzhang6)
* 项目位置：`Co-creation-projects/Danielzhang6-simiu-agent/`

## 🙏 致谢

感谢 Datawhale 社区、Hello-Agents 教程及 HelloAgents 框架提供的学习资料和示例。

