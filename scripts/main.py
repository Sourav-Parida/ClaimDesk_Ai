"""Simple interactive launcher for common ClaimDesk AI tasks."""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"


def main():
    while True:
        print("\nClaimDesk AI")
        print("1. Ingest documents")
        print("2. Generate evaluation report (Day 40)")
        print("3. Start API")
        print("4. Start Streamlit app")
        print("0. Exit")
        choice = input("Choose an option: ").strip()

        if choice == "1":
            subprocess.run([sys.executable, str(PROJECT_ROOT / "scripts" / "ingest_all.py")],
                        cwd=PROJECT_ROOT, check=True)
        elif choice == "2":
            subprocess.run([sys.executable, str(PROJECT_ROOT / "scripts" / "evaluate.py")],
                        cwd=PROJECT_ROOT, check=True)
        elif choice == "3":
            subprocess.run([sys.executable, "-m", "uvicorn", "claimdesk_ai.api.main:app",
                            "--app-dir", str(SRC_DIR), "--host", "127.0.0.1", "--port", "8000"],
                        cwd=PROJECT_ROOT, check=True)
        elif choice == "4":
            subprocess.run([sys.executable, "-m", "streamlit", "run",
                            str(SRC_DIR / "claimdesk_ai" / "frontend" / "app.py")],
                        cwd=PROJECT_ROOT, check=True)
        elif choice == "0":
            break
        else:
            print("Invalid option. Choose 0, 1, 2, 3, or 4.")


if __name__ == "__main__":
    main()
