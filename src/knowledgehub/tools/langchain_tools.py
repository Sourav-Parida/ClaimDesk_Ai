"""LangChain @tool adapters for deterministic claims services and retrieval."""
from knowledgehub.tools.claims_tools import ClaimsTools
from knowledgehub.retrieval.rag import RAGService


def build_langchain_tools(role: str):
    """Build role-scoped LangChain tools with validated, narrow interfaces."""
    if role not in {"claims_officer", "claims_reviewer"}:
        raise PermissionError("A recognised internal role is required")

    try:
        from langchain_core.tools import tool
    except ImportError as exc:
        raise RuntimeError("Install langchain-core to expose LangChain tools") from exc

    services = ClaimsTools()
    rag = RAGService()

    @tool
    def get_claim_details(claim_id: str) -> dict:
        """Retrieve one authoritative structured claim record by claim ID."""
        return services.get_claim_details(claim_id).model_dump(mode="json")

    @tool
    def lookup_policy_coverage(
        policy_number: str, incident_date: str, damage_type: str
    ) -> dict:
        """Apply deterministic training coverage rules to a policy and incident."""
        return services.lookup_policy_coverage(
            policy_number, incident_date, damage_type
        ).model_dump(mode="json")

    @tool
    def calculate_repair_estimate(
        damage_type: str, vehicle_type: str, severity: str, claim_id: str | None = None
    ) -> dict:
        """Calculate an indicative repair estimate from the approved training rate card."""
        return services.calculate_repair_estimate(
            damage_type, vehicle_type, severity, claim_id
        ).model_dump(mode="json")

    @tool
    def search_knowledge(question: str, top_k: int = 6) -> list[dict]:
        """Retrieve authorised policy and procedure excerpts with source metadata."""
        documents = rag.retrieve(question, role=role, top_k=top_k, strategy="hybrid")
        return [
            {"page_content": doc.page_content, "metadata": doc.metadata}
            for doc in documents
        ]

    return [
        get_claim_details,
        lookup_policy_coverage,
        calculate_repair_estimate,
        search_knowledge,
    ]
