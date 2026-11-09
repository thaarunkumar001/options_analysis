"""Deterministic risk and level rules. The LLM does NOT calculate stops or targets."""
from dataclasses import dataclass
from typing import Optional

from ..config import RISK
from .indicators import FeatureSnapshot


@dataclass
class CalculatedLevels:
    direction: str  # "BUY_CE" (Bullish) | "BUY_PE" (Bearish) | "NO_TRADE"
    entry_low: float
    entry_high: float
    stop_loss: float
    target_1: float
    target_2: float
    reward_to_risk: float
    is_valid: bool
    rejection_reasons: list[str]


def calculate_trade_levels(direction: str, features: FeatureSnapshot) -> CalculatedLevels:
    """Calculates stop-loss and targets using ATR and intraday structure deterministically."""
    reasons = []
    
    if direction not in ("BUY_CE", "BUY_PE"):
        return CalculatedLevels(
            direction="NO_TRADE",
            entry_low=0.0,
            entry_high=0.0,
            stop_loss=0.0,
            target_1=0.0,
            target_2=0.0,
            reward_to_risk=0.0,
            is_valid=False,
            rejection_reasons=["Invalid or neutral direction; forced NO_TRADE."]
        )

    if not features.atr_14 or features.atr_14 <= 0:
        return CalculatedLevels(
            direction="NO_TRADE",
            entry_low=0.0,
            entry_high=0.0,
            stop_loss=0.0,
            target_1=0.0,
            target_2=0.0,
            reward_to_risk=0.0,
            is_valid=False,
            rejection_reasons=["ATR indicator unavailable; cannot compute deterministic risk."]
        )

    current_price = features.close
    atr = features.atr_14
    stop_distance = max(RISK.min_stop_distance_points, atr * RISK.atr_stop_multiplier)
    
    # Cap stop distance
    if stop_distance > RISK.max_stop_distance_points:
        reasons.append(
            f"Calculated stop distance ({stop_distance:.1f} pts) exceeds maximum permissible ({RISK.max_stop_distance_points:.1f} pts)."
        )

    # Entry zone (0.2 * ATR buffer around current price)
    buffer = atr * 0.2
    entry_low = round(current_price - buffer, 1)
    entry_high = round(current_price + buffer, 1)

    if direction == "BUY_CE":
        stop_loss = round(current_price - stop_distance, 1)
        target_1 = round(current_price + (stop_distance * RISK.min_reward_to_risk), 1)
        target_2 = round(current_price + (stop_distance * RISK.atr_target_multiplier), 1)
        risk = current_price - stop_loss
        reward = target_1 - current_price
    else:  # BUY_PE
        stop_loss = round(current_price + stop_distance, 1)
        target_1 = round(current_price - (stop_distance * RISK.min_reward_to_risk), 1)
        target_2 = round(current_price - (stop_distance * RISK.atr_target_multiplier), 1)
        risk = stop_loss - current_price
        reward = current_price - target_1

    reward_to_risk = round(reward / risk, 2) if risk > 0 else 0.0

    if reward_to_risk < RISK.min_reward_to_risk:
        reasons.append(
            f"Reward-to-risk ratio {reward_to_risk} is lower than required {RISK.min_reward_to_risk}."
        )

    is_valid = len(reasons) == 0

    return CalculatedLevels(
        direction=direction if is_valid else "NO_TRADE",
        entry_low=entry_low,
        entry_high=entry_high,
        stop_loss=stop_loss,
        target_1=target_1,
        target_2=target_2,
        reward_to_risk=reward_to_risk,
        is_valid=is_valid,
        rejection_reasons=reasons
    )
