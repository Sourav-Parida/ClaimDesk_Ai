"""Structured Gemini evidence specialist that preserves deterministic evidence facts."""

import logging

from claimdesk_ai.config.settings import CHAT_MODEL, get_gemini_api_key
from claimdesk_ai.schemas.specialists import EvidenceSpecialistOutput

logger = logging.getLogger(__name__)


def run_evidence_specialist(claim, evidence_facts, passages):
    rows = [row for row in passages if row.get("source_type") == "sop"]
    if not rows:
        return {"status": "needs_review", "summary": "No procedure excerpts were retrieved; manual review is required.",
                "findings": ["Deterministic required/present/missing evidence facts are retained."], "citations": [],
                "recommendation": "needs_review_manually", "recommendation_reason": "SOP excerpts are unavailable.",
                "requires_human_verification": True}
    try:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_google_genai import ChatGoogleGenerativeAI

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are an evidence specialist. Explain evidence handling from supplied SOP excerpts. "
             "Required, present, and missing evidence facts are authoritative; do not change them. Do not label "
             "anyone fraudulent and do not make claim decisions. Cite only supplied SOP chunk IDs. "
             "Compare the available claim evidence with the supplied SOP requirements and identify any additional "
             "information or verification a reviewer should consider. The evidence record lists what is recorded, "
             "not proof that a document is absent or that a photograph is adequate; do not invent facts. "
             "If an item is not listed as present or missing, say it is not recorded and should be verified; "
             "do not claim it was not provided or is missing. Respect conditional SOP wording such as 'where available'. "
             "Return needs_more_information when the SOP indicates additional evidence may be needed, "
             "needs_review_manually when sufficiency cannot be determined, or no_issue only when no additional "
             "evidence concern is identified. Explain the recommendation briefly and cite supplied SOP IDs. "
             "All results require human verification."),
            ("human", "Claim: {claim}\nRecorded evidence facts: {facts}\nProcedure excerpts: {context}\n"
             "Allowed citation IDs: {allowed_ids}\n{citation_feedback}"),
        ])
        model = ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0, timeout=30, retries=1,
                                      google_api_key=get_gemini_api_key())
        chain = prompt | model.with_structured_output(EvidenceSpecialistOutput)
        valid = {row["chunk_id"] for row in rows}
        inputs = {"claim": claim, "facts": evidence_facts,
                  "context": "\n".join(f"[{row['chunk_id']}] {row['text']}" for row in rows),
                  "allowed_ids": ", ".join(sorted(valid)), "citation_feedback": ""}
        for attempt in range(2):
            output = chain.invoke(inputs)
            invalid = set(output.citations) - valid
            if output.citations and not invalid:
                break
            if attempt == 0:
                inputs["citation_feedback"] = (
                    "Your previous citations were missing or invalid. Return at least one citation "
                    "using exact IDs from the allowed citation IDs above."
                )
        citations = list(dict.fromkeys(item for item in output.citations if item in valid))
        findings = list(output.findings)
        invalid = set(output.citations) - valid
        unverified = bool(invalid) or not citations
        if unverified:
            findings.append("SOP citations could not be verified; reviewer verification is required.")
        return {"status": "needs_review" if unverified else "completed", "summary": output.summary,
                "findings": findings, "citations": citations,
                "recommendation": "needs_review_manually" if unverified else output.recommendation,
                "recommendation_reason": "SOP citations could not be verified." if unverified else output.recommendation_reason,
                "requires_human_verification": True}
    except Exception as exc:
        logger.warning("Evidence specialist analysis failed (%s)", type(exc).__name__)
        return {"status": "needs_review", "summary": "Automated evidence analysis is unavailable; manual review is required.",
                "findings": ["Deterministic evidence facts are retained; no model conclusion is available."],
                "citations": [],
                "recommendation": "needs_review_manually", "recommendation_reason": "Automated evidence analysis unavailable.",
                "requires_human_verification": True}
