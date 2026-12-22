# ClaimDesk AI

A local FastAPI and Streamlit demo for searching synthetic motor-insurance documents, answering from cited passages, and preparing claims for human review. Claim outcomes are preliminary; the application does not settle claims.

## Setup and run

Python 3.10 or newer is supported. Run commands from this project root (the directory containing `requirements.txt`). Use one terminal for ingestion when needed, then keep two terminals running for the backend and frontend. The Streamlit entry point is `frontend/app.py`.

### Bash (Linux/macOS/Git Bash)

**1. Create and prepare the environment** (one time):

~~~bash
cd /path/to/ClaimDesk_Ai
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env and set GEMINI_API_KEY to your key for Gemini features.
~~~

**2. Ingestion** (when the PDF corpus or index needs refreshing):

~~~bash
cd /path/to/ClaimDesk_Ai
source .venv/bin/activate
python scripts/ingest_all.py
~~~

**3. Backend** (leave this terminal running):

~~~bash
cd /path/to/ClaimDesk_Ai
source .venv/bin/activate
python -m uvicorn claimdesk_ai.api.main:app --app-dir src --reload
~~~

**4. Frontend** (open a second terminal; leave it running too):

~~~bash
cd /path/to/ClaimDesk_Ai
source .venv/bin/activate
python -m streamlit run frontend/app.py
~~~

### PowerShell (Windows)

**1. Create and prepare the environment** (one time):

~~~powershell
Set-Location C:\path\to\ClaimDesk_Ai
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY to your key for Gemini features.
~~~

**2. Ingestion** (when the PDF corpus or index needs refreshing):

~~~powershell
Set-Location C:\path\to\ClaimDesk_Ai
.\.venv\Scripts\Activate.ps1
python scripts/ingest_all.py
~~~

**3. Backend** (leave this terminal running):

~~~powershell
Set-Location C:\path\to\ClaimDesk_Ai
.\.venv\Scripts\Activate.ps1
python -m uvicorn claimdesk_ai.api.main:app --app-dir src --reload
~~~

**4. Frontend** (open another terminal; leave it running too):

~~~powershell
Set-Location C:\path\to\ClaimDesk_Ai
.\.venv\Scripts\Activate.ps1
python -m streamlit run frontend/app.py
~~~

