"""yfinance adapter (prototype only; delayed/incomplete data is expected)."""
from datetime import datetime, timezone

import pandas as pd
import yfinance as yf

from ..config import DATA, IST
from .models import DataQuality, OptionChain, Quote
from .provider import MarketDataProvider

SOURCE = "yfinance"


def _to_ist(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    if idx.tz is None:  # naive: assume UTC explicitly, then convert
        idx = idx.tz_localize("UTC")
    return idx.tz_convert(IST)


class YFinanceProvider(MarketDataProvider):
    def get_ohlcv(self, symbol, interval=None, period=None) -> pd.DataFrame:
        try:
            df = yf.Ticker(symbol).history(
                interval=interval or DATA.interval, period=period or DATA.period
            )
        except Exception:
            return pd.DataFrame()
        if df is None or df.empty:
            return pd.DataFrame()
        df.index = _to_ist(df.index)
        return df

    def get_index_quote(self, symbol) -> Quote:
        now = datetime.now(timezone.utc)
        q = Quote(symbol=symbol, retrieved_at=now, source=SOURCE)
        df = self.get_ohlcv(symbol, "5m", "5d")
        if df.empty or pd.isna(df["Close"].iloc[-1]):
            q.warnings.append("No data returned by Yahoo; quote unavailable.")
            return q
        last_ts = df.index[-1].to_pydatetime()
        q.price = float(df["Close"].iloc[-1])
        q.data_timestamp = last_ts
        # previous session close from daily candles (None if unavailable)
        day = df.index[-1].date()
        prev = df[df.index.date < day]
        if not prev.empty:
            q.prev_close = float(prev["Close"].iloc[-1])
            q.change_pct = (q.price - q.prev_close) / q.prev_close * 100
        else:
            q.warnings.append("Previous close unavailable; change not computed.")
        age_min = (now - last_ts).total_seconds() / 60
        if age_min > DATA.max_quote_age_minutes:
            q.quality = DataQuality.STALE
            q.warnings.append(
                f"Data is {age_min:.0f} min old (limit {DATA.max_quote_age_minutes}). "
                "Market may be closed or feed delayed; no actionable signal."
            )
        else:
            q.quality = DataQuality.LIMITED if q.warnings else DataQuality.GOOD
        return q

    def get_expiries(self, symbol) -> list[str]:
        try:
            return list(yf.Ticker(symbol).options or [])
        except Exception:
            return []  # unavailable, not "no expiries exist"

    def get_option_chain(self, symbol, expiry) -> OptionChain:
        now = datetime.now(timezone.utc)
        chain = OptionChain(symbol=symbol, expiry=expiry, retrieved_at=now, source=SOURCE)
        chain.warnings.append(
            "Yahoo NSE option-chain coverage unverified; contracts not mapped. "
            "Treat option data as unavailable."
        )
        return chain
