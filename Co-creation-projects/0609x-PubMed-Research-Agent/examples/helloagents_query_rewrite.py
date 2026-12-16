"""Run the production rewrite stage without starting any search services."""

import argparse
import json
from contextlib import nullcontext
from importlib.metadata import version
from pathlib import Path

from hello_agents.core.llm_response import LLMResponse

from backend.agents.helloagents_rewriter import HelloAgentsRewriter
from backend.agents.query_rewrite import QueryRewriter


class OfflineModel:
    """Deterministic model boundary. SimpleAgent still builds and sends messages."""

    model = "offline-fixture"

    def __init__(self, samples):
        self.samples = samples

    def invoke(self, messages, **kwargs):
        prompt = messages[-1]["content"]
        for sample in self.samples:
            if sample["query"] in prompt:
                return LLMResponse(json.dumps(sample["offline_response"]), model=self.model)
        raise ValueError("No matching offline example")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--live", action="store_true")
    args = parser.parse_args()
    samples = json.loads(Path(__file__).with_name("sample_queries.json").read_text("utf-8"))
    if args.offline:
        model = OfflineModel(samples)
        adapter = HelloAgentsRewriter(lambda: nullcontext(model), (model.model,))
    else:
        # Import settings only here. Offline must never load the application .env.
        from backend.app.core.config import settings

        required = ("llm_api_base", "llm_api_key", "llm_model")
        missing = [k.upper() for k in required if k not in settings.model_fields_set
                   or not getattr(settings, k).strip()]
        if missing or settings.llm_api_key == "sk-your-api-key-here":
            parser.error("Set LLM_API_BASE, LLM_API_KEY and LLM_MODEL explicitly for --live.")
        adapter = HelloAgentsRewriter.from_settings(settings)

    rewriter = QueryRewriter(None, advanced=adapter)
    rows = []
    for sample in samples:
        result, fallback = rewriter.rewrite_with_status(sample["query"])
        rows.append({"id": sample["id"], **result, "fallback": fallback})
    print(json.dumps({
        "hello-agents": version("hello-agents"),
        "agent": "SimpleAgent",
        "mode": "offline" if args.offline else "live",
        "results": rows,
    }, indent=2, ensure_ascii=False))
    return int(any(row["fallback"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
