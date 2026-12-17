"""Sparse lexical retrieval using LangChain's BM25Retriever wrapper."""
from knowledgehub.core.exceptions import ConfigurationError


def build_bm25_retriever(documents, *, top_k: int = 8):
    """Create a framework-native BM25 retriever from authorized Documents.

    Authorization must be applied to ``documents`` before this function is
    called. BM25Retriever then owns tokenization, indexing and scoring.
    """
    if not documents:
        raise ValueError("BM25 requires at least one authorized Document")
    try:
        from langchain_community.retrievers import BM25Retriever
    except ImportError as exc:
        raise ConfigurationError(
            "Install langchain-community and rank-bm25 for BM25 retrieval",
            error_code="BM25_DEPENDENCY_MISSING",
        ) from exc

    return BM25Retriever.from_documents(documents, k=top_k)
