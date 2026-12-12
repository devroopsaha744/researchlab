"""Embedding providers.

* `fastembed` (default): BAAI/bge-small-en-v1.5 via ONNX on CPU. No key, 384 dims.
* `voyage`: Voyage AI embeddings over HTTPS (`VOYAGE_API_KEY`).
* `none`: semantic stage disabled; the pipeline says so in its stats.

Each stored vector is tagged with the model name, so switching providers never mixes vector spaces.
"""

import asyncio
from functools import lru_cache

import httpx

from app.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)


class EmbeddingService:
    def __init__(self) -> None:
        s = get_settings()
        self.provider = s.embedding_provider
        if self.provider == "voyage" and not s.voyage_api_key:
            log.warning("EMBEDDING_PROVIDER=voyage but VOYAGE_API_KEY is not set; semantic search disabled")
            self.provider = "none"
        self.model_name = s.voyage_embedding_model if self.provider == "voyage" else s.embedding_model
        self._model = None
        self._lock = asyncio.Lock()

    @property
    def enabled(self) -> bool:
        return self.provider in {"fastembed", "voyage"}

    @property
    def model_id(self) -> str:
        return f"{self.provider}:{self.model_name}"

    async def _fastembed(self):
        async with self._lock:
            if self._model is None:
                from fastembed import TextEmbedding

                s = get_settings()
                self._model = await asyncio.to_thread(TextEmbedding, self.model_name, cache_dir=s.model_cache_dir)
        return self._model

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.provider == "fastembed":
            model = await self._fastembed()
            return await asyncio.to_thread(lambda: [v.tolist() for v in model.embed(texts, batch_size=get_settings().inference_batch_size)])
        if self.provider == "voyage":
            return await self._voyage(texts, "document")
        raise RuntimeError("embeddings disabled")

    async def embed_query(self, text: str) -> list[float]:
        if self.provider == "fastembed":
            model = await self._fastembed()
            # query_embed applies the model's retrieval instruction prefix for asymmetric search.
            return await asyncio.to_thread(lambda: next(iter(model.query_embed(text))).tolist())
        if self.provider == "voyage":
            return (await self._voyage([text], "query"))[0]
        raise RuntimeError("embeddings disabled")

    async def _voyage(self, texts: list[str], input_type: str) -> list[list[float]]:
        s = get_settings()
        out: list[list[float]] = []
        async with httpx.AsyncClient(timeout=30) as client:
            for i in range(0, len(texts), 128):
                resp = await client.post(
                    "https://api.voyageai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {s.voyage_api_key}"},
                    json={"input": texts[i : i + 128], "model": self.model_name, "input_type": input_type},
                )
                resp.raise_for_status()
                out.extend(d["embedding"] for d in sorted(resp.json()["data"], key=lambda d: d["index"]))
        return out


@lru_cache
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()


def paper_text(title: str, abstract: str | None) -> str:
    return f"{title}. {abstract or ''}".strip()[:2000]
