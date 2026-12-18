"""Public local demo UI for chat, claim-officer, and claim-reviewer workflows."""

import ast
import html
import json
import os
from datetime import datetime
from uuid import uuid4

import requests
import streamlit as st

st.set_page_config(page_title="KnowledgeHub", layout="wide")
st.title("KnowledgeHub")
api = os.getenv("KNOWLEDGEHUB_API_URL", "http://127.0.0.1:8000")


def request(method, path, **options):
    try:
        response = requests.request(method, api + path, timeout=300, **options)
        if not response.ok:
            st.error(response.text)
            st.stop()
        return response.json()
    except requests.RequestException as error:
        st.error(f"Cannot reach the API. Check the server and try again. ({error})")
        st.stop()


def format_timestamp(value):
    """Format stored ISO timestamps as dd-Mon-yyyy HH:MM:SS (24-hour time)."""
    if not value:
        return "—"
    try:
        normalized = value.replace("Z", "+00:00") if isinstance(value, str) else value
        return datetime.fromisoformat(normalized).strftime("%d-%b-%Y %H:%M:%S")
    except (TypeError, ValueError):
        return str(value)


def show_claim_details(claim):
    """Render a claim record as readable fields instead of a JSON dump."""
    if not claim:
        return
    st.markdown("#### Claim details")
    details = [
        ("Claim ID", claim.get("claim_id")),
        ("Status", claim.get("claim_status", claim.get("status"))),
        ("Policy number", claim.get("policy_number")),
        ("Incident date", claim.get("incident_date")),
        ("Vehicle type", claim.get("vehicle_type")),
        ("Damage type", claim.get("damage_type")),
        ("Severity", claim.get("severity")),
        ("Estimated damage", claim.get("estimated_damage_amount")),
        ("Assigned team", claim.get("assigned_team")),
    ]
    left, right = st.columns(2)
    for index, (label, value) in enumerate(details):
        if value is not None:
            with (left if index % 2 == 0 else right):
                st.write(f"**{label}:** {str(value).replace('_', ' ').title() if label == 'Status' else value}")
    if claim.get("reported_description"):
        st.markdown("**Incident description**")
        st.write(claim["reported_description"])
    for field, label in (("evidence_present", "Evidence available"),
                        ("evidence_missing", "Evidence still needed"),
                        ("evidence_files", "Uploaded files")):
        values = claim.get(field) or []
        st.markdown(f"**{label}:** " + (", ".join(map(str, values)) if values else "None"))


