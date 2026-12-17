"""Framework-native ensemble and query-expansion retriever composition."""
from knowledgehub.core.exceptions import ConfigurationError
from knowledgehub.retrieval.bm25 import build_bm25_retriever


def build_ensemble_retriever(retrievers, weights=None):
    """Combine retrievers with LangChain's weighted Reciprocal Rank Fusion."""
    if len(retrievers) < 2:
        raise ValueError("Ensemble retrieval requires at least two retrievers")
    try:
        from langchain_classic.retrievers import EnsembleRetriever
    except ImportError as exc:
        raise ConfigurationError(
            "Install langchain-classic for EnsembleRetriever",
            error_code="ENSEMBLE_DEPENDENCY_MISSING",
        ) from exc
    selected_weights = weights or [1.0 / len(retrievers)] * len(retrievers)
    if len(selected_weights) != len(retrievers):
        raise ValueError("Each retriever must have exactly one weight")
    return EnsembleRetriever(
        retrievers=list(retrievers),
        weights=selected_weights,
        id_key="chunk_id",
        c=60,
    )


def build_hybrid_retriever(
    dense_retriever,
    authorized_documents,
    *,
    top_k: int = 8,
    weights=None,
):
    """Combine role-filtered dense and BM25 retrievers with weighted RRF.

    If no authorized corpus is available for BM25, retain dense retrieval.
    """
    if not authorized_documents:
        return dense_retriever
    sparse_retriever = build_bm25_retriever(authorized_documents, top_k=top_k)
    return build_ensemble_retriever(
        [dense_retriever, sparse_retriever],
        weights=weights,
    )


def build_multi_query_retriever(base_retriever, llm):
    """Use LangChain MultiQueryRetriever to generate alternate search queries."""
    try:
        from langchain_classic.retrievers import MultiQueryRetriever
    except ImportError as exc:
        raise ConfigurationError(
            "Install langchain-classic for MultiQueryRetriever",
            error_code="MULTI_QUERY_DEPENDENCY_MISSING",
        ) from exc
    return MultiQueryRetriever.from_llm(
        retriever=base_retriever,
        llm=llm,
        include_original=True,
    )
