import re
import xml.etree.ElementTree as ET
from datetime import date

from app.schemas.paper import AuthorRecord, NormalizedPaper, SourceRecord

from .base import AcademicSource, RateLimiter, SourceQuery, clean_text, normalize_arxiv_id, normalize_doi

NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom", "os": "http://a9.com/-/spec/opensearch/1.1/"}

ARXIV_CATEGORY_NAMES = {
    "cs": "Computer Science", "math": "Mathematics", "stat": "Statistics", "physics": "Physics",
    "q-bio": "Quantitative Biology", "q-fin": "Quantitative Finance", "eess": "Electrical Engineering",
    "econ": "Economics", "astro-ph": "Astrophysics", "cond-mat": "Condensed Matter", "quant-ph": "Quantum Physics",
    "hep-th": "High Energy Physics", "gr-qc": "General Relativity", "nlin": "Nonlinear Sciences",
}

_STOP = set("a an and are as at be by can do does for from how in into is it of on or over the to what which with why when".split())


def build_arxiv_query(text: str, keywords: list[str]) -> str:
    """arXiv's API is Lucene-style. Phrase-match each keyword in title/abstract and OR them; arXiv's
    relevance sort rewards papers matching several. Falls back to the significant terms of the raw text."""
    phrases = [re.sub(r"\s+", " ", re.sub(r'["()]', " ", k)).strip() for k in keywords if k.strip()][:6]
    if phrases:
        return " OR ".join(f'(ti:"{p}" OR abs:"{p}")' for p in phrases)
    terms = [t for t in re.findall(r"[A-Za-z0-9\-]+", text.lower()) if t not in _STOP and len(t) > 2][:6]
    return " AND ".join(f"all:{t}" for t in terms) or f'all:"{text}"'


class ArxivSource(AcademicSource):
    """arXiv API (Atom). https://info.arxiv.org/help/api/ — asks for one request every 3 seconds."""

    name = "arxiv"
    BASE = "https://export.arxiv.org/api/query"
    rate_limiter = RateLimiter(3.0)
    max_retries = 1

    async def search(self, query: SourceQuery) -> list[NormalizedPaper]:
        q = build_arxiv_query(query.text, query.keywords)
        f = query.filters
        if f.year_from or f.year_to:
            start = f"{f.year_from or 1991}01010000"
            end = f"{f.year_to or 2100}12312359"
            q = f"({q}) AND submittedDate:[{start} TO {end}]"
        params = {"search_query": q, "start": 0, "max_results": min(query.limit, 100), "sortBy": "relevance"}
        resp = await self._get(self.BASE, params=params)
        return self.parse_feed(resp.text)

    @classmethod
    def parse_feed(cls, xml_text: str) -> list[NormalizedPaper]:
        root = ET.fromstring(xml_text)
        out: list[NormalizedPaper] = []
        for i, entry in enumerate(root.findall("a:entry", NS)):
            p = cls.parse_entry(entry, i)
            if p:
                out.append(p)
        return out

    @staticmethod
    def parse_entry(entry: ET.Element, rank: int | None = None) -> NormalizedPaper | None:
        def text(path: str) -> str | None:
            el = entry.find(path, NS)
            return el.text if el is not None and el.text else None

        abs_url = text("a:id")
        arxiv_id = normalize_arxiv_id(abs_url)
        title = clean_text(text("a:title"))
        if not arxiv_id or not title or title.lower() == "error":
            return None
        published = text("a:published")
        pub_date = date.fromisoformat(published[:10]) if published else None
        pdf_url = None
        for link in entry.findall("a:link", NS):
            if link.get("title") == "pdf" or link.get("type") == "application/pdf":
                pdf_url = link.get("href")
        if pdf_url and pdf_url.startswith("http://"):
            pdf_url = "https://" + pdf_url[len("http://") :]
        journal_ref = clean_text(text("arxiv:journal_ref"))
        categories = [c.get("term") for c in entry.findall("a:category", NS) if c.get("term")]
        fields = list(dict.fromkeys(ARXIV_CATEGORY_NAMES.get(c.split(".")[0], c.split(".")[0]) for c in categories))
        authors = []
        for a in entry.findall("a:author", NS):
            name = a.findtext("a:name", default="", namespaces=NS).strip()
            if name:
                aff = a.findtext("arxiv:affiliation", default=None, namespaces=NS)
                authors.append(AuthorRecord(name=name, affiliation=aff))
        url = f"https://arxiv.org/abs/{arxiv_id}"
        return NormalizedPaper(
            title=title,
            abstract=clean_text(text("a:summary")),
            authors=authors,
            publication_year=pub_date.year if pub_date else None,
            publication_date=pub_date,
            venue=journal_ref or "arXiv",
            publication_type="preprint" if not journal_ref else "article",
            # A journal_ref means the authors report a published version; otherwise it is a preprint.
            is_preprint=journal_ref is None,
            doi=normalize_doi(text("arxiv:doi")),
            arxiv_id=arxiv_id,
            url=url,
            pdf_url=pdf_url,
            open_access=True,
            fields_of_study=fields,
            concepts=categories,
            sources=[SourceRecord(source="arxiv", external_id=arxiv_id, url=url, rank=rank)],
        )
