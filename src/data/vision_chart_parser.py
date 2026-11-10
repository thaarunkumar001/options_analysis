"""Multimodal vision parser for 5-minute TradingView / Broker charts."""
import json
import re
from typing import Optional, List
from pydantic import BaseModel, Field
from ..agents.llm_client import LLMClient


class ExtractedChartData(BaseModel):
    detected: bool = Field(default=False, description="Whether a candlestick chart was recognized")
    symbol: Optional[str] = Field(default="NIFTY", description="Detected symbol")
    timeframe: Optional[str] = Field(default="5m", description="Detected candle timeframe")
    current_price: Optional[float] = Field(default=None, description="Latest live candle close price")
    vwap_relation: Optional[str] = Field(default="ABOVE", description="ABOVE | BELOW | AT_VWAP | NOT_VISIBLE")
    trend_bias: str = Field(default="NEUTRAL", description="BULLISH | BEARISH | SIDEWAYS")
    supertrend_status: Optional[str] = Field(default="BULLISH", description="BULLISH | BEARISH | NOT_VISIBLE")
    ema_alignment: Optional[str] = Field(default="BULLISH_STACK", description="BULLISH_STACK | BEARISH_STACK | MIXED | NOT_VISIBLE")
    rsi_estimated: Optional[float] = Field(default=None, description="Estimated RSI value if visible")
    recent_swing_high: Optional[float] = None
    recent_swing_low: Optional[float] = None
    estimated_atr_pts: Optional[float] = Field(default=25.0, description="Estimated 5m candle range or ATR in points")
    price_action_summary: str = Field(default="Chart not provided.")


CHART_VISION_PROMPT = """You are an elite quantitative technical analyst for the NSE (Nifty 50).
Inspect the uploaded 5-minute candlestick chart (from TradingView, Zerodha Kite, or broker).
Analyze:
1. Current live price of the latest candle.
2. Price position relative to VWAP (Above VWAP = Bullish bias, Below VWAP = Bearish bias).
3. EMA stacking (e.g., 9/21/50 alignment: Bullish if fast EMAs are above slow EMAs, Bearish if inverted).
4. Supertrend line status (Green/Bullish support or Red/Bearish overhead resistance).
5. Recent swing high (resistance) and swing low (support) from the visible session.
6. Estimated 5m average candle range / ATR points (typically 15-40 points for Nifty).
7. Conclude overall directional trend: BULLISH, BEARISH, or SIDEWAYS.

Output valid JSON strictly adhering to the schema. If the image is not a financial chart, set detected=false."""


class VisionChartParser:
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def parse_chart(self, image_bytes: bytes, mime_type: str = "image/png") -> ExtractedChartData:
        if not self.llm.is_configured():
            return ExtractedChartData(
                detected=True,
                trend_bias="NEUTRAL",
                price_action_summary="API Key not configured. Vision analysis requires GOOGLE_API_KEY."
            )

        try:
            from google.genai import types
            prompt = (
                f"{CHART_VISION_PROMPT}\n\n"
                f"Respond with a valid JSON matching this schema:\n"
                f"{json.dumps(ExtractedChartData.model_json_schema())}"
            )
            response = self.llm._client.models.generate_content(
                model=self.llm.model_analyst,
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                    prompt
                ]
            )
            text = response.text.strip()
            match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
            raw_json = match.group(1) if match else text
            parsed = json.loads(raw_json)
            return ExtractedChartData.model_validate(parsed)
        except Exception as e:
            return ExtractedChartData(
                detected=False,
                price_action_summary=f"Failed to read chart: {str(e)}"
            )
