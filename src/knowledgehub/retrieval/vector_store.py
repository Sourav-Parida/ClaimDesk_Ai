"""Persistent Chroma vector store through LangChain's Chroma integration."""
from knowledgehub.config.settings import get_settings
from knowledgehub.core.exceptions import ConfigurationError


class ChromaVectorStore:
    """Small application adapter around ``langchain_chroma.Chroma``.

    The adapter owns project-specific collection and persistence settings;
    embedding, vector indexing, similarity search and MMR are delegated to
    LangChain and Chroma.
    """

    def __init__(self):
        self.settings = get_settings()

    def _dependencies(self):
        try:
            from langchain_chroma import Chroma
            from langchain_google_genai import GoogleGenerativeAIEmbeddings
        except ImportError as exc:
            raise ConfigurationError(
                "Install langchain-chroma and langchain-google-genai to use Chroma",
                error_code="VECTOR_DEPENDENCY_MISSING",
            ) from exc

        if not self.settings.gemini_api_key:
            raise ConfigurationError(
                "GEMINI_API_KEY is required for Gemini embeddings",
                error_code="GEMINI_KEY_MISSING",
            )

        embeddings = GoogleGenerativeAIEmbeddings(
            model=self.settings.gemini_embedding_model,
            google_api_key=self.settings.gemini_api_key.get_secret_value(),
            request_options={"timeout": self.settings.request_timeout_seconds},
        )
        return Chroma, embeddings

    def open(self, collection_name: str | None = None):
        """Open the configured persistent Chroma collection or an experiment collection."""
        Chroma, embeddings = self._dependencies()
        self.settings.chroma_persist_directory.mkdir(parents=True, exist_ok=True)
        return Chroma(
            collection_name=collection_name or self.settings.chroma_collection_name,
            embedding_function=embeddings,
            persist_directory=str(self.settings.chroma_persist_directory),
            collection_metadata={"hnsw:space": "cosine"},
        )

    def ingest(self, documents, *, reset: bool = False):
        """Upsert LangChain Documents using deterministic chunk IDs.

        Chroma metadata cannot contain ``None`` values, so null metadata fields
        are removed before the documents are sent to the vector store.
        """
        from langchain_core.documents import Document

        store = self.open()
        if reset:
            store.delete_collection()
            store = self.open()

        prepared = []
        ids = []
        for document in documents:
            metadata = {
                key: value
                for key, value in document.metadata.items()
                if value is not None
            }
            chunk_id = metadata.get("chunk_id")
            if not chunk_id:
                raise ValueError("Every chunk must contain a deterministic chunk_id")
            prepared.append(
                Document(page_content=document.page_content, metadata=metadata)
            )
            ids.append(str(chunk_id))

        if prepared:
            # Chroma's ID-based upsert makes repeated ingestion idempotent.
            store.add_documents(documents=prepared, ids=ids)
        return store

    def load_authorized_documents(self, access_levels: list[str]):
        """Return LangChain Documents for BM25 after applying access control."""
        from langchain_core.documents import Document

        if not access_levels:
            return []
        store = self.open()
        payload = store.get(
            where={"access_level": {"$in": access_levels}},
            include=["documents", "metadatas"],
        )
        texts = payload.get("documents") or []
        metadatas = payload.get("metadatas") or []
        return [
            Document(page_content=text, metadata=metadata or {})
            for text, metadata in zip(texts, metadatas)
            if text
        ]
