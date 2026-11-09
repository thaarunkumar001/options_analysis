# GEMINI.md --- NSE Intraday Options Multi-Agent Research System

## 1. Project mission

Build a research and signal-generation application inspired by the
multi-agent workflow in
`https://github.com/tauricresearch/tradingagents`, adapted for Indian
index options.

The application must analyse NSE index markets and produce transparent,
reviewable trade ideas. It must **never place, modify, or cancel
orders**. The human user makes every trading decision and places any
order manually outside this application.

This is an experimental research tool, not a guaranteed-profit system or
financial advice.

## 2. Non-negotiable safety and development rules

### Trading safety

-   Do not implement broker order placement, order modification, order
    cancellation, auto-trading, or unattended execution.
-   Do not add `place_order`, `modify_order`, `cancel_order`,
    `submit_order`, or equivalent functions, wrappers, routes, tools, or
    agent capabilities.
-   Do not give any agent broker credentials or execution tools.
-   Do not add a hidden execution path, browser automation, or a
    confirmation button that submits an order.
-   The dashboard may display a proposed contract, side, entry zone,
    stop-loss, target, rationale, invalidation conditions, and data
    timestamp. It must clearly label these as research signals requiring
    human review.
-   Use `NO TRADE` whenever evidence is insufficient, stale,
    conflicting, illiquid, or fails configured risk rules.
-   Never fabricate prices, option-chain values, OI, IV, Greeks,
    timestamps, or data availability.
-   Every displayed market value must carry its source and timestamp
    where available.
-   If Yahoo Finance data is delayed, missing, stale, or inconsistent,
    show a visible warning and block a fresh actionable-looking signal.
    Do not silently reuse stale values.
-   Do not describe model confidence as a probability of profit unless
    it has been statistically calibrated on suitable out-of-sample data.

### Development and computer-use restrictions

-   First inspect the existing repository, files, architecture, and
    configuration. Do not overwrite working files without understanding
    them.
-   Do not install packages, update dependencies, run shell commands,
    start servers, run tests, run scripts, or modify the environment
    unless the user explicitly asks for that specific action.
-   Do not run destructive commands, delete files, change system
    settings, or access unrelated directories.
-   Do not expose API keys or secrets in source code, logs, screenshots,
    or generated reports.
-   Use `.env` for secrets and provide `.env.example` with placeholder
    names only. Ensure `.env`, credentials, local databases, and private
    data are excluded from version control.
-   Before changing files, provide a concise plan and identify the files
    to be changed. Make small, reviewable changes.
-   If a dependency is needed, explain why and show the proposed package
    and version; wait for explicit approval before installing it.
-   If tests or commands would be useful, provide the exact commands for
    the user to run manually. Do not run them yourself.
-   Do not claim that code works, tests pass, data is live, or a feature
    is complete unless that has actually been verified with permission.

## 3. Initial technology choices

Prefer a simple, modular Python application:

-   UI: Streamlit.
-   Workflow orchestration: LangGraph.
-   Optional integrations/utilities: LangChain only where they provide a
    concrete benefit. Do not add LangChain merely because LangGraph is
    used.
-   LLM: Gemma 4 26B through the Google Gemini API, configured through
    environment variables. Keep model/provider configuration in one
    place.
-   LLM SDK: prefer the official `google-genai` SDK for direct Gemini
    API calls unless the existing repository already has a suitable,
    working abstraction.
-   Market data, initial prototype: `yfinance`.
-   Data analysis: pandas and NumPy; use a maintained
    technical-indicator library only if needed and approved.
-   Persistence: SQLite for signal history, agent reports, configuration
    snapshots, and outcomes.
-   Charts: Streamlit-compatible charting, reusing existing dependencies
    where practical.

Do not assume that Gemini CLI is the runtime for the trading agents.
Gemini CLI is the coding assistant used to develop the project. The
running Python application calls the configured model API itself.

Use the model ID from the user's current Google AI Studio/API
configuration. Do not silently substitute a different model ID. Keep it
configurable, for example with `GOOGLE_MODEL` in `.env`.

## 4. Data-provider design and Yahoo Finance limitations

Create a provider interface so the data source can later be replaced
without rewriting agents.

