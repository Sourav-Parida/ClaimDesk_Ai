# KnowledgeHub

A local FastAPI and Streamlit demo for searching synthetic motor-insurance documents, answering from cited passages, and preparing claims for human review. Claim outcomes are preliminary; the application does not settle claims.

## Setup and run

Python 3.10 or newer is supported. Run commands from this project root (the directory containing `requirements.txt`). Use one terminal for ingestion when needed, then keep two terminals running for the backend and frontend. The frontend is the Streamlit UI in `src/knowledgehub/frontend/app.py`; `streamlit_app.py` remains as a compatibility launcher.

### Bash (Linux/macOS/Git Bash)

**1. Create and prepare the environment** (one time):

~~~bash
cd /path/to/Incremental_Project/KnowledgeHub
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env and set GEMINI_API_KEY to your key for Gemini features.
~~~

**2. Ingestion** (when the PDF corpus or index needs refreshing):

~~~bash
cd /path/to/Incremental_Project/KnowledgeHub
source .venv/bin/activate
python scripts/ingest_all.py
~~~

**3. Backend** (leave this terminal running):

~~~bash
cd /path/to/Incremental_Project/KnowledgeHub
source .venv/bin/activate
python -m uvicorn knowledgehub.api.main:app --app-dir src --reload
~~~

**4. Frontend** (open a second terminal; leave it running too):

~~~bash
cd /path/to/Incremental_Project/KnowledgeHub
source .venv/bin/activate
python -m streamlit run src/knowledgehub/frontend/app.py
~~~

### PowerShell (Windows)

**1. Create and prepare the environment** (one time):

~~~powershell
Set-Location C:\path\to\Incremental_Project\KnowledgeHub
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY to your key for Gemini features.
~~~

**2. Ingestion** (when the PDF corpus or index needs refreshing):

~~~powershell
Set-Location C:\path\to\Incremental_Project\KnowledgeHub
.\.venv\Scripts\Activate.ps1
python scripts/ingest_all.py
~~~

**3. Backend** (leave this terminal running):

~~~powershell
Set-Location C:\path\to\Incremental_Project\KnowledgeHub
.\.venv\Scripts\Activate.ps1
python -m uvicorn knowledgehub.api.main:app --app-dir src --reload
~~~

**4. Frontend** (open another terminal; leave it running too):

~~~powershell
Set-Location C:\path\to\Incremental_Project\KnowledgeHub
.\.venv\Scripts\Activate.ps1
python -m streamlit run src/knowledgehub/frontend/app.py
~~~

Open the [Streamlit app](http://localhost:8501) and [FastAPI docs](http://127.0.0.1:8000/docs). BM25 search can read the local PDFs without a vector index, so ingestion can be skipped in that mode; generating an answer still requires Gemini. Dense and hybrid retrieval also require a populated index and Gemini embeddings. Keep the key private.

## Main launcher

Run the simple interactive menu from the project root:

~~~powershell
python scripts/main.py
~~~

It can ingest documents, evaluate tools, start the API, or launch the Streamlit app.

## API

The local demo API does not require authentication.

- GET /health - application liveness.
- POST /knowledge/query or POST /conversation - retrieve passages and generate an answer. Supports mode (bm25, dense, hybrid), top_k, category, filename, page and metadata filters.
- POST /claims/assistant - Gemini function-calling demo using deterministic claim, coverage, and estimate tools.
- GET /claims/{claim_id} - fetch an existing claim by ID.
- POST /claims/{claim_id}/preliminary-assessment - generate and persist a preliminary report.
- GET /reviews/generated-reports - list generated reports.
- POST /reviews/{review_id}/submit - send a generated report to the human-review queue.
- GET /reviews/pending and GET /reviews/cases - list pending and tracked reviews.
- POST /reviews/{review_id}/decision - record reviewer approval or rejection with remarks.
- GET /claims/{claim_id}/evidence - list any existing evidence files; GET /claims/{claim_id}/evidence/{index} downloads one.

Example keyword-only query:

~~~powershell
$body = @{ question = "What photographs are required?"; mode = "bm25"; top_k = 3 } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/knowledge/query -Method Post -ContentType "application/json" -Body $body
~~~

## Application and notebooks

The Streamlit app has sidebar sections for **Chat Bot**, **Claim Officer**, and **Claim Reviewer**. Chat Bot contains separate **RAG Chat Bot** and **Claim Agent** tabs, each with its own displayed conversation history. Claim officers look up claims, generate preliminary reports, select saved reports, and explicitly send them for review. The three officer tabs are **Generate Report**, **Generated Reports**, and **Track Claims**. Officers and reviewers use the same `/reviews/cases` records for processing-state counts and completed-node tracking. Reviewers can approve, reject, or request more evidence. Search uses the catalogued PDFs in [data/raw](data/raw/). Run [the ingestion script](scripts/ingest_all.py) to sync the vector index with that corpus and remove stale passages. See the [project overview](PROJECT_OVERVIEW.md) for the file tree and screen descriptions.

The application includes PDF loading, configurable chunking, Gemini embeddings, persistent Chroma, BM25/dense/hybrid RRF retrieval, optional metadata filtering, conversational RAG and claim-assistant views, claim-ID lookup and saved preliminary reports, a human-review queue, SQLite workflow checkpoints and audit events, FastAPI, and Streamlit. Claim assessment uses separate structured-output Gemini policy and evidence specialists, a model-assisted supervisor with a deterministic requirement that both specialists run, a coordinator, and a LangGraph human-review interrupt with persisted decisions and audit history. Specialist citations are checked against retrieved chunk IDs, and generation failures fall back to manual review. The local demo API is intentionally unauthenticated and document retrieval is not role-filtered. It excludes container deployment, retrieval caching, knowledge-graph search, and reranking.

See [the project guide](docs/PROJECT_GUIDE.md) and its JPEG [workflow diagram](docs/knowledgehub_workflow.jpg) and [folder map](docs/knowledgehub_folder_map.jpg) for an illustrated overview of the code and runtime paths.

Install optional notebook packages only when needed:

~~~powershell
.\.venv\Scripts\python -m pip install -r requirements-notebooks.txt
~~~

- [Day 32](notebooks/day_32_ingestion_and_basic_rag.ipynb): PDF ingestion, chunking, embeddings, and basic RAG.
- [Day 33](notebooks/day_33_retrieval_and_evaluation.ipynb): compare BM25, dense, hybrid, and cross-encoder-reranked results for one golden question, with Precision@k, Recall@k, and MRR shown in the notebook.
- [Days 36-37](notebooks/day_36_37_claim_review.ipynb): notebook-only coordinator/specialist pattern and human review.
- [Day 40](notebooks/day_40_scorecard.ipynb): evaluate hybrid retrieval across the full golden question set and grade generated answers against golden facts and expected abstentions. Save the aggregate and per-question report to `data/evaluation/hybrid_scorecard.csv`.


## Configuration and data

.env.example lists settings for Gemini models, chunk size and overlap, and retrieval mode. The sample corpus and synthetic records live in data/; the persistent Chroma index, submitted evidence files, applications, and review checkpoints live in storage/. BM25 retrieval without an index reads the local PDFs directly. Scanned PDFs are not OCR-processed.
