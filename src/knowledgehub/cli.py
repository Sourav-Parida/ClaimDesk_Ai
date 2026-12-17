"""Command-line entry points for validation, ingestion and evaluation."""
import argparse
import json

from knowledgehub.services.data_repository import DataRepository
from knowledgehub.ingestion.pipeline import run_ingestion
from knowledgehub.evaluation.tool_runner import run_tool_evaluation
from knowledgehub.evaluation.retrieval_runner import run_retrieval_evaluation
from knowledgehub.evaluation.generation_runner import run_generation_evaluation
from knowledgehub.evaluation.agent_runner import run_agent_evaluation
from knowledgehub.evaluation.ragas_runner import run_ragas_golden_set_evaluation


def main():
    parser = argparse.ArgumentParser(prog="knowledgehub")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate-data", help="Validate all datasets and cross-file references")
    ingest = sub.add_parser("ingest", help="Load PDFs, split, embed and persist in ChromaDB")
    ingest.add_argument("--reset", action="store_true", help="Delete and rebuild the Chroma collection")

    sub.add_parser("evaluate-tools", help="Run deterministic business-tool test cases")
    retrieval = sub.add_parser("evaluate-retrieval", help="Compare LangChain retrieval strategies")
    retrieval.add_argument("--include-llm", action="store_true", help="Include query expansion")

    sub.add_parser("evaluate-generation", help="Run Gemini-backed generation/citation evaluation")
    sub.add_parser("evaluate-ragas", help="Run optional RAGAS model-judged evaluation")
    sub.add_parser("evaluate-agents", help="Run model-backed LangGraph agent scenarios")
    args = parser.parse_args()

    if args.command == "validate-data":
        result = DataRepository().validate_cross_references()
    elif args.command == "ingest":
        result = run_ingestion(reset=args.reset)
    elif args.command == "evaluate-tools":
        result = run_tool_evaluation()
    elif args.command == "evaluate-retrieval":
        result = run_retrieval_evaluation(
            include_llm_strategies=args.include_llm,
        )
    elif args.command == "evaluate-generation":
        result = run_generation_evaluation()
    elif args.command == "evaluate-ragas":
        result = run_ragas_golden_set_evaluation()
    elif args.command == "evaluate-agents":
        result = run_agent_evaluation()
    else:
        raise ValueError(f"Unsupported command: {args.command}")

    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
