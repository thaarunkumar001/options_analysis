"""Unified LLM client supporting multi-model routing per agent role."""
import json
import os
import re
from typing import Type, TypeVar, Optional
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

T = TypeVar("T", bound=BaseModel)

TIMEOUT_SECONDS = 15


class LLMClient:
    def __init__(self, api_key: str = None, timeout: int = TIMEOUT_SECONDS):
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY", "")
        self.timeout = timeout
        
        # Dedicated model per agent tier (falls back to defaults if not specified)
        self.model_analyst = os.getenv("MODEL_ANALYST", "gemini-3.1-flash-lite")
        self.model_researcher = os.getenv("MODEL_RESEARCHER", "gemma-4-26b-a4b-it")
        self.model_trader = os.getenv("MODEL_TRADER", "gemma-4-31b-it")

        self._client = None
        if self.api_key and not self.api_key.startswith("your_"):
            try:
                from google import genai
                self._client = genai.Client(api_key=self.api_key)
            except Exception:
                self._client = None

    def is_configured(self) -> bool:
        """Returns True if a real API key is present."""
        return bool(self._client and self.api_key and not self.api_key.startswith("your_"))

    def call_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_class: Type[T],
        model_name: Optional[str] = None
    ) -> T:
        """Calls the specific model with a timeout and returns a validated Pydantic model."""
        target_model = model_name or self.model_analyst

        if not self.is_configured():
            return self._build_offline_fallback(schema_class, "LLM API Key not configured in .env.")

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(self._do_call, target_model, system_prompt, user_prompt, schema_class)
            try:
                return future.result(timeout=self.timeout)
            except TimeoutError:
                return self._build_offline_fallback(
                    schema_class,
                    f"Agent call ({target_model}) timed out after {self.timeout}s."
                )
            except Exception as e:
                return self._build_offline_fallback(schema_class, f"API error ({target_model}): {str(e)}")

    def _do_call(self, model: str, system_prompt: str, user_prompt: str, schema_class: Type[T]) -> T:
        prompt = (
            f"{system_prompt}\n\n"
            f"Input Data:\n{user_prompt}\n\n"
            f"Respond with a valid JSON object matching this schema:\n"
            f"{json.dumps(schema_class.model_json_schema())}"
        )
        response = self._client.models.generate_content(
            model=model,
            contents=prompt,
        )
        text = response.text.strip()
        
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        raw_json = match.group(1) if match else text
        
        parsed = json.loads(raw_json)
        return schema_class.model_validate(parsed)

    def _build_offline_fallback(self, schema_class: Type[T], error_msg: str = None) -> T:
        name = schema_class.__name__
        msg = error_msg or "Safe mode fallback."

        if name == "AnalystReport":
            return schema_class(
                agent_name="Fast Fallback Analyst",
                bias="UNCLEAR",
                confidence=0.0,
                key_observations=[msg],
                risks_or_uncertainties=["Model fallback active."],
                missing_data_notes=["Fallback triggered."]
            )
        elif name == "ResearchDebateReport":
            return schema_class(
                role="FALLBACK_RESEARCH",
                core_thesis=msg,
                supporting_arguments=[],
                counter_arguments_to_opposing_view=[],
                invalidation_criteria=["Fallback triggered."]
            )
        elif name == "TraderProposal":
            return schema_class(
                proposed_action="NO_TRADE",
                suggested_contract_type="INDEX_ONLY",
                rationale_summary=msg,
                holding_horizon="INTRADAY",
                primary_risks=["Agent execution fallback; forced NO_TRADE."]
            )
        elif name == "RiskManagerReview":
            return schema_class(
                verdict="NO_TRADE",
                checks_passed=[],
                checks_failed=["Model check"],
                comments=msg
            )
        return schema_class()
