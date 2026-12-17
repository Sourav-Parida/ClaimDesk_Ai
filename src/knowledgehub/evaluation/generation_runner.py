"""Deterministic citation/abstention checks and optional RAGAS evaluation."""
import json

from knowledgehub.config.settings import get_settings
from knowledgehub.retrieval.rag import RAGService
from knowledgehub.evaluation.metrics import citation_validity, abstention_correct


def run_generation_evaluation(role: str = "claims_reviewer"):
    settings = get_settings()
    cases = json.loads(
        (settings.evaluation_directory / "generation_golden_set.json").read_text(encoding="utf-8")
    )
    metadata = json.loads(
        (settings.metadata_directory / "document_metadata.json").read_text(encoding="utf-8")
    )
    known_ids = {row["document_id"] for row in metadata}
    rag = RAGService()
    results = []
    for case in cases:
        answer = rag.answer(case["question"], role=role)
        citations_valid = (
            not answer["citations"]
            if case.get("must_abstain", False)
            else citation_validity(answer["citations"], known_ids)
        )
        facts_found = [
            fact for fact in case.get("expected_answer_facts", [])
            if fact.casefold() in answer["answer"].casefold()
        ]
        results.append(
            {
                "id": case["id"],
                "citation_valid": citations_valid and answer.get("citation_valid", False),
                "abstention_correct": abstention_correct(
                    case["answerable"], answer["abstained"]
                ),
                "expected_facts_found": facts_found,
                "expected_facts_count": len(case.get("expected_answer_facts", [])),
                "answer": answer["answer"],
            }
        )

    return {
        "cases": len(results),
        "citation_validity_rate": sum(row["citation_valid"] for row in results) / max(len(results), 1),
        "abstention_accuracy": sum(row["abstention_correct"] for row in results) / max(len(results), 1),
        "details": results,
    }
