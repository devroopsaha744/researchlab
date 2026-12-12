from datetime import date

from app.schemas.paper import AuthorRecord, NormalizedPaper, RankingSignals, SourceRecord
from app.services.llm.query_understanding import heuristic_understanding
from app.services.retrieval.deduplication import deduplicate
from app.services.retrieval.fusion import reciprocal_rank_fusion
from app.services.retrieval.keyword_search import bm25_rank
from app.services.retrieval.ranking import categorize
from app.services.retrieval.reranking import calibrate_logit
from app.services.retrieval.text import phrase_in_text, tokenize


def P(title, source, ext, **kw):
    return NormalizedPaper(title=title, sources=[SourceRecord(source=source, external_id=ext)], **kw)


def test_dedup_by_doi_arxiv_and_title():
    a = P("Attention Is All You Need", "semantic_scholar", "s1", doi="10.1/a", s2_id="s1", citation_count=100)
    b = P("Attention is all you need", "crossref", "10.1/a", doi="10.1/a", venue="NeurIPS", is_preprint=False)
    c = P("Attention Is All You Need.", "arxiv", "1706.03762", arxiv_id="1706.03762", publication_year=2017,
          abstract="long abstract text here", pdf_url="https://arxiv.org/pdf/1706.03762", is_preprint=True)
    d = P("Attention Is All You Need", "openalex", "W1", openalex_id="W1", arxiv_id="1706.03762",
          publication_year=2017)
    e = P("Something else entirely different", "arxiv", "9999.00001", arxiv_id="9999.00001")
    merged, removed = deduplicate([a, b, c, d, e])
    assert removed == 3 and len(merged) == 2
    m = merged[0]
    assert {s.source for s in m.sources} == {"semantic_scholar", "crossref", "arxiv", "openalex"}
    assert m.doi == "10.1/a" and m.arxiv_id == "1706.03762" and m.s2_id == "s1" and m.openalex_id == "W1"
    assert m.is_preprint is False  # a published version exists
    assert m.venue == "NeurIPS" and m.abstract == "long abstract text here" and m.citation_count == 100


def test_dedup_title_requires_compatible_year_and_length():
    a = P("Introduction", "crossref", "10.1/x", doi="10.1/x", publication_year=2010)
    b = P("Introduction", "crossref", "10.1/y", doi="10.1/y", publication_year=2010)
    c = P("Deep learning for protein structure prediction", "openalex", "W1", publication_year=2015)
    d = P("Deep Learning for Protein Structure Prediction", "openalex", "W2", publication_year=2021)
    merged, removed = deduplicate([a, b, c, d])
    assert removed == 0 and len(merged) == 4  # short generic titles and distant years never merge


def test_merge_never_invents_metadata():
    a = P("Some Long Paper Title Here", "arxiv", "1", arxiv_id="1")
    merged, _ = deduplicate([a])
    assert merged[0].doi is None and merged[0].citation_count is None and merged[0].venue is None


def test_rrf():
    fused = reciprocal_rank_fusion({"a": ["x", "y", "z"], "b": ["y", "x"]})
    assert [k for k, _ in fused] == ["x", "y", "z"]  # ties broken by first-seen order
    assert abs(dict(fused)["z"] - 1 / 63) < 1e-9


def test_bm25_prefers_matching_title():
    ps = [P("Graph neural networks for chemistry", "arxiv", "1"), P("Cooking with butter", "arxiv", "2"),
          P("Molecules", "arxiv", "3", abstract="graph neural network message passing for molecules")]
    ranked = bm25_rank(["graph neural networks"], ps)
    assert ranked[0][0] == 0 and 1 not in [i for i, _ in ranked]


def test_text_helpers():
    assert tokenize("The Models are improving retrieval") == ["model", "retrieval"]
    assert phrase_in_text("knowledge graphs", "Using a knowledge graph for QA")
    assert not phrase_in_text("knowledge graphs", "a graph of friends")


def test_calibration_monotonic_and_centered():
    assert calibrate_logit(3.0) == 0.5
    assert calibrate_logit(-11) < 0.01 < calibrate_logit(0) < calibrate_logit(9) < 1


def test_categorize_uses_evidence():
    today = date(2026, 12, 1)
    old_cited = P("x", "openalex", "1", publication_year=2018, citation_count=5000)
    sig = RankingSignals(rerank_score=0.8, matched_concepts=["a", "b"])
    cat, why = categorize(old_cited, 0.8, sig, [1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 5000], 2, today)
    assert cat == "foundational" and any("influence, not of quality" in w for w in why)
    recent = P("y", "arxiv", "2", publication_year=2026, is_preprint=True)
    cat, why = categorize(recent, 0.5, RankingSignals(rerank_score=0.5), [], 2, today)
    assert cat == "recent" and any("Preprint" in w for w in why)
    cat, _ = categorize(recent, 0.9, RankingSignals(rerank_score=0.9, matched_concepts=["a", "b"]), [], 2, today)
    assert cat == "highly_relevant"
    cat, _ = categorize(recent, 0.1, RankingSignals(rerank_score=0.1), [], 2, today)
    assert cat == "related"


def test_heuristic_understanding_keeps_query_terms():
    u = heuristic_understanding("How can RAG systems improve multi-hop reasoning over enterprise knowledge bases?")
    assert "multi-hop reasoning" in u.keywords and "RAG systems" in u.keywords
    assert u.research_questions and u.scope.startswith("Not determined")
