"""NSE Nifty Multi-Agent Research System - Streamlit Dashboard.
RESEARCH ONLY: No automated order execution. The human trader makes all decisions manually.
"""
import streamlit as st
import pandas as pd
import json

from src.data.yfinance_provider import YFinanceProvider
from src.graph.pipeline import ResearchGraphPipeline
from src.storage.db import save_signal, get_recent_signals
from src.agents.llm_client import LLMClient

st.set_page_config(
    page_title="NSE Nifty AI Research Terminal",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling for Modern Financial Terminal Look
st.markdown("""
<style>
    .metric-card {
        background-color: #131722;
        border: 1px solid #2a2e39;
        border-radius: 8px;
        padding: 15px;
        color: #d1d4dc;
    }
    .stButton>button {
        background: linear-gradient(90deg, #1e53e5 0%, #0070f3 100%);
        color: white;
        font-weight: 600;
        border-radius: 6px;
        height: 48px;
        border: none;
    }
    .trade-box {
        border-radius: 10px;
        padding: 20px;
        margin-bottom: 25px;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar: System Controls & Engine Status
with st.sidebar:
    st.header("⚙️ Engine Configuration")
    llm_client = LLMClient()
    
    if llm_client.is_configured():
        st.success(f"🟢 **Models Configured & Active**")
        st.caption(f"• Analysts: `{llm_client.model_analyst}`\n• Researchers: `{llm_client.model_researcher}`\n• Trader/Risk: `{llm_client.model_trader}`")
    else:
        st.warning("🟠 **Safe Fallback Active**\nAdd `GOOGLE_API_KEY` to `.env` to enable multi-agent debate.")
    
    st.markdown("---")
    st.subheader("Data Provider")
    st.info("📡 **Feed:** Yahoo Finance (`^NSEI`)\n⏱️ **Interval:** 5-minute candles\n🛡️ **Execution:** Read-only (Blocked)")
    
    st.markdown("---")
    st.caption("🛡️ **Safety Guardrail:** Automated order placement is permanently disabled. Human verification is required for all trade execution.")

# Main Header
st.title("⚡ NSE Nifty Options Research Terminal")
st.caption("Multi-Agent Intelligence Network for NIFTY 50 Intraday Structure & Probability Analysis")

# Top Metrics Row
top_col1, top_col2, top_col3, top_col4 = st.columns(4)
with top_col1:
    st.metric("Primary Instrument", "NIFTY 50", "^NSEI")
with top_col2:
    st.metric("Strategy Focus", "Intraday Options", "Momentum & Reversal")
with top_col3:
    st.metric("Multi-Agent Consensus", "Parallel Graph", "3 Analysts + 2 Researchers")
with top_col4:
    st.metric("Risk Governance", "Deterministic ATR", "Hard Pass/Fail Rules")

st.markdown("---")

# Main Action Button with Live Progress Bar
run_col, _ = st.columns([2, 1])
with run_col:
    trigger_analysis = st.button("🚀 Analyze Latest Nifty 5m Candle & Generate Setup", use_container_width=True)

if trigger_analysis:
    progress_bar = st.progress(0)
    status_text = st.empty()

    def update_progress(pct, msg):
        progress_bar.progress(pct)
        status_text.markdown(f"⏳ **Step [{pct}%]:** *{msg}*")

    pipeline = ResearchGraphPipeline(llm_client=llm_client)
    state = pipeline.run("NIFTY", "^NSEI", progress_callback=update_progress)
    st.session_state["latest_state"] = state
    save_signal(state.model_dump())

    progress_bar.progress(100)
    status_text.success("✅ Multi-agent synthesis and risk verification complete!")

# Render Active Output
if "latest_state" in st.session_state:
    state = st.session_state["latest_state"]
    q = state.quote
    f = state.features
    levels = state.calculated_levels

    st.markdown("<br>", unsafe_allow_html=True)
    
    # 1. Main Action Decision Banner
    if state.final_decision == "BUY_CE":
        box_bg = "rgba(14, 203, 129, 0.12)"
        box_border = "#0ecb81"
        badge_text = "🟢 BUY CALL (CE) SETUP IDENTIFIED"
    elif state.final_decision == "BUY_PE":
        box_bg = "rgba(246, 70, 93, 0.12)"
        box_border = "#f6465d"
        badge_text = "🔴 BUY PUT (PE) SETUP IDENTIFIED"
    else:
        box_bg = "rgba(140, 150, 165, 0.12)"
        box_border = "#8c96a5"
        badge_text = "⚪ NO TRADE / RISK REJECTED"

    st.markdown(f"""
        <div class="trade-box" style="background-color: {box_bg}; border: 2px solid {box_border};">
            <h2 style="color: {box_border}; margin: 0;">{badge_text}</h2>
            <p style="margin: 6px 0 0 0; color: #cbd5e1; font-size: 0.95rem;">
                <b>Index Snapshot:</b> {f.close if f else 'N/A'} | 
                <b>Feed Timestamp:</b> {q.data_timestamp if q else 'N/A'} | 
                <b>Data Quality:</b> <code>{q.quality.value if q else 'N/A'}</code>
            </p>
        </div>
    """, unsafe_allow_html=True)

    if state.warnings:
        for w in state.warnings:
            st.warning(f"⚠️ {w}")

    # 2. Execution Levels Card
    st.subheader("🎯 Deterministic Risk & Execution Plan")
    if levels and levels.is_valid:
        lvl1, lvl2, lvl3, lvl4 = st.columns(4)
        lvl1.metric("Recommended Entry Zone", f"{levels.entry_low} - {levels.entry_high}")
        lvl2.metric("Stop Loss (Strict)", f"{levels.stop_loss}", delta=f"-{round(abs(f.close - levels.stop_loss), 1)} pts")
        lvl3.metric("Target 1 (1.5 R:R)", f"{levels.target_1}", delta=f"+{round(abs(levels.target_1 - f.close), 1)} pts")
        lvl4.metric("Target 2 (2.5 R:R)", f"{levels.target_2}", delta=f"+{round(abs(levels.target_2 - f.close), 1)} pts")
    else:
        st.info("No actionable levels displayed. Automated risk algorithms withheld trade coordinates.")

    st.markdown("##### 📋 Core Summary & Decision Rules:")
    for r in state.summary_reasons:
        st.markdown(f"- {r}")

    # 3. Technical Indicator Grid
    st.markdown("---")
    st.subheader("📊 5-Minute Technical Indicators")
    if f:
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("VWAP", f.vwap or "N/A", delta=f"{round(f.close - f.vwap, 1)} pts" if f.vwap else None)
        m2.metric("Supertrend", f"{f.supertrend}", f"{f.supertrend_direction}")
        m3.metric("RSI (14)", f.rsi_14 or "N/A")
        m4.metric("ATR (14)", f"{f.atr_14} pts" if f.atr_14 else "N/A")
        m5.metric("Fast EMAs (9 / 21)", f"{f.ema_9} / {f.ema_21}")
        m6.metric("Trend EMA (50)", f.ema_50 or "N/A")

    # 4. Multi-Agent Deliberation Workspace
    st.markdown("---")
    st.subheader("🧠 Multi-Agent Analysis Workspace")
    tab_agents, tab_risk = st.tabs(["Specialist Analysts (Parallel)", "🛡️ Independent Risk Officer"])

    with tab_agents:
        cols = st.columns(len(state.analyst_reports)) if state.analyst_reports else [st]
        for i, a in enumerate(state.analyst_reports):
            with cols[i]:
                st.markdown(f"#### {a.agent_name}")
                st.write(f"**Bias:** `{a.bias}` | **Confidence:** `{int(a.confidence*100)}%`")
                st.markdown("**Observations:**")
                for obs in a.key_observations:
                    st.caption(f"• {obs}")
                if a.risks_or_uncertainties:
                    st.markdown("**Risks:**")
                    for u in a.risks_or_uncertainties:
                        st.caption(f"• {u}")

    with tab_risk:
        if state.risk_review:
            st.markdown(f"### Governance Verdict: `{state.risk_review.verdict}`")
            st.write(f"**Reviewer Remarks:** {state.risk_review.comments}")
            if state.risk_review.checks_failed:
                st.error("Failed Criteria:")
                for cf in state.risk_review.checks_failed:
                    st.write(f"❌ {cf}")

# 5. History Table
st.markdown("---")
st.subheader("📜 Historical Research Signals (SQLite)")
recent_signals = get_recent_signals(limit=15)
if recent_signals:
    history_df = pd.DataFrame(recent_signals)[
        ["id", "timestamp", "symbol", "decision", "price", "entry_low", "entry_high", "stop_loss", "target_1", "reward_to_risk", "data_quality"]
    ]
    st.dataframe(history_df, use_container_width=True)
else:
    st.info("No history yet. Trigger an analysis above to populate.")
