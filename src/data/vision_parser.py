"""Multimodal vision parser for Option Chain screenshots (NSE / Sensibull / Broker charts)."""
import json
import re
from typing import Optional
from pydantic import BaseModel, Field
from ..agents.llm_client import LLMClient


class ExtractedOptionData(BaseModel):
    detected: bool = Field(default=False, description="Whether an option chain was recognized")
    source_platform: Optional[str] = Field(default=None, description="Sensibull, NSE India, Zerodha, etc.")
    spot_price: Optional[float] = None
    pcr: Optional[float] = Field(default=None, description="Put-Call Ratio")
    atm_strike: Optional[float] = None
    max_pain: Optional[float] = None
    call_oi_build_up_strikes: list[str] = Field(default_factory=list, description="Strikes with heavy Call writing")
    put_oi_build_up_strikes: list[str] = Field(default_factory=list, description="Strikes with heavy Put writing")
    bias: str = Field(default="NEUTRAL", description="BULLISH | BEARISH | NEUTRAL | RANGE_BOUND")
    key_takeaway: str = Field(default="No image uploaded.")


VISION_SYSTEM_PROMPT = """You are an expert NSE Options Derivatives Analyst.
Inspect the uploaded screenshot of an Option Chain (e.g. from Sensibull, NSE India, TradingView, or Zerodha).
Extract:
1. Spot or Underlying Index Price if visible.
2. ATM Strike and Put-Call Ratio (PCR) if visible.
3. Strikes showing heavy Open Interest (OI) buildup or OI addition on CE vs PE.
4. Conclude the options derivatives bias:
   - BULLISH: Heavy Put writing (support building below spot) or Call unwinding.
   - BEARISH: Heavy Call writing (resistance building above spot) or Put unwinding.
   - RANGE_BOUND / NEUTRAL: Balanced writing on both sides.
5. Output valid JSON strictly conforming to the requested schema. If not an option chain, set detected=false."""


class VisionOptionParser:
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def parse_screenshot(self, image_bytes: bytes, mime_type: str = "image/png") -> ExtractedOptionData:
        if not self.llm.is_configured():
            return ExtractedOptionData(
                detected=True,
                source_platform="Offline Mode",
                bias="NEUTRAL",
                key_takeaway="API Key not configured. Screenshot received but vision analysis requires GOOGLE_API_KEY."
            )

        try:
            from google.genai import types
            
            prompt = (
                f"{VISION_SYSTEM_PROMPT}\n\n"
                f"Respond with a valid JSON matching this schema:\n"
                f"{json.dumps(ExtractedOptionData.model_json_schema())}"
            )

            response = self.llm._client.models.generate_content(
                model=self.llm.model_analyst,  # Gemini Flash/Flash-Lite has native multimodal vision
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                    prompt
                ]
            )

            text = response.text.strip()
            match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
            raw_json = match.group(1) if match else text
            
            parsed = json.loads(raw_json)
            return ExtractedOptionData.model_validate(parsed)
        except Exception as e:
            return ExtractedOptionData(
                detected=False,
                key_takeaway=f"Failed to parse screenshot: {str(e)}"
            )
