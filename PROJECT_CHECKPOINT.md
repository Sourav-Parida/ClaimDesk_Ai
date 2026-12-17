# Claims Assessment — Project Checkpoint

**Version:** 1.2.0  
**Status:** Claims-assessment API and Streamlit frontend, including role-filtered RAG Chat, are in place. Live Gemini, Chroma and LangGraph integrations still require environment-specific execution.

## Current scope

The application supports structured claim lookup, deterministic coverage/evidence/estimate calculations, access-controlled policy/evidence retrieval, a LangGraph assessment workflow, SQLite checkpointing, mandatory human-review handoff, a reviewer workflow-tracking page, and a role-filtered RAG chat endpoint. The Streamlit UI is under `src/frontend/app.py`: officers create assessments, reviewers select pending requests, record decisions, and track generated reports, and either role can use the RAG Chat page.

RAG Chat is served by `POST /chat`; `POST /chat/clear` clears its session. Conversation history is held in a bounded, process-local memory store keyed by authenticated user, role, and session. It is not persisted and is lost on API restart. Up to 10 recent messages are provided to the RAG chain as follow-up context, never as evidence.

Removed from the application: the separate knowledge Q&A endpoint, pytest suite/configuration/dependencies, optional parent-document experiment, reranking implementations/options, Redis/in-memory LangChain LLM cache, and custom LangChain callback handler. Retrieval required by the assessment workflow remains.

## Architecture map

| Capability | Current implementation |
|---|---|
| API and UI | FastAPI backend; role-specific Streamlit pages at `src/frontend/app.py` |
| Document loading and splitting | `pypdf` text extraction and `RecursiveCharacterTextSplitter` |
| Embeddings and model | Gemini integrations |
| Vector store | Chroma via `langchain-chroma` |
| Retrieval | Strategy implementations separated into `retrieval/dense.py`, `retrieval/bm25.py`, and `retrieval/hybrid.py`; RAG service handles role filtering and strategy selection |
| RAG chat memory | Bounded in-memory history isolated by user, role, and session; no persistence |
| Workflow | LangGraph StateGraph with supervisor and policy/evidence specialists |
| Human review | Officer generates a saved draft, then explicitly submits it to the reviewer queue; LangGraph interrupt/resume and review decisions are recorded in SQLite |
| Workflow tracking | `GET /workflow/tracking` lists all saved reports, assessment stage outputs, status and decision history from SQLite for either authenticated role; no role-based record filtering |
| Checkpointing | LangGraph SQLite checkpointer |
| Business rules | Deterministic Python for coverage, evidence and indicative repair estimates |
| Evaluation | Data validation, retrieval/generation/tool/agent evaluation; optional RAGAS |

## Project layout

- `src/frontend`: Streamlit claims lookup, assessment and reviewer UI.
- `src/knowledgehub/api`: FastAPI routes.
- `src/knowledgehub/agents`: assessment workflow and specialist logic.
- `src/knowledgehub/retrieval`: Gemini/Chroma adapters plus separate dense, BM25 and hybrid strategy modules; `rag.py` orchestrates access filtering and strategy selection.
- `src/knowledgehub/ingestion`: per-page `pypdf` text extraction, chunking and indexing. Image-only PDFs require OCR preprocessing.
- `src/knowledgehub/infrastructure`: LangGraph checkpointing, SQLite review audit store/tracking query, and process-local RAG chat memory.
- `src/knowledgehub/evaluation`: evaluation runners and metrics.
- `data`: source documents, reference records and evaluation datasets.

The `knowledgehub` Python import/package path remains unchanged for compatibility; the user-facing product is the Claims Assessment Assistant.

## Run locally

1. Create a Python 3.11+ virtual environment and install `requirements.txt`.
2. Install the project with `python -m pip install -e . --no-deps`.
3. Copy `.env.example` to `.env` and configure the Gemini key locally.
4. Validate data with `python -m knowledgehub.cli validate-data`.
5. Ingest PDFs with `python -m knowledgehub.cli ingest`.
6. Start the API with `uvicorn knowledgehub.api.main:app --reload`.
7. In another terminal, set local `CLAIMS_API_URL`, then run `streamlit run src/frontend/app.py`.
8. Open the Streamlit URL, normally `http://localhost:8501`.

In local/development mode, use the sidebar to switch between Claims Officer, Claims Reviewer, RAG Chat, and Workflow Tracking pages. Both authenticated roles can view the same complete Workflow Tracking list; no per-role record filter is applied. RAG Chat provides a local role selector to test retrieval access for either role. In production, the trusted gateway role controls the available workspace and RAG retrieval; the selector is hidden. Chat requires the gateway to provide both `X-Authenticated-Role` and `X-Authenticated-User-ID` to the API.

Workflow Tracking displays saved assessment outputs and reviewer decision events. It is not a durable per-agent event trace: the existing `stream_assessment` function emits safe step-name events to the assessment streaming endpoint, while LangGraph SQLite checkpointing persists graph state for resume. Detailed timestamped agent execution logging is not currently implemented.

The API relies on a trusted gateway to inject `X-Authenticated-Role` and `X-Authenticated-User-ID` and strip any client-provided values. Do not expose the API directly to an untrusted network.

## Validation status

The prior validation report records checks from the earlier project state, before pytest and the listed optional features were removed. Those historical results do not validate this updated tree. No tests or runtime integrations have been run as part of the removal/frontend/chat change.

## Safety requirements

- Keep role filtering before retrieved text reaches a model.
- Treat historical claims as examples, not policy authority.
- Never let the system autonomously approve, reject, settle or authorise repairs.
- Require human review for consequential outcomes.
- Do not log secrets or claim narratives.
