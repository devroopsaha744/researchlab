"""Final ranking, evidence-based categories and per-paper explanations.

Relevance (what the cross-encoder / fused retrieval says) is kept separate from influence (citations) and
recency. A category is assigned only when the measured signals support it, and every label comes with the
evidence that produced it.
"""

from datetime import date

from app.schemas.paper import NormalizedPaper, RankingSignals

HIGH_RELEVANCE = 0.75
RELEVANT = 0.40
SOURCE_LABELS = {"semantic_scholar": "Semantic Scholar", "arxiv": "arXiv", "openalex": "OpenAlex", "crossref": "Crossref"}


def percentile_rank(value: float, population: list[float]) -> float:
    if not population:
        return 0.0
    below = sum(1 for v in population if v < value)
    return below / len(population)


def categorize(
    p: NormalizedPaper, relevance: float, signals: RankingSignals, pool_citations: list[int], concept_count: int,
    today: date | None = None,
) -> tuple[str, list[str]]:
    today = today or date.today()
    why: list[str] = []

    if signals.rerank_score is not None:
        why.append(f"Cross-encoder relevance {signals.rerank_score:.2f} for your question")
    elif signals.rrf_score is not None:
        why.append(f"Ranked #{(signals.fused_rank or 0) + 1} after fusing keyword, semantic and source rankings")

    if signals.matched_concepts:
        cov = f"{len(signals.matched_concepts)}/{concept_count}" if concept_count else str(len(signals.matched_concepts))
        why.append(f"Covers {cov} query concepts: " + ", ".join(signals.matched_concepts[:4]))
    elif signals.matched_terms:
        why.append("Mentions: " + ", ".join(signals.matched_terms[:4]))

    if signals.semantic_similarity is not None and signals.semantic_rank is not None and signals.semantic_rank < 10:
        why.append(f"Top-{signals.semantic_rank + 1} semantic match (cosine {signals.semantic_similarity:.2f})")

    top_sources = [SOURCE_LABELS.get(s, s) for s, r in signals.source_ranks.items() if r < 5]
    if top_sources:
        why.append("In the top 5 results of " + " and ".join(top_sources))

    cites = p.citation_count
    cite_pct = percentile_rank(cites, [c for c in pool_citations]) if cites is not None else None
    if cites is not None and cites > 0:
        note = f"Cited {cites:,} times"
        if cite_pct is not None and cite_pct >= 0.9 and relevance >= RELEVANT:
            note += " (top 10% of the relevant results)"
        why.append(note + " — a measure of influence, not of quality")

    if p.is_preprint:
        why.append("Preprint: not marked as peer-reviewed in the source metadata")

    age = (today.year - p.publication_year) if p.publication_year else None
    relevant_enough = relevance >= RELEVANT

    if (
        relevant_enough
        and cites is not None
        and cites >= 100
        and cite_pct is not None
        and cite_pct >= 0.90
        and age is not None
        and age >= 3
    ):
        why.insert(0, f"Foundational: relevant, published {p.publication_year}, and among the most-cited works in this set")
        return "foundational", why
    if relevance >= HIGH_RELEVANCE and len(signals.matched_concepts) >= max(1, min(2, concept_count)):
        return "highly_relevant", why
    if relevant_enough and age is not None and age <= 1:
        why.insert(0, f"Recent development: published {p.publication_year}")
        return "recent", why
    if relevance >= HIGH_RELEVANCE or relevant_enough:
        return "relevant", why
    return "related", why
