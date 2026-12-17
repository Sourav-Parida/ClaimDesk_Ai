import json
import logging
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from time import perf_counter
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from knowledgehub.config.settings import STORAGE_DIR
from knowledgehub.workflows.claim_graph import build_graph

run_lock = Lock()
EVENTS = {"load_claim": "claim_loaded", "check_policy": "policy_checked",
          "retrieve_evidence": "evidence_retrieved", "calculate_estimate": "estimate_calculated",
          "supervisor": "specialists_routed", "policy_specialist": "policy_analysis_completed",
          "evidence_specialist": "evidence_analysis_completed", "coordinator": "findings_coordinated",
          "prepare_assessment": "assessment_prepared", "__interrupt__": "review_required",
          "human_review": "completed"}


def connect():
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(STORAGE_DIR / "reviews.sqlite", timeout=10, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS runs (
        id TEXT PRIMARY KEY, claim TEXT NOT NULL, request_key TEXT NOT NULL)""")
    columns = {row["name"] for row in db.execute("PRAGMA table_info(runs)")}
    if "owner" in columns or "role" in columns:
        db.execute("ALTER TABLE runs RENAME TO runs_with_roles")
        db.execute("""CREATE TABLE runs (
            id TEXT PRIMARY KEY, claim TEXT NOT NULL, request_key TEXT NOT NULL)""")
        db.execute("""INSERT INTO runs (id, claim, request_key)
                      SELECT id, claim, request_key FROM runs_with_roles""")
        db.execute("DROP TABLE runs_with_roles")
    db.execute("CREATE TABLE IF NOT EXISTS events (run TEXT, body TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS applications (
        claim TEXT PRIMARY KEY, body TEXT NOT NULL, attachments TEXT NOT NULL,
        request_key TEXT UNIQUE, created_at TEXT NOT NULL)""")
    db.commit()
    return db


def record(db, run, event, **details):
    row = {"execution_id": run["id"], "claim_id": run["claim"], "event": event,
           "timestamp": datetime.now(timezone.utc).isoformat(), **details}
    db.execute("INSERT INTO events VALUES (?,?)", (run["id"], json.dumps(row)))
    db.commit()
    return row


def execute(claim_id, key):
    with run_lock, closing(connect()) as db, closing(connect()) as checkpoints:
        run = db.execute("SELECT * FROM runs WHERE claim=? AND request_key=? ORDER BY rowid DESC LIMIT 1",
                (claim_id, key)).fetchone()
        if run is None:
            run_id = uuid4().hex
            db.execute("INSERT INTO runs VALUES (?,?,?)", (run_id, claim_id, key))
            db.commit()
            run = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        graph = build_graph(SqliteSaver(checkpoints))
        config = {"configurable": {"thread_id": run["id"]}, "recursion_limit": 12}
        snapshot = graph.get_state(config)
        if not snapshot.values or (snapshot.next and not snapshot.interrupts):
            inputs = None if snapshot.values else {"claim_id": claim_id}
            started = perf_counter()
            try:
                for update in graph.stream(inputs, config, stream_mode="updates"):
                    node = next(iter(update))
                    event = EVENTS[node]
                    if node == "load_claim" and update[node]["status"] == "claim_not_found":
                        event = "failed"
                    details = {"node": node, "duration_ms": round((perf_counter()-started)*1000)}
                    if node == "prepare_assessment":
                        details.update(report=update[node].get("report"), status=update[node].get("status"))
                    yield record(db, run, event, **details)
                    started = perf_counter()
            except Exception as error:
                logging.getLogger("uvicorn.error").error(json.dumps({
                    "execution_id": run["id"], "error": type(error).__name__}))
                yield record(db, run, "failed", message="Assessment interrupted. Check the index and provider.")
                return
        state = graph.get_state(config).values
        yield {"review_id": run["id"], "claim_id": claim_id, **state}


