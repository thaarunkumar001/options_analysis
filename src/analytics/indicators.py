"""Deterministic technical indicator calculations. Pure Python/pandas/numpy, no LLM math."""
from typing import Optional
import numpy as np
import pandas as pd
from pydantic import BaseModel

from ..config import INDICATORS


class FeatureSnapshot(BaseModel):
    timestamp: str
    close: float
    vwap: Optional[float] = None
    ema_9: Optional[float] = None
    ema_21: Optional[float] = None
    ema_50: Optional[float] = None
    rsi_14: Optional[float] = None
    atr_14: Optional[float] = None
    supertrend: Optional[float] = None
    supertrend_direction: Optional[str] = None  # "BULLISH" | "BEARISH"
    volume_ratio: Optional[float] = None  # Current vol / 20-period avg vol
    day_high: Optional[float] = None
    day_low: Optional[float] = None


def compute_vwap(df: pd.DataFrame) -> pd.Series:
    """Computes session-anchored VWAP resetting each calendar date."""
    typical_price = (df["High"] + df["Low"] + df["Close"]) / 3.0
    vol = df["Volume"].replace(0, np.nan).fillna(1.0)
    tp_vol = typical_price * vol

    # Group by date to anchor VWAP to session start
    dates = df.index.date
    cum_tp_vol = tp_vol.groupby(dates).cumsum()
    cum_vol = vol.groupby(dates).cumsum()
    return cum_tp_vol / cum_vol


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Standard Wilder's RSI calculation."""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    
    avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50.0)


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range using Wilder's smoothing."""
    high = df["High"]
    low = df["Low"]
    prev_close = df["Close"].shift(1)
    
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    
    return tr.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()


def compute_supertrend(df: pd.DataFrame, period: int = 10, multiplier: float = 3.0):
    """Computes Supertrend line and trend direction."""
    hl2 = (df["High"] + df["Low"]) / 2.0
    atr = compute_atr(df, period)
    
    upper_basic = hl2 + (multiplier * atr)
    lower_basic = hl2 - (multiplier * atr)
    
    upper_band = upper_basic.copy()
    lower_band = lower_basic.copy()
    direction = np.zeros(len(df))  # 1 = Bullish, -1 = Bearish
    
    close = df["Close"].to_numpy()
    ub = upper_band.to_numpy(copy=True)
    lb = lower_band.to_numpy(copy=True)
    
    for i in range(1, len(df)):
        if close[i - 1] > lb[i - 1]:
            lb[i] = max(lower_basic.iloc[i], lb[i - 1])
        else:
            lb[i] = lower_basic.iloc[i]
            
        if close[i - 1] < ub[i - 1]:
            ub[i] = min(upper_basic.iloc[i], ub[i - 1])
        else:
            ub[i] = upper_basic.iloc[i]
            
        if close[i] > ub[i - 1]:
            direction[i] = 1
        elif close[i] < lb[i - 1]:
            direction[i] = -1
        else:
            direction[i] = direction[i - 1]
            
    supertrend_line = np.where(direction == 1, lb, ub)
    return pd.Series(supertrend_line, index=df.index), pd.Series(direction, index=df.index)


def calculate_features(df: pd.DataFrame) -> Optional[FeatureSnapshot]:
    """Calculates all indicators on the dataframe and returns snapshot for the latest candle."""
    if df.empty or len(df) < 20:
        return None

    close = df["Close"]
    df_calc = df.copy()

    df_calc["vwap"] = compute_vwap(df_calc)
    df_calc["ema_9"] = close.ewm(span=INDICATORS.ema_fast, adjust=False).mean()
    df_calc["ema_21"] = close.ewm(span=INDICATORS.ema_slow, adjust=False).mean()
    df_calc["ema_50"] = close.ewm(span=INDICATORS.ema_trend, adjust=False).mean()
    df_calc["rsi_14"] = compute_rsi(close, INDICATORS.rsi_period)
    df_calc["atr_14"] = compute_atr(df_calc, INDICATORS.atr_period)
    
    st_line, st_dir = compute_supertrend(
        df_calc, INDICATORS.supertrend_period, INDICATORS.supertrend_multiplier
    )
    df_calc["supertrend"] = st_line
    df_calc["supertrend_dir"] = st_dir

    # Volume average
    vol_sma = df_calc["Volume"].rolling(20).mean()
    current_vol = df_calc["Volume"].iloc[-1]
    avg_vol = vol_sma.iloc[-1]
    vol_ratio = float(current_vol / avg_vol) if avg_vol and avg_vol > 0 else 1.0

    # Current session intraday high / low
    current_date = df_calc.index[-1].date()
    today_df = df_calc[df_calc.index.date == current_date]
    day_high = float(today_df["High"].max()) if not today_df.empty else float(df_calc["High"].iloc[-1])
    day_low = float(today_df["Low"].min()) if not today_df.empty else float(df_calc["Low"].iloc[-1])

    last = df_calc.iloc[-1]
    st_status = "BULLISH" if last["supertrend_dir"] == 1 else ("BEARISH" if last["supertrend_dir"] == -1 else "NEUTRAL")

    return FeatureSnapshot(
        timestamp=str(df_calc.index[-1]),
        close=round(float(last["Close"]), 2),
        vwap=round(float(last["vwap"]), 2) if not pd.isna(last["vwap"]) else None,
        ema_9=round(float(last["ema_9"]), 2) if not pd.isna(last["ema_9"]) else None,
        ema_21=round(float(last["ema_21"]), 2) if not pd.isna(last["ema_21"]) else None,
        ema_50=round(float(last["ema_50"]), 2) if not pd.isna(last["ema_50"]) else None,
        rsi_14=round(float(last["rsi_14"]), 2) if not pd.isna(last["rsi_14"]) else None,
        atr_14=round(float(last["atr_14"]), 2) if not pd.isna(last["atr_14"]) else None,
        supertrend=round(float(last["supertrend"]), 2) if not pd.isna(last["supertrend"]) else None,
        supertrend_direction=st_status,
        volume_ratio=round(vol_ratio, 2),
        day_high=round(day_high, 2),
        day_low=round(day_low, 2)
    )