Suggested interface (adapt to the repository's style):

-   `get_index_quote(symbol)`
-   `get_ohlcv(symbol, interval, period)`
-   `get_expiries(symbol)`
-   `get_option_chain(symbol, expiry)`
-   `get_option_contract_history(contract_symbol, interval, period)`
    where available
-   `get_market_status()` if the provider can supply it reliably

Implement `YFinanceProvider` first. Keep provider-specific code inside
the data layer. Agents must consume normalised data objects, not call
`yfinance` directly.

Important limitations: - Yahoo Finance data is for prototyping and
research, not a dependable live execution feed. - Intraday intervals,
retention, timestamps, option-chain coverage, and quote freshness can
vary. - Do not assume that Yahoo provides a complete, timestamped
historical options-chain dataset or reliable real-time bid/ask/depth for
every NSE contract. - Verify actual symbol coverage and returned fields
before using them. - If an options field is unavailable, mark it
unavailable. Never invent or infer a precise value. - Separate
index/underlying data from option-contract premium data. A signal based
on the underlying is not proof that an option premium is tradable at a
proposed price. - Store raw response metadata, retrieval timestamp,
exchange/session timezone, and data-quality flags where feasible. - Use
`Asia/Kolkata` for exchange session display. Handle timezone-aware and
timezone-naive timestamps explicitly. - Do not treat an empty response
as a zero price or zero OI. - Do not make an actionable signal from
stale or partial data.

Design for a future provider such as Zerodha Kite Connect, but do not
implement broker connectivity now unless requested. If a future broker
connector is added, keep it read-only and do not include trading
endpoints.

## 5. Proposed agent roles

Use one configured Gemma model with separate role-specific prompts
initially. Do not create a separate model/API key for every agent. Each
agent should receive only the relevant, validated input it needs and
return a structured report.

### A. Market Regime Agent

Purpose: - Classify the session as trending up, trending down,
range-bound, volatile, or unclear. - Assess opening behaviour, intraday
structure, volatility, and important levels. - State evidence and
uncertainty.

### B. Technical Analysis Agent

Purpose: - Analyse 1-minute and 5-minute candles when available. -
Evaluate VWAP, EMA structure, RSI, ATR, Supertrend, volume,
support/resistance, price action, and momentum. - Do not treat any
indicator as a standalone entry trigger. - Report indicator values
supplied by deterministic Python calculations; do not invent them.

### C. Options Analytics Agent

Purpose: - Analyse available CE/PE contracts, expiry, strike, premium,
volume, OI, change in OI, IV, Greeks, and bid/ask only when actually
supplied by the provider. - Distinguish missing data from neutral
data. - Flag wide spreads, low volume, missing Greeks, uncertain
expiry/contract mapping, and poor liquidity. - Do not manufacture a full
options-chain picture from incomplete Yahoo data.

### D. Market Context Agent

Purpose: - Review available India VIX, index/futures context, and
relevant market events only when reliable data is supplied. -
Institutional activity may be one contextual factor, never the sole
reason for a trade. - If news or institutional data is not connected,
explicitly say it is unavailable rather than guessing.

### E. Bull Researcher

Purpose: - Construct the strongest evidence-based bullish case from
analyst reports. - Identify what confirms the bullish scenario and what
invalidates it. - Do not invent supporting evidence.

### F. Bear Researcher

Purpose: - Construct the strongest evidence-based bearish/counter
case. - Challenge assumptions, identify downside risks, and explain what
would invalidate the bearish scenario. - Do not argue for a trade merely
to create debate.

### G. Trader / Signal Proposal Agent

Purpose: - Review analyst outputs and bull/bear arguments. - Propose at
most one best setup, or `NO TRADE`. - Specify underlying direction and,
only when contract data is adequate, the candidate option contract. -
Return entry zone, stop-loss, target(s), rationale, invalidation,
expected holding horizon, and unresolved risks. - Never invent exact
option premium levels. If a reliable premium feed is unavailable, return
an underlying setup for research only and mark option entry as
unavailable.

### H. Independent Risk Manager

Purpose: - Independently validate the proposed setup against
deterministic risk checks. - Reject setups with stale/insufficient data,
poor liquidity, unacceptable spread, invalid contract metadata, missing
stop, invalid reward/risk, or breached session rules. - It may only
approve, reject, or request `NO TRADE`; it cannot place an order. - It
must not loosen risk rules to make a trade pass.

### I. Signal Validator (deterministic Python, not an LLM)

Purpose: - Enforce hard rules after the LLM proposal and risk review. -
Validate schema, data freshness, contract identity, expiry, price
bounds, stop/target direction, reward/risk, and configured session
limits. - A failed or missing check forces `NO TRADE`. - Record each
check and its pass/fail reason.

Do not add agents that merely repeat another agent's work. Start with a
small number of useful agents and add roles only when a measurable
benefit is demonstrated.

## 6. Recommended LangGraph orchestration

Use LangGraph as a controlled workflow/state machine, not as an
unrestricted autonomous swarm.

Recommended flow:

1.  `fetch_market_data`
2.  `validate_and_normalise_data`
3.  `calculate_features` (deterministic Python)
4.  Parallel analyst nodes:
    -   `market_regime_agent`
    -   `technical_agent`
    -   `options_analytics_agent`
    -   `market_context_agent`
5.  `bull_researcher` and `bear_researcher` receive the same analyst
    evidence. They may run in parallel.
6.  `trader_agent` creates one proposal or `NO TRADE`.
7.  `risk_manager_agent` independently reviews the proposal.
8.  `deterministic_signal_validator` enforces hard constraints.
9.  Conditional route:
    -   If all checks pass: `publish_signal`
    -   Otherwise: `publish_no_trade`
10. `persist_run` stores inputs, outputs, timestamps, data-quality
    flags, and validation results.
11. Streamlit renders the result and agent reports.

Use LangGraph shared typed state. Keep nodes small and testable. Use
parallel execution only for independent analysts. Use conditional edges
for rejection and missing-data paths. Limit debate rounds (start with
one round) to control API usage and latency. Avoid infinite
agent-to-agent loops.

The graph must never contain an execution node. There must be no route
from any graph node to a broker order endpoint.

### Suggested shared state fields

-   `run_id`
-   `created_at`
-   `market_session`
-   `instrument`
-   `underlying_snapshot`
-   `option_chain_snapshot`
-   `data_quality`
-   `feature_snapshot`
-   `analyst_reports`
-   `bull_report`
-   `bear_report`
-   `trade_proposal`
-   `risk_review`
-   `validation_checks`
-   `final_signal`
-   `warnings`
-   `errors`

Use typed models (for example Pydantic) to validate agent outputs. If
the model response is invalid JSON or fails schema validation, allow at
most a small, configured retry; otherwise return `NO TRADE`. Do not
parse a trade decision from unvalidated free-form text.

## 7. Signal contract

Use a strict output schema. Adapt names to the codebase, but preserve
the meaning:

``` json
{
  "decision": "BUY_CE | BUY_PE | NO_TRADE",
  "instrument": "NIFTY | BANKNIFTY | OTHER",
  "underlying_symbol": "",
  "option_symbol": null,
  "expiry": null,
  "strike": null,
  "entry_type": "LIMIT_ZONE | NOT_AVAILABLE",
  "entry_low": null,
  "entry_high": null,
  "stop_loss": null,
  "target_1": null,
  "target_2": null,
  "holding_horizon": "INTRADAY",
  "setup_rationale": [],
  "bullish_evidence": [],
  "bearish_risks": [],
  "invalidation_conditions": [],
  "data_timestamp": null,
  "data_source": "yfinance",
  "data_quality": "GOOD | LIMITED | STALE | INVALID",
  "risk_reward": null,
  "risk_verdict": "APPROVED_FOR_REVIEW | REJECTED | NOT_APPLICABLE",
  "warnings": []
}
```

The schema is illustrative. Ensure the actual implementation uses proper
types, enums, and nullability. `APPROVED_FOR_REVIEW` means only that
automated checks passed; it is not an order approval or a guarantee of
profitability.

For `NO_TRADE`, explain the reason and list missing or failed checks.
Never fill unavailable fields with fabricated numbers.

## 8. Deterministic calculations and risk rules

Python, not the LLM, must calculate: - EMA, VWAP, RSI, ATR, Supertrend,
volume statistics, and other configured indicators. - Option moneyness
and contract metadata from verified instrument data. - Stop distance,
target distance, reward/risk, and any position-risk calculations. - Data
age and market-session checks. - Any thresholds and hard pass/fail
validation.

Keep all strategy thresholds in a central configuration file. Do not
scatter magic numbers through prompts or agent code.

Do not invent default capital, lot size, risk percentage, max daily
loss, or position sizing. If a value is required but not configured,
display it as unconfigured and avoid position-size recommendations.

Risk rules must be configurable and conservative. Include configurable
checks for: - Data freshness and missing fields. - Option liquidity and
bid/ask spread (only if trustworthy quotes exist). - Contract expiry and
symbol correctness. - Minimum reward/risk. - Maximum stop distance. -
Session entry cutoff and market hours. - Daily loss/trade limits only
after the user defines them.

## 9. Streamlit dashboard requirements

Build a clean Streamlit interface with these sections:

1.  **Market overview** --- selected index, latest available price,
    change, timestamp, source, freshness warning.
2.  **Charts** --- available 1-minute/5-minute candles, VWAP and
    selected indicators.
3.  **Options analysis** --- available expiries/contracts and only
    fields actually returned by the provider.
4.  **Agent room** --- individual agent conclusions, evidence, missing
    data, bull/bear debate.
5.  **Final signal** --- BUY CE, BUY PE, or NO TRADE; proposed contract,
    entry zone, stop-loss, target, rationale, risk verdict, timestamp
    and warnings.
6.  **Signal history** --- prior proposals and later observed outcomes,
    clearly distinguishing hypothetical tracking from actual fills.
7.  **Settings/data health** --- provider status, data freshness,
    selected symbols, intervals, model configuration (never reveal API
    key).

Do not make a button that places or transmits an order. A
refresh/analyse button may only fetch data and run analysis.

## 10. Persistence and learning from outcomes

Store each analysis run as an immutable record: - Market snapshot and
data source/time. - Feature values. - Each agent's structured output. -
Final proposal and risk checks. - Later outcome observations.

Do not claim that agents learn automatically from a few examples.
Initially, use memory only to retrieve prior signal outcomes and lessons
as context. Keep prior outcomes separate from current live facts.

Do not train or fine-tune a model unless explicitly requested. Do not
let a memory note override current data or deterministic risk rules.

For outcome tracking, distinguish: - Signal theoretical entry price. -
Actual market price observed after signal. - Hypothetical target/stop
outcome. - User-entered actual fill (optional, manually entered). Never
imply that a hypothetical result was an actual trade.

## 11. Reliability, observability, and cost control

-   Record model name, prompt version, run ID, latency, token usage if
    available, and parsing/validation failures.
-   Use bounded timeouts and limited retries for API/data errors.
-   Avoid calling the LLM for arithmetic or indicator calculations.
-   Use parallel agent calls only where independent and safe.
-   Cache market snapshots carefully and display their timestamps.
-   Keep prompts concise and pass structured evidence rather than entire
    raw dataframes.
-   Limit debate rounds and avoid repeatedly asking agents to restate
    the same evidence.
-   If an agent fails, record the failure; do not silently substitute a
    fabricated report.
-   If a required analyst or data source fails, default to `NO TRADE` or
    clearly mark the run as non-actionable.

## 12. Configuration and secrets

Use environment variables for: - `GOOGLE_API_KEY` - `GOOGLE_MODEL` - Any
future provider credentials (not to be implemented now).

Use a `.env.example` with placeholders. Never commit `.env`. Never print
secrets. Keep non-secret strategy settings in a readable configuration
file.

## 13. Implementation approach

Work incrementally. Do not attempt to build the entire application in
one large change.

### Phase 0 --- Repository inspection

-   List and inspect the current project structure and relevant files.
-   Identify existing working components and dependencies.
-   Report proposed architecture and files to create/change.
-   Do not install, execute, test, or overwrite anything.

### Phase 1 --- Data foundation

-   Define normalised data models and provider interface.
-   Implement the yfinance adapter only after inspecting the existing
    code.
-   Add data-quality and freshness handling.
-   Do not assume Yahoo has all required options fields.

### Phase 2 --- Deterministic analytics

-   Implement feature calculations and unit-level validation code.
-   Keep strategy thresholds centralised.
-   Do not run tests; provide suggested manual test commands only.

### Phase 3 --- Agent layer

-   Implement shared LLM client, role prompts, typed agent output
    schemas, and error handling.
-   Start with technical, options, bull, bear, trader, and risk roles.
-   Add market regime/context roles when data supports them.
-   Do not give agents arbitrary tools or filesystem access.

### Phase 4 --- LangGraph workflow

-   Build the typed shared state and controlled graph described above.
-   Add conditional NO TRADE paths.
-   Ensure there is no execution node or broker trading capability.

### Phase 5 --- Streamlit UI and persistence

-   Render data health, agent reports, final signals, and signal
    history.
-   Make missing/stale data prominent.
-   Keep the UI read-only with respect to trading.

### Phase 6 --- User-led verification

-   Provide setup instructions, dependency list, `.env.example`, and
    manual commands.
-   Explain limitations of yfinance and what must change before live
    use.
-   Wait for the user to run commands and share results before making
    further changes.

At the end of each phase, summarize: - Files
inspected/changed/created. - What is implemented. - What remains
incomplete. - Any assumptions or limitations. - Manual commands the user
may choose to run.

## 14. First task for Gemini CLI

Do not start coding immediately.

First: 1. Inspect the repository and identify its current structure and
existing implementation. 2. Check whether this is a new project or an
existing trading dashboard that should be extended. 3. Identify the
current Python version and dependency files by reading them only. 4.
Propose a phased implementation plan and a file-by-file change list. 5.
Identify which yfinance fields are actually available in the current
implementation and which required options fields are missing. 6.
Explicitly confirm that no order-execution functionality will be
created. 7. Stop and wait for the user's approval before editing files.

## 15. Reference architecture

Use the TauricResearch TradingAgents repository as an architectural
reference, not as code to copy blindly:
https://github.com/tauricresearch/tradingagents

Useful concepts to adapt: - Parallel specialist analysts. - Bull/bear
research debate. - Trader synthesis. - Independent risk review. - A
graph-controlled workflow and persisted reports.

Replace stock-fundamentals assumptions and US-market data dependencies
with NSE index/options-specific data handling. Do not assume the
original repository's data providers, strategy logic, or execution
simulation are suitable for NSE options.