def generate_preliminary_assessment(claim_id, key):
    """Run the workflow through report preparation; the officer can then submit it."""
    from knowledgehub.tools.claims import get_claim_details

    claim_result = get_claim_details(claim_id)
    if not claim_result["ok"]:
        return {"ok": False, "error_code": claim_result["error_code"]}

    with run_lock, closing(connect()) as db, closing(connect()) as checkpoints:
        run = db.execute(
            "SELECT * FROM runs WHERE claim=? AND request_key=? ORDER BY rowid DESC LIMIT 1",
            (claim_id, key),
        ).fetchone()
        if run is None:
            run_id = uuid4().hex
            db.execute("INSERT INTO runs VALUES (?,?,?)", (run_id, claim_id, key))
            db.commit()
            run = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()

        graph = build_graph(SqliteSaver(checkpoints))
        config = {"configurable": {"thread_id": run["id"]}, "recursion_limit": 12}
        snapshot = graph.get_state(config)
        if snapshot.values.get("report"):
            audit = [json.loads(row[0]) for row in db.execute(
                "SELECT body FROM events WHERE run=? ORDER BY rowid", (run["id"],)
            )]
            waiting = any(item.get("event") == "review_required" for item in audit)
            completion = any(item.get("event") == "completed" for item in audit)
            return {"ok": True, "review_id": run["id"], "claim_id": claim_id,
                    "claim": claim_result["claim"], "report": snapshot.values["report"],
                    "status": "awaiting_reviewer" if waiting and not completion else
                              snapshot.values.get("status", "report_generated"),
                    "current_stage": "human_review" if waiting and not completion else "report_ready_for_review",
                    "completed_nodes": _completed_nodes(audit), "audit": audit}
        inputs = None if snapshot.values else {"claim_id": claim_id}
        started = perf_counter()
        try:
            for update in graph.stream(inputs, config, stream_mode="updates"):
                node = next(iter(update))
                details = {"node": node, "duration_ms": round((perf_counter() - started) * 1000)}
                if node == "prepare_assessment":
                    details.update(report=update[node].get("report"), status=update[node].get("status"))
                event = "failed" if node == "load_claim" and update[node].get("status") == "claim_not_found" else EVENTS[node]
                record(db, run, event, **details)
                started = perf_counter()
                if node == "load_claim" and update[node].get("status") == "claim_not_found":
                    return {"ok": False, "error_code": "CLAIM_NOT_FOUND"}
                if node == "prepare_assessment":
                    break
        except Exception as error:
            logging.getLogger("uvicorn.error").error(json.dumps({
                "execution_id": run["id"], "error": type(error).__name__}))
            record(db, run, "failed", message="Assessment interrupted. Check the index and provider.")
            return {"ok": False, "error_code": "ASSESSMENT_FAILED"}

        state = graph.get_state(config).values
        if not state.get("report"):
            return {"ok": False, "error_code": "ASSESSMENT_FAILED"}
        audit = [json.loads(row[0]) for row in db.execute(
            "SELECT body FROM events WHERE run=? ORDER BY rowid", (run["id"],)
        )]
        return {"ok": True, "review_id": run["id"], "claim_id": claim_id,
                "claim": claim_result["claim"], "report": state["report"],
                "status": "report_generated", "current_stage": "report_ready_for_review",
                "completed_nodes": _completed_nodes(audit), "audit": audit}


def decide(review_id, decision, reviewer="reviewer"):
    with run_lock, closing(connect()) as db, closing(connect()) as checkpoints:
        run = db.execute("SELECT * FROM runs WHERE id=?", (review_id,)).fetchone()
        if not run:
            raise KeyError(review_id)
        graph = build_graph(SqliteSaver(checkpoints))
        config = {"configurable": {"thread_id": review_id}, "recursion_limit": 12}
        before = graph.get_state(config)
        if not before.interrupts:
            raise ValueError("Review is not pending.")
        details = {**decision, "reviewer": reviewer, "timestamp": datetime.now(timezone.utc).isoformat(),
                   "old_status": before.values["status"]}
        state = graph.invoke(Command(resume=details), config)
        record(db, run, "completed", **details, new_status=state["status"])
        application = db.execute("SELECT body FROM applications WHERE claim=?", (run["claim"],)).fetchone()
        if application:
            claim = json.loads(application["body"])
            claim["claim_status"] = state["status"]
            db.execute("UPDATE applications SET body=? WHERE claim=?",
                       (json.dumps(claim), run["claim"]))
            db.commit()
        return {"review_id": review_id, **state}


def pending_reviews():
    with closing(connect()) as db:
        runs = db.execute("SELECT id, claim FROM runs ORDER BY rowid DESC").fetchall()
        pending = []
        for run in runs:
            events = [json.loads(row[0]) for row in db.execute(
                "SELECT body FROM events WHERE run=? ORDER BY rowid", (run["id"],)
            )]
            if not any(item["event"] == "review_required" for item in events):
                continue
            if any(item["event"] == "completed" for item in events):
                continue
            assessment = next((item for item in reversed(events)
                            if item["event"] == "assessment_prepared"), {})
            application = db.execute(
                "SELECT body FROM applications WHERE claim=?", (run["claim"],)
            ).fetchone()
            claim = json.loads(application["body"]) if application else None
            if claim is None:
                from knowledgehub.tools.claims import get_claim_details
                claim_result = get_claim_details(run["claim"])
                claim = claim_result.get("claim", {})
            pending.append({"review_id": run["id"], "claim_id": run["claim"],
                             "status": "review_required", "claim": claim,
                             "report": assessment.get("report")})
        return pending


def _completed_nodes(events):
    """Return successful workflow nodes in the intended graph order."""
    order = ("load_claim", "check_policy", "retrieve_evidence", "calculate_estimate",
             "supervisor", "policy_specialist", "evidence_specialist", "coordinator",
             "prepare_assessment", "human_review")
    completed = {item.get("node") for item in events
                 if item.get("event") not in {"failed", "review_required"}
                 and item.get("node") and item.get("node") != "__interrupt__"}
    if any(item.get("event") == "completed" for item in events):
        completed.add("human_review")
    return [node for node in order if node in completed]


