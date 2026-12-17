"""SQLite persistence for review requests and append-only decision history."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from knowledgehub.config.settings import get_settings


class ReviewStore:
    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or get_settings().sqlite_database_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialise()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _initialise(self):
        with self._connect() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS review_requests (
                request_id TEXT PRIMARY KEY, claim_id TEXT NOT NULL,
                status TEXT NOT NULL, assessment_json TEXT NOT NULL,
                created_at TEXT NOT NULL)""")
            con.execute("""CREATE TABLE IF NOT EXISTS review_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL, actor_role TEXT NOT NULL,
                decision TEXT NOT NULL, reason TEXT, created_at TEXT NOT NULL)""")

    def create_request(
        self,
        request_id: str,
        claim_id: str,
        assessment: dict,
        *,
        status: str = "assessment_generated",
    ):
        with self._connect() as con:
            existing = con.execute(
                "SELECT claim_id, assessment_json FROM review_requests WHERE request_id=?",
                (request_id,),
            ).fetchone()
            if existing:
                # Idempotency is valid only when the same request ID is reused
                # for the same claim. A conflicting payload must not overwrite it.
                if existing[0] != claim_id:
                    raise ValueError("Request ID is already associated with another claim")
                return
            con.execute(
                "INSERT INTO review_requests VALUES (?, ?, ?, ?, ?)",
                (request_id, claim_id, status, json.dumps(assessment, default=str), datetime.now(timezone.utc).isoformat()),
            )

    def submit_for_review(self, request_id: str, claim_id: str):
        """Move a generated assessment into the reviewer queue exactly once."""
        with self._connect() as con:
            row = con.execute(
                "SELECT status FROM review_requests WHERE request_id=? AND claim_id=?",
                (request_id, claim_id),
            ).fetchone()
            if not row:
                raise ValueError("Generated assessment was not found")
            current_status = row[0]
            if current_status == "pending_review":
                return current_status
            if current_status != "assessment_generated":
                raise ValueError("Only a newly generated assessment can be sent for review")
            con.execute(
                "UPDATE review_requests SET status='pending_review' WHERE request_id=?",
                (request_id,),
            )
        return "pending_review"

    def list_pending_requests(self):
        """Return outstanding reviewer requests, including their saved assessment."""
        with self._connect() as con:
            rows = con.execute(
                "SELECT request_id, claim_id, status, assessment_json, created_at "
                "FROM review_requests WHERE status='pending_review' "
                "ORDER BY created_at ASC"
            ).fetchall()
        return [
            {
                "request_id": request_id,
                "claim_id": claim_id,
                "status": status,
                "assessment": json.loads(assessment_json),
                "created_at": created_at,
            }
            for request_id, claim_id, status, assessment_json, created_at in rows
        ]

    def list_workflow_tracking(self):
        """Return generated assessments and their review-event history."""
        with self._connect() as con:
            rows = con.execute(
                "SELECT request_id, claim_id, status, assessment_json, created_at "
                "FROM review_requests ORDER BY created_at DESC"
            ).fetchall()
            event_rows = con.execute(
                "SELECT request_id, actor_role, decision, reason, created_at "
                "FROM review_events ORDER BY created_at ASC, event_id ASC"
            ).fetchall()

        events_by_request = {}
        for request_id, actor_role, decision, reason, created_at in event_rows:
            events_by_request.setdefault(request_id, []).append(
                {
                    "actor_role": actor_role,
                    "decision": decision,
                    "reason": reason,
                    "created_at": created_at,
                }
            )

        return [
            {
                "request_id": request_id,
                "claim_id": claim_id,
                "status": status,
                "assessment": json.loads(assessment_json),
                "created_at": created_at,
                "review_events": events_by_request.get(request_id, []),
            }
            for request_id, claim_id, status, assessment_json, created_at in rows
        ]

    def record_decision(self, request_id: str, actor_role: str, decision: str, reason: str | None = None):
        if actor_role != "claims_reviewer":
            raise PermissionError("Only claims reviewers may record review decisions")
        if decision not in {"approve", "override", "request_more_information"}:
            raise ValueError("Unsupported reviewer decision")
        if decision == "override" and not (reason and reason.strip()):
            raise ValueError("An override requires a reason")
        with self._connect() as con:
            exists = con.execute(
                "SELECT 1 FROM review_requests WHERE request_id=?", (request_id,)
            ).fetchone()
            if not exists:
                raise ValueError("Review request does not exist")
            con.execute(
                "INSERT INTO review_events(request_id, actor_role, decision, reason, created_at) VALUES (?, ?, ?, ?, ?)",
                (request_id, actor_role, decision, reason, datetime.now(timezone.utc).isoformat()),
            )
            new_status = {
                "approve": "reviewer_approved",
                "override": "reviewer_overridden",
                "request_more_information": "needs_information",
            }[decision]
            con.execute(
                "UPDATE review_requests SET status=? WHERE request_id=?",
                (new_status, request_id),
            )
