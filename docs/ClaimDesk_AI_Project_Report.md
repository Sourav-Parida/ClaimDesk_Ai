# ClaimDesk AI — Project Report & Architecture Presentation

**Intelligent Motor Insurance Claims Support, Hybrid RAG & Human-in-the-Loop Review System**

> *Preliminary decision support only. All claim outcomes require human review and approval; ClaimDesk AI never automatically approves, rejects, or settles claims.*

---

## 1. Executive Summary

**ClaimDesk AI** is a full-stack local AI application built with **FastAPI**, **Streamlit**, **LangChain**, **LangGraph**, **ChromaDB**, and **Google Gemini** to assist motor insurance teams across two core workflows:

1. **Cited Policy & SOP Knowledge Search (Hybrid RAG):** Answers natural-language questions from catalogued motor policy wordings, standard operating procedures (SOPs), and historical claim cases with page-level citations and explicit abstention when evidence is missing.
2. **Assisted Claim Assessment & Human Review (Multi-Agent Workflow):** Combines deterministic Python business rules (claim lookup, coverage validation, INR repair estimation) with parallel Gemini specialist agents and a mandatory LangGraph human-in-the-loop interrupt so reviewers retain full decision authority.

### Key Highlights for Presentation
- **Deterministic First, AI Second:** Coverage decisions and repair cost calculations are executed strictly by Python rules and JSON rate cards — the LLM explains and synthesizes, never invents numbers or overrides policy rules.
- **Grounded & Citable Answers:** Every RAG and specialist output is checked against retrieved chunk IDs; unsupported claims trigger abstention or manual review.
- **Mandatory Human Oversight:** Both the Policy Specialist and Evidence Specialist are enforced by a deterministic supervisor safety floor, and every workflow pauses at `human_review` until a reviewer records a decision with remarks.
- **End-to-End Traceability:** Every node execution, duration, status transition, and reviewer remark is persisted in SQLite (`storage/reviews.sqlite`) via LangGraph checkpointing and structured audit events.

---

## 2. Business Problem, Scope & Actors

### Business Problem
Motor insurance claims handling requires staff to cross-reference multiple policy documents, SOP checklists, historical examples, policy schedules, and repair rate cards under tight turnaround times. Manual lookup is slow and error-prone, yet naive LLM automation introduces unacceptable hallucination, pricing, and compliance risks.

### Solution Scope & Boundary

| In Scope | Out of Scope (Intentional Demo Boundary) |
|---|---|
| Catalogued PDF ingestion, chunking & persistent Chroma indexing | OCR processing for scanned image PDFs |
| Dense, BM25 & Hybrid RRF document search with citations | Authentication & role-based document access filtering |
| Conversational follow-up rewriting (`standalone_question()`) | Uploaded application attachments / external storage |
| Tool-augmented claim assistant (claim, coverage, INR estimate) | Automated claim approval, rejection, or payout settlement |
| Multi-agent LangGraph assessment with human-review interrupt | Container deployment, caching, knowledge graphs & reranking |
| SQLite workflow checkpoints, audit trails & reviewer queue | Live production core-insurance system integration |

### Primary Actors

| Actor | Role in ClaimDesk AI | Primary Workspace |
|---|---|---|
| **Knowledge / Chat User** | Queries policies, SOPs, historical cases, or individual claims via conversational AI assistants. | **Chat Bot** (`RAG Chat Bot`, `Claim Agent`) |
| **Claim Officer** | Verifies claim availability, runs automated preliminary assessments, inspects saved drafts, and submits reports for review. | **Claim Officer** (`Generate Report`, `Generated Reports`, `Track Claims`) |
| **Claim Reviewer** | Reviews submitted assessments, inspects policy/evidence findings and INR estimates, and records final human decisions with remarks. | **Claim Reviewer** (`Review Queue`, `Track Claims`) |

---

## 3. Data Assets & Synthetic Corpus

