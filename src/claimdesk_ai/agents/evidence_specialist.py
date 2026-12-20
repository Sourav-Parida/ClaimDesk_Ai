"""Structured Gemini evidence specialist that preserves deterministic evidence facts."""

from claimdesk_ai.config.settings import CHAT_MODEL, get_gemini_api_key
from claimdesk_ai.schemas.specialists import EvidenceSpecialistOutput


def run_evidence_specialist(claim, evidence_facts, passages):
    rows = [row for row in passages if row.get("source_type") == "sop"]
    if not rows:
        return {"status": "needs_review", "summary": "No procedure excerpts were retrieved; manual review is required.",
                "findings": ["Deterministic required/present/missing evidence facts are retained."], "citations": [],
                "recommendation": "needs_review_manually", "requires_human_verification": True}
    try:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_google_genai import ChatGoogleGenerativeAI

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are an evidence specialist. Explain evidence handling from supplied SOP excerpts. "
             "Required, present, and missing evidence facts are authoritative; do not change them. Do not label "
             "anyone fraudulent and do not make claim decisions. Cite only supplied SOP chunk IDs. "
             "Explain evidence sufficiency and compliance concerns in the findings. Choose recommendation from "
             "these exact codes: needs_more_information when evidence is missing or additional information is needed; "
             "needs_review_manually when sufficiency is uncertain or cannot be verified; no_issue only when the supplied "
             "evidence is sufficient and no evidence concern remains. Do not invent missing items. "
             "All results require human verification."),
            ("human", "Claim: {claim}\nDeterministic evidence facts: {facts}\nProcedure excerpts: {context}"),
        ])
        model = ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0, timeout=30, retries=1,
                                      google_api_key=get_gemini_api_key())
        chain = prompt | model.with_structured_output(EvidenceSpecialistOutput)
        output = chain.invoke({"claim": claim, "facts": evidence_facts,
            "context": "\n".join(f"[{row['chunk_id']}] {row['text']}" for row in rows)})
        valid = {row["chunk_id"] for row in rows}
        citations = list(dict.fromkeys(item for item in output.citations if item in valid))
        findings = list(output.findings)
        invalid = set(output.citations) - valid
        unverified = bool(invalid) or not citations
        if unverified:
            findings.append("An unverified citation was omitted; reviewer verification is required.")
        return {"status": "needs_review" if unverified else "completed", "summary": output.summary,
                "findings": findings, "citations": citations,
                "recommendation": "needs_review_manually" if unverified else output.recommendation,
                "requires_human_verification": True}
    except Exception:
        return {"status": "needs_review", "summary": "Automated evidence analysis is unavailable; manual review is required.",
                "findings": ["Deterministic evidence facts are retained; no model conclusion is available."],
                "citations": [],
                "recommendation": "needs_review_manually", "requires_human_verification": True}
