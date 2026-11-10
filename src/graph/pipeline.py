"""LangGraph workflow definition for the research pipeline.
Supports Multimodal Chart & Option Chain Ingestion and Staged Zerodha Connectivity.
"""
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel, Field

from ..data.yfinance_provider import YFinanceProvider
from ..data.models import Quote, OptionChain, DataQuality
from ..data.vision_parser import VisionOptionParser, ExtractedOptionData
from ..data.vision_chart_parser import VisionChartParser, ExtractedChartData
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
    vision_option_data: Optional[ExtractedOptionData] = None
    vision_chart_data: Optional[ExtractedChartData] = None
    features: Optional[FeatureSnapshot] = None
    analyst_reports: List[AnalystReport] = Field(default_factory=list)
    trader_proposal: Optional[TraderProposal] = None
    risk_review: Optional[RiskManagerReview] = None
    calculated_levels: Optional[CalculatedLevels] = None
    final_decision: str = "NO_TRADE"
    summary_reasons: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    simulation_mode: bool = False
    executed_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ResearchGraphPipeline:
    def __init__(self, data_provider=None, llm_client: LLMClient = None):
        self.provider = data_provider or YFinanceProvider()
        self.llm = llm_client or LLMClient()
        self.agents = SpecialistAgents(self.llm)
        self.vision_parser = VisionOptionParser(self.llm)
        self.chart_parser = VisionChartParser(self.llm)

    def run(
        self,
        symbol: str = "NIFTY",
        ticker: str = "^NSEI",
        chart_bytes: Optional[bytes] = None,
        chart_mime: str = "image/png",
        options_bytes: Optional[bytes] = None,
        options_mime: str = "image/png",
        simulation_mode: bool = False,
        progress_callback=None
    ) -> ResearchState:
        state = ResearchState(symbol=symbol, ticker=ticker, simulation_mode=simulation_mode)

        # 1. Chart / Technicals Ingestion
        if chart_bytes:
            if progress_callback:
                progress_callback(15, "Reading live 5-minute chart via Gemini Vision...")
            state.vision_chart_data = self.chart_parser.parse_chart(chart_bytes, chart_mime)
            vc = state.vision_chart_data

            # Build synthetic live feature snapshot directly from your real-time chart screenshot
            current_p = vc.current_price or 25000.0
            atr_pts = vc.estimated_atr_pts or 25.0
            state.features = FeatureSnapshot(
                timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S IST"),
                close=current_p,
                vwap=round(current_p - 15.0 if vc.vwap_relation == "ABOVE" else current_p + 15.0, 1),
                supertrend=round(current_p - 25.0 if vc.supertrend_status == "BULLISH" else current_p + 25.0, 1),
                supertrend_direction=vc.supertrend_status or "BULLISH",
                rsi_14=vc.rsi_estimated or (60.0 if vc.trend_bias == "BULLISH" else 40.0),
                atr_14=atr_pts,
                day_high=vc.recent_swing_high or (current_p + 40.0),
                day_low=vc.recent_swing_low or (current_p - 40.0)
            )
            # Create live simulated quote
            state.quote = Quote(
                symbol=symbol,
                price=current_p,
                retrieved_at=datetime.now(timezone.utc),
                source="Live Chart Screenshot",
                quality=DataQuality.GOOD
            )
        else:
            # Fallback to provider (yfinance / Zerodha)
            if progress_callback:
                progress_callback(15, "Fetching candles from data provider...")
            state.quote = self.provider.get_index_quote(ticker)
            if state.quote.warnings:
                state.warnings.extend(state.quote.warnings)
            df = self.provider.get_ohlcv(ticker, "5m", "5d")
            state.features = calculate_features(df)

        if not state.features:
            state.final_decision = "NO_TRADE"
            state.summary_reasons.append("Technical data unavailable.")
            return state

        # 2. Options Data (Screenshot Vision OR Provider fallback)
        if progress_callback:
            progress_callback(35, "Inspecting Option Chain derivatives...")

        if options_bytes:
            if progress_callback:
                progress_callback(40, "Reading Option Chain screenshot via Gemini Vision...")
            state.vision_option_data = self.vision_parser.parse_screenshot(options_bytes, options_mime)
            options_payload = {
                "source": "Option Chain Screenshot",
                "detected": state.vision_option_data.detected,
                "spot_price": state.vision_option_data.spot_price,
                "pcr": state.vision_option_data.pcr,
                "atm_strike": state.vision_option_data.atm_strike,
                "call_oi_build_up": state.vision_option_data.call_oi_build_up_strikes,
                "put_oi_build_up": state.vision_option_data.put_oi_build_up_strikes,
                "options_bias": state.vision_option_data.bias,
                "key_takeaway": state.vision_option_data.key_takeaway
            }
        else:
            expiries = self.provider.get_expiries(ticker)
            first_expiry = expiries[0] if expiries else "UNAVAILABLE"
            state.option_chain = self.provider.get_option_chain(ticker, first_expiry)
            options_payload = {
                "source": "Yahoo Finance (Default)",
                "expiry": first_expiry,
                "contracts_count": len(state.option_chain.contracts),
                "warnings": state.option_chain.warnings
            }

        # 3. Dispatch Parallel Analysts
        if progress_callback:
            progress_callback(60, "Running specialist analyst team...")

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

        # 4. Trader Agent Synthesis
        if progress_callback:
            progress_callback(80, "Trader synthesizing chart & options confluence...")
        serialized_analysts = [
            {
                "agent": r.agent_name,
                "bias": r.bias,
                "confidence": r.confidence,
                "observations": r.key_observations[:2]
            }
            for r in state.analyst_reports
        ]
        trader_context = {
            "close": state.features.close,
            "vwap": state.features.vwap,
            "supertrend": state.features.supertrend_direction,
            "rsi": state.features.rsi_14,
            "analysts": serialized_analysts,
            "options_bias": options_payload.get("options_bias") or options_payload.get("source"),
            "chart_action": state.vision_chart_data.price_action_summary if state.vision_chart_data else "Calculated"
        }
        state.trader_proposal = self.agents.run_trader_agent(trader_context)

        # 5. Risk Officer Review
        if progress_callback:
            progress_callback(90, "Risk Officer auditing setup and risk-to-reward...")
        is_live_screenshot = bool(chart_bytes)
        market_state = {
            "data_quality": "GOOD" if (is_live_screenshot or simulation_mode) else state.quote.quality.value,
            "simulation_mode": simulation_mode or is_live_screenshot,
            "quote_warnings": state.quote.warnings
        }
        state.risk_review = self.agents.run_risk_manager(state.trader_proposal, market_state)

        # 6. Hard Deterministic Signal Validator
        proposed_dir = state.trader_proposal.proposed_action
        is_stale_blocked = (not is_live_screenshot) and (state.quote.quality in (DataQuality.STALE, DataQuality.INVALID)) and (not simulation_mode)

        if is_stale_blocked:
            state.final_decision = "NO_TRADE"
            state.summary_reasons.append("Data is STALE. Upload a live chart screenshot or enable Simulation Mode.")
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