All project data is synthetic and organized under `data/` into two distinct layers — unstructured documents for retrieval and structured records for deterministic tools.

### Unstructured PDF Corpus (`data/raw/` — 19 Primary PDFs)

| Category | Folder | Count | Role in System |
|---|---|---|---|
| **Policies** | `data/raw/policies/` | 6 PDFs | Binding motor coverage wording, exclusions, deductibles, renewals & cancellation rules. |
| **SOPs** | `data/raw/sops/` | 5 PDFs | Registration checklists, photo/evidence requirements, surveyor assignment & escalation procedures. |
| **Historical Claims** | `data/raw/historical_claims/` | 8 PDFs | Prior handling examples only — never treated as binding policy wording. |

- Document metadata is maintained in `data/metadata/document_metadata.json` (19 records).
- Plain-text `.txt` mirrors exist alongside PDFs strictly for inspection and debugging; ingestion indexes **PDFs only**.

### Structured Synthetic Database (`data/synthetic_db/`)

| File | Records | Used By | Purpose |
|---|---|---|---|
| `claims.json` | 10 claims | `tools/claims.py` | Authoritative claim details, incident date, damage/vehicle type, severity & evidence status. |
| `policies.json` | 10 policies | `tools/policy.py` | Policy schedule type (`comprehensive` / `third_party_only`), active dates & cancellation dates. |
| `coverage_rules.json` | 7 rules | `tools/policy.py` | Deterministic decision rules (`PERIOD-001`, `CANCEL-001`, `TP-OWN-001`, `WEAR-001`, `THEFT-001`, `FIRE-001`, `OD-ACC-001`). |
| `rate_card.json` | Rate table | `tools/estimates.py` | Fixed parts costs, hourly labour rates, severity multipliers & tax rate in **INR**. |

---

## 4. System Architecture & Technology Stack

### Layered Application Architecture

| Layer | Technology | Repository Location | Responsibility |
|---|---|---|---|
| **Presentation UI** | Streamlit | `frontend/app.py` | Sidebar navigation, Chat Bot assistants, Claim Officer & Reviewer workspaces, tracking dashboards. |
| **API Layer** | FastAPI + Uvicorn | `src/claimdesk_ai/api/` | REST endpoints for health, RAG chat, claim assistant, claim lookup, assessment & human review. |
| **Service Layer** | Python Services | `src/claimdesk_ai/services/` | Grounded RAG answering, tool-calling assistant loop, workflow execution & SQLite persistence. |
| **Orchestration** | LangGraph (`StateGraph`) | `src/claimdesk_ai/workflows/` | 10-node claim assessment graph with conditional routing, parallel fan-out/fan-in & interrupt. |
| **Agents** | LangChain + Gemini | `src/claimdesk_ai/agents/` | Structured-output Supervisor, Policy Specialist & Evidence Specialist. |
| **Deterministic Tools** | Python + Pydantic | `src/claimdesk_ai/tools/` | Claim lookup, policy coverage rules, INR repair estimator & knowledge search. |
| **Retrieval & Ingestion** | PyPDF, Chroma, `rank-bm25` | `ingestion/`, `retrieval/` | PDF loading, chunking, Gemini embeddings, persistent vector sync & Hybrid RRF search. |
| **Observability** | SQLite Audit Log | `observability/audit.py` | Per-node execution events, durations, interrupt status & completion history. |

### Key Configuration (`config/settings.py` & `.env`)

| Setting | Default Value | Purpose |
|---|---|---|
| `GEMINI_CHAT_MODEL` / `GEMINI_MODEL` | `gemini-2.5-flash` | LLM for RAG answers, query rewriting, tool calling & specialist agents. |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Embedding model for Chroma vector indexing and dense search. |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `900` / `100` chars | Recursive character text splitter configuration. |
| `SEARCH_MODE` | `hybrid` | Active retrieval mode (`dense`, `bm25`, or `hybrid`). |
| `RETRIEVAL_CANDIDATES` / `TOP_K` / `RRF_K` | `8` / `5` / `60` | Candidate pool size, final passage count & Reciprocal Rank Fusion constant. |

