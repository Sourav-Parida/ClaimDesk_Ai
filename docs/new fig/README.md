# ClaimDesk AI — Architectural Diagrams & Flows

High-resolution (300 DPI) diagrams reflecting the current codebase in `src/claimdesk_ai/`. Use them for presentations, onboarding, architecture reviews, and documentation.

| # | Figure | Purpose | Best For |
|---|---|---|---|
| **00** | [00_overall_feature_flow.png](00_overall_feature_flow.png) | **Overall End-to-End Feature Flow** — unified journey across Chat Bot (RAG & Claim Agent), Claim Officer, Claim Reviewer, and Shared Tracking | Executive demos, project pitch, quick overview |
| **01** | [01_system_architecture.png](01_system_architecture.png) | **High-Level System Architecture** — 5-layer stack from Streamlit UI and FastAPI to services, AI/tools, and storage | Technical design & architecture reviews |
| **02** | [02_ingestion_and_indexing_flow.png](02_ingestion_and_indexing_flow.png) | **Document Ingestion & Vector Indexing Flow** — PDF loading, chunking (`900`/`100`), Gemini embeddings, and ChromaDB `sync_index()` | Explaining RAG data preparation |
| **03** | [03_hybrid_rag_pipeline.png](03_hybrid_rag_pipeline.png) | **Conversational Hybrid RAG Query Flow** — session memory, query rewrite, Dense + BM25, RRF fusion (`RRF_K=60`), citation guardrails | Deep dive on document search & grounding |
| **04** | [04_claim_agent_tool_flow.png](04_claim_agent_tool_flow.png) | **Claim Assistant Tool-Calling Loop** — bounded 5-step Gemini loop, Pydantic validation, and 3 deterministic Python tools | Explaining safe tool use & INR accuracy |
| **05** | [05_multi_agent_langgraph_workflow.png](05_multi_agent_langgraph_workflow.png) | **Multi-Agent Claim Assessment Graph** — exact `claim_graph.py` topology with supervisor safety floor, parallel specialists, and `interrupt()` | Explaining LangGraph orchestration |
| **06** | [06_claim_review_lifecycle.png](06_claim_review_lifecycle.png) | **Human-in-the-Loop Claim Review Lifecycle** — swimlane across Claim Officer, System/SQLite, and Claim Reviewer with statuses and audit trail | Explaining governance & compliance |
| **07** | [07_end_to_end_user_journey.png](07_end_to_end_user_journey.png) | **Streamlit UI Navigation & Feature Map** — workspaces, tabs, actions, and API health indicator | User onboarding & demo walkthroughs |
| **08** | [08_evaluation_pipeline.png](08_evaluation_pipeline.png) | **Evaluation & Scorecard Framework** — golden datasets, 4 evaluation tracks, and timestamped CSV exports in `data/Evaluation output/` | Quality & benchmarking reviews |
