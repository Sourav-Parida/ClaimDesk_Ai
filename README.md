# ClaimDesk AI

A local FastAPI and Streamlit demo for searching synthetic motor-insurance documents and preparing claims for human review. Assessments are preliminary; the app does not settle claims. The local API is unauthenticated and retrieval is not role-filtered.

## Setup

Use Python 3.10 or newer and run commands from the project root.

```powershell
# Windows PowerShell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

```bash
# Linux/macOS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env` for generated answers and specialist analysis. Dense and hybrid search also require Gemini embeddings and a populated vector index. BM25 can search local PDFs without an index, but still needs Gemini for generated answers.

```bash
# Run when the PDF corpus or index needs refreshing
python scripts/ingest_all.py
```

Start the backend and frontend in separate terminals with the environment activated:

```bash
python -m uvicorn claimdesk_ai.api.main:app --app-dir src --reload
python -m streamlit run frontend/app.py
```

Open the [app](http://localhost:8501) and [API docs](http://127.0.0.1:8000/docs). Alternatively, `python scripts/main.py` opens a menu for ingestion, evaluation, and launching the app.

## Usage

- **Chat Bot:** ask document questions with RAG or use the claim assistant's claim, policy, and estimate tools.
- **Claim Officer:** look up a claim, generate a preliminary report, and submit it for review.
- **Claim Reviewer:** review cases and approve, reject, or request more information with remarks.

Recommendations are advisory, including those labelled `Can_be_approved`; a human reviewer makes the final decision. Specialists use retrieved policy and SOP text and recorded evidence metadata, not the underlying claimant photos or documents. Citations do not guarantee a generated interpretation is correct. RAG conversation history is held in backend memory and is lost on restart; the claim assistant receives only the latest question.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness check |
| POST | `/knowledge/query` | Search documents and generate an answer |
| POST | `/claims/assistant` | Ask the claim assistant |
| GET | `/claims/{claim_id}` | Look up a claim |
| POST | `/claims/{claim_id}/preliminary-assessment` | Generate a report |
| GET | `/reviews/generated-reports` | List saved reports |
| POST | `/reviews/{review_id}/submit` | Submit a report for review |
| GET | `/reviews/pending`, `/reviews/cases` | List reviews and tracked cases |
| POST | `/reviews/{review_id}/decision` | Record a review decision |

## Tests

With the environment activated, run:

```bash
python -m unittest discover -s tests -v
```

The basic route tests mock external services and review operations; they do not test live Gemini responses or the full review workflow.

## Configuration and data

[.env.example](.env.example) lists model, chunking, and retrieval settings. Set `CLAIMDESK_AI_API_URL` in the frontend environment if the API runs elsewhere. Synthetic records and PDFs are in [data/](data/); the Chroma index, review checkpoints, and audit events are stored in `storage/`. Structured claim and policy JSON files are read directly, not indexed. Scanned PDFs are not OCR-processed.

Re-ingest after changing the PDF corpus, not for UI or recommendation logic changes. Reports are saved snapshots: generate a new one to see changed behavior. If generation is unavailable, check the backend logs, API key, provider connectivity, and quota.

See the [project report](docs/ClaimDesk_AI_Project_Report.md), [diagrams](docs/diagrams/), and [notebooks](notebooks/) for more detail. Notebook dependencies are optional: `python -m pip install -r requirements-notebooks.txt`.