---

## 5. Document Ingestion, Indexing & Hybrid RAG Pipeline

![Document Ingestion & Indexing Pipeline](./diagrams/01_ingestion_and_indexing_flow.png)

### Offline Ingestion (`scripts/ingest_all.py`)
1. **Load & Enrich (`ingestion/loaders.py`):** Reads `document_metadata.json`, validates unique `document_id` values, maps `rag_documents/` paths to `data/raw/`, extracts PDF page text via `pypdf.PdfReader` (replacing `\x7f` with `-`), and attaches `source`, `filename`, 1-based `page`, and catalog metadata.
2. **Chunking (`ingestion/chunking.py`):** Splits each page with `RecursiveCharacterTextSplitter` (`CHUNK_SIZE=900`, `CHUNK_OVERLAP=100`). Every chunk receives a deterministic ID:
   `{document_id}-p{page}-chunk-{index}`
3. **Embedding (`ingestion/indexer.py`):** Uses `GeminiEmbeddings` (`gemini-embedding-001`) with a `30s` HTTP timeout and automatic retry policy (`3` attempts, `0.5s–2s` backoff on HTTP `408, 429, 500, 502, 503, 504`).
4. **Vector Store Sync (`sync_index()`):** Upserts current chunks into the persisted Chroma collection `claimdesk_ai_claims_pdf` under `storage/basic_rag/`, then deletes any stale chunk IDs no longer in the corpus.

### Online Retrieval & Hybrid Search (`retrieval/retriever.py`)
- **Hybrid Search (Primary):** Runs **Dense Search** (`similarity_search(k=8)`) and **BM25 Search** (`BM25Okapi`) over the persisted Chroma index, then merges both rankings via **Reciprocal Rank Fusion** (`score += 1 / (60 + rank)`) and returns the top `TOP_K = 5` passages.
- **No-Index BM25 Fallback (`retrieval/local_pages.py`):** When `index is None` and `mode="bm25"`, chunks are loaded directly from `data/raw/` PDFs in memory and ranked with `BM25Okapi` after metadata filtering.
- **Grounded Answering (`services/rag_service.py:ask()`):**
  - Rewrites conversational follow-ups with `standalone_question()` (last 6 turns stored in session history).
  - Enforces structured `Answer` output (`answer`, `chunk_ids`, `abstained`).
  - **Abstention Guard:** Returns *"I don't have enough evidence."* if passages are empty, the model abstains, no chunk IDs are returned, or any cited chunk ID is missing from retrieved passages.

---

## 6. Multi-Agent Claim Assessment Workflow

![Multi-Agent Claim Assessment Workflow Graph](./diagrams/02_multi_agent_workflow.png)

Compiled via `workflows/claim_graph.py:build_graph(saver=SqliteSaver)` using `StateGraph(ClaimState)`.

### Step-by-Step Execution Flow

1. **`START → load_claim`:** Calls `get_claim_details(claim_id)` against `data/synthetic_db/claims.json`. If the claim is missing, routes conditionally to **`END (claim_not_found)`**.
2. **`check_policy`:** Calls deterministic `lookup_policy_coverage()` against `policies.json` and `coverage_rules.json` (checks policy period, cancellation date, third-party-only exclusions, engine breakdown, theft, fire, and own-damage rules).
3. **`retrieve_evidence`:** Executes two targeted hybrid RAG lookups via `search_knowledge()`:
   - **3 policy chunks** matched to applicable clause IDs.
   - **2 SOP chunks** matched to damage type and required evidence/inspection guidance.
