"""Simple interactive launcher for common KnowledgeHub tasks."""

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))


def ingest():
    from knowledgehub.ingestion.chunking import chunk_documents
    from knowledgehub.ingestion.indexer import open_vector_store, sync_index
    from knowledgehub.ingestion.loaders import load_documents
    from knowledgehub.config.settings import DATA_DIR

    chunks = chunk_documents(load_documents(DATA_DIR))
    removed = sync_index(open_vector_store(), chunks)
    print(f"Indexed {len(chunks)} chunks; removed {removed} stale chunks.")


def main():
    while True:
        print("\nKnowledgeHub")
        print("1. Ingest documents")
        print("2. Evaluate tools")
        print("3. Start API")
        print("4. Start Streamlit app")
        print("0. Exit")
        choice = input("Choose an option: ").strip()

        if choice == "1":
            ingest()
        elif choice == "2":
            subprocess.run([sys.executable, str(PROJECT_ROOT / "scripts" / "evaluate_tools.py")],
                cwd=PROJECT_ROOT, check=True)
        elif choice == "3":
            import uvicorn
            uvicorn.run("knowledgehub.api.main:app", host="127.0.0.1", port=8000,
                        app_dir=str(SRC_DIR), reload=False)
        elif choice == "4":
            subprocess.run([sys.executable, "-m", "streamlit", "run",
                            str(SRC_DIR / "knowledgehub" / "frontend" / "app.py")],
                           cwd=PROJECT_ROOT, check=True)
        elif choice == "0":
            break
        else:
            print("Invalid option. Choose 0, 1, 2, 3, or 4.")


if __name__ == "__main__":
    main()
