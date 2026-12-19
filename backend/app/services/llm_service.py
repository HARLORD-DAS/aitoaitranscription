import json
from typing import Any, Dict, Optional
import httpx

from app.config.settings import Settings, get_settings


class LLMService:
    """Configurable LLM provider adapter (Gemini API with deterministic fallback guard)."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.llm_configured and self.settings.llm_provider.lower() == "gemini"

    def status_summary(self) -> Dict[str, Any]:
        return {
            "provider": self.settings.llm_provider,
            "model": self.settings.gemini_model,
            "configured": self.is_configured,
            "mode": "gemini_hybrid" if self.is_configured else "deterministic_rules",
        }

    async def generate_structured_json(
        self,
        *,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.1,
    ) -> Optional[Dict[str, Any]]:
        """Invoke Gemini REST API for structured JSON analysis. Returns None if not configured or on error."""
        if not self.is_configured:
            return None

        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        body = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(endpoint, json=body)
            if resp.status_code != 200:
                return None
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return None
            text = (
                candidates[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            if not text:
                return None
            return json.loads(text)
        except Exception:
            return None


def get_llm_service() -> LLMService:
    return LLMService()
