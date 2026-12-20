"""Run the Day 40 evaluation suites and export timestamped CSV scorecards."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from claimdesk_ai.evaluation import (
    evaluate_agents,
    evaluate_generation,
    evaluate_ragas,
    evaluate_retrieval,
    evaluate_tools,
    write_scorecards,
)


def evaluate():
    mode = "hybrid"
    k = 5
    run_agent_scenarios = True
    run_ragas = False

    retrieval_report = evaluate_retrieval(mode=mode, k=k)
    generation_report = evaluate_generation(mode=mode, k=k)
    tool_report = evaluate_tools()
    scorecards = {"retrieval": retrieval_report, "generation": generation_report,
                "tools": tool_report}

    print("Retrieval:", retrieval_report["scores"])
    print("Generation / LLM judge:", generation_report["scores"])
    print("Tool execution:", tool_report["scores"])

    if run_agent_scenarios:
        agent_report = evaluate_agents()
        scorecards["agents"] = agent_report
        print("Agent/workflow scenarios:", agent_report["scores"])
    if run_ragas:
        ragas_report = evaluate_ragas(generation_report["examples"])
        scorecards["ragas"] = ragas_report
        print("RAGAS:", ragas_report["scores"])

    paths = write_scorecards(PROJECT_ROOT / "data" / "Evaluation output", scorecards)
    for suite, path in paths.items():
        print(f"Saved {suite}: {path}")


if __name__ == "__main__":
    evaluate()
