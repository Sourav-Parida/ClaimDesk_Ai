"""CLI entry point for the evaluation package tool-selection report."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from claimdesk_ai.config.settings import STORAGE_DIR
from claimdesk_ai.evaluation.evaluate_tools import evaluate_tool_selection


if __name__ == "__main__":
    report = evaluate_tool_selection()
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    (STORAGE_DIR / "tool_selection.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report["scores"])
