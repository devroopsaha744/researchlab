"""Run the retrieval benchmark against a running ResearchLab API.

    uv run python -m eval.run_eval --api http://localhost:8000 --k 10 20

For every query it reports the final (reranked) ranking and the pre-rerank fused (RRF) ranking, so the effect
of the cross-encoder can be measured. Results are written to eval/results/<timestamp>.json.
"""

import argparse
import json
import statistics
import time
from datetime import datetime
from pathlib import Path

import httpx

from app.services.academic_sources.base import normalize_title

from .metrics import duplicate_rate, ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank

HERE = Path(__file__).parent


def paper_key(p: dict) -> str:
    if p.get("arxiv_id"):
        return f"arxiv:{p['arxiv_id']}"
    if p.get("doi"):
        return f"doi:{p['doi'].lower()}"
    return f"title:{normalize_title(p['title'])}"


def label_key(r: dict) -> str:
    return f"arxiv:{r['arxiv']}" if r.get("arxiv") else f"doi:{r['doi'].lower()}"


def evaluate(api: str, ks: list[int], limit: int) -> dict:
    bench = json.loads((HERE / "benchmark.json").read_text())
    rows = []
    with httpx.Client(timeout=180) as client:
        for q in bench["queries"]:
            t0 = time.perf_counter()
            resp = client.post(f"{api}/api/discovery/search", json={"query": q["query"], "limit": limit})
            resp.raise_for_status()
            data = resp.json()
            results = data["results"]
            final = [paper_key(r["paper"]) for r in results]
            fused = [paper_key(r["paper"]) for r in sorted(results, key=lambda r: r["signals"]["fused_rank"] or 10**6)]
            grades = {label_key(r): r["grade"] for r in q["relevant"]}
            rel = set(grades)
            row = {
                "id": q["id"],
                "seconds": round(time.perf_counter() - t0, 1),
                "sources_ok": [s["source"] for s in data["sources"] if s["ok"]],
                "duplicate_rate": duplicate_rate(final),
                "found": sorted(rel & set(final)),
                "missing": sorted(rel - set(final)),
                "source_coverage": {
                    s: sum(1 for r in results if any(x["source"] == s for x in r["paper"]["sources"]))
                    for s in ("semantic_scholar", "arxiv", "openalex", "crossref")
                },
            }
            for name, ranking in (("final", final), ("fused", fused)):
                row[name] = {"mrr": reciprocal_rank(ranking, rel)}
                for k in ks:
                    row[name][f"p@{k}"] = precision_at_k(ranking, rel, k)
                    row[name][f"r@{k}"] = recall_at_k(ranking, rel, k)
                    row[name][f"ndcg@{k}"] = ndcg_at_k(ranking, grades, k)
            rows.append(row)
            print(f"{q['id']:<26} MRR {row['final']['mrr']:.2f} (fused {row['fused']['mrr']:.2f})  "
                  f"R@{ks[-1]} {row['final'][f'r@{ks[-1]}']:.2f}  found {len(row['found'])}/{len(rel)}  {row['seconds']}s")

    def mean(stage: str, metric: str) -> float:
        return round(statistics.mean(r[stage][metric] for r in rows), 3)

    metrics = ["mrr"] + [f"{m}@{k}" for k in ks for m in ("p", "r", "ndcg")]
    summary = {stage: {m: mean(stage, m) for m in metrics} for stage in ("final", "fused")}
    summary["duplicate_rate"] = round(statistics.mean(r["duplicate_rate"] for r in rows), 4)
    return {"run_at": datetime.now().isoformat(timespec="seconds"), "api": api, "limit": limit, "summary": summary, "queries": rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--k", type=int, nargs="+", default=[10, 20])
    ap.add_argument("--limit", type=int, default=50)
    args = ap.parse_args()
    report = evaluate(args.api, args.k, args.limit)
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    path = out / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps(report, indent=2))
    print("\nSummary (labels are incomplete, so precision is a lower bound):")
    print(json.dumps(report["summary"], indent=2))
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
