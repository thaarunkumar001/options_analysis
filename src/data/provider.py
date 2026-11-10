"""Read-only market data provider interface.
Designed so that future providers (e.g. Zerodha Kite Connect, Angel One) 
can drop in without changing any agent logic.
"""
from abc import ABC, abstractmethod
from typing import Optional
import pandas as pd
from .models import OptionChain, Quote


class MarketDataProvider(ABC):
    @abstractmethod
    def get_index_quote(self, symbol: str) -> Quote:
        """Fetch latest index quote."""
        ...

    @abstractmethod
    def get_ohlcv(self, symbol: str, interval: str, period: str) -> pd.DataFrame:
        """Returns tz-aware (Asia/Kolkata) index; empty frame if unavailable."""
        ...

    @abstractmethod
    def get_expiries(self, symbol: str) -> list[str]:
        """Fetch list of available option expiry dates."""
        ...

    @abstractmethod
    def get_option_chain(self, symbol: str, expiry: str) -> OptionChain:
        """Fetch option chain with strikes, OI, and premiums."""
        ...


class ZerodhaKiteProvider(MarketDataProvider):
    """Future Zerodha Kite Connect Provider (Read-Only).
    Will plug in directly once you add Kite API credentials.
    ZERO order-placement capabilities.
    """
    def __init__(self, api_key: Optional[str] = None, access_token: Optional[str] = None):
        self.api_key = api_key
        self.access_token = access_token
        self.is_connected = False

    def get_index_quote(self, symbol: str) -> Quote:
        raise NotImplementedError("Zerodha Kite connector is staged. Ready to activate once credentials are provided.")

    def get_ohlcv(self, symbol: str, interval: str, period: str) -> pd.DataFrame:
        raise NotImplementedError("Zerodha Kite connector is staged. Ready to activate once credentials are provided.")

    def get_expiries(self, symbol: str) -> list[str]:
        raise NotImplementedError("Zerodha Kite connector is staged. Ready to activate once credentials are provided.")

    def get_option_chain(self, symbol: str, expiry: str) -> OptionChain:
        raise NotImplementedError("Zerodha Kite connector is staged. Ready to activate once credentials are provided.")
