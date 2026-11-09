"""Central, non-secret settings. Thresholds live here, not in prompts/agents."""
from dataclasses import dataclass, field

IST = "Asia/Kolkata"


@dataclass(frozen=True)
class DataConfig:
    instruments: dict = field(default_factory=lambda: {"NIFTY": "^NSEI"})
    interval: str = "5m"
    period: str = "5d"
    max_quote_age_minutes: int = 15     # older => STALE
    session_open: str = "09:15"
    session_close: str = "15:30"


@dataclass(frozen=True)
class IndicatorConfig:
    ema_fast: int = 9
    ema_slow: int = 21
    ema_trend: int = 50
    rsi_period: int = 14
    rsi_overbought: float = 70.0
    rsi_oversold: float = 30.0
    atr_period: int = 14
    supertrend_period: int = 10
    supertrend_multiplier: float = 3.0


@dataclass(frozen=True)
class RiskConfig:
    min_reward_to_risk: float = 1.5
    atr_stop_multiplier: float = 1.5
    atr_target_multiplier: float = 2.5
    max_stop_distance_points: float = 150.0  # max underlying stop points for Nifty
    min_stop_distance_points: float = 15.0


DATA = DataConfig()
INDICATORS = IndicatorConfig()
RISK = RiskConfig()
