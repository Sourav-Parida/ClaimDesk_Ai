"""Streamlit workspaces for claims officers, reviewers, and RAG chat."""
from __future__ import annotations

import os
from datetime import datetime
from uuid import uuid4
from urllib.parse import quote

import httpx
import streamlit as st


st.set_page_config(page_title="Claims Assessment", page_icon="📋", layout="wide")

# Small, light styling: smaller headings and metrics, less bold text.
st.markdown(
    """
    <style>
    h1 {font-size: 1.5rem !important; font-weight: 600 !important;}
    h2, h3 {font-size: 1.1rem !important; font-weight: 600 !important;}
    [data-testid="stMetricValue"] {font-size: 1.05rem;}
    [data-testid="stMetricLabel"] {font-size: 0.8rem;}
    .block-container {padding-top: 2rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

API_BASE_URL = os.getenv("CLAIMS_API_URL", "http://127.0.0.1:8000").rstrip("/")
ROLE_LABELS = {
    "claims_officer": "Claims Officer",
    "claims_reviewer": "Claims Reviewer",
}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def format_timestamp(value: str | None) -> str:
    """Format ISO timestamps as dd-Mon-yyyy, HH:MM:ss (24-hour clock)."""
    if not value:
        return "—"
    try:
        timestamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return str(value)
    return (
        f"{timestamp.day:02d}-{MONTHS[timestamp.month - 1]}-{timestamp.year:04d}, "
        f"{timestamp.hour:02d}:{timestamp.minute:02d}:{timestamp.second:02d}"
    )


def tracking_status_label(record: dict) -> str:
    """Show the report lifecycle separately from the assessment recommendation."""
    status = record.get("status")
    if status == "assessment_generated":
        return "Report ready to submit for human review"
    if status == "pending_review":
        return "Ready for human review"
    return str(status or "Unknown").replace("_", " ").title()


def label(key) -> str:
    """Turn a data key like 'policy_number' into 'Policy number'."""
    return str(key).replace("_", " ").capitalize()


def data_lines(value, level: int = 0) -> list[str]:
    """Convert dicts/lists into readable markdown bullet lines (no JSON)."""
    pad = "    " * level
    lines = []
    if isinstance(value, dict):
        for key, item in value.items():
            if item in (None, "", [], {}):
                continue
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}- {label(key)}")
                lines += data_lines(item, level + 1)
            else:
                lines.append(f"{pad}- {label(key)}: {item}")
    elif isinstance(value, list):
        for number, item in enumerate(value, start=1):
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}- Item {number}")
                lines += data_lines(item, level + 1)
            else:
                lines.append(f"{pad}- {item}")
    else:
        lines.append(f"{pad}- {value}")
    return lines


def show_data(value):
    """Display any structured data as a clean bullet list."""
    text = "\n".join(data_lines(value)).replace("$", "\\$")
    st.markdown(text or "_No details available._")


def gateway_role() -> str | None:
    """Get the role forwarded by the trusted proxy, if present."""
    try:
        role = st.context.headers.get("X-Authenticated-Role")
    except Exception:
        role = None
    if role and role not in ROLE_LABELS:
        raise ValueError("The gateway supplied an unrecognised role.")
    return role


def api_request(method: str, path: str, **kwargs):
    headers = {"X-Authenticated-Role": st.session_state.active_role}
    headers.update(kwargs.pop("headers", {}))
    try:
        response = httpx.request(
            method,
            f"{API_BASE_URL}{path}",
            headers=headers,
            timeout=300.0,
            **kwargs,
        )
    except httpx.HTTPError as exc:
        raise RuntimeError(
            f"Could not connect to the claims API at {API_BASE_URL}. "
            "Start FastAPI and check CLAIMS_API_URL."
        ) from exc
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    if response.is_error:
        detail = payload.get("detail", "Request failed")
        if isinstance(detail, dict):
            detail = detail.get("message", str(detail))
        raise RuntimeError(str(detail))
    return payload


def authenticated_user_id() -> str:
    """Read identity from the trusted proxy; use a shared local dev identity otherwise."""
    try:
        user_id = st.context.headers.get("X-Authenticated-User-ID")
    except Exception:
        user_id = None
    if user_id:
        return user_id
    if os.getenv("CLAIMS_ENV", "local").lower() in {"local", "development"}:
        return "local-development-user"
    raise RuntimeError("Trusted authentication gateway did not provide a user ID.")


def show_assessment(result: dict, request_id: str | None = None, nested: bool = False):
    """Show an assessment. Set nested=True when already inside an expander."""
    status_col, action_col = st.columns(2)
    status_col.metric(
        "Workflow status",
        str(result.get("workflow_status", "pending")).replace("_", " ").title(),
    )
    action_col.metric(
        "Recommended next action",
        str(result.get("recommended_next_action", "review")).replace("_", " ").title(),
    )
    if request_id:
        st.caption(f"Review request: {request_id}")
    if result.get("rationale"):
        st.write(result["rationale"])
    for key, title in (
        ("coverage", "Coverage assessment"),
        ("evidence_facts", "Evidence checklist"),
        ("estimate", "Indicative repair estimate"),
        ("policy_finding", "Policy specialist findings"),
        ("evidence_finding", "Evidence specialist findings"),
    ):
        if result.get(key):
            if nested:
                st.caption(title)
                show_data(result[key])
            else:
                with st.expander(title):
                    show_data(result[key])


def officer_page():
    st.title("Claims Officer Workspace")
    st.caption("Look up a claim and prepare a preliminary assessment for reviewer handoff.")
    with st.form("officer_claim_lookup"):
        claim_id = st.text_input("Claim ID", placeholder="e.g. CLM-1001")
        load_claim = st.form_submit_button("Load claim", type="primary")

    if load_claim:
        st.session_state.pop("officer_claim", None)
        st.session_state.pop("officer_assessment", None)
        st.session_state.pop("officer_assessment_sent", None)
        if not claim_id.strip():
            st.warning("Enter a claim ID to continue.")
        else:
            try:
                with st.spinner("Loading claim details..."):
                    st.session_state.officer_claim = api_request(
                        "GET", f"/claims/{quote(claim_id.strip(), safe='')}"
                    )
            except RuntimeError as exc:
                st.error(str(exc))

    claim = st.session_state.get("officer_claim")
    if not claim:
        return

    st.divider()
    st.subheader("Claim overview")
    left, right = st.columns(2)
    left.metric("Claim reference", claim.get("claim_id", "—"))
    right.metric("Claim status", str(claim.get("claim_status", "—")).replace("_", " ").title())
    show_data(
        {
            "Policy number": claim.get("policy_number"),
            "Incident date": claim.get("incident_date"),
            "Damage type": claim.get("damage_type"),
            "Vehicle": claim.get("vehicle_type"),
            "Severity": claim.get("severity"),
            "Reported description": claim.get("reported_description"),
        }
    )

    run_col, send_col, _ = st.columns([1, 1, 3])
    if run_col.button("Run assessment", type="primary"):
        try:
            with st.spinner("Running assessment..."):
                st.session_state.officer_assessment = api_request(
                    "POST", f"/claims/{quote(claim['claim_id'], safe='')}/assessment"
                )
                st.session_state.officer_assessment_sent = False
        except RuntimeError as exc:
            st.error(str(exc))

    assessment = st.session_state.get("officer_assessment")
    already_sent = st.session_state.get("officer_assessment_sent", False)
    if send_col.button("Send for review", disabled=not assessment or already_sent):
        request_id = assessment.get("request_id")
        try:
            with st.spinner("Sending assessment to the reviewer queue..."):
                api_request(
                    "POST",
                    f"/claims/{quote(claim['claim_id'], safe='')}/assessment/"
                    f"{quote(request_id, safe='')}/send-for-review",
                )
            st.session_state.officer_assessment_sent = True
            st.session_state.pop("pending_reviews", None)
            st.session_state.pop("workflow_tracking", None)
            st.rerun()
        except RuntimeError as exc:
            st.error(str(exc))

    if assessment:
        st.divider()
        st.subheader("Assessment summary")
        if already_sent:
            st.success("Assessment sent to the reviewer queue.")
        else:
            st.info("Assessment generated. Send it for reviewer review when ready.")
        show_assessment(assessment.get("assessment", {}), assessment.get("request_id"))


def reviewer_page():
    st.title("Claims Reviewer Workspace")
    st.caption("Review pending assessments and record a reviewer decision.")

    if st.button("Refresh pending review queue") or "pending_reviews" not in st.session_state:
        try:
            with st.spinner("Loading pending reviews..."):
                st.session_state.pending_reviews = api_request("GET", "/reviews/pending")
        except RuntimeError as exc:
            st.error(str(exc))
            return

    reviews = st.session_state.get("pending_reviews", [])
    if not reviews:
        st.success("No pending review requests.")
        return

    request_ids = [item["request_id"] for item in reviews]
    selected_id = st.selectbox(
        "Pending assessment",
        request_ids,
        format_func=lambda value: next(
            f"{item['claim_id']} - {value}" for item in reviews if item["request_id"] == value
        ),
    )
    selected = next(item for item in reviews if item["request_id"] == selected_id)
    st.caption(f"Submitted: {format_timestamp(selected.get('created_at'))}")
    st.subheader(f"Assessment for {selected['claim_id']}")
    show_assessment(selected.get("assessment", {}), selected_id)

    if st.session_state.get("reviewed_request_id") == selected_id:
        st.success("Decision recorded. Refresh the queue to see current pending items.")
        return

    st.divider()
    with st.form("review_decision"):
        decision = st.selectbox(
            "Reviewer decision",
            ("request_more_information", "approve", "override"),
            format_func=lambda value: value.replace("_", " ").title(),
        )
        reason = st.text_area("Reason (required for override)", disabled=decision != "override")
        submit = st.form_submit_button("Record decision", type="primary")

    if submit:
        if decision == "override" and not reason.strip():
            st.warning("Provide a reason before recording an override.")
            return
        try:
            with st.spinner("Recording reviewer decision..."):
                api_request(
                    "POST",
                    f"/reviews/{quote(selected_id, safe='')}/decision",
                    json={"decision": decision, "reason": reason.strip() or None},
                )
            st.session_state.reviewed_request_id = selected_id
            st.session_state.pop("pending_reviews", None)
            st.session_state.pop("workflow_tracking", None)
            st.rerun()
        except RuntimeError as exc:
            st.error(str(exc))


def stage_icon(status: str) -> str:
    """Small status icon for the workflow stage list."""
    if status == "Complete":
        return "✅"
    if status == "Awaiting reviewer":
        return "⏳"
    return "⚪"


def workflow_tracking_page():
    st.title("Workflow Tracking")
    st.caption("Track generated assessments, workflow progress, and reviewer decisions.")

    if st.button("Refresh workflow tracking") or "workflow_tracking" not in st.session_state:
        try:
            with st.spinner("Loading workflow history..."):
                st.session_state.workflow_tracking = api_request("GET", "/workflow/tracking")
        except RuntimeError as exc:
            st.error(str(exc))
            return

    records = st.session_state.get("workflow_tracking", [])
    if not records:
        st.info("No generated assessment reports are available yet.")
        return

    st.subheader("Assessment history")
    st.table(
        [
            {
                "Claim": item["claim_id"],
                "Request": item["request_id"],
                "Status": tracking_status_label(item),
                "Report generated": format_timestamp(item.get("created_at")),
            }
            for item in records
        ]
    )

    selected_id = st.selectbox(
        "Inspect workflow",
        [item["request_id"] for item in records],
        format_func=lambda request_id: next(
            f"{item['claim_id']} - {request_id}"
            for item in records
            if item["request_id"] == request_id
        ),
    )
    selected = next(item for item in records if item["request_id"] == selected_id)
    assessment = selected.get("assessment", {})
    st.subheader(f"Workflow for {selected['claim_id']}")
    st.caption(f"Current status: {tracking_status_label(selected)}")

    event_history = selected.get("review_events", [])
    human_review_status = (
        "Complete"
        if event_history
        else "Awaiting reviewer"
        if selected["status"] == "pending_review"
        else "Not submitted"
        if selected["status"] == "assessment_generated"
        else "Not recorded"
    )
    stages = (
        ("Claim lookup", "Complete" if "claim" in assessment else "Not recorded"),
        ("Deterministic assessment", "Complete" if "coverage" in assessment else "Not recorded"),
        ("Supervisor routing", "Complete" if "supervisor_decision" in assessment else "Not recorded"),
        ("Policy specialist", "Complete" if "policy_finding" in assessment else "Not recorded"),
        ("Evidence specialist", "Complete" if "evidence_finding" in assessment else "Not recorded"),
        ("Assessment coordinator", "Complete" if "workflow_status" in assessment else "Not recorded"),
        ("Human review", human_review_status),
    )
    for stage, status in stages:
        st.markdown(f"{stage_icon(status)} {stage} · {status}")

    if event_history:
        st.subheader("Reviewer decision history")
        st.table(
            [
                {
                    "Decision": event["decision"].replace("_", " ").title(),
                    "Recorded at": format_timestamp(event.get("created_at")),
                    "Reason": event.get("reason") or "—",
                }
                for event in event_history
            ]
        )
    else:
        st.info("This assessment is awaiting a reviewer decision.")

    with st.expander("Generated assessment report"):
        show_assessment(assessment, selected["request_id"], nested=True)


def rag_chat_page():
    st.title("RAG Chat")
    st.caption("Ask questions about authorized policy and claims references.")
    st.info(
        "Answers are grounded in retrieved sources and may abstain when evidence is insufficient. "
        "Historical claims are examples, not policy authority."
    )
    st.session_state.setdefault("rag_chat_session_id", str(uuid4()))
    st.session_state.setdefault("rag_chat_messages", [])

    if st.button("Clear chat", key="clear_rag_chat"):
        try:
            api_request(
                "POST",
                "/chat/clear",
                headers={"X-Authenticated-User-ID": authenticated_user_id()},
                json={"session_id": st.session_state.rag_chat_session_id},
            )
        except RuntimeError as exc:
            st.warning(f"Started a new local chat, but server memory could not be cleared: {exc}")
        st.session_state.rag_chat_session_id = str(uuid4())
        st.session_state.rag_chat_messages = []
        st.rerun()

    for message in st.session_state.rag_chat_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("citations"):
                with st.expander("Sources"):
                    for citation in message["citations"]:
                        title = citation.get("title", citation.get("document_id", "Source"))
                        page = citation.get("page") or "n/a"
                        st.markdown(
                            f"{title} (document `{citation.get('document_id')}`, page {page})"
                        )
                        if citation.get("quoted_text"):
                            st.caption(citation["quoted_text"])

    question = st.chat_input("Ask about a policy, procedure, or claim reference...")
    if not question:
        return

    st.session_state.rag_chat_messages.append({"role": "user", "content": question})
    try:
        with st.spinner("Searching authorized sources and preparing a grounded answer..."):
            response = api_request(
                "POST",
                "/chat",
                headers={"X-Authenticated-User-ID": authenticated_user_id()},
                json={
                    "session_id": st.session_state.rag_chat_session_id,
                    "question": question,
                },
            )
        answer = response.get("answer", "No answer was returned.")
        if response.get("abstained"):
            answer = f"_Insufficient supporting evidence_\n\n{answer}"
        st.session_state.rag_chat_messages.append(
            {
                "role": "assistant",
                "content": answer,
                "citations": response.get("citations", []),
            }
        )
        st.rerun()
    except RuntimeError as exc:
        st.session_state.rag_chat_messages.append(
            {"role": "assistant", "content": f"Chat request failed: {exc}"}
        )
        st.rerun()


st.sidebar.subheader("Claims Assessment")
try:
    trusted_role = gateway_role()
    is_local = os.getenv("CLAIMS_ENV", "local").lower() in {"local", "development"}
    if trusted_role:
        pages = ["RAG Chat", f"{ROLE_LABELS[trusted_role]} Workspace", "Workflow Tracking"]
    elif is_local:
        pages = [
            "RAG Chat",
            "Claims Officer Workspace",
            "Claims Reviewer Workspace",
            "Workflow Tracking",
        ]
    else:
        raise ValueError("Trusted authentication gateway did not provide a role.")

    selected_page = st.sidebar.radio("Page", pages)
    if selected_page == "RAG Chat":
        if trusted_role:
            active_role = trusted_role
        else:
            active_role = st.sidebar.selectbox(
                "Select role",
                options=list(ROLE_LABELS),
                index=list(ROLE_LABELS).index(
                    st.session_state.get("rag_chat_selected_role", "claims_officer")
                ),
                format_func=lambda role: ROLE_LABELS[role],
                key="rag_chat_role_selector",
            )
            st.session_state.rag_chat_selected_role = active_role
    elif selected_page == "Claims Reviewer Workspace":
        active_role = "claims_reviewer"
    elif selected_page == "Workflow Tracking":
        active_role = trusted_role or "claims_officer"
    else:
        active_role = trusted_role or "claims_officer"
    st.session_state.active_role = active_role
except ValueError as exc:
    st.error(str(exc))
    st.stop()

if selected_page == "RAG Chat":
    st.session_state.active_role = active_role
    previous_chat_role = st.session_state.get("rag_chat_active_role")
    if previous_chat_role and previous_chat_role != active_role:
        # Avoid displaying messages from a different access scope in this chat.
        st.session_state.rag_chat_session_id = str(uuid4())
        st.session_state.rag_chat_messages = []
    st.session_state.rag_chat_active_role = active_role
    rag_chat_page()
elif selected_page == "Workflow Tracking":
    workflow_tracking_page()
elif active_role == "claims_officer":
    officer_page()
else:
    reviewer_page()