def show_assessment(report):
    """Display the preliminary workflow assessment in labeled sections."""
    if not report:
        return
    st.markdown("#### Preliminary assessment")
    recommendation = report.get("recommendation")
    if recommendation:
        st.info(f"Recommendation: {str(recommendation).replace('_', ' ').title()}")
    if report.get("summary"):
        st.markdown("**Summary**")
        st.write(report["summary"])

    policy = report.get("policy") or {}
    evidence = report.get("evidence") or {}
    estimate = report.get("estimate") or {}
    policy_col, evidence_col = st.columns(2)
    with policy_col:
        with st.container(border=True):
            st.markdown("**Policy review**")
            if policy.get("coverage"):
                st.write(f"Coverage: {str(policy['coverage']).replace('_', ' ').title()}")
            if policy.get("reason"):
                st.write(policy["reason"])
            if policy.get("clauses"):
                st.caption("Applicable clauses: " + ", ".join(map(str, policy["clauses"])))
            if policy.get("citations"):
                st.caption("Policy references: " + ", ".join(map(str, policy["citations"])))
    with evidence_col:
        with st.container(border=True):
            st.markdown("**Evidence review**")
            st.write("Available: " + (", ".join(map(str, evidence.get("present", []))) or "None listed"))
            st.write("Missing: " + (", ".join(map(str, evidence.get("missing", []))) or "None listed"))
            if evidence.get("next_step"):
                st.write(f"Next step: {evidence['next_step']}")
            if evidence.get("citations"):
                st.caption("Process references: " + ", ".join(map(str, evidence["citations"])))
    with st.container(border=True):
        st.markdown("**Repair estimate**")
        if estimate.get("ok") is False:
            st.warning(estimate.get("message", estimate.get("error_code", "Estimate unavailable.")))
        else:
            currency = estimate.get("currency", "INR")

            def money(value):
                return f"{currency} {float(value):,.2f}" if isinstance(value, (int, float)) else "—"

            line_items = estimate.get("line_items") or []
            labor = next((item for item in line_items if item.get("item") == "labour"), None)
            adjustment = next((item for item in line_items
                               if str(item.get("item", "")).startswith("severity adjustment")), None)
            tax_item = next((item for item in line_items if item.get("item") == "tax"), None)
            parts = [item for item in line_items
                     if item is not labor and item is not adjustment and item is not tax_item]

            st.markdown("**Itemized breakdown**")
            if parts:
                with st.container(border=True):
                    st.markdown("**Parts and materials**")
                    for item in parts:
                        label = str(item.get("item", "Part")).replace("_", " ").title()
                        label_col, amount_col = st.columns([5, 1])
                        label_col.write(label)
                        amount_col.markdown(f"**{money(item.get('amount'))}**")
                    st.divider()
                    subtotal_col, subtotal_amount = st.columns([5, 1])
                    subtotal_col.markdown("**Parts subtotal**")
                    subtotal_amount.markdown(f"**{money(estimate.get('parts_total'))}**")

            if labor:
                hours = labor.get("hours")
                rate = labor.get("rate_per_hour")
                detail = (f"{hours:g} hours × {money(rate)} / hour"
                          if isinstance(hours, (int, float)) and isinstance(rate, (int, float))
                          else "Labor charge")
                with st.container(border=True):
                    labor_col, amount_col = st.columns([5, 1])
                    labor_col.markdown("**Labor**")
                    labor_col.caption(detail)
                    amount_col.markdown(f"**{money(labor.get('amount'))}**")

            if adjustment or tax_item:
                with st.container(border=True):
                    if adjustment:
                        detail = (f"Severity multiplier: ×{adjustment['multiplier']:g}"
                                  if isinstance(adjustment.get("multiplier"), (int, float)) else "")
                        label_col, amount_col = st.columns([5, 1])
                        label_col.markdown(f"**{str(adjustment['item']).replace('_', ' ').title()}**")
                        if detail:
                            label_col.caption(detail)
                        amount_col.markdown(f"**{money(adjustment.get('amount'))}**")
                    if tax_item:
                        tax_rate = tax_item.get("rate")
                        detail = f"Rate: {tax_rate:.0%}" if isinstance(tax_rate, (int, float)) else ""
                        label_col, amount_col = st.columns([5, 1])
                        label_col.markdown("**Tax**")
                        if detail:
                            label_col.caption(detail)
                        amount_col.markdown(f"**{money(tax_item.get('amount'))}**")

            with st.container(border=True):
                total_col, total_amount = st.columns([3, 1])
                total_col.markdown("### Indicative total")
                total_col.caption("Preliminary estimate for human review")
                total_amount.markdown(f"## {money(estimate.get('total'))}")
            if estimate.get("assumptions"):
                st.caption(estimate["assumptions"])
    if report.get("uncertainty"):
        st.caption(report["uncertainty"])


