"""Load registered PDF pages with pypdf, preserving source page metadata.

Text-layer extraction is sufficient for the supplied digital PDFs and does
not require native OCR/layout models. Scanned/image-only PDFs need OCR before
they can be indexed by this loader.
"""
from pathlib import Path

from knowledgehub.config.settings import get_settings
from knowledgehub.core.exceptions import ConfigurationError
from knowledgehub.services.data_repository import DataRepository


def load_pdf_documents(data_dir: Path | None = None):
    """Extract each registered PDF into one LangChain Document per page."""
    try:
        from pypdf import PdfReader
        from langchain_core.documents import Document
    except ImportError as exc:
        raise ConfigurationError(
            "Install pypdf and langchain-core to load PDF text",
            error_code="PDF_LOADER_DEPENDENCY_MISSING",
        ) from exc

    root = data_dir or get_settings().data_directory
    metadata_rows = DataRepository(root).document_metadata()
    loaded_documents = []

    for metadata in metadata_rows:
        if not metadata.file_pdf:
            raise ValueError(
                f"Metadata for {metadata.document_id} does not declare file_pdf"
            )
        pdf_path = root / metadata.file_pdf
        if not pdf_path.is_file():
            raise FileNotFoundError(
                f"PDF for {metadata.document_id} was not found: {pdf_path}"
            )

        reader = PdfReader(str(pdf_path))
        canonical_metadata = metadata.model_dump(mode="json", exclude_none=True)
        for page_number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                continue
            loaded_documents.append(
                Document(
                    page_content=text,
                    metadata={
                        **canonical_metadata,
                        "page": page_number,
                        "source_pages": [page_number],
                        "file_name": pdf_path.name,
                    },
                )
            )

    return loaded_documents
