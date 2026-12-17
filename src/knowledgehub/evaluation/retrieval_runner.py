"""Compare LangChain-native retrieval strategies against the golden set."""
import json

from knowledgehub.config.settings import get_settings
from knowledgehub.evaluation.metrics import evaluate_retrieval
from knowledgehub.retrieval.rag import RAGService


def _unique_document_ids(documents):
    """Collapse chunk-level results to unique source document IDs, preserving rank."""
    seen = set()
    ordered = []
    for document in documents:
        document_id = document.metadata.get("document_id")
        if document_id and document_id not in seen:
            seen.add(document_id)
            ordered.append(document_id)
    return ordered


def run_retrieval_evaluation(
    *,
    include_llm_strategies: bool = False,
):
    """Compare dense, MMR, hybrid, and optionally query-expanded retrieval.

    All retrievers are framework implementations. LLM-dependent strategies are
    opt-in because they consume Gemini calls and the cross-encoder downloads a
    model on first use.
    """
    settings = get_settings()
    cases = json.loads(
        (settings.evaluation_directory / "retrieval_golden_set.json").read_text(encoding="utf-8")
    )
    rag = RAGService()
    strategies = {
        "dense_similarity": {"strategy": "dense"},
        "similarity_threshold": {"strategy": "threshold"},
        "mmr": {"strategy": "mmr"},
        "bm25_sparse": {"strategy": "bm25"},
        "hybrid_bm25_dense": {"strategy": "hybrid"},
    }
    if include_llm_strategies:
        strategies["hybrid_multi_query"] = {"strategy": "hybrid", "multi_query": True}

    reports = {}
    for name, options in strategies.items():
        results = {}
        for case in cases:
            documents = rag.build_retriever(
                role="claims_reviewer", top_k=8, **options
            ).invoke(case["question"])
            results[case["id"]] = _unique_document_ids(documents)
        reports[name] = evaluate_retrieval(cases, results, k=5)

    return {
        "strategies": reports,
        "llm_strategies_included": include_llm_strategies,
    }
