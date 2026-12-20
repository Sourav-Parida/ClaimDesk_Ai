"""Ragas 0.4 scoring for generated answers against retrieved context."""

import json
from os import getenv

from claimdesk_ai.config.settings import DATA_DIR, TOP_K
from claimdesk_ai.ingestion.indexer import open_vector_store
from claimdesk_ai.retrieval.context import search_filters
from claimdesk_ai.services.rag_service import PROVIDER_ERRORS, ask, open_chat


def evaluate_ragas(mode="hybrid", k=TOP_K, question_limit=None):
    """Evaluate up to question_limit golden questions; None evaluates all."""
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from langchain_groq import ChatGroq
        from ragas.llms import LangchainLLMWrapper
        from ragas.metrics import AnswerRelevancy, Faithfulness, FactualCorrectness
        from ragas.run_config import RunConfig
    except ImportError as error:
        missing_package = error.name or "a required package"
        raise RuntimeError(
            f"Evaluation dependency '{missing_package}' is missing. "
            "Install project dependencies in this notebook's Python environment with "
            "`python -m pip install -r requirements.txt`, then restart the kernel."
        ) from error
    
    questions = json.loads((DATA_DIR / "evaluation/rag_golden_questions.json").read_text(encoding="utf-8"))
    if question_limit is not None:
        if not isinstance(question_limit, int) or isinstance(question_limit, bool) or question_limit < 1:
            raise ValueError("question_limit must be a positive integer or None.")
        questions = questions[:question_limit]
    
    index = None if mode == "bm25" else open_vector_store()
    filters = search_filters()
    try:
        generation_llm = open_chat()
    except (ValueError, *PROVIDER_ERRORS) as error:
        raise RuntimeError(f"Unable to initialize Gemini answer generation: {error}") from error
    
    rows = []
    for item in questions:
        result = ask(index, generation_llm, item["question"], mode, top_k=k, filters=filters)
        if not result.get("generation_unavailable") and result.get("answer"):
            rows.append({"id": item["id"], "question": item["question"], "answer": result["answer"],
                         "answer_facts": item.get("answer_facts", []),
                         "reference": "; ".join(item.get("answer_facts", [])),
                         "retrieved_chunks": result.get("retrieved_chunks", []),
                         "citations": result.get("citations", []),
                         "abstained": result.get("abstained", False)})
    if not rows:
        return {"scores": {}, "counts": {}, "examples": [], "status": "No generated answers with context to score."}
    dataset = Dataset.from_list([
        {
            # Keep legacy aliases for Faithfulness / AnswerRelevancy and current
            # Ragas column names for reference-based FactualCorrectness.
            "question": row["question"],
            "answer": row["answer"],
            "contexts": [chunk["text"] for chunk in row["retrieved_chunks"]],
            "user_input": row["question"],
            "response": row["answer"],
            "retrieved_contexts": [chunk["text"] for chunk in row["retrieved_chunks"]],
            "reference": row["reference"],
        }
        for row in rows
    ])
    groq_api_key = getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise RuntimeError("GROQ_API_KEY is required for Ragas evaluation. Add it to the project .env.")
    evaluator_llm = LangchainLLMWrapper(ChatGroq(
        model=getenv("GROQ_EVALUATOR_MODEL", "openai/gpt-oss-120b"),
        api_key=groq_api_key,
        temperature=0,
        max_retries=2,
        timeout=90,
    ))
    embedding_model = index.embeddings if index is not None else open_vector_store().embeddings
    evaluator_embeddings = LangchainEmbeddingsWrapper(embedding_model)
    metrics = [Faithfulness(llm=evaluator_llm),
                # Groq chat completions require n=1; Ragas' default strictness=3
                # requests multiple generations for answer relevancy.
                AnswerRelevancy(llm=evaluator_llm, embeddings=evaluator_embeddings, strictness=1),
                FactualCorrectness(llm=evaluator_llm)]
    result = evaluate(
        dataset,
        metrics=metrics,
        run_config=RunConfig(timeout=90, max_retries=3, max_wait=20, max_workers=1),
    )
    # Ragas 0.4 EvaluationResult exposes per-row results in `.scores`; it is
    # not a mapping, so `dict(result)` calls its metric-key lookup incorrectly.
    score_rows = result.scores
    metric_names = score_rows[0].keys() if score_rows else ()
    scores = {
        name: sum(row[name] for row in score_rows if row.get(name) is not None)
        / sum(row.get(name) is not None for row in score_rows)
        for name in metric_names
        if any(row.get(name) is not None for row in score_rows)
    }
    for example, score_row in zip(rows, score_rows):
        example["scores"] = {
            name: value for name, value in score_row.items() if value is not None
        }
    return {"mode": mode, "k": k, "question_limit": question_limit,
            "scores": scores, "counts": {"ragas_rows": len(rows)},
            "examples": rows, "status": "completed"}
