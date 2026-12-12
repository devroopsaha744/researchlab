"""Stage: Reciprocal Rank Fusion (Cormack et al., 2009)."""

from collections.abc import Hashable, Sequence

RRF_K = 60


def reciprocal_rank_fusion(
    rankings: dict[str, Sequence[Hashable]], k: int = RRF_K, weights: dict[str, float] | None = None
) -> list[tuple[Hashable, float]]:
    """`rankings` maps a ranking name to an ordered list of ids (best first).
    Returns (id, score) sorted by descending fused score; ties keep first-seen order."""
    scores: dict[Hashable, float] = {}
    order: dict[Hashable, int] = {}
    for name, ranked in rankings.items():
        w = (weights or {}).get(name, 1.0)
        for rank, item in enumerate(ranked):
            scores[item] = scores.get(item, 0.0) + w / (k + rank + 1)
            order.setdefault(item, len(order))
    return sorted(scores.items(), key=lambda kv: (-kv[1], order[kv[0]]))
