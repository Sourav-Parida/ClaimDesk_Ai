# KnowledgeHub: project overview

KnowledgeHub helps a motor-insurance claims officer answer two questions: **What do the documents say?** and **What does this particular claim still need?** It searches a synthetic collection of policy wording, standard operating procedures (SOPs), and historical claims. It also prepares a case report for a human reviewer. A recommendation is not a settlement or payment decision.

## Folder structure

The application lives in `KnowledgeHub/`. Its sibling [nine-day project guide](../KnowledgeHub_9_Day_Project_Guide/) contains learning material, not code that runs when the app starts. The tree below shows the main application files and directories; package markers, local environments, caches, and individual sample documents are omitted.

```text
KnowledgeHub/
├── streamlit_app.py            Browser interface: search and claim review
├── PROJECT_OVERVIEW.md         This guide
├── README.md                   Installation, configuration, and launch commands
├── .env.example                Example configuration for local settings
├── pyproject.toml              Python package configuration
├── requirements.txt            Application dependencies
├── requirements-notebooks.txt  Extra dependencies for learning notebooks
├── src/knowledgehub/
│   ├── agents/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── claims.py
│   │   │   ├── knowledge.py
│   │   │   └── reviews.py
│   │   └── main.py
│   ├── config/
│   │   └── settings.py
│   ├── ingestion/
│   │   ├── chunking.py
│   │   ├── indexer.py
│   │   └── loaders.py
│   ├── observability/
│   │   └── tracing.py
│   ├── retrieval/
│   │   ├── context.py
│   │   ├── local_pages.py
│   │   └── retriever.py
│   ├── schemas/
│   │   └── tools.py
│   ├── services/
│   │   ├── claim_assistant.py
│   │   ├── evaluation.py
│   │   ├── rag_service.py
│   │   ├── retry.py
│   │   └── review_service.py
│   ├── tools/
│   │   ├── claims.py
│   │   ├── estimates.py
│   │   ├── knowledge.py
│   │   └── policy.py
│   └── workflows/
│       ├── claim_graph.py
│       ├── nodes.py
│       └── state.py
├── data/
│   ├── agent_scenarios/
│   │   └── claim_workflow_scenarios.json
│   ├── evaluation/
│   │   ├── bm25_scorecard.csv
│   │   ├── rag_golden_questions.json
│   │   └── tool_test_cases.json
│   ├── metadata/
│   │   ├── dataset_manifest.json
│   │   └── document_metadata.json
│   ├── raw/
│   │   ├── historical_claims/
│   │   ├── policies/
│   │   └── sops/
│   ├── synthetic_db/
│   │   ├── claims.json
│   │   ├── coverage_rules.json
│   │   ├── policies.json
│   │   └── rate_card.json
│   └── README.md
├── storage/
│   ├── basic_rag/              Application search index (generated)
│   ├── reviews.sqlite          Claim applications, review events, and LangGraph checkpoints (generated)
│   └── claim_evidence/         Uploaded claim evidence (generated)
├── scripts/
│   ├── evaluate_tools.py
│   └── ingest_all.py           Build or refresh the Chroma index
└── notebooks/
    ├── day_32_ingestion_and_basic_rag.ipynb
    ├── day_33_retrieval_and_evaluation.ipynb
    ├── day_34_conversations.ipynb
    ├── day_35_claim_tools.ipynb
    ├── day_36_37_claim_review.ipynb
    └── day_40_scorecard.ipynb
```

## What the application does

| Task | How it works | Output |
| --- | --- | --- |
| Prepare documents for search | The [ingestion code](src/knowledgehub/ingestion/) reads PDF pages, divides them into overlapping passages, and preserves source and page metadata. For vector search, it embeds the passages with Gemini and stores them in Chroma. | Searchable passages that can be traced back to a PDF page. |
| Answer a document question | The [retriever](src/knowledgehub/retrieval/retriever.py) uses BM25 for keyword matches, dense search for similarity in meaning, or hybrid search to combine the rankings. Optional metadata filters can narrow searches; retrieval does not filter documents by user role. The local API has no authentication. | Matching passages alone, or a generated answer with source and page citations. Client-generated session IDs support follow-up questions. |
| Look up a claim | The Claim Officer fetches an existing record by claim ID from stored applications or the synthetic sample set. | Claim details, without creating a new claim application. |
| Prepare a claim assessment | The [claim workflow](src/knowledgehub/workflows/claim_graph.py) checks policy coverage on the incident date, retrieves policy and SOP evidence, and calculates a preliminary repair estimate. The report is persisted with its workflow checkpoints and events in SQLite. | A saved report showing coverage, supporting passages, evidence present or missing, an estimate, and a recommendation. |
| Submit and review a claim | The Claim Officer submits a saved report to the reviewer queue. The [review routes](src/knowledgehub/api/routes/reviews.py) accept reviewer approval or rejection with remarks. These local demo endpoints are intentionally unauthenticated. | A recorded decision, updated review status, and audit history. |
| Provide claim assistance | The [claim assistant](src/knowledgehub/services/claim_assistant.py) uses Gemini to call Python tools for sample or submitted claim facts, coverage, and estimates. | A tool-assisted response in the AI Assistance tab. |
| Compare retrieval and evaluate quality | Day 33 compares BM25, dense, hybrid, and notebook-only cross-encoder reranking on one selected golden question, displaying Precision@k, Recall@k, and MRR in the notebook. Day 40 uses the [evaluation service](src/knowledgehub/services/evaluation.py) across the full golden question set, checks generated answers against golden facts, scores expected abstentions, and evaluates citations, support, and relevance. | Day 33 keeps the focused comparison in its notebook output. The [Day 40 notebook](notebooks/day_40_scorecard.ipynb) writes aggregate and per-question results to `data/evaluation/hybrid_scorecard.csv` by default. |

## Frontend: what the user sees

The frontend is a Python [Streamlit application](streamlit_app.py). It calls the [FastAPI backend](src/knowledgehub/api/main.py) over HTTP rather than accessing the index or claim files directly. Both the claim officer and claim reviewer can use the shared Chat Bot for RAG conversations and corpus findings, then use their respective claim-workflow modules: officers prepare and submit reports, while reviewers inspect submissions and record decisions. This local demo intentionally has no authentication or reviewer access restrictions.

| Workspace | User action | What appears on screen |
| --- | --- | --- |
| **Chat Bot** | Ask a corpus question or use claim tools. | Conversational answers, citations, and a list of tools used. |
| **Claim Officer** | Fetch an existing claim by ID, generate a report, submit it for review, and track its status. | Claim details, a saved preliminary report, review status, and remarks. |
| **Claim Reviewer** | Select a pending claim, inspect its report, then approve or reject with remarks; open the audit tab to inspect the workflow. | A recorded human decision and chronological workflow history. |

### Run it and try a first search

Follow the [setup instructions](README.md#setup-powershell) to install dependencies and configure Gemini if desired. Start FastAPI and Streamlit in separate terminals from the application directory. The [frontend](http://localhost:8501) connects to the API at `http://127.0.0.1:8000` by default; set `KNOWLEDGEHUB_API_URL` in the Streamlit process to point it elsewhere.

For a first run **without a Gemini key or a vector index**, use the AI Assistance tab with BM25 passage-only search. Dense or hybrid search requires a populated vector index; generated answers require Gemini. The claim-application, reviewer, and audit tabs use the local SQLite store.
