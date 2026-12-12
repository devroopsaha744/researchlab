from datetime import date

from app.schemas.paper import AuthorRecord, NormalizedPaper, SourceRecord

from .base import AcademicSource, RateLimiter, SourceQuery, clean_text, normalize_doi

SELECT = "DOI,title,author,issued,published,container-title,abstract,is-referenced-by-count,references-count,URL,link,type,subject,license"
PREPRINT_TYPES = {"posted-content"}


def _date_parts(obj: dict | None) -> tuple[int | None, date | None]:
    parts = ((obj or {}).get("date-parts") or [[None]])[0]
    if not parts or parts[0] is None:
        return None, None
    year = int(parts[0])
    if len(parts) >= 3:
        try:
            return year, date(year, int(parts[1]), int(parts[2]))
        except ValueError:
            return year, None
    return year, None


class CrossrefSource(AcademicSource):
    """Crossref REST API. https://api.crossref.org — authoritative DOI metadata; abstracts are often absent."""

    name = "crossref"
    BASE = "https://api.crossref.org"
    rate_limiter = RateLimiter(0.25)

    def __init__(self, client, timeout: float = 20.0, mailto: str | None = None):
        super().__init__(client, timeout)
        self.mailto = mailto

    async def search(self, query: SourceQuery) -> list[NormalizedPaper]:
        filters = []
        f = query.filters
        if f.year_from:
            filters.append(f"from-pub-date:{f.year_from}")
        if f.year_to:
            filters.append(f"until-pub-date:{f.year_to}")
        params: dict = {"query.bibliographic": query.text[:300], "rows": min(query.limit, 50), "select": SELECT}
        if filters:
            params["filter"] = ",".join(filters)
        if self.mailto:
            params["mailto"] = self.mailto
        resp = await self._get(f"{self.BASE}/works", params=params)
        items = (resp.json().get("message") or {}).get("items") or []
        return [p for i, item in enumerate(items) if (p := self.parse(item, i))]

    async def resolve_doi(self, doi: str) -> NormalizedPaper | None:
        params = {"mailto": self.mailto} if self.mailto else None
        resp = await self._get(f"{self.BASE}/works/{doi}", params=params)
        return self.parse(resp.json().get("message") or {})

    @staticmethod
    def parse(item: dict, rank: int | None = None) -> NormalizedPaper | None:
        doi = normalize_doi(item.get("DOI"))
        titles = item.get("title") or []
        title = clean_text(titles[0]) if titles else None
        if not doi or not title:
            return None
        year, pub_date = _date_parts(item.get("published") or item.get("issued"))
        containers = item.get("container-title") or []
        pdf_url = None
        for link in item.get("link") or []:
            if link.get("content-type") == "application/pdf" and link.get("intended-application") in {"text-mining", "similarity-checking", None}:
                pdf_url = link.get("URL")
                break
        has_open_license = any("creativecommons.org" in (lic.get("URL") or "") for lic in item.get("license") or [])
        authors = []
        for a in item.get("author") or []:
            name = " ".join(x for x in [a.get("given"), a.get("family")] if x) or a.get("name")
            if name:
                aff = (a.get("affiliation") or [{}])[0].get("name") if a.get("affiliation") else None
                authors.append(AuthorRecord(name=name, orcid=a.get("ORCID"), affiliation=aff))
        url = f"https://doi.org/{doi}"
        work_type = item.get("type")
        return NormalizedPaper(
            title=title,
            abstract=clean_text(item.get("abstract")),
            authors=authors,
            publication_year=year,
            publication_date=pub_date,
            venue=clean_text(containers[0]) if containers else None,
            publication_type=work_type,
            is_preprint=True if work_type in PREPRINT_TYPES else (False if work_type in {"journal-article", "proceedings-article"} else None),
            doi=doi,
            citation_count=item.get("is-referenced-by-count"),
            reference_count=item.get("references-count"),
            url=url,
            # Only surface a PDF link when the licence is open; otherwise access is unknown.
            pdf_url=pdf_url if has_open_license else None,
            open_access=True if has_open_license else None,
            fields_of_study=list(item.get("subject") or []),
            sources=[SourceRecord(source="crossref", external_id=doi, url=url, rank=rank)],
        )
