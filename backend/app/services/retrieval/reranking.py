"""Stage: reranking with a cross-encoder.

A cross-encoder reads the query and the paper text together and scores relevance. It is far more accurate than
bi-encoder similarity, and unlike an LLM "rate this 1-10" prompt it is deterministic and cheap to evaluate.

* `fastembed`: Xenova/ms-marco-MiniLM-L-6-v2 (ONNX, CPU).
* `voyage`: Voyage rerank API.
* `none`: keep the fused order (reported in the pipeline stats).
"""

import asyncio
import math
from functools import lru_cache

import httpx

from app.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


# ms-marco MiniLM emits unbounded logits: unrelated abstracts score about -11, loosely related about -4 and
# on-topic papers 4 to 10. A plain sigmoid saturates (every on-topic paper becomes 0.9999), so we
# temperature-scale it: logit 3 -> 0.50, 5 -> 0.73, 9 -> 0.95, -4 -> 0.03. Ordering is unaffected.
LOGIT_CENTER = 3.0
LOGIT_TEMPERATURE = 2.0


def calibrate_logit(x: float) -> float:
    return sigmoid((x - LOGIT_CENTER) / LOGIT_TEMPERATURE)


class Reranker:
    def __init__(self) -> None:
        s = get_settings()
        self.provider = s.reranker_provider
        if self.provider == "voyage" and not s.voyage_api_key:
            log.warning("RERANKER_PROVIDER=voyage but VOYAGE_API_KEY is not set; reranking disabled")
            self.provider = "none"
        self.model_name = s.voyage_rerank_model if self.provider == "voyage" else s.reranker_model
        self._model = None
        self._lock = asyncio.Lock()

    @property
    def enabled(self) -> bool:
        return self.provider in {"fastembed", "voyage"}

    @property
    def model_id(self) -> str:
        return f"{self.provider}:{self.model_name}"

    async def score(self, query: str, documents: list[str]) -> list[float]:
        """Relevance probabilities in [0, 1], aligned with `documents`."""
        if not documents:
            return []
        if self.provider == "fastembed":
            async with self._lock:
                if self._model is None:
                    from fastembed.rerank.cross_encoder import TextCrossEncoder

                    self._model = await asyncio.to_thread(
                        TextCrossEncoder, self.model_name, cache_dir=get_settings().model_cache_dir
                    )
            model = self._model
            logits = await asyncio.to_thread(lambda: list(model.rerank(query, documents, batch_size=get_settings().inference_batch_size)))
            return [calibrate_logit(float(x)) for x in logits]
        if self.provider == "voyage":
            s = get_settings()
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    "https://api.voyageai.com/v1/rerank",
                    headers={"Authorization": f"Bearer {s.voyage_api_key}"},
                    json={"query": query, "documents": documents, "model": self.model_name},
                )
                resp.raise_for_status()
            scores = [0.0] * len(documents)
            for d in resp.json()["data"]:
                scores[d["index"]] = float(d["relevance_score"])
            return scores
        raise RuntimeError("reranker disabled")


@lru_cache
def get_reranker() -> Reranker:
    return Reranker()
