from pathlib import Path

from app.services.academic_sources.arxiv import ArxivSource, build_arxiv_query
from app.services.academic_sources.base import clean_text, normalize_arxiv_id, normalize_doi, normalize_title
from app.services.academic_sources.crossref import CrossrefSource
from app.services.academic_sources.openalex import OpenAlexSource, reconstruct_abstract
from app.services.academic_sources.semantic_scholar import SemanticScholarSource

FIX = Path(__file__).parent / "fixtures"


def test_normalize_doi_variants():
    assert normalize_doi("https://doi.org/10.1145/3292500.3330701") == "10.1145/3292500.3330701"
    assert normalize_doi("DOI: 10.18653/V1/2020.ACL-MAIN.1.") == "10.18653/v1/2020.acl-main.1"
    assert normalize_doi("not a doi") is None
    assert normalize_doi(None) is None


def test_normalize_arxiv_id_variants():
    assert normalize_arxiv_id("http://arxiv.org/abs/2005.11401v4") == "2005.11401"
    assert normalize_arxiv_id("arXiv:2005.11401") == "2005.11401"
    assert normalize_arxiv_id("https://arxiv.org/pdf/2005.11401v2.pdf") == "2005.11401"
    assert normalize_arxiv_id("hep-th/9901001v2") == "hep-th/9901001"
    assert normalize_arxiv_id("") is None


def test_normalize_title_and_clean_text():
    assert normalize_title("BERT: Pre-training of <i>Deep</i> Bidirectional Transformers") == (
        "bert pre training of deep bidirectional transformers"
    )
    assert clean_text("<jats:p>Hello&amp; <b>world</b></jats:p>") == "Hello& world"
    assert clean_text("   ") is None


def test_arxiv_parse_feed():
    papers = ArxivSource.parse_feed((FIX / "arxiv_sample.xml").read_text())
    assert len(papers) == 2
    rag, pre = papers
    assert rag.arxiv_id == "2005.11401"
    assert rag.title.startswith("Retrieval-Augmented Generation")
    assert rag.abstract.startswith("Large pre-trained")
    assert rag.pdf_url == "https://arxiv.org/pdf/2005.11401v4"
    assert rag.is_preprint is False and rag.venue == "NeurIPS 2020"
    assert rag.publication_year == 2020
    assert [a.name for a in rag.authors] == ["Patrick Lewis", "Ethan Perez"]
    assert rag.sources[0].source == "arxiv" and rag.sources[0].rank == 0
    assert pre.is_preprint is True and pre.venue == "arXiv"


def test_arxiv_query_builder():
    q = build_arxiv_query("ignored", ["multi-hop QA", 'retrieval "augmented"'])
    assert q == '(ti:"multi-hop QA" OR abs:"multi-hop QA") OR (ti:"retrieval augmented" OR abs:"retrieval augmented")'
    assert build_arxiv_query("How do graph neural networks work?", []) == "all:graph AND all:neural AND all:networks AND all:work"


def test_openalex_parse_and_abstract():
    assert reconstruct_abstract({"world": [1], "Hello": [0]}) == "Hello world"
    item = {
        "id": "https://openalex.org/W123",
        "doi": "https://doi.org/10.1234/ABC",
        "title": "A Paper",
        "publication_year": 2021,
        "publication_date": "2021-03-04",
        "type": "article",
        "primary_location": {"source": {"display_name": "Nature", "type": "journal"}, "landing_page_url": "https://x"},
        "locations": [{"landing_page_url": "https://arxiv.org/abs/2101.00001"}],
        "open_access": {"is_oa": True},
        "best_oa_location": {"pdf_url": "https://x/pdf"},
        "authorships": [{"author": {"id": "https://openalex.org/A1", "display_name": "Ann"}, "institutions": [{"display_name": "MIT"}]}],
        "cited_by_count": 7,
        "abstract_inverted_index": {"An": [0], "abstract": [1]},
        "topics": [{"display_name": "Topic", "field": {"display_name": "Computer Science"}}],
    }
    p = OpenAlexSource.parse(item, 3)
    assert p.openalex_id == "W123" and p.doi == "10.1234/abc" and p.arxiv_id == "2101.00001"
    assert p.abstract == "An abstract" and p.is_preprint is False and p.venue == "Nature"
    assert p.authors[0].affiliation == "MIT" and p.fields_of_study == ["Computer Science"]
    assert p.sources[0].rank == 3


def test_crossref_parse_only_open_license_pdf():
    item = {
        "DOI": "10.5555/XYZ",
        "title": ["Crossref Title"],
        "author": [{"given": "A", "family": "B"}],
        "published": {"date-parts": [[2019, 5, 1]]},
        "container-title": ["Journal"],
        "type": "journal-article",
        "link": [{"URL": "https://pub/pdf", "content-type": "application/pdf"}],
        "license": [{"URL": "https://publisher.com/tdm"}],
        "is-referenced-by-count": 4,
    }
    p = CrossrefSource.parse(item)
    assert p.doi == "10.5555/xyz" and p.publication_year == 2019 and p.is_preprint is False
    assert p.pdf_url is None and p.open_access is None  # licence not open -> not claimed
    item["license"] = [{"URL": "https://creativecommons.org/licenses/by/4.0/"}]
    assert CrossrefSource.parse(item).pdf_url == "https://pub/pdf"


def test_semantic_scholar_parse():
    item = {
        "paperId": "abc", "title": "S2 Paper", "externalIds": {"DOI": "10.1234/X", "ArXiv": "2001.00001"},
        "year": 2020, "publicationDate": "2020-01-02", "venue": "ACL", "authors": [{"authorId": "1", "name": "N"}],
        "citationCount": 10, "publicationTypes": ["Conference"], "openAccessPdf": {"url": "https://p"},
        "isOpenAccess": True, "tldr": {"text": "short"},
    }
    p = SemanticScholarSource.parse(item, 0)
    assert p.s2_id == "abc" and p.doi == "10.1234/x" and p.arxiv_id == "2001.00001"
    assert p.is_preprint is False and p.tldr == "short" and p.pdf_url == "https://p"
    assert SemanticScholarSource.parse({"paperId": "x", "title": None}) is None
