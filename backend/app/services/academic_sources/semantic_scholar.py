from datetime import date

from app.schemas.paper import AuthorRecord, NormalizedPaper, SourceRecord

from .base import AcademicSource, RateLimiter, SourceQuery, clean_text, normalize_arxiv_id, normalize_doi

FIELDS = ",".join(
    [
        "paperId", "externalIds", "title", "abstract", "year", "publicationDate", "venue", "journal",
        "authors", "citationCount", "referenceCount", "influentialCitationCount", "url", "openAccessPdf",
        "isOpenAccess", "fieldsOfStudy", "s2FieldsOfStudy", "publicationTypes", "tldr",
    ]
)


class SemanticScholarSource(AcademicSource):
    """Semantic Scholar Academic Graph API. https://api.semanticscholar.org/api-docs/graph

    Without an API key requests share a public pool and are frequently throttled (HTTP 429); with a key the
    limit is 1 request/second.
    """

    name = "semantic_scholar"
    BASE = "https://api.semanticscholar.org/graph/v1"
    rate_limiter = RateLimiter(1.05)

    def __init__(self, client, timeout: float = 20.0, api_key: str | None = None):
        super().__init__(client, timeout)
        self.api_key = api_key
        if not api_key:
            self.max_retries = 2

    async def search(self, query: SourceQuery) -> list[NormalizedPaper]:
        params: dict = {"query": query.text[:300], "limit": min(query.limit, 100), "fields": FIELDS}
        f = query.filters
        if f.year_from or f.year_to:
            params["year"] = f"{f.year_from or ''}-{f.year_to or ''}"
        if f.open_access_only:
            params["openAccessPdf"] = ""
        if f.field:
            params["fieldsOfStudy"] = f.field
        if f.venue:
            params["venue"] = f.venue
        headers = {"x-api-key": self.api_key} if self.api_key else None
        resp = await self._get(f"{self.BASE}/paper/search", params=params, headers=headers)
        data = resp.json().get("data") or []
        return [p for i, item in enumerate(data) if (p := self.parse(item, i))]

    @staticmethod
    def parse(item: dict, rank: int | None = None) -> NormalizedPaper | None:
        title = clean_text(item.get("title"))
        if not title or not item.get("paperId"):
            return None
        ext = item.get("externalIds") or {}
        pub_types = item.get("publicationTypes") or []
        journal = item.get("journal") or {}
        venue = clean_text(item.get("venue")) or clean_text(journal.get("name"))
        arxiv_id = normalize_arxiv_id(ext.get("ArXiv"))
        pdf = (item.get("openAccessPdf") or {}).get("url") or None
        pub_date = None
        if item.get("publicationDate"):
            try:
                pub_date = date.fromisoformat(item["publicationDate"])
            except ValueError:
                pub_date = None
        is_preprint: bool | None = None
        if pub_types:
            peer_types = {"JournalArticle", "Conference", "Review", "Book", "BookSection"}
            is_preprint = not any(t in peer_types for t in pub_types)
        elif arxiv_id and (venue or "").lower() in {"", "arxiv", "arxiv.org"}:
            is_preprint = True
        fos = list(
            dict.fromkeys(
                [*(item.get("fieldsOfStudy") or []), *[f.get("category") for f in item.get("s2FieldsOfStudy") or [] if f.get("category")]]
            )
        )
        return NormalizedPaper(
            title=title,
            abstract=clean_text(item.get("abstract")),
            authors=[
                AuthorRecord(name=a["name"], s2_author_id=a.get("authorId"))
                for a in item.get("authors") or []
                if a.get("name")
            ],
            publication_year=item.get("year"),
            publication_date=pub_date,
            venue=venue,
            publication_type=pub_types[0] if pub_types else None,
            is_preprint=is_preprint,
            doi=normalize_doi(ext.get("DOI")),
            arxiv_id=arxiv_id,
            s2_id=item["paperId"],
            citation_count=item.get("citationCount"),
            reference_count=item.get("referenceCount"),
            influential_citation_count=item.get("influentialCitationCount"),
            url=item.get("url"),
            pdf_url=pdf,
            open_access=item.get("isOpenAccess"),
            fields_of_study=fos,
            tldr=((item.get("tldr") or {}).get("text")) or None,
            sources=[SourceRecord(source="semantic_scholar", external_id=item["paperId"], url=item.get("url"), rank=rank)],
        )
