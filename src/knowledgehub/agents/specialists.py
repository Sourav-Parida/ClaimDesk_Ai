"""LangChain structured-output specialist chains for insurance analysis."""
from knowledgehub.core.exceptions import ConfigurationError
from knowledgehub.domain.models import Citation, SpecialistFinding
from knowledgehub.retrieval.gemini_client import get_chat_model, with_gemini_retry
from knowledgehub.retrieval.rag import format_documents
from knowledgehub.retrieval.schemas import SpecialistOutput


def build_policy_specialist_chain():
    """Create a policy specialist as ChatPromptTemplate | structured Gemini."""
    try:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.runnables import RunnableLambda
    except ImportError as exc:
        raise ConfigurationError(
            "Install langchain-core to build specialist chains",
            error_code="SPECIALIST_DEPENDENCY_MISSING",
        ) from exc

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are the policy wording specialist for an internal motor claims "
                "assessment workflow. Analyse only the supplied policy excerpts and "
                "deterministic coverage facts. Historical claim records are examples, "
                "not binding policy rules. Never approve, reject or settle a claim. "
                "Return SpecialistOutput with specialist='policy'. Citations must "
                "identify only supplied document IDs, pages and exact short quotations.",
            ),
            (
                "human",
                "Claim facts:\n{claim}\n\nDeterministic coverage result:\n{coverage}"
                "\n\nRetrieved policy context:\n{context}",
            ),
        ]
    )
    primary = with_gemini_retry(
        prompt | get_chat_model(temperature=0.0).with_structured_output(SpecialistOutput)
    )
    fallback = RunnableLambda(
        lambda _: SpecialistOutput(
            specialist="policy",
            status="needs_review",
            summary="Automated policy analysis is unavailable; manual reviewer analysis is required.",
            findings=["No automated policy conclusion has been produced."],
            citations=[],
        )
    )
    return primary.with_fallbacks([fallback])


def build_evidence_specialist_chain():
    """Create an evidence specialist using a typed LangChain output schema."""
    try:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.runnables import RunnableLambda
    except ImportError as exc:
        raise ConfigurationError(
            "Install langchain-core to build specialist chains",
            error_code="SPECIALIST_DEPENDENCY_MISSING",
        ) from exc

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are the evidence specialist for an internal motor claims workflow. "
                "Use SOP and guideline excerpts to explain evidence handling. The "
                "deterministic required/present/missing lists are authoritative; do not "
                "change them. Do not label a claimant or case fraudulent. Return "
                "SpecialistOutput with specialist='evidence'. Cite only supplied "
                "document IDs, pages and exact short quotations.",
            ),
            (
                "human",
                "Claim facts:\n{claim}\n\nDeterministic evidence status:\n{evidence}"
                "\n\nRetrieved procedure context:\n{context}",
            ),
        ]
    )
    primary = with_gemini_retry(
        prompt | get_chat_model(temperature=0.0).with_structured_output(SpecialistOutput)
    )
    fallback = RunnableLambda(
        lambda _: SpecialistOutput(
            specialist="evidence",
            status="needs_review",
            summary="Automated evidence analysis is unavailable; manual reviewer analysis is required.",
            findings=["The deterministic evidence list is retained; no automated interpretation was produced."],
            citations=[],
        )
    )
    return primary.with_fallbacks([fallback])


def _to_domain_finding(output: SpecialistOutput, documents, expected_specialist: str):
    if output.specialist != expected_specialist:
        raise ValueError(
            f"Expected {expected_specialist} specialist output, received {output.specialist}"
        )
    citations = []
    findings = list(output.findings)
    for reference in output.citations:
        candidates = [
            document for document in documents
            if str(document.metadata.get("document_id")) == reference.document_id
            and (reference.page is None or document.metadata.get("page") == reference.page)
        ]
        matching = next(
            (document for document in candidates
             if reference.quote.casefold() in document.page_content.casefold()),
            None,
        )
        if matching is None:
            findings.append(
                f"An unverified citation was returned for {reference.document_id}; human verification is required."
            )
            continue
        metadata = matching.metadata
        citations.append(
            Citation(
                document_id=reference.document_id,
                title=metadata.get("title", "Untitled"),
                source_type=metadata["source_type"],
                chunk_id=metadata.get("chunk_id", "unknown"),
                page=metadata.get("page"),
                section=metadata.get("section"),
                quoted_text=reference.quote,
            )
        )
    status = output.status
    if output.citations and len(citations) != len(output.citations):
        status = "needs_review"
    return SpecialistFinding(
        specialist=expected_specialist,
        status=status,
        summary=output.summary,
        findings=findings,
        citations=citations,
    )


def run_policy_specialist(claim: dict, coverage: dict, documents):
    if not documents:
        return SpecialistFinding(
            specialist="policy",
            status="needs_review",
            summary="No authorised policy excerpts were retrieved; manual review is required.",
            findings=["Automated policy analysis was not completed."],
            citations=[],
        )
    chain = build_policy_specialist_chain()
    output = chain.invoke(
        {
            "claim": claim,
            "coverage": coverage,
            "context": format_documents(documents),
        },

    )
    return _to_domain_finding(output, documents, "policy")


def run_evidence_specialist(claim: dict, evidence: dict, documents):
    if not documents:
        return SpecialistFinding(
            specialist="evidence",
            status="needs_review",
            summary="No authorised procedure excerpts were retrieved; manual review is required.",
            findings=["Deterministic required/present/missing evidence facts are retained."],
            citations=[],
        )
    chain = build_evidence_specialist_chain()
    output = chain.invoke(
        {
            "claim": claim,
            "evidence": evidence,
            "context": format_documents(documents),
        },

    )
    return _to_domain_finding(output, documents, "evidence")
