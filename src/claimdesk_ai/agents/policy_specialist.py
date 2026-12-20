"""Structured Gemini policy-wording specialist with verified chunk citations."""

from pydantic import BaseModel, Field

from claimdesk_ai.config.settings import CHAT_MODEL, get_gemini_api_key


class PolicySpecialistOutput(BaseModel):
    summary: str
    findings: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list, description="Supplied policy chunk IDs only")


def run_policy_specialist(claim, coverage, passages):
    rows = [row for row in passages if row.get("source_type") == "policy"]
    if not rows:
        return {"status": "needs_review", "summary": "No policy excerpts were retrieved; manual review is required.",
                "findings": ["No automated policy interpretation was produced."], "citations": []}
    try:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_google_genai import ChatGoogleGenerativeAI

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a policy wording specialist. Interpret only supplied deterministic coverage facts "
             "and policy excerpts. Do not approve, reject, or settle claims. Return structured output and cite only "
             "the supplied policy chunk IDs. Require human verification."),
            ("human", "Claim: {claim}\nCoverage facts: {coverage}\nPolicy excerpts: {context}"),
        ])
        model = ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0, timeout=30, retries=1,
                                      google_api_key=get_gemini_api_key())
        chain = prompt | model.with_structured_output(PolicySpecialistOutput)
        output = chain.invoke({"claim": claim, "coverage": coverage,
            "context": "\n".join(f"[{row['chunk_id']}] {row['text']}" for row in rows)})
        valid = {row["chunk_id"] for row in rows}
        citations = list(dict.fromkeys(item for item in output.citations if item in valid))
        findings = list(output.findings)
        invalid = set(output.citations) - valid
        if invalid:
            findings.append("An unverified citation was omitted; reviewer verification is required.")
        return {"status": "needs_review" if invalid else "completed", "summary": output.summary,
                "findings": findings, "citations": citations, "requires_human_verification": True}
    except Exception:
        return {"status": "needs_review", "summary": "Automated policy analysis is unavailable; manual review is required.",
                "findings": ["Deterministic coverage facts are retained; no model conclusion is available."],
                "citations": [], "requires_human_verification": True}
