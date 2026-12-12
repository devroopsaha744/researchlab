from datetime import datetime, timezone
from uuid import uuid4

from app.schemas.paper import AuthorOut, PaperOut
from app.services.export.citations import to_bibtex, to_csv


def paper(**kw):
    base = dict(
        id=uuid4(), title="Deep Learning & Co_operation", abstract=None, authors=[AuthorOut(name="Yann LeCun", affiliation=None)],
        publication_year=2015, publication_date=None, venue="Nature", publication_type="journal-article", is_preprint=False,
        doi="10.1038/nature14539", arxiv_id=None, s2_id=None, openalex_id=None, citation_count=None, reference_count=None,
        influential_citation_count=None, url=None, pdf_url=None, open_access=None, fields_of_study=[], concepts=[],
        tldr=None, sources=[], created_at=datetime.now(timezone.utc),
    )
    base.update(kw)
    return PaperOut(**base)


def test_bibtex_escapes_and_unique_keys():
    bib = to_bibtex([paper(), paper()])
    assert "@article{lecun2015deep," in bib and "@article{lecun2015deepb," in bib
    assert "Deep Learning \\& Co\\_operation" in bib and "journal = {Nature}" in bib
    assert "doi = {10.1038/nature14539}" in bib


def test_bibtex_preprint_and_missing_fields():
    bib = to_bibtex([paper(authors=[], venue="arXiv", is_preprint=True, doi=None, arxiv_id="2005.11401", publication_year=None)])
    assert bib.startswith("@misc{anonnd") and "eprint = {2005.11401}" in bib and "year" not in bib and "author" not in bib


def test_csv_selected_fields():
    out = to_csv([paper()], ["title", "doi", "bogus"])
    assert out.splitlines()[0] == "title,doi"