Open the [Streamlit app](http://localhost:8501) and [FastAPI docs](http://127.0.0.1:8000/docs). BM25 search can read the local PDFs without a vector index, so ingestion can be skipped when `SEARCH_MODE=bm25`; Gemini is still needed for generated answers and specialist analysis. Dense and hybrid retrieval require a populated index and Gemini embeddings. Set `GEMINI_API_KEY` in `.env` and keep the key private.

After pulling changes, install any updated requirements and restart the API (or let `uvicorn --reload` restart it). Refresh the Streamlit page; restart Streamlit if its configuration changes. Changes to recommendation logic or the UI alone do not require re-ingestion. Existing reports are saved snapshots: generate a **new** report to see the new behavior. Structured claim and policy JSON files are read by the tools directly; they are not part of the PDF index.

## Main launcher

Run the simple interactive menu from the project root:

~~~powershell
python scripts/main.py
~~~

It can ingest documents, evaluate tools, start the API, or launch the Streamlit app.

## API

The local demo API does not require authentication.

- GET /health - application liveness.
- POST /knowledge/query - retrieve passages and generate an answer. Supports mode (bm25, dense, hybrid), top_k, source types, filename, page and metadata filters.
- POST /claims/assistant - Gemini function-calling demo using deterministic claim, coverage, and estimate tools.
- GET /claims/{claim_id} - fetch an existing claim by ID.
- POST /claims/{claim_id}/preliminary-assessment - generate and persist a preliminary report.
- GET /reviews/generated-reports - list generated reports.
- POST /reviews/{review_id}/submit - send a generated report to the human-review queue.
- GET /reviews/pending and GET /reviews/cases - list pending and tracked reviews.
- POST /reviews/{review_id}/decision - record reviewer approval or rejection with remarks.

Example keyword-only query:

~~~powershell
$body = @{ question = "What photographs are required?"; mode = "bm25"; top_k = 3 } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/knowledge/query -Method Post -ContentType "application/json" -Body $body
~~~

## Application and notebooks

The Streamlit app has sidebar sections for **Chat Bot**, **Claim Officer**, and **Claim Reviewer**. Chat Bot contains separate **RAG Chat Bot** and **Claim Agent** tabs, each with its own displayed conversation history. Claim officers look up claims, generate preliminary reports, select saved reports, and explicitly send them for review. The three officer tabs are **Generate Report**, **Generated Reports**, and **Track Claims**. Officers and reviewers use the same `/reviews/cases` records for processing-state counts and completed-node tracking. Reviewers can approve, reject, or request more evidence. Search uses the catalogued PDFs in [data/raw](data/raw/). Run [the ingestion script](scripts/ingest_all.py) to sync the vector index with that corpus and remove stale passages.

The application includes PDF loading, configurable chunking, Gemini embeddings, persistent Chroma, BM25/dense/hybrid RRF retrieval, optional metadata filtering, conversational RAG and claim-assistant views, claim-ID lookup and saved preliminary reports, a human-review queue, SQLite workflow checkpoints and audit events, FastAPI, and Streamlit. Claim assessment uses separate structured-output Gemini policy and evidence specialists, a deterministic supervisor that routes every claim to both specialists, a coordinator, and a LangGraph human-review interrupt with persisted decisions and audit history. Specialist citations are checked against retrieved chunk IDs, and generation failures fall back to manual review. The local demo API is intentionally unauthenticated and document retrieval is not role-filtered. It excludes container deployment, retrieval caching, knowledge-graph search, and reranking.

See the [project report](docs/ClaimDesk_AI_Project_Report.md) and [diagrams](docs/diagrams/) for an overview of the code and workflows.

### Assessment recommendations

The report displays the policy and evidence lookup results separately from the two specialist findings. The policy specialist explains the deterministic policy result without making a separate recommendation. The evidence specialist uses the recorded evidence and retrieved SOP passages to recommend whether more information or manual verification may be needed, and provides a reason and citations. Its output is advisory; it does not change the claim's recorded evidence.

The assessment retrieval node searches policy passages using the applicable clause IDs (up to three results) and SOP passages using the claim's `damage_type` followed by `required evidence and inspection` (up to two results). It uses the configured search mode. These passages are policy and procedure text, not the claimant's actual photographs or documents. The evidence specialist compares the SOP text with the claim's recorded evidence metadata; it does not inspect the underlying files.

The coordinator combines the deterministic policy result, recorded missing evidence, and the SOP-based evidence specialist recommendation. Recorded missing evidence is never cleared by the model; an unavailable specialist or unverifiable citations require manual review. The existing `ready_for_human_review_Can_be_approved` category applies when neither side has an issue, or one completed side needs manual review and the other has no issue. The combined recommendation is **preliminary**: even a case labelled `Can_be_approved` must be submitted to a human reviewer, who makes the decision and records remarks.

The coverage lookup currently returns `needs_review` or `not_covered`; it does not confirm coverage as `covered`. In particular, the accidental own-damage rule calls for inspection and exclusion checks. Favorable synthetic cases CLM-1011, CLM-1012, and CLM-1013 have active comprehensive policies and no listed missing evidence, but their specialist recommendations can still require review. An empty missing-evidence list does not verify the actual documents or photographs.

The report's **Policy review** and **Evidence review** cards show the policy tool result and claim-record evidence, respectively; the specialist section shows the separate model outputs. **Reported description** comes from the claim record. Recommendation considerations show the source and reason; specialist citations remain in the report data and specialist findings.

### Chat history and unavailable answers

The RAG Chat Bot calls `POST /knowledge/query`. Its session ID identifies up to six recent question-and-answer turns held in backend memory for follow-up rewriting; these are lost on backend restart. The Claim Agent uses claim, policy and estimate tools, not document retrieval. Its displayed chat history is held in the Streamlit session, but only the latest question is sent to its API. Ask document-wide policy questions in the RAG Chat Bot.

If retrieval succeeds but Gemini generation fails, the RAG response displays **Generation unavailable** and the retrieved passages. Check the backend logs, API key, provider connectivity and quota. Citations identify retrieved chunks, but do not by themselves prove that the generated interpretation is correct.

### Run targeted tests

From the project root with the environment activated:

~~~powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
~~~

On Bash, use `PYTHONPATH=src python -m unittest discover -s tests -v`. These tests use mocked specialist responses; they do not verify a live Gemini assessment.

Install optional notebook packages only when needed:

~~~powershell
.\.venv\Scripts\python -m pip install -r requirements-notebooks.txt
~~~

- [Day 32](notebooks/day_32_ingestion_and_basic_rag.ipynb): PDF ingestion, chunking, embeddings, and basic RAG.
- [Day 33](notebooks/day_33_retrieval_and_evaluation.ipynb): compare BM25, dense, hybrid, and cross-encoder-reranked results for one golden question, with Precision@k, Recall@k, and MRR shown in the notebook.
- [Days 36-37](notebooks/day_36_37_claim_review.ipynb): the application's assessment graph, specialist findings, coordinator and human review. Uses simulated specialists and a temporary review database by default; live Gemini specialists are optional.
- [Day 40](notebooks/day_40_scorecard.ipynb): evaluate hybrid retrieval across the full golden question set and grade generated answers against golden facts and expected abstentions. Save the aggregate and per-question report to `data/evaluation/hybrid_scorecard.csv`.


## Configuration and data

.env.example lists settings for Gemini models, chunk size and overlap, and retrieval mode. The frontend defaults to `http://127.0.0.1:8000`; set `CLAIMDESK_AI_API_URL` in the frontend process environment if the API runs elsewhere. The Streamlit theme is configured in [.streamlit/config.toml](.streamlit/config.toml), with custom styling in [frontend/styles.css](frontend/styles.css).

The sample corpus and synthetic records live in [data/](data/); the persistent Chroma index and SQLite review checkpoints and audit events live in `storage/`. BM25 retrieval without an index reads the local PDFs directly. Scanned PDFs are not OCR-processed.
