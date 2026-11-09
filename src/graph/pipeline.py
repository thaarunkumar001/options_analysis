"""LangGraph workflow definition for the research pipeline.
Optimized for ultra-fast Intraday Execution: Streamlined direct Analyst-to-Trader flow.
"""
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel, Field

from ..data.yfinance_provider import YFinanceProvider
from ..data.models import Quote, OptionChain, DataQuality
from ..analytics.indicators import calculate_features, FeatureSnapshot
from ..analytics.risk_rules import calculate_trade_levels, CalculatedLevels
from ..agents.llm_client import LLMClient
from ..agents.specialists import SpecialistAgents
from ..agents.schemas import (
    AnalystReport,
    TraderProposal,
    RiskManagerReview
)


class ResearchState(BaseModel):
    symbol: str = "NIFTY"
    ticker: str = "^NSEI"
    quote: Optional[Quote] = None
    option_chain: Optional[OptionChain] = None
    features: Optional[FeatureSnapshot] = None
    analyst_reports: List[AnalystReport] = Field(default_factory=list)
    trader_proposal: Optional[TraderProposal] = None
    risk_review: Optional[RiskManagerReview] = None
    calculated_levels: Optional[CalculatedLevels] = None
    final_decision: str = "NO_TRADE"
    summary_reasons: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    executed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ResearchGraphPipeline:
    def __init__(self, data_provider: YFinanceProvider = None, llm_client: LLMClient = None):
        self.provider = data_provider or YFinanceProvider()
        self.llm = llm_client or LLMClient()
        self.agents = SpecialistAgents(self.llm)

    def run(self, symbol: str = "NIFTY", ticker: str = "^NSEI", progress_callback=None) -> ResearchState:
        state = ResearchState(symbol=symbol, ticker=ticker)

        # 1. Fetch Market Snapshot
        if progress_callback:
            progress_callback(15, "Fetching live market quote & 5-minute candles...")
        state.quote = self.provider.get_index_quote(ticker)
        if state.quote.warnings:
            state.warnings.extend(state.quote.warnings)

        df = self.provider.get_ohlcv(ticker, "5m", "5d")

        # 2. Options Data Check
        if progress_callback:
            progress_callback(30, "Checking options liquidity...")
        expiries = self.provider.get_expiries(ticker)
        first_expiry = expiries[0] if expiries else "UNAVAILABLE"
        state.option_chain = self.provider.get_option_chain(ticker, first_expiry)
        if state.option_chain.warnings:
            state.warnings.extend(state.option_chain.warnings)

        # 3. Deterministic Python Features
        if progress_callback:
            progress_callback(45, "Computing VWAP, EMAs, RSI, ATR, and Supertrend...")
        state.features = calculate_features(df)
        if not state.features:
            state.final_decision = "NO_TRADE"
            state.summary_reasons.append("Insufficient candle history to calculate technical indicators.")
            return state

        # 4. Run Analysts in PARALLEL via ThreadPoolExecutor
        if progress_callback:
            progress_callback(65, "Dispatching parallel analyst team...")

        options_payload = {
            "symbol": symbol,
            "expiry": first_expiry,
            "contracts_count": len(state.option_chain.contracts),
            "warnings": state.option_chain.warnings
        }
        regime_payload = {
            "close": state.features.close,
            "day_high": state.features.day_high,
            "day_low": state.features.day_low,
            "supertrend_direction": state.features.supertrend_direction,
            "atr": state.features.atr_14
        }

        with ThreadPoolExecutor(max_workers=3) as executor:
            fut_tech = executor.submit(self.agents.run_technical_analyst, state.features.model_dump())
            fut_opt = executor.submit(self.agents.run_options_analyst, options_payload)
            fut_regime = executor.submit(self.agents.run_regime_analyst, regime_payload)

            tech_report = fut_tech.result()
            options_report = fut_opt.result()
            regime_report = fut_regime.result()

        state.analyst_reports = [tech_report, options_report, regime_report]

        # 5. Direct Fast Synthesis by Trader Agent (Bull/Bear debate bypassed for speed)
        if progress_callback:
            progress_callback(80, "Trader Agent synthesizing signals directly...")
        serialized_analysts = [r.model_dump() for r in state.analyst_reports]
        trader_context = {
            "features": state.features.model_dump(),
            "analysts": serialized_analysts
        }
        state.trader_proposal = self.agents.run_trader_agent(trader_context)

        # 6. Independent Risk Review
        if progress_callback:
            progress_callback(90, "Risk Officer auditing setup and deterministic bounds...")
        market_state = {
            "data_quality": state.quote.quality.value,
            "quote_warnings": state.quote.warnings
        }
        state.risk_review = self.agents.run_risk_manager(state.trader_proposal, market_state)

        # 7. Hard Deterministic Signal Validator (Python Code Enforcement)
        proposed_dir = state.trader_proposal.proposed_action
        if state.quote.quality in (DataQuality.STALE, DataQuality.INVALID):
            state.final_decision = "NO_TRADE"
            state.summary_reasons.append(f"Data is {state.quote.quality.value}. Actionable trading signals are blocked.")
            state.calculated_levels = calculate_trade_levels("NO_TRADE", state.features)
        elif state.risk_review.verdict != "APPROVED":
            state.final_decision = "NO_TRADE"
            state.summary_reasons.append(f"Risk Officer rejected proposal: {state.risk_review.comments}")
            state.calculated_levels = calculate_trade_levels("NO_TRADE", state.features)
        elif proposed_dir not in ("BUY_CE", "BUY_PE"):
            state.final_decision = "NO_TRADE"
            state.summary_reasons.append("Trader proposed NO_TRADE based on current market evidence.")
            state.calculated_levels = calculate_trade_levels("NO_TRADE", state.features)
        else:
            levels = calculate_trade_levels(proposed_dir, state.features)
            state.calculated_levels = levels
            if levels.is_valid:
                state.final_decision = proposed_dir
                state.summary_reasons.append(state.trader_proposal.rationale_summary)
            else:
                state.final_decision = "NO_TRADE"
                state.summary_reasons.extend(levels.rejection_reasons)

        if progress_callback:
            progress_callback(100, "Analysis complete.")

        return state
