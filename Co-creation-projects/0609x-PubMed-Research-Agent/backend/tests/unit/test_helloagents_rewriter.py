"""Exercise the real agent and model SDK. Only external transports are replaced."""

import json
import logging
from contextlib import nullcontext
from unittest.mock import Mock

import httpx
import pytest
from hello_agents import SimpleAgent
from hello_agents.core.llm_response import LLMResponse

from backend.agents import helloagents_rewriter
from backend.agents.helloagents_rewriter import HelloAgentsRewriter
from backend.agents.query_rewrite import QUERY_REWRITE_SYSTEM, QueryRewriter
from backend.app.core.config import Settings
from backend.services.agent_factory import build_agent
from backend.services.prompt_cache import PromptCache
from backend.tools.pubmed_tool import PubMedSearchResult
from backend.tests.unit.test_prompt_cache import FakeRedis


def test_production_rewrite_reaches_search(monkeypatch, tmp_path, caplog):
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.INFO)
    settings = Settings(
        _env_file=None, llm_api_base="https://model.invalid/v1",
        llm_api_key="synthetic-only", llm_model="review-model", llm_timeout=67,
        llm_temperature=0.2, llm_max_tokens=321,
        prompt_cache_backend="disk", neo4j_enabled=False, pubmed_email="demo@example.org",
    )
    requests, searches, turns = [], [], []
    rewritten = "sleep quality[Title/Abstract]"

    def respond(self, request):
        requests.append(request)
        return httpx.Response(200, json={
            "id": "fixture", "object": "chat.completion", "created": 1,
            "model": settings.llm_model,
            "choices": [{"index": 0, "finish_reason": "stop", "message": {
                "role": "assistant", "content": json.dumps({"pubmed_query": rewritten}),
            }}],
        })

    def search(query, **kwargs):
        searches.append(query)
        return PubMedSearchResult(query=query, total_count=0)

    # Observe the completed SDK turn without stubbing run() or its return value.
    def observe_agent(*args, **kwargs):
        agent = SimpleAgent(*args, **kwargs)
        turns.append(agent)
        return agent

    monkeypatch.setattr(helloagents_rewriter, "SimpleAgent", observe_agent)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    agent = build_agent(settings)
    monkeypatch.setattr(agent.pubmed, "search", search)
    query = "private input for testing"
    agent.research(query, search_mode="keyword")
    assert searches == [query] and not requests and not turns
    report = agent.research(query, search_mode="advanced")
    assert report.rewritten_query == rewritten
    assert searches == [query, rewritten]
    assert len(turns) == len(requests) == 1
    assert json.loads(turns[0].last_run.answer)["pubmed_query"] == rewritten
    request = requests[0]
    assert str(request.url) == "https://model.invalid/v1/chat/completions"
    assert request.extensions["timeout"]["read"] == 67
    body = json.loads(request.content)
    assert body["model"] == "review-model"
    assert body["temperature"] == 0.2 and body["max_tokens"] == 321
    assert body["messages"][0]["content"] == QUERY_REWRITE_SYSTEM
    assert query in body["messages"][-1]["content"]
    assert query not in caplog.text and settings.llm_api_key not in caplog.text
    agent.research(query, search_mode="advanced")
    assert len(requests) == 1 and searches[-1] == rewritten
    agent.research("different request", search_mode="advanced")
    assert len(turns) == len(requests) == 2
    assert query not in requests[-1].content.decode()


def make_rewriter(model, cache=None):
    adapter = HelloAgentsRewriter(lambda: nullcontext(model), (model.model,))
    return QueryRewriter(None, cache=cache, advanced=adapter)


@pytest.mark.parametrize("bad", [
    "", "not json", "{}", "[]", '{"pubmed_query":"  "}', '{"pubmed_query":42}',
    '{"pubmed_query":"q","concepts":"bad"}', '{"pubmed_query":"q","mesh_terms":[1]}',
    TimeoutError("private detail"), RuntimeError("private detail"),
])
def test_failure_is_not_cached(bad, tmp_path, caplog):
    model = Mock(model="fixture")
    good = LLMResponse('```json\n{"pubmed_query":"ok"}\n```', model.model)
    first = bad if isinstance(bad, Exception) else LLMResponse(bad, model.model)
    model.invoke.side_effect = [first, good]
    cache = PromptCache(cache_dir=str(tmp_path))
    rewriter = make_rewriter(model, cache)
    result, fallback = rewriter.rewrite_with_status("private input")
    assert fallback and result == {
        "original": "private input", "pubmed_query": "private input",
        "concepts": [], "mesh_terms": [], "cached": False,
    }
    assert "private input" not in caplog.text and "private detail" not in caplog.text
    result, fallback = rewriter.rewrite_with_status("private input")
    assert not fallback and result["pubmed_query"] == "ok"
    assert model.invoke.call_count == 2


@pytest.mark.parametrize("backend", ["disk", "redis"])
def test_versioned_shared_cache_separates_models(backend, monkeypatch, tmp_path):
    options = {"cache_dir": str(tmp_path)}
    if backend == "redis":
        redis = FakeRedis()
        monkeypatch.setattr("backend.services.prompt_cache.redis_lib.Redis.from_url",
                            lambda *args, **kwargs: redis)
        options["redis_url"] = "redis://cache/1"
    cache = PromptCache(**options)
    cache.set("query-rewrite:sleep", {"pubmed_query": "stale"})
    for name in ("one", "two"):
        model = Mock(model=name)
        model.invoke.return_value = LLMResponse(json.dumps({"pubmed_query": name}), name)
        rewriter = make_rewriter(model, cache)
        assert rewriter.rewrite("sleep")["pubmed_query"] == name
        assert rewriter.rewrite("sleep")["cached"]
        other = make_rewriter(model, PromptCache(**options))
        assert other.rewrite("sleep")["cached"]
        model.invoke.assert_called_once()
