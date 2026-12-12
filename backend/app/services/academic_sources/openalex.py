from datetime import date

from app.schemas.paper import AuthorRecord, NormalizedPaper, SourceRecord

from .base import AcademicSource, RateLimiter, SourceQuery, clean_text, normalize_arxiv_id, normalize_doi

SELECT = ",".join(
    [
        "id", "doi", "title", "display_name", "publication_year", "publication_date", "type", "ids",
        "primary_location", "best_oa_location", "locations", "open_access", "authorships", "cited_by_count",
        "referenced_works_count", "abstract_inverted_index", "primary_topic", "topics", "keywords",
    ]
)


def reconstruct_abstract(inverted: dict | None) -> str | None:
    if not inverted:
        return None
    positions: list[tuple[int, str]] = [(pos, word) for word, idxs in inverted.items() for pos in idxs]
    if not positions:
        return None
    positions.sort()
    return clean_text(" ".join(w for _, w in positions))


class OpenAlexSource(AcademicSource):
    """OpenAlex works API. https://docs.openalex.org — polite pool via `mailto`, optional API key."""

    name = "openalex"
    BASE = "https://api.openalex.org"
    rate_limiter = RateLimiter(0.12)

    def __init__(self, client, timeout: float = 20.0, mailto: str | None = None, api_key: str | None = None):
        super().__init__(client, timeout)
        self.mailto = mailto
        self.api_key = api_key

    async def search(self, query: SourceQuery) -> list[NormalizedPaper]:
        filters = []
        f = query.filters
        if f.year_from:
            filters.append(f"from_publication_date:{f.year_from}-01-01")
        if f.year_to:
            filters.append(f"to_publication_date:{f.year_to}-12-31")
        if f.open_access_only:
            filters.append("is_oa:true")
        params: dict = {"search": query.text[:400], "per-page": min(query.limit, 100), "select": SELECT}
        if filters:
            params["filter"] = ",".join(filters)
        if query.sort == "citations":
            params["sort"] = "cited_by_count:desc"
        if self.mailto:
            params["mailto"] = self.mailto
        if self.api_key:
            params["api_key"] = self.api_key
        resp = await self._get(f"{self.BASE}/works", params=params)
        results = resp.json().get("results") or []
        return [p for i, item in enumerate(results) if (p := self.parse(item, i))]

    @staticmethod
    def parse(item: dict, rank: int | None = None) -> NormalizedPaper | None:
        title = clean_text(item.get("title") or item.get("display_name"))
        oa_id_url = item.get("id")
        if not title or not oa_id_url:
            return None
        openalex_id = oa_id_url.rsplit("/", 1)[-1]
        primary = item.get("primary_location") or {}
        best_oa = item.get("best_oa_location") or {}
        source = primary.get("source") or {}
        arxiv_id = None
        for loc in item.get("locations") or []:
            landing = (loc or {}).get("landing_page_url") or ""
            if "arxiv.org" in landing:
                arxiv_id = normalize_arxiv_id(landing)
                if arxiv_id:
                    break
        pub_date = None
        if item.get("publication_date"):
            try:
                pub_date = date.fromisoformat(item["publication_date"])
            except ValueError:
                pub_date = None
        work_type = item.get("type")
        is_preprint = True if work_type == "preprint" else (False if work_type in {"article", "book-chapter", "book", "review"} and source.get("type") in {"journal", "conference"} else None)
        topics = [t.get("display_name") for t in item.get("topics") or [] if t.get("display_name")]
        fields = list(
            dict.fromkeys(
                [(t.get("field") or {}).get("display_name") for t in item.get("topics") or [] if (t.get("field") or {}).get("display_name")]
            )
        )
        keywords = [k.get("display_name") for k in item.get("keywords") or [] if k.get("display_name")]
        authors = []
        for a in item.get("authorships") or []:
            author = a.get("author") or {}
            if not author.get("display_name"):
                continue
            insts = [i.get("display_name") for i in a.get("institutions") or [] if i.get("display_name")]
            authors.append(
                AuthorRecord(
                    name=author["display_name"],
                    openalex_author_id=(author.get("id") or "").rsplit("/", 1)[-1] or None,
                    orcid=author.get("orcid"),
                    affiliation=insts[0] if insts else None,
                )
            )
        oa = item.get("open_access") or {}
        url = f"https://openalex.org/{openalex_id}"
        return NormalizedPaper(
            title=title,
            abstract=reconstruct_abstract(item.get("abstract_inverted_index")),
            authors=authors,
            publication_year=item.get("publication_year"),
            publication_date=pub_date,
            venue=clean_text(source.get("display_name")),
            publication_type=work_type,
            is_preprint=is_preprint,
            doi=normalize_doi(item.get("doi")),
            arxiv_id=arxiv_id,
            openalex_id=openalex_id,
            citation_count=item.get("cited_by_count"),
            reference_count=item.get("referenced_works_count"),
            url=primary.get("landing_page_url") or url,
            pdf_url=best_oa.get("pdf_url") or primary.get("pdf_url"),
            open_access=oa.get("is_oa"),
            fields_of_study=fields,
            concepts=list(dict.fromkeys([*topics[:3], *keywords[:5]])),
            sources=[SourceRecord(source="openalex", external_id=openalex_id, url=url, rank=rank)],
        )
