"""Shared Pydantic output schemas for all agent roles."""
from typing import List, Optional
from pydantic import BaseModel, Field


class AnalystReport(BaseModel):
    agent_name: str
    bias: str = Field(description="BULLISH | BEARISH | NEUTRAL | UNCLEAR")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="0.0 to 1.0 confidence score")
    key_observations: List[str] = Field(default_factory=list)
    risks_or_uncertainties: List[str] = Field(default_factory=list)
    missing_data_notes: List[str] = Field(default_factory=list)


class ResearchDebateReport(BaseModel):
    role: str = Field(description="BULL_RESEARCHER | BEAR_RESEARCHER")
    core_thesis: str
    supporting_arguments: List[str] = Field(default_factory=list)
    counter_arguments_to_opposing_view: List[str] = Field(default_factory=list)
    invalidation_criteria: List[str] = Field(default_factory=list)


class TraderProposal(BaseModel):
    proposed_action: str = Field(description="BUY_CE | BUY_PE | NO_TRADE")
    suggested_contract_type: Optional[str] = Field(default="INDEX_ONLY", description="INDEX_ONLY | CE | PE")
    rationale_summary: str
    holding_horizon: str = Field(default="INTRADAY")
    primary_risks: List[str] = Field(default_factory=list)


class RiskManagerReview(BaseModel):
    verdict: str = Field(description="APPROVED | REJECTED | NO_TRADE")
    checks_passed: List[str] = Field(default_factory=list)
    checks_failed: List[str] = Field(default_factory=list)
    comments: str
