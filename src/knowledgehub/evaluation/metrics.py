"""Deterministic retrieval, citation and abstention metrics."""
import math


def precision_at_k(expected: list[str], retrieved: list[str], k: int = 5) -> float:
    if k <= 0:
        raise ValueError("k must be positive")
    top = retrieved[:k]
    if not top:
        return 0.0
    relevant = set(expected)
    return sum(item in relevant for item in top) / len(top)


def recall_at_k(expected: list[str], retrieved: list[str], k: int = 5) -> float:
    if k <= 0:
        raise ValueError("k must be positive")
    relevant = set(expected)
    if not relevant:
        return 0.0
    return len(relevant.intersection(retrieved[:k])) / len(relevant)


def hit_rate_at_k(expected: list[str], retrieved: list[str], k: int = 5) -> float:
    return float(bool(set(expected).intersection(retrieved[:k])))


def reciprocal_rank(expected: list[str], retrieved: list[str]) -> float:
    relevant = set(expected)
    for rank, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(expected: list[str], retrieved: list[str], k: int = 5) -> float:
    relevant = set(expected)
    if not relevant:
        return 0.0
    dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank, item in enumerate(retrieved[:k], start=1)
        if item in relevant
    )
    ideal_count = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_count + 1))
    return dcg / idcg if idcg else 0.0


def average_precision(expected: list[str], retrieved: list[str]) -> float:
    relevant = set(expected)
    if not relevant:
        return 0.0
    hits = 0
    precision_sum = 0.0
    for rank, item in enumerate(retrieved, start=1):
        if item in relevant:
            hits += 1
            precision_sum += hits / rank
    return precision_sum / len(relevant)


def evaluate_retrieval(cases: list[dict], results: dict[str, list[str]], k: int = 5):
    """Compute ranking metrics; unanswerable questions are scored separately."""
    rows = []
    for case in cases:
        retrieved = results.get(case["id"], [])
        expected = case.get("expected_sources", [])
        unanswerable = bool(case.get("unanswerable", not expected))
        rows.append(
            {
                "id": case["id"],
                "precision_at_k": None if unanswerable else precision_at_k(expected, retrieved, k),
                "recall_at_k": None if unanswerable else recall_at_k(expected, retrieved, k),
                "hit_rate_at_k": None if unanswerable else hit_rate_at_k(expected, retrieved, k),
                "reciprocal_rank": None if unanswerable else reciprocal_rank(expected, retrieved),
                "ndcg_at_k": None if unanswerable else ndcg_at_k(expected, retrieved, k),
                "average_precision": None if unanswerable else average_precision(expected, retrieved),
                "unanswerable": unanswerable,
                "retrieved_sources": retrieved,
            }
        )
    answerable_rows = [row for row in rows if not row["unanswerable"]]
    unanswerable_rows = [row for row in rows if row["unanswerable"]]

    def mean(field):
        return sum(row[field] for row in answerable_rows) / max(len(answerable_rows), 1)

    return {
        "cases": len(rows),
        "answerable_cases": len(answerable_rows),
        "unanswerable_cases": len(unanswerable_rows),
        "precision_at_k": mean("precision_at_k"),
        "recall_at_k": mean("recall_at_k"),
        "hit_rate_at_k": mean("hit_rate_at_k"),
        "mrr": mean("reciprocal_rank"),
        "ndcg_at_k": mean("ndcg_at_k"),
        "map": mean("average_precision"),
        "unanswerable_empty_rate": sum(not row["retrieved_sources"] for row in unanswerable_rows) / max(len(unanswerable_rows), 1),
        "details": rows,
    }


def citation_validity(citations: list[dict], known_document_ids: set[str]) -> bool:
    return bool(citations) and all(c.get("document_id") in known_document_ids for c in citations)


def abstention_correct(expected_answerable: bool, actual_abstained: bool) -> bool:
    return (not expected_answerable and actual_abstained) or (expected_answerable and not actual_abstained)
