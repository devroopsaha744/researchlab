"""Stage 1: research query understanding and expansion.

Claude reads the question and returns a `QueryUnderstanding` (validated by Pydantic via structured outputs).
If no API key is configured, or the call fails, a deterministic parser produces the same shape so discovery
keeps working. The original query is always searched as-is too: generated terms only add to it.
"""

import re

import anthropic

from app.config import get_settings
from app.core.logging import get_logger
from app.schemas.query import QueryUnderstanding
from app.services.retrieval.text import STOPWORDS

from .client import get_claude

log = get_logger(__name__)

SYSTEM = """You help researchers search academic literature. Read the research topic or question and describe it
for a literature search across Semantic Scholar, arXiv, OpenAlex and Crossref.

Rules:
- Use terminology that appears in paper titles and abstracts in this field, including standard abbreviations.
- Keywords are short search phrases (1-4 words), most important first. Do not invent paper titles, authors or
  claims about the literature.
- expanded_queries are alternative phrasings of the same information need, using different but standard terms.
- Stay within what the user asked; do not broaden into unrelated subfields."""


async def understand_query(query: str) -> tuple[QueryUnderstanding, str]:
    """Returns (understanding, method) where method is 'claude:<model>' or 'heuristic'."""
    client = get_claude()
    if client is not None:
        model = get_settings().anthropic_model
        try:
            resp = await client.messages.parse(
                model=model,
                max_tokens=4000,
                system=SYSTEM,
                output_config={"effort": "low"},
                messages=[{"role": "user", "content": f"Research topic or question:\n{query}"}],
                output_format=QueryUnderstanding,
            )
            if resp.stop_reason == "refusal" or resp.parsed_output is None:
                log.warning("query understanding returned no parsed output", extra={"stop_reason": resp.stop_reason})
            else:
                return _clean(resp.parsed_output), f"claude:{model}"
        except anthropic.APIError as exc:
            log.warning("query understanding via Claude failed; using heuristic", extra={"error": str(exc)})
    return heuristic_understanding(query), "heuristic"


def _clean(u: QueryUnderstanding) -> QueryUnderstanding:
    def dedupe(xs: list[str], n: int) -> list[str]:
        seen, out = set(), []
        for x in xs:
            k = x.strip().lower()
            if k and k not in seen:
                seen.add(k)
                out.append(x.strip())
        return out[:n]

    return u.model_copy(
        update={
            "keywords": dedupe(u.keywords, 10),
            "concepts": dedupe(u.concepts, 8),
            "expanded_queries": dedupe(u.expanded_queries, 4),
            "research_questions": dedupe(u.research_questions, 3),
            "related_fields": dedupe(u.related_fields, 4),
        }
    )


_SPLIT = re.compile(r"[^A-Za-z0-9\-\+/ ]+")


def heuristic_understanding(query: str) -> QueryUnderstanding:
    """Noun-phrase-ish chunks: split the query at stopwords and punctuation; keep 1-4 word chunks."""
    chunks: list[str] = []
    for segment in _SPLIT.split(query):
        current: list[str] = []
        for word in segment.split():
            if word.lower() in STOPWORDS:
                if current:
                    chunks.append(" ".join(current))
                current = []
            else:
                current.append(word)
        if current:
            chunks.append(" ".join(current))
    phrases: list[str] = []
    for c in chunks:
        words = c.split()
        while len(words) > 4:
            phrases.append(" ".join(words[:4]))
            words = words[4:]
        if words:
            phrases.append(" ".join(words))
    seen: set[str] = set()
    keywords = [p for p in phrases if not (p.lower() in seen or seen.add(p.lower()))]
    keywords.sort(key=lambda p: -len(p.split()))
    main = keywords[0] if keywords else query.strip()
    return QueryUnderstanding(
        main_topic=main,
        research_questions=[query.strip()] if query.strip().endswith("?") else [],
        concepts=keywords[:8],
        keywords=keywords[:10],
        related_fields=[],
        scope="Not determined (LLM query understanding is not configured)",
        expanded_queries=[" ".join(keywords[:4])] if len(keywords) > 1 else [],
    )
