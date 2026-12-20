"""Structured Gemini policy-wording specialist with verified chunk citations."""

import logging

from claimdesk_ai.config.settings import CHAT_MODEL, get_gemini_api_key
from claimdesk_ai.schemas.specialists import PolicySpecialistOutput

logger = logging.getLogger(__name__)


def run_policy_specialist(claim, coverage, passages):
    rows = [row for row in passages if row.get("source_type") == "policy"]
    if not rows:
        return {"status": "needs_review", "summary": "No policy excerpts were retrieved; manual review is required.",
                "findings": ["No automated policy interpretation was produced."], "citations": [],
                "recommendation": "needs_review_manually", "requires_human_verification": True}
    try:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_google_genai import ChatGoogleGenerativeAI

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a policy wording specialist. Interpret only supplied deterministic coverage facts "
             "and policy excerpts. Do not approve, reject, or settle claims. Return structured output and cite only "
             "the supplied policy chunk IDs. Explain unresolved policy interpretation and exclusions in the findings. "
             "Choose recommendation from these exact codes: Policy_was_Not_active when the policy "
             "was inactive on the incident date; Coverage_not_covered_under_policy when the "
             "damage is not covered; needs_review_manually when coverage, exclusions, or facts are uncertain; "
             "and no_issue only when the policy was active, coverage is established, and no policy concern remains. "
             "If multiple concerns exist, report the inactive policy first and explain all concerns in findings. "
             "Do not contradict supplied coverage facts. "
             "All results require human verification."),
            ("human", "Claim: {claim}\nCoverage facts: {coverage}\nPolicy excerpts: {context}\n"
             "Allowed citation IDs: {allowed_ids}\n{citation_feedback}"),
        ])
        model = ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0, timeout=30, retries=1,
                                      google_api_key=get_gemini_api_key())
        chain = prompt | model.with_structured_output(PolicySpecialistOutput)
        valid = {row["chunk_id"] for row in rows}
        inputs = {"claim": claim, "coverage": coverage,
                  "context": "\n".join(f"[{row['chunk_id']}] {row['text']}" for row in rows),
                  "allowed_ids": ", ".join(sorted(valid)), "citation_feedback": ""}
        for attempt in range(2):
            output = chain.invoke(inputs)
            invalid = set(output.citations) - valid
            if output.citations and not invalid:
                break
            if attempt == 0:
                inputs["citation_feedback"] = (
                    "Your previous citations were missing or invalid. Return at least one citation, "
                    "using exact IDs from the allowed citation IDs above."
                )
        invalid = set(output.citations) - valid
        citations = list(dict.fromkeys(item for item in output.citations if item in valid))
        findings = list(output.findings)
        unverified = bool(invalid) or not citations
        if unverified:
            logger.warning("Policy specialist returned missing or invalid citations after retry")
            findings.append("Policy citations could not be verified; reviewer verification is required.")
        return {"status": "needs_review" if unverified else "completed", "summary": output.summary,
                "findings": findings, "citations": citations,
                "recommendation": "needs_review_manually" if unverified else output.recommendation,
                "requires_human_verification": True}
    except Exception as exc:
        logger.warning("Policy specialist analysis failed (%s)", type(exc).__name__)
        return {"status": "needs_review", "summary": "Automated policy analysis is unavailable; manual review is required.",
                "findings": ["Deterministic coverage facts are retained; no model conclusion is available."],
                "citations": [],
                "recommendation": "needs_review_manually", "requires_human_verification": True}
