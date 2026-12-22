import json
import logging
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from threading import Lock
from time import perf_counter
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from claimdesk_ai.config.settings import STORAGE_DIR
from claimdesk_ai.observability.audit import (
    NODE_EVENTS, completed_audit_nodes, fetch_audit_events, record_audit_event,
)
from claimdesk_ai.tools.claims import get_claim_details
from claimdesk_ai.workflows.claim_graph import build_graph

# Only one review workflow can write its state at a time in this process.
run_lock = Lock()


def connect():
    # Open the database and create the tables if they do not exist yet.
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(STORAGE_DIR / "reviews.sqlite", timeout=10, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS runs (
        id TEXT PRIMARY KEY, claim TEXT NOT NULL, request_key TEXT NOT NULL)""")
    # Older databases may have extra columns; keep their existing run records.
    columns = {row["name"] for row in db.execute("PRAGMA table_info(runs)")}
    if "owner" in columns or "role" in columns:
        db.execute("ALTER TABLE runs RENAME TO runs_with_roles")
        db.execute("""CREATE TABLE runs (
            id TEXT PRIMARY KEY, claim TEXT NOT NULL, request_key TEXT NOT NULL)""")
        db.execute("""INSERT INTO runs (id, claim, request_key)
                      SELECT id, claim, request_key FROM runs_with_roles""")
        db.execute("DROP TABLE runs_with_roles")
    db.execute("CREATE TABLE IF NOT EXISTS events (run TEXT, body TEXT)")
    db.commit()
    return db


def _get_or_create_run(db, claim_id, key):
    # Reuse the same run for the same claim and request key, or create one.
    run = db.execute(
        "SELECT * FROM runs WHERE claim=? AND request_key=? ORDER BY rowid DESC LIMIT 1",
        (claim_id, key),
    ).fetchone()
    if run is None:
        run_id = uuid4().hex
        db.execute("INSERT INTO runs VALUES (?,?,?)", (run_id, claim_id, key))
        db.commit()
        run = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    return run


def _stream_audit_events(graph, inputs, config, db, run):
    # Save each workflow step in the audit log as the graph produces updates.
    started = perf_counter()
    for update in graph.stream(inputs, config, stream_mode="updates"):
        node = next(iter(update))
        node_result = update[node]
        # This is time between updates, not the exact runtime of parallel nodes.
        duration_ms = round((perf_counter() - started) * 1000)
        details = {"node": node, "duration_ms": duration_ms}
        if node == "prepare_assessment":
            details["report"] = node_result.get("report")
            details["status"] = node_result.get("status")
        event = NODE_EVENTS[node]
        if node == "load_claim" and node_result.get("status") == "claim_not_found":
            event = "failed"
        audit_event = record_audit_event(db, run, event, **details)
        yield node, audit_event, node_result
        started = perf_counter()


def _record_failure(db, run, error):
    # Record the error type without exposing the full exception or claim data.
    logging.getLogger("uvicorn.error").error(json.dumps({
        "execution_id": run["id"], "error": type(error).__name__,
    }))
    return record_audit_event(db, run, "failed", message="Assessment interrupted. Check the index and provider.")


def _latest_event(events, event_name):
    # Search backwards so the first match is the most recent event.
    for event in reversed(events):
        if event["event"] == event_name:
            return event
    return None


def execute(claim_id, key):
    # Run the claim workflow and return each step until it pauses or finishes.
    # One database connection stores audit events; the other stores graph checkpoints.
    with run_lock, closing(connect()) as db, closing(connect()) as checkpoints:
        run = _get_or_create_run(db, claim_id, key)
        graph = build_graph(SqliteSaver(checkpoints))
        config = {"configurable": {"thread_id": run["id"]}, "recursion_limit": 12}
        snapshot = graph.get_state(config)
        has_not_started = not snapshot.values
        can_continue = snapshot.next and not snapshot.interrupts
        if has_not_started or can_continue:
            inputs = None if snapshot.values else {"claim_id": claim_id}
            try:
                for _, event, _ in _stream_audit_events(graph, inputs, config, db, run):
                    yield event
            except Exception as error:
                yield _record_failure(db, run, error)
                return
        state = graph.get_state(config).values
        yield {"review_id": run["id"], "claim_id": claim_id, **state}


def generate_preliminary_assessment(claim_id, key):
    # Build and save a preliminary report so an officer can submit it for review.
    claim_result = get_claim_details(claim_id)
    if not claim_result["ok"]:
        return {"ok": False, "error_code": claim_result["error_code"]}

    with run_lock, closing(connect()) as db, closing(connect()) as checkpoints:
        run = _get_or_create_run(db, claim_id, key)

        graph = build_graph(SqliteSaver(checkpoints))
        config = {"configurable": {"thread_id": run["id"]}, "recursion_limit": 12}
        snapshot = graph.get_state(config)
        if snapshot.values.get("report"):
            audit = fetch_audit_events(db, run["id"])
            submitted = any(item.get("event") == "review_required" for item in audit)
            completed = any(item.get("event") == "completed" for item in audit)
            if submitted and not completed:
                status = "awaiting_reviewer"
                current_stage = "human_review"
            else:
                status = snapshot.values.get("status", "report_generated")
                current_stage = "report_ready_for_review"
            return {
                "ok": True,
                "review_id": run["id"],
                "claim_id": claim_id,
                "claim": claim_result["claim"],
                "report": snapshot.values["report"],
                "status": status,
                "current_stage": current_stage,
                "completed_nodes": completed_audit_nodes(audit),
                "audit": audit,
            }
        inputs = None if snapshot.values else {"claim_id": claim_id}
        try:
            for node, _, update in _stream_audit_events(graph, inputs, config, db, run):
                if node == "load_claim" and update.get("status") == "claim_not_found":
                    return {"ok": False, "error_code": "CLAIM_NOT_FOUND"}
                if node == "prepare_assessment":
                    break
        except Exception as error:
            _record_failure(db, run, error)
            return {"ok": False, "error_code": "ASSESSMENT_FAILED"}

        state = graph.get_state(config).values
        if not state.get("report"):
            return {"ok": False, "error_code": "ASSESSMENT_FAILED"}
        audit = fetch_audit_events(db, run["id"])
        return {
            "ok": True,
            "review_id": run["id"],
            "claim_id": claim_id,
            "claim": claim_result["claim"],
            "report": state["report"],
            "status": "report_generated",
            "current_stage": "report_ready_for_review",
            "completed_nodes": completed_audit_nodes(audit),
            "audit": audit,
        }


def decide(review_id, decision, reviewer="reviewer"):
    # Resume the paused workflow with the human reviewer's decision.
    with run_lock, closing(connect()) as db, closing(connect()) as checkpoints:
        run = db.execute("SELECT * FROM runs WHERE id=?", (review_id,)).fetchone()
        if not run:
            raise KeyError(review_id)
        graph = build_graph(SqliteSaver(checkpoints))
        config = {"configurable": {"thread_id": review_id}, "recursion_limit": 12}
        before = graph.get_state(config)
        if not before.interrupts:
            raise ValueError("Review is not pending.")
        details = {
            **decision,
            "reviewer": reviewer,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "old_status": before.values["status"],
        }
        state = graph.invoke(Command(resume=details), config)
        record_audit_event(db, run, "completed", **details, new_status=state["status"])
        return {"review_id": review_id, **state}


def pending_reviews():
    # Find submitted reports that have not yet received a decision.
    with closing(connect()) as db:
        runs = db.execute("SELECT id, claim FROM runs ORDER BY rowid DESC").fetchall()
        pending = []
        for run in runs:
            events = fetch_audit_events(db, run["id"])
            if not any(item["event"] == "review_required" for item in events):
                continue
            if any(item["event"] == "completed" for item in events):
                continue
            assessment = _latest_event(events, "assessment_prepared") or {}
            claim_result = get_claim_details(run["claim"])
            claim = claim_result.get("claim", {})
            pending.append({
                "review_id": run["id"],
                "claim_id": run["claim"],
                "status": "review_required",
                "claim": claim,
                "report": assessment.get("report"),
            })
        return pending


def review_cases():
    # List each claim run with its report, current status, and audit history.
    with closing(connect()) as db:
        runs = db.execute("SELECT id, claim FROM runs ORDER BY rowid DESC").fetchall()
        cases = []
        for run in runs:
            events = fetch_audit_events(db, run["id"])
            if not events:
                continue
            assessment = _latest_event(events, "assessment_prepared")
            completion = _latest_event(events, "completed")
            failed = _latest_event(events, "failed")
            waiting = any(item["event"] == "review_required" for item in events)

            # A finished decision takes priority over failures and earlier steps.
            if completion:
                current_stage = "completed"
                status = completion.get("new_status")
            elif failed:
                current_stage = "failed"
                status = "failed"
            elif waiting:
                current_stage = "human_review"
                status = "awaiting_reviewer"
            elif assessment:
                current_stage = "report_ready_for_review"
                status = "report_generated"
            else:
                current_stage = "not_started"
                status = "in_progress"
                for item in reversed(events):
                    node = item.get("node")
                    if node and node != "__interrupt__":
                        current_stage = node
                        break
            claim = get_claim_details(run["claim"]).get("claim", {})
            cases.append({
                "review_id": run["id"],
                "claim_id": run["claim"],
                "status": status,
                "current_stage": current_stage,
                "completed_nodes": completed_audit_nodes(events),
                "submitted_at": next((item.get("timestamp") for item in events
                                       if item.get("event") == "review_required"), None),
                "reviewed_at": completion.get("timestamp") if completion else None,
                "claim": claim,
                "report": assessment.get("report") if assessment else None,
                "audit": events,
            })
        return cases


def generated_reports():
    # List saved preliminary reports, including submitted and reviewed reports.
    with closing(connect()) as db:
        runs = db.execute("SELECT id, claim, request_key FROM runs ORDER BY rowid DESC").fetchall()
        reports = []
        for run in runs:
            events = fetch_audit_events(db, run["id"])
            assessment = _latest_event(events, "assessment_prepared")
            if assessment is None:
                continue
            submitted = next((item for item in events if item["event"] == "review_required"), None)
            completion = _latest_event(events, "completed")
            claim = get_claim_details(run["claim"]).get("claim", {})
            if completion:
                status = completion.get("new_status")
            elif submitted:
                status = "review_required"
            else:
                status = "report_generated"
            reports.append({
                "review_id": run["id"],
                "claim_id": run["claim"],
                "status": status,
                "generated_at": assessment.get("timestamp"),
                "submitted_at": submitted.get("timestamp") if submitted else None,
                "claim": claim,
                "report": assessment.get("report"),
            })
        return reports


def submit_review_run(review_id):
    # Send a saved report to the point where the workflow waits for a reviewer.
    with closing(connect()) as db:
        run = db.execute("SELECT claim, request_key FROM runs WHERE id=?", (review_id,)).fetchone()
        if run is None:
            raise KeyError(review_id)
        events = fetch_audit_events(db, review_id)
        if not any(item.get("event") == "assessment_prepared" for item in events):
            raise ValueError("Generate a preliminary report before submitting it for review.")
        if any(item.get("event") == "review_required" for item in events):
            return {"review_id": review_id, "status": "awaiting_reviewer"}
        claim_id, key = run["claim"], run["request_key"]
    return list(execute(claim_id, key))[-1]