4. **`calculate_estimate`:** Computes an indicative repair breakdown (`parts + labour × severity multiplier + tax`) in **INR** from `rate_card.json`.
5. **`supervisor` (LLM-Assisted with Safety Floor):** `select_specialists()` asks Gemini (`SupervisorDecision`, `temperature=0`, `timeout=30s`, `retries=1`) to select specialists. A deterministic safety floor **always enforces both `{"policy", "evidence"}`** even if the model omits one or fails.
6. **Parallel Specialist Fan-Out:**
   - **`policy_specialist` (`PolicySpecialistOutput`):** Interprets deterministic coverage facts alongside retrieved policy excerpts; verifies every cited chunk ID and flags unverified/missing citations as `needs_review`.
   - **`evidence_specialist` (`EvidenceSpecialistOutput`):** Explains evidence handling from SOP excerpts while preserving deterministic present/missing evidence facts unchanged.
7. **`coordinator` (Fan-In):** Merges both specialist findings and the repair estimate, explicitly setting `human_review_required = True`.
8. **`prepare_assessment` (Draft Pause Point):** Assembles the final structured report and recommendation status (`ready_for_human_review_all_GOOD`, `needs_review_Policy_Not_active`, `needs_review_Coverage_not_covered`, or `needs_more_information`). The Claim Officer API pauses here so the draft can be saved and reviewed before submission.
9. **`human_review` (LangGraph Interrupt):** Triggered when the officer submits the report (`submit_review_run()`). Pauses via `interrupt(state["report"])` until a reviewer calls `POST /reviews/{review_id}/decision`, resuming via `Command(resume=details)` to map actions (`approve`, `reject`, `override`, `request_more_information`) to final status and persist the audit trail in `storage/reviews.sqlite`.

---

## 7. Deterministic Claim Tools & Claim Agent

### Authoritative Tools (`src/claimdesk_ai/tools/`)

| Tool Name | Input Schema | Output / Rule Behavior |
|---|---|---|
| `get_claim_details` | `ClaimDetailsRequest` (`^CLM-\d{4}$`) | Reads authoritative claim record from `data/synthetic_db/claims.json`. |
| `lookup_policy_coverage` | `PolicyCoverageRequest` (`^POLICY-\d{4}$`, date, damage) | Evaluates deterministic policy period, cancellation & exclusion rules. |
| `calculate_repair_estimate` | `RepairEstimateRequest` (damage, vehicle, severity) | Calculates parts, labour, severity multiplier, tax & total in **INR**. |
| `search_knowledge` | `query`, `source_types`, `top_k` | Runs configured retriever (`hybrid` / `bm25` / `dense`) for workflow evidence. |

### Conversational Claim Agent (`services/claim_assistant.py`)
- Binds the 3 structured claim tools to Gemini (`model.bind_tools(TOOLS)`).
- Executes a bounded **5-step tool-calling loop** (`run_claim_assistant()`).
- Validates every model-supplied argument against its Pydantic schema before execution, returning structured errors (`UNKNOWN_TOOL`, `INVALID_ARGUMENTS`, `TOOL_EXECUTION_ERROR`) on failure.
- Enforces **Indian Rupees (INR)** formatting for all estimates and reminds users that every result is preliminary.

---

## 8. API Endpoints & End-to-End User Journey

![End-to-End UI Navigation & User Journey](./diagrams/03_end_to_end_user_journey.png)

### FastAPI Endpoints (`src/claimdesk_ai/api/`)

| Method & Path | Handler | Purpose |
|---|---|---|
| `GET /health` | `api/main.py:health()` | Service liveness check for sidebar health indicator. |
| `POST /conversation`<br>`POST /knowledge/query` | `routes/knowledge.py:query()` | Conversational hybrid RAG search with metadata filters & session history. |
| `POST /claims/assistant` | `routes/claims.py:claim_assistant()` | Tool-augmented Gemini assistant over deterministic claim tools. |
| `GET /claims/{claim_id}` | `routes/claims.py:claim_details()` | Validates and returns authoritative claim record. |
| `POST /claims/{claim_id}/preliminary-assessment` | `routes/reviews.py:assessment()` | Runs LangGraph workflow up to draft report (`Idempotency-Key` supported). |
| `GET /reviews/generated-reports` | `routes/reviews.py:reports()` | Lists all generated preliminary draft reports. |
| `POST /reviews/{review_id}/submit` | `routes/reviews.py:submit_saved_report()` | Resumes draft report into `human_review` interrupt queue. |
| `GET /reviews/pending` | `routes/reviews.py:pending()` | Lists claims currently awaiting human review. |
| `GET /reviews/cases` | `routes/reviews.py:cases()` | Shared tracking payload with status, stage, report & audit timeline. |
| `POST /reviews/{review_id}/decision` | `routes/reviews.py:review()` | Records final decision (`approve`, `reject`, `request_more_information`) with required remarks. |

