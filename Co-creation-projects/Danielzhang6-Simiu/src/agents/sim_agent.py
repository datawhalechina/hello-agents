import os
from pathlib import Path
import requests

from src.tools.sim_tools import run_sim_script
from .prompts import SIM_DIAGNOSIS_SYSTEM_PROMPT


def _load_env():
    """读取项目根目录下的 .env 文件"""
    for env_path in (Path(".env"), Path(__file__).resolve().parents[2] / ".env"):
        if not env_path.exists():
            continue
        with open(env_path, "r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        break


def ask_llm(user_message, system_prompt=SIM_DIAGNOSIS_SYSTEM_PROMPT):
    """给大模型发一次请求并返回回复文本"""
    _load_env()

    url = f"{os.getenv('LLM_BASE_URL', '').rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {os.getenv('LLM_API_KEY', '')}"}
    payload = {
        "model": os.getenv("LLM_MODEL_ID", ""),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
    }

    resp = requests.post(url, json=payload, headers=headers, timeout=60)
    if resp.status_code == 200:
        return resp.json()["choices"][0]["message"]["content"]
    else:
        raise RuntimeError(f"请求失败 ({resp.status_code}): {resp.text}")


def diagnose(script_path, case_note="无"):
    """运行本地脚本，并把源码和运行日志发给大模型诊断"""
    if not os.path.isfile(script_path):
        return f"错误：找不到脚本 {script_path}"

    f = open(script_path, "r", encoding="utf-8")  # 1. 打开文件，存进变量 f
    code = f.read()                               # 2. 把里面的字全读出来，存进变量 code
    f.close()                                     # 3. 关掉文件

    exec_log = run_sim_script(script_path)

    user_prompt = f"""请基于下面的仿真源码和真实运行日志，直接给出诊断报告。

算例说明：{case_note}

### 源码
```python
{code}
```

### 真实运行日志
```text
{exec_log}
```"""

    return ask_llm(user_prompt)