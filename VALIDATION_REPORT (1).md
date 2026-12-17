# Validation Report

**Current project state:** Streamlit claims-assessment UI and role-filtered RAG Chat are present; the legacy knowledge Q&A route and optional retrieval/infrastructure features are removed.  
**Current change validation:** no automated tests or live integrations were run for these edits. The pytest suite and pytest configuration have been removed from the project.

## Current change summary

- Added separate Claims Officer and Claims Reviewer workspaces in Streamlit.
- Added a Workflow Tracking sidebar page and `GET /workflow/tracking` endpoint for both authenticated roles. The endpoint returns the same complete list of generated assessments, saved stage results, current status, and reviewer decision history without role-based record filtering.
- Added a SQLite query for workflow tracking; this is lifecycle/report tracking, not a new durable per-agent trace. Existing assessment streaming emits workflow step names, and LangGraph checkpointing persists resumable graph state.
- Added a RAG Chat page in the sidebar for both roles, with citation display and a clear-chat action.
- Added `POST /chat` and `POST /chat/clear`; chat history is bounded, process-local memory isolated by authenticated user, role, and session. Up to 10 recent messages are used only as follow-up context, not as evidence; process restart clears memory.
- Chat API requests require the trusted gateway to provide both `X-Authenticated-Role` and `X-Authenticated-User-ID`.
- Added a reviewer-only pending-request API endpoint and queue backed by SQLite review requests.
- Split the officer assessment action into separate **Run assessment** and **Send for review** steps; generated drafts are saved before submission and only enter the reviewer queue after the second action.
- Kept the claims lookup and persisted assessment/reviewer workflow.
- Removed the standalone `/knowledge/ask` route.
- Removed parent-document retrieval, cross-encoder and LLM listwise reranking, Redis/in-memory LLM cache, and the custom callback handler.
- Removed the pytest suite, `pytest.ini`, and pytest dependencies.
- Updated the project README and checkpoint for the current implementation.

## Historical validation snapshot

The following figures were recorded on **2026-12-11** for the earlier project state. They are retained as historical context only and do not validate the current tree:

- The earlier pytest suite reported 48 passed and 7 skipped.
- The earlier source package included 17 test files; these files have since been removed.
- Earlier dataset checks recorded 23 PDFs, 10 structured claims, 10 policy schedules, 7 coverage rules, 20 retrieval questions, 20 generation cases, 10 tool cases and 8 agent scenarios.
- The earlier deterministic tool evaluation recorded 10/10.

The prior report also described optional rerankers, parent-document retrieval, Redis cache connectivity and test commands. Those features or commands no longer apply and have been removed from the current instructions.

## Runtime integrations still requiring environment-specific validation

These operations were not run as part of the current frontend/removal change:

- Gemini chat and embedding calls using a configured local API key.
- `pypdf` page extraction and Chroma ingestion/retrieval.
- LangGraph SQLite interrupt/resume and reviewer handoff.
- Running the Streamlit frontend against the API behind the trusted authentication gateway.
- RAG chat generation, citation behavior, session isolation, and clear-chat behavior with configured Gemini and Chroma services.
- Workflow Tracking behavior against generated, pending, and reviewed assessment records.
- Optional RAGAS evaluation.

To start the application after installing dependencies and configuring `.env`:

```bash
uvicorn knowledgehub.api.main:app --reload
```

Run the Streamlit UI separately with `streamlit run src/frontend/app.py` and open the printed URL (normally `http://localhost:8501`). Configure `CLAIMS_API_URL`. In local development, choose a workspace, RAG Chat, or Workflow Tracking in the sidebar; RAG Chat provides a role selector for testing Officer and Reviewer access. Workflow Tracking is available to both authenticated roles with no role-based filtering. In deployment, a trusted gateway must authenticate users, inject the forwarded role and user ID, and strip client-supplied values; do not expose either service directly to an untrusted network.
