"""Translate keywords and rewrite advanced queries with HelloAgents."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Optional, TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from backend.agents.helloagents_rewriter import HelloAgentsRewriter
from backend.services.literature_summary import LiteratureSummarizer

if TYPE_CHECKING:
    from backend.services.prompt_cache import PromptCache

logger = logging.getLogger(__name__)

QUERY_REWRITE_SYSTEM = """You are a PubMed search expert. Your ONLY task is to convert
a user's research question into an optimized PubMed query string.

Rules:
1. Use MeSH terms when standard ones exist (e.g. "Lung Neoplasms"[MeSH])
2. Add field qualifiers: [All Fields], [MeSH Terms], [Title/Abstract]
3. Include common synonyms and abbreviations
4. Use boolean operators: AND, OR, NOT (uppercase)
5. Group related terms with parentheses
6. Output ONLY a JSON object with {"pubmed_query": "...", "concepts": [...], "mesh_terms": [...]}
7. Do NOT include markdown or extra text."""

QUERY_REWRITE_USER = (
    "Convert this research question into a PubMed query:\n\n"
    'Question: "{query}"\n\n'
    "Return JSON with:\n"
    '- "pubmed_query": optimized PubMed search string\n'
    '- "concepts": list of identified biomedical concepts\n'
    '- "mesh_terms": list of MeSH terms used'
)

CJK_RE = re.compile(r"[\u4e00-\u9fff]")

TRANSLATE_SYSTEM = (
    "You are a biomedical search assistant. Translate the user's research "
    "query into English suitable for a PubMed keyword search.\n"
    "Rules:\n"
    "1. Keep gene/protein symbols, MeSH terms, and numbers unchanged.\n"
    "2. Keep it a concise keyword query; do not add boolean operators.\n"
    "3. Output ONLY a JSON object with {\"translated_query\": \"...\"}.\n"
    "4. Do not include markdown or extra text."
)

TRANSLATE_USER = (
    "Translate this research query into English:\n\n"
    'Query: "{query}"\n\n'
    'Return JSON with "translated_query".'
)


class _Rewrite(BaseModel):
    model_config = ConfigDict(strict=True, str_strip_whitespace=True)

    pubmed_query: str = Field(min_length=1)
    concepts: list[str] = Field(default_factory=list)
    mesh_terms: list[str] = Field(default_factory=list)


class QueryRewriter:
    """Use the existing translator and isolate advanced rewrites by model and prompt."""

    def __init__(
        self, llm, cache: Optional["PromptCache"] = None, *, advanced: HelloAgentsRewriter
    ) -> None:
        self.llm = llm
        self.advanced = advanced
        self.shared_cache = cache
        self._cache: dict[str, dict] = {}

    def rewrite(self, query: str) -> dict:
        return self.rewrite_with_status(query)[0]

    def rewrite_with_status(self, query: str) -> tuple[dict, bool]:
        """Return the public result and an explicit fallback flag for diagnostics."""
        identity = json.dumps([
            self.advanced.cache_scope, QUERY_REWRITE_SYSTEM, QUERY_REWRITE_USER, query.strip(),
        ])
        key = "query-rewrite:helloagents-v1:" + hashlib.sha256(identity.encode()).hexdigest()
        cached = self._cache.get(key)
        if cached is None and self.shared_cache is not None:
            cached = self.shared_cache.get(key)
        if cached is not None:
            try:
                data = _Rewrite.model_validate(cached)
            except ValueError:
                logger.warning("Ignoring invalid rewrite cache entry")
            else:
                self._cache[key] = data.model_dump()
                return {"original": query, **data.model_dump(), "cached": True}, False

        try:
            raw = self.advanced.run(QUERY_REWRITE_SYSTEM, QUERY_REWRITE_USER.format(query=query))
            # Strip fences using the existing helper, but never salvage truncated queries.
            data = _Rewrite.model_validate_json(LiteratureSummarizer._repair_json(raw))
        except Exception as exc:
            logger.warning("Advanced rewrite failed (%s), using input", type(exc).__name__)
            return {
                "original": query, "pubmed_query": query,
                "concepts": [], "mesh_terms": [], "cached": False,
            }, True

        self._cache[key] = data.model_dump()
        if self.shared_cache is not None:
            self.shared_cache.set(key, self._cache[key])
        return {"original": query, **data.model_dump(), "cached": False}, False

    def translate_to_english(self, query: str) -> str:
        """Translate a Chinese research query into English.

        Queries without CJK characters pass through unchanged. The result
        is cached per normalized query. Falls back to the original query
        when the LLM call or JSON parsing fails.
        """
        if not query or not CJK_RE.search(query):
            return query

        cache_key = hashlib.md5(("en:" + query.strip().lower()).encode()).hexdigest()
        if cache_key in self._cache:
            cached = self._cache[cache_key].get("translated_query")
            if cached:
                logger.info("Query translation cache HIT")
                return cached
        shared_key = f"query-translation:{query.strip().lower()}"
        if self.shared_cache is not None:
            cached = self.shared_cache.get(shared_key)
            if isinstance(cached, str) and cached:
                self._cache[cache_key] = {"translated_query": cached}
                logger.info("Shared query translation cache HIT")
                return cached

        logger.info("Translating query to English")
        try:
            raw = self.llm._call_llm(TRANSLATE_SYSTEM, TRANSLATE_USER.format(query=query))
            data = json.loads(raw)
            translated = (data.get("translated_query") or "").strip()
        except Exception as exc:
            logger.warning("Query translation failed, using original: %s", type(exc).__name__)
            return query

        if not translated:
            logger.warning("Empty translation result, using original query")
            return query

        self._cache[cache_key] = {"translated_query": translated}
        if self.shared_cache is not None:
            self.shared_cache.set(shared_key, translated)
        logger.info("Query translated")
        return translated

    def expand_with_synonyms(
        self, query: str, synonyms: Optional[dict[str, list[str]]] = None
    ) -> str:
        """Fallback: expand query with synonym dictionary (no LLM needed)."""
        if synonyms is None:
            synonyms = {
                "lung cancer": ["lung neoplasm", "NSCLC", "lung carcinoma"],
                "liver cancer": ["hepatocellular carcinoma", "HCC"],
                "breast cancer": ["breast neoplasm", "breast carcinoma"],
                "immunotherapy": ["immune checkpoint", "PD-1", "PD-L1"],
            }
        parts = [query]
        for term, syns in synonyms.items():
            if term.lower() in query.lower():
                expanded = " OR ".join(syns)
                parts.append(f"({expanded})")
                break
        return " AND ".join(parts) if len(parts) > 1 else query
