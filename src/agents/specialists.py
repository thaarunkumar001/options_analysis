"""Instantiations of individual specialist agents with custom model routing."""
from typing import Dict, Any
from .llm_client import LLMClient
from .prompts import (
    TECHNICAL_ANALYST_SYSTEM,
    OPTIONS_ANALYST_SYSTEM,
    MARKET_REGIME_SYSTEM,
    BULL_RESEARCHER_SYSTEM,
    BEAR_RESEARCHER_SYSTEM,
    TRADER_PROPOSAL_SYSTEM,
    RISK_MANAGER_SYSTEM
)
from .schemas import (
    AnalystReport,
    ResearchDebateReport,
    TraderProposal,
    RiskManagerReview
)


class SpecialistAgents:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run_technical_analyst(self, feature_data: Dict[str, Any]) -> AnalystReport:
        user_prompt = f"Technical Indicators Snapshot:\n{feature_data}"
        report = self.llm.call_structured(
            TECHNICAL_ANALYST_SYSTEM, user_prompt, AnalystReport, model_name=self.llm.model_analyst
        )
        report.agent_name = "Technical Analyst"
        return report

    def run_options_analyst(self, option_chain_summary: Dict[str, Any]) -> AnalystReport:
        user_prompt = f"Options Chain & Derivatives Data:\n{option_chain_summary}"
        report = self.llm.call_structured(
            OPTIONS_ANALYST_SYSTEM, user_prompt, AnalystReport, model_name=self.llm.model_analyst
        )
        report.agent_name = "Options Analyst"
        return report

    def run_regime_analyst(self, market_data: Dict[str, Any]) -> AnalystReport:
        user_prompt = f"Session Price Structure & High/Low Data:\n{market_data}"
        report = self.llm.call_structured(
            MARKET_REGIME_SYSTEM, user_prompt, AnalystReport, model_name=self.llm.model_analyst
        )
        report.agent_name = "Market Regime Analyst"
        return report

    def run_bull_researcher(self, analyst_reports: list) -> ResearchDebateReport:
        user_prompt = f"Analyst Findings:\n{analyst_reports}"
        report = self.llm.call_structured(
            BULL_RESEARCHER_SYSTEM, user_prompt, ResearchDebateReport, model_name=self.llm.model_researcher
        )
        report.role = "BULL_RESEARCHER"
        return report

    def run_bear_researcher(self, analyst_reports: list) -> ResearchDebateReport:
        user_prompt = f"Analyst Findings:\n{analyst_reports}"
        report = self.llm.call_structured(
            BEAR_RESEARCHER_SYSTEM, user_prompt, ResearchDebateReport, model_name=self.llm.model_researcher
        )
        report.role = "BEAR_RESEARCHER"
        return report

    def run_trader_agent(self, context: Dict[str, Any]) -> TraderProposal:
        user_prompt = f"Synthesize Analysts & Researchers to propose an action:\n{context}"
        return self.llm.call_structured(
            TRADER_PROPOSAL_SYSTEM, user_prompt, TraderProposal, model_name=self.llm.model_trader
        )

    def run_risk_manager(self, proposal: TraderProposal, market_state: Dict[str, Any]) -> RiskManagerReview:
        user_prompt = f"Proposal:\n{proposal.model_dump()}\n\nMarket State:\n{market_state}"
        return self.llm.call_structured(
            RISK_MANAGER_SYSTEM, user_prompt, RiskManagerReview, model_name=self.llm.model_trader
        )
