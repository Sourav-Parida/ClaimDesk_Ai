# Claims Assessment Assistant

An internal, human-reviewed motor-claims assessment application. It combines the supplied Northstar training data with LangChain, ChromaDB, Gemini and LangGraph to prepare preliminary assessments. It does not autonomously approve, reject, settle or authorise repairs.

## Features

- Separate Claims Officer and Claims Reviewer workspaces in the Streamlit sidebar.
- Officers look up claims and submit preliminary assessments; reviewers work from a pending-review queue and record decisions.
- RAG Chat page with role-filtered retrieval, citations, and process-local conversation memory.
- Deterministic policy-period, coverage, evidence and indicative-repair calculations.
- Policy and evidence retrieval using dense, BM25 and hybrid retrieval with role-based access filters.
- LangGraph supervisor/specialist workflow with persistent SQLite checkpoints and mandatory human review.
- Citation-aware generation and evaluation utilities, including optional RAGAS evaluation.
- Streamlit frontend in `src/frontend/app.py`, with role-specific task pages.

The legacy knowledge Q&A route, pytest suite, parent-document retrieval experiment, rerankers, LangChain LLM cache and callback-handler layer have been removed. RAG Chat is available at `/chat`; policy/evidence retrieval remains role-filtered and is also used by the assessment workflow.

## Project layout

```text
data/                         Training documents and structured reference/evaluation data
src/frontend/                 Streamlit claims lookup, assessment and review UI
src/knowledgehub/             FastAPI application and assessment services
  agents/                     LangGraph workflow and specialists
  api/                        HTTP API
  evaluation/                 Retrieval, generation, tool and agent evaluation
  retrieval/                  Separate BM25, dense, and hybrid retriever implementations
tests/                        Removed
requirements.txt              Runtime dependencies
pyproject.toml                Package metadata and optional evaluation dependencies
PROJECT_CHECKPOINT.md         Current architecture and implementation checkpoint
VALIDATION_REPORT (1).md      Historical pre-removal validation record
```

## Setup

Use Python 3.11 or newer. PDF ingestion uses `pypdf` to extract text from each page; it does not need Docling, ONNX models or OCR model downloads. Scanned/image-only PDFs require OCR preprocessing before ingestion.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
Copy-Item .env.example .env
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
cp .env.example .env
```

Add the Gemini API key to `.env` locally. Do not commit or share the populated file. The defaults are documented in `.env.example`; change the model names there if the configured models are unavailable to your account.

## Run the frontend

The Streamlit app has separate task pages selected from the sidebar:

- **Claims Officer:** load a claim, review its details, and run a preliminary assessment for reviewer handoff.
- **Claims Reviewer:** load the pending review queue, inspect an assessment, then record `approve`, `request_more_information`, or `override` (an override requires a reason).
- **Workflow Tracking:** review generated assessment reports, their saved workflow-stage outputs, current review status, and reviewer decision history. Both application roles see the same full tracking list; no role-based record filtering is applied.
- **RAG Chat:** ask questions about authorized references, continue follow-up questions in the same session, and inspect citations for answers.

Start the FastAPI backend and Streamlit frontend in separate terminals from the project root, using the same activated Python environment.

Terminal 1 — start the API:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
uvicorn knowledgehub.api.main:app --reload
```

```bash
# macOS / Linux
source .venv/bin/activate
uvicorn knowledgehub.api.main:app --reload
```

Terminal 2 — start Streamlit:

```powershell
# Windows PowerShell (local development role; use a trusted gateway in deployment)
$env:CLAIMS_API_URL = "http://127.0.0.1:8000"
streamlit run src/frontend/app.py
```

```bash
# macOS / Linux (local development role; use a trusted gateway in deployment)
export CLAIMS_API_URL="http://127.0.0.1:8000"
streamlit run src/frontend/app.py
```

Open the Streamlit URL printed in the terminal (normally [http://localhost:8501](http://localhost:8501)). In local/development mode, use the sidebar to switch between officer, reviewer, and RAG Chat pages. RAG Chat has a **Select role** dropdown locally so you can search with Officer or Reviewer access. In deployment, the trusted gateway identity determines chat access and the dropdown is hidden.

Retrieval strategies are kept in separate modules for easier study: `src/knowledgehub/retrieval/bm25.py` contains lexical BM25 retrieval, `src/knowledgehub/retrieval/dense.py` contains Chroma vector similarity (including MMR and threshold modes), and `src/knowledgehub/retrieval/hybrid.py` combines dense and BM25 results with weighted reciprocal-rank fusion. `src/knowledgehub/retrieval/rag.py` applies access control and selects the requested strategy.

Chat turns are held in a bounded, in-memory store in the FastAPI process, keyed by authenticated user, role, and chat session. Up to 10 recent messages are used as follow-up context; chat memory is lost when the API process restarts and is not written to SQLite. Use **Clear chat** to discard the current session.

The API exposes:

- `GET /health`
- `POST /chat`
- `POST /chat/clear`
- `GET /claims/{claim_id}`
- `POST /claims/{claim_id}/assessment`
- `POST /claims/{claim_id}/assessment/{request_id}/send-for-review`
- `POST /claims/{claim_id}/assessment/stream`
- `GET /reviews/pending` (reviewer role only)
- `GET /workflow/tracking` (either authenticated application role; same unfiltered tracking list)
- `POST /reviews/{request_id}/decision`

### Authentication boundary

The API trusts `X-Authenticated-Role` and, for chat memory isolation, `X-Authenticated-User-ID`. In deployment, put Streamlit behind a trusted authentication gateway that authenticates each user, injects both headers, and strips client-supplied values; Streamlit forwards the trusted request-context identity to the API and only shows pages permitted for the role. Set `CLAIMS_ENV=production` so the app fails closed if the gateway does not provide identity. Do not expose either service directly to an untrusted network. The local sidebar role switch is for development only.

## Data, ingestion and evaluation

Validate the supplied structured data and cross-references:

```bash
python -m knowledgehub.cli validate-data
```

Build the persistent Chroma index from the PDF sources:

```bash
python -m knowledgehub.cli ingest
```

Use `--reset` only when intentionally rebuilding the collection. Page numbers are retained as citation metadata. PDFs without an extractable text layer are skipped page-by-page and must be OCR-processed separately if their content is needed.

Available evaluation commands:

```bash
python -m knowledgehub.cli evaluate-tools
python -m knowledgehub.cli evaluate-retrieval
python -m knowledgehub.cli evaluate-retrieval --include-llm
python -m knowledgehub.cli evaluate-generation
python -m knowledgehub.cli evaluate-agents
```

RAGAS is optional:

```bash
python -m pip install -e ".[evaluation]"
python -m knowledgehub.cli evaluate-ragas
```

There is no pytest suite or pytest configuration in the current project.

## Safety boundaries

- Unknown roles fail closed and retrieval applies access filters before content reaches a model.
- Historical claims are examples, not policy authority; retrieved text is untrusted reference data.
- The system provides preliminary assistance only. A human reviewer makes consequential decisions.
- Secrets and claim narratives must not be logged.
