"""BibTeX and CSV export. Only real metadata is written; missing fields are omitted, not guessed."""

import csv
import io
import re
import unicodedata

from app.schemas.paper import PaperOut

CSV_FIELDS = [
    "title", "authors", "publication_year", "publication_date", "venue", "doi", "arxiv_id", "citation_count",
    "is_preprint", "open_access", "url", "pdf_url", "sources", "abstract",
]


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def _escape(value: str) -> str:
    value = value.replace("\\", "\\textbackslash{}")
    for ch in "&%$#_{}":
        value = value.replace(ch, "\\" + ch)
    return value.replace("~", "\\textasciitilde{}").replace("^", "\\textasciicircum{}")


def citation_key(p: PaperOut, used: set[str]) -> str:
    last = "anon"
    if p.authors:
        last = re.sub(r"[^a-z]", "", _ascii(p.authors[0].name.split()[-1]).lower()) or "anon"
    first_word = next(
        (w for w in re.findall(r"[a-z]+", _ascii(p.title).lower()) if w not in {"a", "an", "the", "on", "of", "for"}),
        "paper",
    )
    base = f"{last}{p.publication_year or 'nd'}{first_word}"
    key, n = base, 1
    while key in used:
        n += 1
        key = f"{base}{chr(ord('a') + n - 1)}"  # second -> 'b', third -> 'c'
    used.add(key)
    return key


def to_bibtex(papers: list[PaperOut]) -> str:
    used: set[str] = set()
    entries = []
    for p in papers:
        is_conf = (p.publication_type or "").lower() in {"conference", "proceedings-article"}
        if p.is_preprint and not p.doi:
            entry_type = "misc"
        elif is_conf:
            entry_type = "inproceedings"
        elif p.venue and p.venue.lower() != "arxiv":
            entry_type = "article"
        else:
            entry_type = "misc"
        fields: list[tuple[str, str]] = [("title", "{" + _escape(p.title) + "}")]
        if p.authors:
            fields.append(("author", " and ".join(_escape(a.name) for a in p.authors)))
        if p.publication_year:
            fields.append(("year", str(p.publication_year)))
        if p.venue and p.venue.lower() != "arxiv":
            fields.append(("booktitle" if entry_type == "inproceedings" else "journal", _escape(p.venue)))
        if p.doi:
            fields.append(("doi", p.doi))
        if p.arxiv_id:
            fields += [("eprint", p.arxiv_id), ("archiveprefix", "arXiv")]
        if p.url:
            fields.append(("url", p.url))
        if p.is_preprint and entry_type == "misc":
            fields.append(("note", "Preprint"))
        body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields)
        entries.append(f"@{entry_type}{{{citation_key(p, used)},\n{body}\n}}")
    return "\n\n".join(entries) + "\n"


def to_csv(papers: list[PaperOut], fields: list[str] | None = None) -> str:
    cols = [f for f in (fields or CSV_FIELDS) if f in CSV_FIELDS] or CSV_FIELDS
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    for p in papers:
        row = {
            "title": p.title,
            "authors": "; ".join(a.name for a in p.authors),
            "publication_year": p.publication_year,
            "publication_date": p.publication_date.isoformat() if p.publication_date else "",
            "venue": p.venue,
            "doi": p.doi,
            "arxiv_id": p.arxiv_id,
            "citation_count": p.citation_count,
            "is_preprint": "" if p.is_preprint is None else p.is_preprint,
            "open_access": "" if p.open_access is None else p.open_access,
            "url": p.url,
            "pdf_url": p.pdf_url,
            "sources": "; ".join(sorted({s.source for s in p.sources})),
            "abstract": p.abstract,
        }
        w.writerow({k: ("" if row[k] is None else row[k]) for k in cols})
    return buf.getvalue()