def show_response(answer):
    """Display assistant responses as readable text, including JSON-shaped replies."""
    value = answer
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].removesuffix("```").strip()
        for parser in (json.loads, ast.literal_eval):
            try:
                value = parser(text)
                break
            except (ValueError, SyntaxError, TypeError):
                value = answer

    if isinstance(value, dict):
        for key in ("answer", "response", "message", "summary", "text", "content"):
            if key in value and value[key] not in (None, ""):
                show_response(value[key])
                return
        for key, item in value.items():
            if key in {"tool_results", "tool_calls", "metadata", "usage"}:
                continue
            label = str(key).replace("_", " ").title()
            if isinstance(item, (dict, list)):
                st.markdown(f"**{label}**")
                show_response(item)
            else:
                st.markdown(f"**{label}:** {item}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and item.get("text"):
                show_response(item["text"])
            elif isinstance(item, dict):
                show_response(item)
            else:
                st.markdown(f"- {item}")
    else:
        st.markdown(str(value))


def show_tools_used(tool_results):
    """Show only the names of tools called, not their raw outputs."""
    names = list(dict.fromkeys(
        str(item.get("tool_name", "Claim tool")).replace("_", " ").title()
        for item in (tool_results or [])
    ))
    if names:
        with st.expander("Tools used"):
            for name in names:
                st.markdown(f"- {name}")


def show_workflow_tracking(events, current_stage=None):
    """Render the current workflow stage and recorded audit events."""
    st.markdown("#### Claim workflow tracking")
    current_stage = current_stage or "not_started"
    stage_label = str(current_stage).replace("_", " ").title()
    st.info(f"**Current stage:** {stage_label}")
    if not events:
        st.info("No workflow steps have been recorded yet.")
        return

    rows = []
    for event in events:
        event_name = event.get("event", "")
        node = event.get("node")
        status = "Done"
        if event_name == "review_required":
            node = node or "human_review"
            status = "Waiting for reviewer"
        elif event_name == "failed":
            status = "Failed"
        elif event_name == "completed":
            node = node or "human_review"
        rows.append({
            "Node called": str(node or event_name).replace("_", " ").title(),
            "Step": str(event_name).replace("_", " ").title(),
            "Status": status,
            "Time": format_timestamp(event.get("timestamp")),
            "Duration (ms)": event.get("duration_ms", ""),
        })
    st.dataframe(rows, hide_index=True, width="stretch")


def show_claim_tracking_panel(cases, key_prefix):
    """Show aggregate processing states and audit access, without claim details."""
    if not cases:
        st.info("No claim records are available yet.")
        return

    labels = {
        "report_generated": "Reports ready",
        "awaiting_reviewer": "Awaiting reviewer",
        "approved_for_progression": "Approved",
        "recommendation_rejected": "Rejected",
        "needs_information": "Need more evidence",
        "failed": "Failed",
    }
    counts = {key: sum(item.get("status") == key for item in cases) for key in labels}
    columns = st.columns(3)
    for index, (status, label) in enumerate(labels.items()):
        columns[index % len(columns)].metric(label, counts[status])

    stage_counts = {}
    for item in cases:
        stage = item.get("current_stage", "unknown")
        stage_counts[stage] = stage_counts.get(stage, 0) + 1
    st.markdown("**Claims by current workflow stage**")
    st.dataframe([{"Stage": stage.replace("_", " ").title(), "Claims": count}
                  for stage, count in sorted(stage_counts.items())],
                 hide_index=True, width="stretch")

    rows = [{
        "Claim ID": item["claim_id"],
        "Status": labels.get(item.get("status"), str(item.get("status", "unknown")).replace("_", " ").title()),
        "Current stage": str(item.get("current_stage", "unknown")).replace("_", " ").title(),
        "Reviewed": format_timestamp(item.get("reviewed_at")),
    } for item in cases]
    st.dataframe(rows, hide_index=True, width="stretch")
    option_labels = {
        item["review_id"]: f"{item['claim_id']} — {labels.get(item.get('status'), item.get('status', 'Unknown'))}"
        for item in cases
    }
    selected_id = st.selectbox("Select a claim to inspect workflow steps", list(option_labels),
                               format_func=option_labels.get, key=f"{key_prefix}_workflow_selection")
    selected = next(item for item in cases if item["review_id"] == selected_id)
    show_workflow_tracking(selected.get("audit", []), selected.get("current_stage"))


main_section = st.sidebar.radio(
    "Main navigation",
    ["Chat Bot", "Claim Officer", "Claim Reviewer"],
    label_visibility="collapsed",
)

if main_section == "Chat Bot":
    st.subheader("Chat Bot")
    rag_tab, claim_agent_tab = st.tabs(["RAG Chat Bot", "Claim Agent"])

    for messages_key in ("rag_chat_messages", "claim_agent_messages"):
        if messages_key not in st.session_state:
            st.session_state[messages_key] = []
    if "rag_chat_session_id" not in st.session_state:
        st.session_state.rag_chat_session_id = uuid4().hex

    def render_chat_history(messages):
        for message in messages:
            with st.chat_message(message["role"]):
                show_response(message["content"])
                for citation in message.get("citations", []):
                    st.caption(f"{citation['source']} | page {citation['page']}")
                if message.get("tool_results"):
                    show_tools_used(message["tool_results"])

    with rag_tab:
        render_chat_history(st.session_state.rag_chat_messages)
        rag_question = st.chat_input("Ask a question about your documents", key="rag_chat_input")
        if rag_question:
            st.session_state.rag_chat_messages.append({"role": "user", "content": rag_question})
            with st.chat_message("user"):
                st.write(rag_question)
            with st.chat_message("assistant"):
                with st.spinner("Searching documents and generating an answer..."):
                    result = request("POST", "/conversation", json={
                        "question": rag_question, "mode": "hybrid",
                        "session_id": st.session_state.rag_chat_session_id,
                    })
                show_response(result["answer"])
            st.session_state.rag_chat_messages.append({
                "role": "assistant", "content": result["answer"],
                "citations": result.get("citations", []), "tool_results": [],
            })
            st.rerun()
        if st.button("Clear RAG conversation", key="clear_rag_conversation"):
            st.session_state.rag_chat_messages = []
            st.session_state.rag_chat_session_id = uuid4().hex
            st.rerun()

    with claim_agent_tab:
        render_chat_history(st.session_state.claim_agent_messages)
        claim_question = st.chat_input("Ask about a claim, coverage, or estimate", key="claim_agent_chat_input")
        if claim_question:
            st.session_state.claim_agent_messages.append({"role": "user", "content": claim_question})
            with st.chat_message("user"):
                st.write(claim_question)
            with st.chat_message("assistant"):
                with st.spinner("Checking claim information and preparing an answer..."):
                    result = request("POST", "/claims/assistant", json={"question": claim_question})
                show_response(result.get("answer", "No answer was returned."))
            st.session_state.claim_agent_messages.append({
                "role": "assistant",
                "content": result.get("answer", "No answer was returned."),
                "citations": [], "tool_results": result.get("tool_results", []),
            })
            st.rerun()
        if st.button("Clear Claim Agent conversation", key="clear_claim_agent_conversation"):
            st.session_state.claim_agent_messages = []
            st.rerun()

elif main_section == "Claim Officer":
    generate_tab, reports_tab, tracking_tab = st.tabs(
        ["Generate Report", "Generated Reports", "Track Claims"]
    )

    with generate_tab:
        st.subheader("Generate a Preliminary Report")
        with st.form("claim_availability_lookup"):
            claim_id_input = st.text_input("Claim ID", placeholder="CLM-1001")
            check_claim = st.form_submit_button("Check claim availability", type="primary")
        if check_claim:
            claim_id = claim_id_input.strip().upper()
            claim = request("GET", f"/claims/{claim_id}")
            st.session_state.claim_officer_claim = claim
            st.session_state.claim_officer_claim_id = claim_id
            st.session_state.claim_officer_report = None
            st.session_state.last_claim_id = claim_id

        claim = st.session_state.get("claim_officer_claim")
        claim_id = st.session_state.get("claim_officer_claim_id")
        if claim and claim_id:
            st.success(f"Claim {claim_id} is available")
            show_claim_details(claim)
            if st.button("Generate preliminary report", type="primary"):
                with st.spinner("Generating and saving the preliminary report..."):
                    result = request(
                        "POST", f"/claims/{claim_id}/preliminary-assessment",
                        headers={"Idempotency-Key": uuid4().hex},
                    )
                st.session_state.claim_officer_report = result
                st.session_state.claim_tracking_cases = request("GET", "/reviews/cases")
                st.session_state.generated_reports = request("GET", "/reviews/generated-reports")
                st.success("Preliminary report saved. Select it in Generated Reports to send it for review.")
                st.rerun()
            if st.session_state.get("claim_officer_report"):
                show_assessment(st.session_state.claim_officer_report.get("report"))

    with reports_tab:
        st.subheader("Generated Reports")
        st.caption("Select a saved report to inspect it and submit it to the reviewer queue.")
        if st.button("Refresh generated reports", key="refresh_generated_reports") or "generated_reports" not in st.session_state:
            st.session_state.generated_reports = request("GET", "/reviews/generated-reports")
        generated = st.session_state.generated_reports
        if not generated:
            st.info("No preliminary reports have been generated yet.")
        else:
            report_labels = {
                item["review_id"]: f"{item['claim_id']} — {str(item['status']).replace('_', ' ').title()}"
                for item in generated
            }
            selected_report_id = st.selectbox("Select generated report", list(report_labels),
                format_func=report_labels.get, key="officer_generated_report_selection")
            selected_report = next(item for item in generated if item["review_id"] == selected_report_id)
            st.write(f"**Claim:** {selected_report['claim_id']}  ·  **Status:** "
                     f"{str(selected_report['status']).replace('_', ' ').title()}")
            show_assessment(selected_report.get("report"))
            if selected_report.get("status") == "report_generated":
                if st.button("Apply for review", type="primary", key=f"apply-{selected_report_id}"):
                    with st.spinner("Sending report to the reviewer queue..."):
                        request("POST", f"/reviews/{selected_report_id}/submit")
                    st.session_state.generated_reports = request("GET", "/reviews/generated-reports")
                    st.session_state.claim_tracking_cases = request("GET", "/reviews/cases")
                    st.session_state.shared_claim_cases = st.session_state.claim_tracking_cases
                    st.success("Report submitted. It is now waiting at the human-review stage.")
                    st.rerun()
            elif selected_report.get("status") in {"review_required", "awaiting_reviewer"}:
                st.info("This report is in the reviewer queue.")

    with tracking_tab:
        st.subheader("Claim Processing Overview")
        st.caption("See how many claims are at each status, then inspect the audit history for one record.")
        if st.button("Refresh claim records", key="officer_refresh_claims") or "claim_tracking_cases" not in st.session_state:
            st.session_state.claim_tracking_cases = request("GET", "/reviews/cases")
        show_claim_tracking_panel(st.session_state.claim_tracking_cases, "officer")

else:
    queue_tab, reviewer_audit_tab = st.tabs(["Review Queue", "Track Claims"])
    with queue_tab:
        st.subheader("Claims Awaiting Review")
        st.caption("Reports appear here after the officer submits them from Generated Reports.")
        if st.button("Refresh review queue", key="reviewer_refresh_queue") or "shared_claim_cases" not in st.session_state:
            st.session_state.shared_claim_cases = request("GET", "/reviews/cases")
        pending = [item for item in st.session_state.shared_claim_cases
                   if item.get("status") == "awaiting_reviewer"]
        if not pending:
            st.info("No claims are currently waiting for review.")
        else:
            labels = {
                item["review_id"]: f"{item['claim_id']} — {item['review_id'][:8]}"
                for item in pending
            }
            review_id = st.selectbox("Select claim to review", list(labels), format_func=labels.get)
            selected = next(item for item in pending if item["review_id"] == review_id)
            show_claim_details(selected.get("claim") or {})
            show_assessment(selected.get("report"))
            for file_index, evidence in enumerate(request("GET", f"/claims/{selected['claim_id']}/evidence")):
                response = requests.get(api + evidence["download_url"], timeout=60)
                if response.ok:
                    st.download_button(
                        f"Download evidence: {evidence['filename']}", response.content,
                        file_name=evidence["filename"], key=f"evidence-{review_id}-{file_index}",
                    )
            with st.form(f"decision-{review_id}"):
                reviewer_name = st.text_input("Reviewer name", value="Reviewer", key=f"reviewer-{review_id}")
                remarks = st.text_area("Reviewer remarks (required)", key=f"remarks-{review_id}")
                approve_col, reject_col, evidence_col = st.columns(3)
                with approve_col:
                    approve_decision = st.form_submit_button(
                        "Approve", type="primary", key=f"approve-{review_id}"
                    )
                with reject_col:
                    reject_decision = st.form_submit_button(
                        "Reject", key=f"reject-{review_id}"
                    )
                with evidence_col:
                    request_evidence_decision = st.form_submit_button(
                        "Need more evidence", key=f"more-evidence-{review_id}"
                    )
            action = None
            if approve_decision:
                action = "approve"
            elif reject_decision:
                action = "reject"
            elif request_evidence_decision:
                action = "request_more_information"
            if action:
                if not remarks.strip():
                    st.error("Enter reviewer remarks before recording the decision.")
                else:
                    request("POST", f"/reviews/{review_id}/decision", json={
                        "action": action, "reviewer_name": reviewer_name, "reason": remarks,
                    })
                    st.session_state.shared_claim_cases = request("GET", "/reviews/cases")
                    decision_label = {
                        "approve": "approved",
                        "reject": "rejected",
                        "request_more_information": "returned for more evidence",
                    }[action]
                    st.success(f"Claim {selected['claim_id']} {decision_label}.")
                    st.rerun()

    with reviewer_audit_tab:
        st.subheader("Claim Processing Overview")
        if st.button("Refresh all claim records", key="reviewer_refresh_cases") or "shared_claim_cases" not in st.session_state:
            st.session_state.shared_claim_cases = request("GET", "/reviews/cases")
        show_claim_tracking_panel(st.session_state.shared_claim_cases, "reviewer")

if st.sidebar.button("Check service health"):
    st.sidebar.json(request("GET", "/health"))
