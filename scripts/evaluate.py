"""Run the Day 40 evaluation suites and export timestamped CSV scorecards."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from claimdesk_ai.evaluation import (
    evaluate_agents,
    evaluate_ragas,
    evaluate_retrieval,
    evaluate_tools,
    write_scorecards,
)


def evaluate():
    mode = "hybrid"
    k = 5
    num_questions = 5  # Set to None to run the full golden question set.
    run_agent_scenarios = True

    retrieval_report = evaluate_retrieval(mode=mode, k=k)
    ragas_report = evaluate_ragas(mode=mode, k=k, question_limit=num_questions)
    tool_report = evaluate_tools()
    scorecards = {"retrieval": retrieval_report, "ragas": ragas_report,
                "tools": tool_report}

    print("Retrieval:", retrieval_report["scores"])
    print("RAGAS:", ragas_report["scores"])
    print("Tool execution:", tool_report["scores"])

    if run_agent_scenarios:
        agent_report = evaluate_agents()
        scorecards["agents"] = agent_report
        print("Agent/workflow scenarios:", agent_report["scores"])
    paths = write_scorecards(PROJECT_ROOT / "data" / "Evaluation output", scorecards)
    for suite, path in paths.items():
        print(f"Saved {suite}: {path}")


if __name__ == "__main__":
    evaluate()
