"""Normalised, provider-agnostic data objects. None means unavailable (never 0)."""
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class DataQuality(str, Enum):
    GOOD = "GOOD"
    LIMITED = "LIMITED"
    STALE = "STALE"
    INVALID = "INVALID"


class Quote(BaseModel):
    symbol: str
    price: Optional[float] = None
    prev_close: Optional[float] = None
    change_pct: Optional[float] = None
    data_timestamp: Optional[datetime] = None  # tz-aware, Asia/Kolkata
    retrieved_at: datetime
    source: str
    quality: DataQuality = DataQuality.INVALID
    warnings: list[str] = Field(default_factory=list)


class OptionContract(BaseModel):
    contract_symbol: str
    option_type: str  # CE | PE
    strike: float
    expiry: str
    last_price: Optional[float] = None
    bid: Optional[float] = None
    ask: Optional[float] = None
    volume: Optional[int] = None
    open_interest: Optional[int] = None
    implied_vol: Optional[float] = None


class OptionChain(BaseModel):
    symbol: str
    expiry: str
    contracts: list[OptionContract] = Field(default_factory=list)
    retrieved_at: datetime
    source: str
    warnings: list[str] = Field(default_factory=list)
