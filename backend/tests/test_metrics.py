from eval.metrics import duplicate_rate, ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank


def test_metrics():
    ranked = ["a", "x", "b", "y"]
    rel = {"a", "b", "c"}
    assert precision_at_k(ranked, rel, 2) == 0.5
    assert recall_at_k(ranked, rel, 4) == 2 / 3
    assert reciprocal_rank(["x", "b"], rel) == 0.5
    assert ndcg_at_k(["a", "b"], {"a": 3, "b": 1}, 2) == 1.0
    assert 0 < ndcg_at_k(["b", "a"], {"a": 3, "b": 1}, 2) < 1
    assert duplicate_rate(["a", "a", "b", "c"]) == 0.25
