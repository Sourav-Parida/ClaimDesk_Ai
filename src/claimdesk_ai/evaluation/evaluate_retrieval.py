"""Golden-set retrieval evaluation."""

import json
from statistics import mean

from claimdesk_ai.config.settings import DATA_DIR, TOP_K
from claimdesk_ai.ingestion.indexer import open_vector_store
from claimdesk_ai.retrieval.context import search_filters
from claimdesk_ai.retrieval.retriever import retrieve


def retrieval_scores(ranked, expected, k):
    top = ranked[:k]
    first = next((rank for rank, item in enumerate(top, 1) if item in expected), None)
    return {f"precision@{k}": sum(item in expected for item in top) / k,
            f"recall@{k}": len(expected.intersection(top)) / len(expected) if expected else None,
            "MRR": 1 / first if first else 0}


def evaluate_retrieval(mode="hybrid", k=TOP_K, questions=None):
    """Evaluate a mode on the full golden set or a supplied subset of golden rows."""
    golden_questions = json.loads((DATA_DIR / "evaluation/rag_golden_questions.json").read_text(encoding="utf-8"))
    if questions is None:
        questions = golden_questions
    else:
        by_id = {item["id"]: item for item in golden_questions}
        by_question = {item["question"]: item for item in golden_questions}
        questions = [q if isinstance(q, dict) else by_id.get(q, by_question.get(q)) for q in questions]
        missing = [q for q in questions if q is None]
        if missing:
            raise ValueError(f"Unknown evaluation questions: {missing}")
    index = None if mode == "bm25" else open_vector_store()
    if index is not None and not index.get(limit=1, include=[])["ids"]:
        raise ValueError("Index the corpus before evaluating dense retrieval.")
    filters, examples, totals = search_filters(), [], {}
    for item in questions:
        docs, _ = retrieve(index, item["question"], mode, top_k=k, filters=filters)
        ranked = [doc.metadata["document_id"] for doc in docs]
        scores = retrieval_scores(ranked, set(item["expected_sources"]), k) if item.get("expected_sources") else {}
        examples.append({"id": item.get("id", "custom"), "question": item["question"],
                         "expected_sources": item.get("expected_sources", []),
                         "sources": ranked, "scores": scores, "mode": mode})
        for metric, score in scores.items():
            if score is not None:
                totals.setdefault(metric, []).append(score)
    return {"mode": mode, "k": k, "scores": {m: mean(v) for m, v in totals.items()},
            "counts": {m: len(v) for m, v in totals.items()}, "examples": examples}
