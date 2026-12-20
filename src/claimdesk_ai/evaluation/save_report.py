"""Suite-specific CSV report writers."""

import csv
import json
from datetime import datetime, timezone
from pathlib import Path


def _write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def save_summary_csv(output_dir, reports, run_id):
    path = output_dir / f"evaluation_summary_{run_id}.csv"
    rows = [{"run_id": run_id, "suite": suite, "metric": metric, "score": score,
             "sample_count": report.get("counts", {}).get(metric, 0)}
            for suite, report in reports.items()
            for metric, score in report.get("scores", {}).items()]
    return _write_csv(path, ["run_id", "suite", "metric", "score", "sample_count"], rows)


def save_retrieval_csv(output_dir, report, run_id):
    path = output_dir / f"retrieval_{run_id}.csv"
    rows = []
    for item in report.get("examples", []):
        rows.append({"run_id": run_id, "mode": item.get("mode", report.get("mode")), "k": report.get("k"),
                     "question_id": item.get("id"), "question": item.get("question"),
                     "expected_sources": "; ".join(item.get("expected_sources", [])),
                     "ranked_sources": "; ".join(item.get("sources", [])),
                     **item.get("scores", {})})
        
    metrics = sorted({key for row in rows for key in row if key not in {
        "run_id", "mode", "k", "question_id", "question", "expected_sources", "ranked_sources"}}
                    | set(report.get("scores", {})))
    fields = ["run_id", "row_type", "mode", "k", "question_id", "question", "expected_sources",
              "ranked_sources", *metrics]

    rows = [{"row_type": "question", **row} for row in rows]

    return _write_csv(path, fields, rows)


def save_retrieval_model_summary_csv(output_dir, model_scores, run_id, k):
    """Save one aggregate metric row per retrieval mode in a separate CSV."""
    path = output_dir / f"retrieval_model_summary_{run_id}.csv"
    metrics = sorted({metric for scores in model_scores.values() for metric in scores})
    rows = [{"run_id": run_id, "model": model, "k": k, **scores}
            for model, scores in model_scores.items()]
    return _write_csv(path, ["run_id", "model", "k", *metrics], rows)


def save_generation_csv(output_dir, report, run_id, suite="generation"):
    path = output_dir / f"{suite}_{run_id}.csv"
    rows = []
    for item in report.get("examples", []):
        rows.append({"run_id": run_id, "question_id": item.get("id"), "question": item.get("question"),
                     "answer": item.get("answer", ""),
                     "answer_facts": "; ".join(item.get("answer_facts", [])),
                     "expected_abstention": item.get("expected_abstention", ""),
                     "abstained": item.get("abstained", ""),
                     "citations": "; ".join(str(c.get("chunk_id", c)) for c in item.get("citations", [])),
                     "retrieved_sources": "; ".join(str(c.get("document_id", "")) for c in item.get("retrieved_chunks", [])),
                     "generation_error": item.get("generation_error", ""),
                     "grading_error": item.get("grading_error", ""), **item.get("scores", {})})
    fixed = ["run_id", "mode", "k", "question_id", "question", "answer", "answer_facts", "expected_abstention",
             "abstained", "citations", "retrieved_sources", "generation_error", "grading_error"]
    metrics = sorted(set(report.get("scores", {})) | {key for row in rows for key in row if key not in fixed})
    fields = ["run_id", "row_type", *[key for key in fixed if key != "run_id"], *metrics]
    rows = [{"row_type": "question", **row, "mode": report.get("mode"), "k": report.get("k")} for row in rows]
    return _write_csv(path, fields, rows)


def save_case_csv(output_dir, report, run_id, suite):
    """Write tool or agent case outcomes without mixing their schemas."""
    path = output_dir / f"{suite}_{run_id}.csv"
    rows = [{"run_id": run_id, "row_type": "case", **item} for item in report.get("examples", [])]
    fields = sorted({field for row in rows for field in row} | {"row_type"})
    for row in rows:
        for key, value in list(row.items()):
            if isinstance(value, (dict, list, tuple)):
                row[key] = json.dumps(value, ensure_ascii=False, default=str)
    fields = ["run_id", "row_type", *[field for field in fields if field not in {"run_id", "row_type"}]]
    return _write_csv(path, fields, rows)


def write_scorecards(output_dir: Path, scorecards: dict):
    """Save one run in its own folder beneath output_dir; return paths by suite."""
    output_dir.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    run_dir = output_dir / run_id
    run_dir.mkdir()
    paths = {"run_folder": run_dir, "summary": save_summary_csv(run_dir, scorecards, run_id)}
    for suite, report in scorecards.items():
        if suite == "retrieval":
            paths[suite] = save_retrieval_csv(run_dir, report, run_id)
        elif suite in {"generation", "ragas"}:
            paths[suite] = save_generation_csv(run_dir, report, run_id, suite=suite)
        elif suite in {"tools", "agents"}:
            paths[suite] = save_case_csv(run_dir, report, run_id, suite)
        else:
            paths[suite] = save_case_csv(run_dir, report, run_id, suite)
    return paths
