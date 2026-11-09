"""Read-only market data provider interface. No trading endpoints, ever."""
from abc import ABC, abstractmethod

import pandas as pd

from .models import OptionChain, Quote


class MarketDataProvider(ABC):
    @abstractmethod
    def get_index_quote(self, symbol: str) -> Quote: ...

    @abstractmethod
    def get_ohlcv(self, symbol: str, interval: str, period: str) -> pd.DataFrame:
        """Returns tz-aware (Asia/Kolkata) index; empty frame if unavailable."""

    @abstractmethod
    def get_expiries(self, symbol: str) -> list[str]: ...

    @abstractmethod
    def get_option_chain(self, symbol: str, expiry: str) -> OptionChain: ...