### Streamlit Workspaces (`frontend/app.py`)
1. **Chat Bot:** Two independent tabs — **RAG Chat Bot** (cited document search with page pills) and **Claim Agent** (claim lookup, coverage & INR estimates with expandable *"Tools used"* chips).
2. **Claim Officer:**
   - **Generate Report:** Check claim availability → generate & save preliminary report.
   - **Generated Reports:** Inspect saved drafts → click **Apply for review** to push to the reviewer queue.
   - **Track Claims:** Aggregate KPI cards, stage breakdown & per-claim audit timeline.
3. **Claim Reviewer:**
   - **Review Queue:** Select pending claim → inspect claim details (policy, incident & evidence chips) and full AI assessment → record **Approve**, **Reject**, or **Need more evidence** with required remarks.
   - **Track Claims:** Shared `/reviews/cases` overview panel reflecting decisions immediately.

---

## 9. Guardrails, Reliability & Blueprint Evolution

### Built-In Safety & Reliability Guardrails
- **No Unverified AI Decisions:** Deterministic rules govern coverage and INR estimates; AI outputs are always framed as preliminary.
- **Citation Integrity:** Both RAG answering and specialist agents drop or reject unverified chunk IDs.
- **Graceful Degradation:** LLM or API failures trigger safe manual-review fallback states rather than silent crashes.
- **Idempotency & Auditability:** `Idempotency-Key` prevents duplicate assessment runs; SQLite stores checkpoints (`SqliteSaver`) and structured audit events (`runs`, `events`).
- **Retry & Timeout Discipline:** Gemini embedding calls retry up to 3 times with backoff; chat and agent calls enforce explicit 30-second timeouts.

### Evolution from Early Discovery Blueprint (`KnowledgeHub`)

| Area | Early Blueprint Proposal | Current ClaimDesk AI Implementation |
|---|---|---|
| **Application Name** | KnowledgeHub | **ClaimDesk AI** |
| **Access Control** | Role-based auth & document filtering | Unauthenticated local demo (no role filtering) |
| **Application Evidence** | Uploaded attachment files | Uses structured `evidence_present` / `evidence_missing` fields from `claims.json` |
| **Database Tables** | `runs`, `events`, `applications` | Streamlined to `runs`, `events` + LangGraph checkpoint tables |
| **Review Handoff** | Single-step review | Two-step officer flow: generate draft → inspect → explicitly **Apply for review** |

---

## 10. Quick Setup & Presentation Runbook

```powershell
# 1. Create virtual environment & install dependencies
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 2. Configure environment variables (.env)
Copy-Item .env.example .env
# Add your GEMINI_API_KEY in .env

# 3. Build / refresh the Chroma vector index (19 PDFs)
python scripts/ingest_all.py

# 4. Start Backend API (Terminal 1)
python -m uvicorn claimdesk_ai.api.main:app --app-dir src --reload

# 5. Start Streamlit Frontend (Terminal 2)
python -m streamlit run frontend/app.py
```

Alternatively, launch any task from the interactive CLI menu:
```powershell
python scripts/main.py
```

- **Streamlit UI:** `http://localhost:8501`
- **FastAPI Swagger Docs:** `http://127.0.0.1:8000/docs`