def review_cases():
    """Return generated, submitted, pending, failed, and reviewed claim records."""
    with closing(connect()) as db:
        runs = db.execute("SELECT id, claim FROM runs ORDER BY rowid DESC").fetchall()
        cases = []
        for run in runs:
            events = [json.loads(row[0]) for row in db.execute(
                "SELECT body FROM events WHERE run=? ORDER BY rowid", (run["id"],)
            )]
            if not events:
                continue
            assessment = next((item for item in reversed(events)
                               if item["event"] == "assessment_prepared"), None)
            completion = next((item for item in reversed(events)
                               if item["event"] == "completed"), None)
            failed = next((item for item in reversed(events)
                           if item["event"] == "failed"), None)
            waiting = any(item["event"] == "review_required" for item in events)
            current_stage = ("completed" if completion else "failed" if failed else
                             "human_review" if waiting else "report_ready_for_review" if assessment else
                             next((item.get("node") for item in reversed(events)
                                   if item.get("node") and item.get("node") != "__interrupt__"), "not_started"))
            status = (completion.get("new_status") if completion else "failed" if failed else
                      "awaiting_reviewer" if waiting else "report_generated" if assessment else "in_progress")
            application = db.execute(
                "SELECT body FROM applications WHERE claim=?", (run["claim"],)
            ).fetchone()
            claim = json.loads(application["body"]) if application else None
            if claim is None:
                from knowledgehub.tools.claims import get_claim_details
                claim = get_claim_details(run["claim"]).get("claim", {})
            cases.append({
                "review_id": run["id"],
                "claim_id": run["claim"],
                "status": status,
                "current_stage": current_stage,
                "completed_nodes": _completed_nodes(events),
                "submitted_at": next((item.get("timestamp") for item in events
                                       if item.get("event") == "review_required"), None),
                "reviewed_at": completion.get("timestamp") if completion else None,
                "claim": claim,
                "report": assessment.get("report") if assessment else None,
                "audit": events,
            })
        return cases


def generated_reports():
    """List generated preliminary reports, whether or not they were submitted."""
    with closing(connect()) as db:
        runs = db.execute("SELECT id, claim, request_key FROM runs ORDER BY rowid DESC").fetchall()
        reports = []
        for run in runs:
            events = [json.loads(row[0]) for row in db.execute(
                "SELECT body FROM events WHERE run=? ORDER BY rowid", (run["id"],)
            )]
            assessment = next((item for item in reversed(events)
                               if item["event"] == "assessment_prepared"), None)
            if assessment is None:
                continue
            submitted = next((item for item in events if item["event"] == "review_required"), None)
            completion = next((item for item in reversed(events)
                               if item["event"] == "completed"), None)
            application = db.execute(
                "SELECT body FROM applications WHERE claim=?", (run["claim"],)
            ).fetchone()
            claim = json.loads(application["body"]) if application else None
            if claim is None:
                from knowledgehub.tools.claims import get_claim_details
                claim = get_claim_details(run["claim"]).get("claim", {})
            reports.append({
                "review_id": run["id"],
                "claim_id": run["claim"],
                "status": completion.get("new_status") if completion
                else "review_required" if submitted else "report_generated",
                "generated_at": assessment.get("timestamp"),
                "submitted_at": submitted.get("timestamp") if submitted else None,
                "claim": claim,
                "report": assessment.get("report"),
            })
        return reports


def submit_review_run(review_id):
    """Resume a generated report into the graph's human-review interrupt."""
    with closing(connect()) as db:
        run = db.execute("SELECT claim, request_key FROM runs WHERE id=?", (review_id,)).fetchone()
        if run is None:
            raise KeyError(review_id)
        events = [json.loads(row[0]) for row in db.execute(
            "SELECT body FROM events WHERE run=? ORDER BY rowid", (review_id,)
        )]
        if not any(item.get("event") == "assessment_prepared" for item in events):
            raise ValueError("Generate a preliminary report before submitting it for review.")
        if any(item.get("event") == "review_required" for item in events):
            return {"review_id": review_id, "status": "awaiting_reviewer"}
        claim_id, key = run["claim"], run["request_key"]
    return list(execute(claim_id, key))[-1]


def application_evidence(claim_id):
    with closing(connect()) as db:
        row = db.execute("SELECT attachments FROM applications WHERE claim=?", (claim_id,)).fetchone()
        return json.loads(row[0]) if row else None


def application_claim(claim_id):
    with closing(connect()) as db:
        row = db.execute("SELECT body FROM applications WHERE claim=?", (claim_id,)).fetchone()
        return json.loads(row[0]) if row else None


def evidence_file_path(claim_id, index):
    attachments = application_evidence(claim_id)
    if attachments is None or index < 0 or index >= len(attachments):
        raise KeyError((claim_id, index))
    root = (Path(STORAGE_DIR) / "claim_evidence" / claim_id).resolve()
    path = (Path(STORAGE_DIR) / attachments[index]["storage_path"]).resolve()
    if root not in path.parents or not path.is_file():
        raise KeyError((claim_id, index))
    return path, attachments[index]["filename"]
