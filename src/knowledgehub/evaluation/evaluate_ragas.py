"""Optional RAGAS scoring adapter, kept separate from the custom LLM judge."""


def evaluate_ragas(examples, llm=None, embeddings=None):
    """Score records containing question, answer, and retrieved_chunks fields."""
    try:
        from datasets import Dataset
        from ragas import evaluate
        from ragas.metrics import faithfulness, answer_relevancy
    except ImportError as error:
        raise RuntimeError("RAGAS is optional. Install it with %pip install ragas.") from error
    rows = [row for row in examples if row.get("answer") and row.get("retrieved_chunks")]
    if not rows:
        return {"scores": {}, "counts": {}, "examples": [], "status": "No generated answers with context to score."}
    dataset = Dataset.from_list([{"question": r["question"], "answer": r["answer"],
                                "contexts": [c["text"] for c in r["retrieved_chunks"]]} for r in rows])
    kwargs = {}
    if llm is not None:
        kwargs["llm"] = llm
    if embeddings is not None:
        kwargs["embeddings"] = embeddings
    result = evaluate(dataset, metrics=[faithfulness, answer_relevancy], **kwargs)
    return {"scores": dict(result), "counts": {"ragas_rows": len(rows)}, "examples": rows, "status": "completed"}
