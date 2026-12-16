"""Typed contracts between agents. LLM output must validate against these or it is discarded."""
from typing import Literal

from pydantic import BaseModel, Field


class VisionResult(BaseModel):
    description: str = ""
    detected_objects: list[str] = Field(default_factory=list)
    visible_text: str = ""
    risk: Literal["Low", "Medium", "High"] = "Low"
    concerns: list[str] = Field(default_factory=list)
    matches_listing: bool = True
    reason: str = ""


class PolicyViolation(BaseModel):
    code: str
    reason: str
    evidence: str = Field("", description="Exact quote from the listing that triggered the policy")


class ComplianceDecision(BaseModel):
    violation: bool
    confidence: int = Field(ge=0, le=100)
    violated_policies: list[PolicyViolation] = Field(default_factory=list)
    summary: str
    seller_guidance: str = ""
