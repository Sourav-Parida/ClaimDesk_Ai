# ClaimDesk AI project overview

ClaimDesk AI is a local demonstration for searching synthetic motor-insurance documents and preparing claim assessments for human review. It does not automatically settle claims. See the [README](README.md) for installation and launch instructions and the [project report](docs/ClaimDesk_AI_Project_Report.md) for more detail.

## Main parts

| Location | Purpose |
| --- | --- |
| [frontend/app.py](frontend/app.py) | Streamlit interface for chat, report generation and review. |
| [frontend/styles.css](frontend/styles.css) and [.streamlit/config.toml](.streamlit/config.toml) | Custom frontend styles and Streamlit theme. |
| [src/claimdesk_ai/api/](src/claimdesk_ai/api/) | FastAPI routes for knowledge search, claims and reviews. |
| [src/claimdesk_ai/tools/](src/claimdesk_ai/tools/) | Claim lookup, deterministic policy rules, repair estimate and knowledge search. |
| [src/claimdesk_ai/workflows/](src/claimdesk_ai/workflows/) and [agents/](src/claimdesk_ai/agents/) | Claim assessment graph, specialists and recommendation coordinator. |
| [src/claimdesk_ai/ingestion/](src/claimdesk_ai/ingestion/) and [retrieval/](src/claimdesk_ai/retrieval/) | PDF ingestion, indexing and BM25, dense or hybrid retrieval. |
| [data/](data/) | Synthetic claims, policy rules, sample PDFs and evaluation data. |
| `storage/` | Generated search index and persisted SQLite review checkpoints and audit events. |

## Two assistants

The **RAG Chat Bot** searches indexed policy, SOP and historical-claim passages using `POST /knowledge/query`, then generates a cited answer. It keeps up to six recent turns per session in backend memory for follow-up rewriting. This memory is lost when the backend restarts.

The **Claim Agent** uses tools to look up a specific claim, evaluate sample policy rules and calculate an indicative repair estimate. It does not have a document-search tool. Streamlit displays its chat history, but the API receives only the latest question. Use the RAG Chat Bot for general policy-document questions.

Both assistants use Gemini for generated responses. If RAG generation fails after retrieval, the interface can still show the retrieved passages.

## Claim assessment

1. Load the claim and apply deterministic policy rules based on its policy, incident date and damage type.
2. Retrieve up to three policy passages using applicable clause IDs and up to two SOP passages using the damage type plus `required evidence and inspection`. The search uses the configured retrieval mode.
3. Calculate an indicative repair estimate and run both specialists. The policy specialist explains the policy result. The evidence specialist compares recorded evidence metadata against SOP passages and recommends whether further information or manual review is needed.
4. The coordinator combines the policy result, recorded missing evidence and evidence specialist recommendation. Known missing items are not cleared by the model. The specialists do not inspect actual photos or change the claim record.
5. The officer generates a saved report and submits it for review. A human reviewer makes the final decision and records remarks. Even `ready_for_human_review_Can_be_approved` is only a preliminary label, not an approval.

The report displays the policy and evidence facts, specialist outputs, recommendation considerations, estimate and reported description. Reports are snapshots: generate a new report to see changes in assessment logic.

## Frontend and operational notes

The Streamlit app has **Chat Bot**, **Claim Officer** and **Claim Reviewer** sections. Officers can generate and submit reports; reviewers can inspect the queue and record a decision. Tracking uses stored workflow events and statuses. Recorded intervals between graph updates are not precise execution times for parallel nodes.

This is an unauthenticated local demo with synthetic data and no role-based document filtering. PDF ingestion does not perform OCR. BM25 can search local PDF chunks without a vector index, whereas dense and hybrid retrieval require the index and embeddings. Generated answers and specialist analysis require a configured Gemini API key.
