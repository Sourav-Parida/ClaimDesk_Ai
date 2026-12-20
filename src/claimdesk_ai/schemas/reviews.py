from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ReviewDecision(BaseModel):
    decision: Literal["approve", "reject", "request_more_information"]
    reason: str = ""
    missing_items: list[str] = Field(default_factory=list)
    sanctioned_amount: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_decision(self):
        if self.decision in {"approve", "reject"} and not self.reason.strip():
            raise ValueError("Reviewer remarks are required")
        if self.sanctioned_amount is not None and self.decision != "approve":
            raise ValueError("Sanctioned amount is allowed only for approval")
        return self
