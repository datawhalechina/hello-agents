"""Two HelloAgents roles share a bounded set of evidence tools."""
import json
import os

from hello_agents import HelloAgentsLLM, SimpleAgent, ToolRegistry

from audit import KEYS, conflicts, coverage, preview_quarantine, verdict


class LocalPolicy:
    """Deterministic decision adapter for reproducible, key-free demonstrations."""
    def invoke(self, messages, **kwargs):
        state = json.loads(messages[-1]["content"])
        candidates = state["choices"]
        if state["role"] == "inspect":
            choice = max(candidates, key=lambda f: state["available"][f])
        else:
            choice = max(candidates, key=lambda f: state["affected_samples"][f])
        return json.dumps({"choice": choice})


def decide(agent, state, trace):
    """Accept only actions available in this state, preserving audit coverage."""
    options = state["choices"]
    try:
        answer = agent.run(json.dumps(state, ensure_ascii=False))
        choice = json.loads(answer)["choice"]
        if choice not in options:
            raise ValueError("unavailable choice")
        source = "角色选择"
    except Exception:
        choice = options[0]
        source = "规则接管（角色响应异常）"
    trace.append({"role": state["role"], "choice": choice, "source": source})
    return choice


def run(manifest, mode="local", independent=True, llm=None):
    if llm is None:
        if mode == "live":
            required = ("LLM_API_KEY", "LLM_MODEL_ID", "LLM_BASE_URL")
            if any(not os.environ.get(key) for key in required):
                raise ValueError("模型模式需要配置 " + "、".join(required))
            llm = HelloAgentsLLM(provider="auto", temperature=0, timeout=30)
        else:
            llm = LocalPolicy()
    contract = '从 choices 选一项，严格返回 JSON 对象 {"choice":"字段名"}。'
    inspector = SimpleAgent("审计员", llm, "优先检查覆盖更多样本的证据。" + contract)
    planner = SimpleAgent("修复员", llm, "优先处理影响样本较多的证据，兼顾后续隔离代价。" + contract)
    rules = list(KEYS) if independent else ["sha256"]
    original = manifest.rows
    active = original
    registry = ToolRegistry()
    for field in rules:
        registry.register_function(field, KEYS[field],
            lambda _, f=field: json.dumps(conflicts(active, f), ensure_ascii=False))

    def inspect(field):
        result = json.loads(registry.execute_tool(field, ""))
        if not isinstance(result, list):
            raise ValueError("审计工具未返回有效证据。")
        return result

    trace, before, quarantine = [], {}, {}
    available = coverage(original, rules)
    pending = rules.copy()
    while pending:
        field = decide(inspector, {"role": "inspect", "choices": pending,
                                   "available": available}, trace)
        before[field] = inspect(field)
        pending.remove(field)

    current = before
    while any(current.values()):
        choices = [f for f in rules if current[f]]
        affected = {f: sum(len(g["members"]) for g in current[f]) for f in choices}
        costs = {f: len(preview_quarantine(current[f])) for f in choices}
        field = decide(planner, {"role": "repair", "choices": choices,
                                 "affected_samples": affected, "quarantine_cost": costs}, trace)
        removed = preview_quarantine(current[field])
        quarantine.update(removed)
        active = [row for row in active if row["sample_id"] not in removed]
        trace[-1]["removed"] = len(removed)
        # Removal cannot create a new cross-split group. Recheck every enabled rule.
        current = {f: inspect(f) for f in rules}

    after_counts = coverage(active, rules)
    report = {"mode": mode, "independent": independent, "rules": rules, "rows": len(original),
              "splits": sorted({r["split"] for r in original}), "available": available,
              "before": before, "status": verdict(original, before, available),
              "after": current, "remaining": len(active), "after_available": after_counts,
              "after_status": verdict(active, current, after_counts),
              "quarantine": list(quarantine.values()), "trace": trace}
    return report, active
