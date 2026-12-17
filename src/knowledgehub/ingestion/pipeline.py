"""End-to-end PDF -> LangChain Documents -> chunks -> persistent Chroma."""
from knowledgehub.config.settings import get_settings
from knowledgehub.ingestion.document_loader import load_pdf_documents
from knowledgehub.ingestion.chunking import chunk_documents
from knowledgehub.retrieval.vector_store import ChromaVectorStore


def run_ingestion(reset: bool = False):
    pages = load_pdf_documents()
    chunks = chunk_documents(pages)
    store = ChromaVectorStore().ingest(chunks, reset=reset)
    return {
        "pages_loaded": len(pages),
        "chunks_created": len(chunks),
        "collection": get_settings().chroma_collection_name,
    }
