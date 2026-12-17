"""Split LangChain Documents with RecursiveCharacterTextSplitter."""
from hashlib import sha256

from knowledgehub.config.settings import get_settings
from knowledgehub.core.exceptions import ConfigurationError


def chunk_documents(documents, chunk_size: int | None = None, chunk_overlap: int | None = None):
    """Split page Documents and assign stable, traceable chunk identifiers.

    The splitting algorithm is provided by LangChain. The small amount of
    application code here only validates settings and assigns deterministic
    IDs so that re-ingestion can safely upsert the same chunks in Chroma.
    """
    settings = get_settings()
    size = settings.chunk_size if chunk_size is None else chunk_size
    overlap = settings.chunk_overlap if chunk_overlap is None else chunk_overlap
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Require chunk_size > chunk_overlap >= 0")

    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError as exc:
        raise ConfigurationError(
            "Install langchain-text-splitters to chunk documents",
            error_code="LANGCHAIN_SPLITTER_DEPENDENCY_MISSING",
        ) from exc

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        add_start_index=True,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(documents)

    for chunk in chunks:
        metadata = dict(chunk.metadata)
        document_id = str(metadata.get("document_id", "unknown"))
        page = str(metadata.get("page", "0"))
        start_index = str(metadata.get("start_index", "0"))
        identity = "|".join((document_id, page, start_index, chunk.page_content))
        chunk.metadata = {
            **metadata,
            "chunk_id": sha256(identity.encode("utf-8")).hexdigest(),
        }

    return chunks
