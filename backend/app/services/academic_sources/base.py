"""Shared plumbing for academic source connectors: HTTP with retry/backoff, rate limiting, id normalisation."""

import asyncio
import html
import re
import time
import unicodedata
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import httpx

from app.core.logging import get_logger
from app.schemas.paper import NormalizedPaper
from app.schemas.query import SearchFilters

log = get_logger(__name__)

USER_AGENT = "ResearchLab/0.1 (academic research discovery; https://github.com/devroopsaha744/researchlab)"


class SourceError(Exception):
    pass


class RateLimiter:
    """Minimum interval between requests to one upstream, shared across concurrent searches."""

    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._lock = asyncio.Lock()
        self._last = 0.0

    async def wait(self) -> None:
        async with self._lock:
            delay = self._last + self.min_interval - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self._last = time.monotonic()


@dataclass
class SourceQuery:
    """What a connector is asked to search for."""

    text: str
    keywords: list[str] = field(default_factory=list)
    filters: SearchFilters = field(default_factory=SearchFilters)
    limit: int = 40
    sort: str = "relevance"  # relevance | citations


class AcademicSource(ABC):
    name: str
    rate_limiter: RateLimiter
    max_retries: int = 3

    def __init__(self, client: httpx.AsyncClient, timeout: float = 20.0):
        self.client = client
        self.timeout = timeout

    @abstractmethod
    async def search(self, query: SourceQuery) -> list[NormalizedPaper]: ...

    async def _get(self, url: str, *, params: dict | None = None, headers: dict | None = None) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            await self.rate_limiter.wait()
            try:
                resp = await self.client.get(
                    url, params=params, headers={"User-Agent": USER_AGENT, **(headers or {})}, timeout=self.timeout
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                log.warning("source request failed", extra={"source": self.name, "attempt": attempt, "error": str(exc)})
            else:
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_exc = SourceError(f"HTTP {resp.status_code}")
                    retry_after = resp.headers.get("retry-after")
                    wait = float(retry_after) if retry_after and retry_after.isdigit() else 1.5 * (2**attempt)
                    log.warning(
                        "source throttled or errored",
                        extra={"source": self.name, "status": resp.status_code, "attempt": attempt, "wait_s": wait},
                    )
                    if attempt < self.max_retries:
                        await asyncio.sleep(min(wait, 8.0))
                    continue
                if resp.status_code >= 400:
                    raise SourceError(f"HTTP {resp.status_code}: {resp.text[:200]}")
                return resp
            if attempt < self.max_retries:
                await asyncio.sleep(1.0 * (2**attempt))
        if isinstance(last_exc, SourceError) and "429" in str(last_exc):
            raise SourceError("rate limited by upstream (HTTP 429)")
        raise SourceError(str(last_exc) if last_exc else "request failed")


# ---------------------------------------------------------------- identifiers & text normalisation

_DOI_RE = re.compile(r"10\.\d{4,9}/\S+", re.IGNORECASE)
_ARXIV_NEW = re.compile(r"(\d{4}\.\d{4,5})(v\d+)?")
_ARXIV_OLD = re.compile(r"([a-z\-]+(?:\.[A-Z]{2})?/\d{7})(v\d+)?", re.IGNORECASE)


def normalize_doi(value: str | None) -> str | None:
    if not value:
        return None
    m = _DOI_RE.search(value.strip())
    if not m:
        return None
    return m.group(0).rstrip(".,;").lower()


def normalize_arxiv_id(value: str | None) -> str | None:
    """Return the version-less arXiv id (e.g. '2005.11401' or 'hep-th/9901001')."""
    if not value:
        return None
    v = value.strip()
    v = re.sub(r"^(arxiv:|https?://(export\.)?arxiv\.org/(abs|pdf)/)", "", v, flags=re.IGNORECASE)
    v = v.removesuffix(".pdf")
    m = _ARXIV_NEW.fullmatch(v) or _ARXIV_NEW.search(v)
    if m:
        return m.group(1)
    m = _ARXIV_OLD.search(v)
    return m.group(1).lower() if m else None


def normalize_title(title: str) -> str:
    t = unicodedata.normalize("NFKD", html.unescape(title)).encode("ascii", "ignore").decode()
    t = re.sub(r"<[^>]+>", " ", t).lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def clean_text(text: str | None) -> str | None:
    """Strip JATS/HTML tags and collapse whitespace. Returns None for empty strings."""
    if not text:
        return None
    t = re.sub(r"<jats:title>.*?</jats:title>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"\s+", " ", t).strip()
    return t or None
