"""One stateless HelloAgents turn per advanced-query cache miss."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field

from hello_agents import AgentComponents, Config, HelloAgentsLLM, SimpleAgent


class _SingleTurnCounter:
    """Estimate history size locally. The SDK default may download token tables."""

    def count_message(self, message) -> int:
        return 4 + len(message.content.encode("utf-8"))

    def count_messages(self, messages) -> int:
        return sum(self.count_message(message) for message in messages)

    def clear_cache(self) -> None:
        pass


@dataclass(frozen=True)
class HelloAgentsRewriter:
    client_factory: Callable[[], AbstractContextManager] = field(repr=False)
    cache_scope: tuple
    timeout: float = 240.0

    @classmethod
    def from_settings(cls, settings) -> HelloAgentsRewriter:
        # Capture only the model configuration. No client or history on a cache hit.
        model = settings.llm_model
        base = settings.llm_api_base.rstrip("/")
        key = settings.llm_api_key
        temperature = settings.llm_temperature
        tokens = settings.llm_max_tokens
        timeout = settings.llm_timeout

        def client() -> HelloAgentsLLM:
            if not all((model, base, key)):
                raise ValueError("Incomplete model configuration")
            return HelloAgentsLLM(
                model=model, base_url=base, api_key=key, provider="openai",
                temperature=temperature, max_tokens=tokens, timeout=timeout,
            )

        return cls(client, (model, base, temperature, tokens), timeout)

    def run(self, system: str, user: str) -> str:
        with self.client_factory() as llm:
            agent = SimpleAgent(
                name="PubMedQueryRewriter",
                llm=llm,
                system_prompt=system,
                config=Config(llm_async_timeout=self.timeout),
                components=AgentComponents(token_counter=_SingleTurnCounter()),
                enable_tool_calling=False,
            )
            return agent.run(user)
