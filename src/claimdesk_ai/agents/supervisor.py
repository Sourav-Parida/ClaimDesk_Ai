"""LLM-assisted supervisor with a deterministic safety floor."""

from pydantic import BaseModel, Field


class SupervisorDecision(BaseModel):
    specialists: list[str] = Field(default_factory=lambda: ["policy", "evidence"])
    rationale: str = ""


def select_specialists(state):
    """Ask Gemini to route, but always retain both mandatory specialist checks."""
    try:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_google_genai import ChatGoogleGenerativeAI
        from claimdesk_ai.config.settings import CHAT_MODEL, get_gemini_api_key

        prompt = ChatPromptTemplate.from_messages([
            ("system", "Route claim analyses only. Never approve or reject. Both policy and evidence "
            "specialists are mandatory for every claim. Return a structured SupervisorDecision."),
            ("human", "Claim: {claim}\nCoverage pre-check: {policy}"),
        ])
        model = ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0, timeout=30, retries=1,
                                    google_api_key=get_gemini_api_key())
        decision = (prompt | model.with_structured_output(SupervisorDecision)).invoke(
            {"claim": state.get("claim", {}), "policy": state.get("policy", {})})
        selected = set(decision.specialists)
        rationale = decision.rationale
    except Exception:
        selected = set()
        rationale = "Supervisor unavailable; mandatory specialist checks were selected."
    selected.update({"policy", "evidence"})
    return {"specialists": sorted(selected), "rationale": rationale}
