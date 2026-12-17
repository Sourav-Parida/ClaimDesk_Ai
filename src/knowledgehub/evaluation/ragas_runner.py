"""Optional model-based RAG evaluation using RAGAS and LangChain wrappers."""
from knowledgehub.core.exceptions import ConfigurationError


def run_ragas_evaluation(samples: list[dict], *, evaluator_llm=None):
    """Run Faithfulness, Answer Relevancy, Context Precision and Context Recall.

    Each sample must contain user_input, retrieved_contexts, response and
    reference. This function is intentionally separate from deterministic
    tests because RAGAS is an LLM-as-judge evaluation and incurs model usage.
    """
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.llms import LangchainLLMWrapper
        from ragas.metrics import (
            answer_relevancy,
            context_precision,
            context_recall,
            faithfulness,
        )
    except ImportError as exc:
        raise ConfigurationError(
            "Install ragas and datasets to run model-based RAG evaluation",
            error_code="RAGAS_DEPENDENCY_MISSING",
        ) from exc

    if not samples:
        raise ValueError("RAGAS evaluation requires at least one sample")
    required = {"user_input", "retrieved_contexts", "response", "reference"}
    for index, sample in enumerate(samples):
        missing = required - set(sample)
        if missing:
            raise ValueError(f"RAGAS sample {index} is missing fields: {sorted(missing)}")

    from knowledgehub.retrieval.gemini_client import get_chat_model
    judge = evaluator_llm or LangchainLLMWrapper(get_chat_model(temperature=0.0))
    dataset = Dataset.from_list(samples)
    result = evaluate(
        dataset=dataset,
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
        llm=judge,
    )
    return result.to_pandas().to_dict(orient="records")


def run_ragas_golden_set_evaluation(role: str = "claims_reviewer"):
    """Prepare answerable generation golden cases and evaluate them with RAGAS."""
    import json
    from knowledgehub.config.settings import get_settings
    from knowledgehub.retrieval.rag import RAGService

    settings = get_settings()
    cases = json.loads(
        (settings.evaluation_directory / "generation_golden_set.json").read_text(encoding="utf-8")
    )
    rag = RAGService()
    samples = []
    for case in cases:
        if not case.get("answerable", False):
            # RAGAS reference-answer metrics are run on answerable cases only;
            # unanswerable cases remain covered by deterministic abstention tests.
            continue
        documents = rag.retrieve(case["question"], role=role, top_k=8)
        answer = rag.answer(case["question"], role=role)
        samples.append(
            {
                "user_input": case["question"],
                "retrieved_contexts": [document.page_content for document in documents],
                "response": answer["answer"],
                "reference": " ".join(case.get("expected_answer_facts", [])),
            }
        )
    return run_ragas_evaluation(samples)
