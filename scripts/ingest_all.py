"""Build or refresh the local index from the catalogued PDF corpus."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from claimdesk_ai.config.settings import DATA_DIR
from claimdesk_ai.ingestion.chunking import chunk_documents
from claimdesk_ai.ingestion.indexer import open_vector_store, sync_index
from claimdesk_ai.ingestion.loaders import load_documents


def main():
    documents = load_documents(DATA_DIR)
    chunks = chunk_documents(documents)
    removed = sync_index(open_vector_store(), chunks)
    print(f"Indexed {len(chunks)} chunks. Removed {removed} stale chunks.")


if __name__ == "__main__":
    main()
