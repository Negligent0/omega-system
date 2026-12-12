"""Çok katmanlı (Groq + Google AI Studio) LLM yönlendirici, fallback ve token sayacı.

KRİTİK KURAL: gemini-3.8-flash bu projede KESİNLİKLE kullanılmaz.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types as genai_types
from openai import OpenAI

from backend.config import (
    FORBIDDEN_MODELS,
    TIER1_MODELS,
    TIER2_MODELS,
    ModelSpec,
    get_api_keys,
)
from backend.database import Database

logger = logging.getLogger("omega.llm_router")


@dataclass
class LLMResult:
    """Başarılı veya yerel fallback LLM çağrı çıktısı."""

    text: str
    model_used: str
    provider: str
    tokens_used: int
    used_fallback_offline: bool = False


class LLMRouter:
    """Katmanlı (Tier 1 / Tier 2) model yönlendirici ve otomatik 429/hata fallback motoru."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self._groq_key, self._gemini_key = get_api_keys()
        self._groq_client: OpenAI | None = (
            OpenAI(
                api_key=self._groq_key,
                base_url="https://api.groq.com/openai/v1",
                timeout=35.0,
            )
            if self._groq_key and not self._groq_key.startswith("gsk_your_")
            else None
        )
        self._google_client: genai.Client | None = (
            genai.Client(api_key=self._gemini_key)
            if self._gemini_key and not self._gemini_key.startswith("AIza_your_")
            else None
        )

    def _assert_allowed(self, spec: ModelSpec) -> None:
        if spec.model_id in FORBIDDEN_MODELS:
            raise RuntimeError(
                f"KOTA KORUMA İHLALİ: '{spec.model_id}' modeli OMEGA System içinde yasaklıdır."
            )

    def generate(
        self,
        *,
        tier: int,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        expect_json: bool = False,
        temperature: float = 0.4,
    ) -> LLMResult:
        """İlgili katmandaki model zincirini sırayla dener; hata/429 durumunda yedeğe geçer."""
        chain = TIER1_MODELS if tier == 1 else TIER2_MODELS
        errors: list[str] = []

        for spec in chain:
            self._assert_allowed(spec)
            try:
                if spec.provider == "groq":
                    if self._groq_client is None:
                        errors.append(f"groq:{spec.model_id} (API anahtarı eksik)")
                        continue
                    result = self._call_groq(
                        spec=spec,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        max_tokens=max_tokens,
                        expect_json=expect_json,
                        temperature=temperature,
                    )
                elif spec.provider == "google":
                    if self._google_client is None:
                        errors.append(f"google:{spec.model_id} (API anahtarı eksik)")
                        continue
                    result = self._call_google(
                        spec=spec,
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        max_tokens=max_tokens,
                        expect_json=expect_json,
                        temperature=temperature,
                    )
                else:
                    continue

                logger.info(
                    "LLM başarıyla yanıt verdi | tier=%d provider=%s model=%s tokens=%d",
                    tier,
                    result.provider,
                    result.model_used,
                    result.tokens_used,
                )
                self.db.record_token_usage(result.tokens_used, result.model_used)
                self.db.log_model_event(
                    model_used=result.model_used,
                    provider=result.provider,
                    tier=tier,
                    tokens_used=result.tokens_used,
                    success=True,
                )
                return result

            except Exception as exc:
                err_msg = f"{spec.provider}:{spec.model_id} -> {type(exc).__name__}: {exc}"
                errors.append(err_msg)
                self.db.log_model_event(
                    model_used=f"{spec.provider}/{spec.model_id}",
                    provider=spec.provider,
                    tier=tier,
                    tokens_used=0,
                    success=False,
                    fallback_reason=f"{type(exc).__name__}: {exc}",
                )
                logger.warning("Model başarısız, sıradaki yedeğe geçiliyor: %s", err_msg)

        logger.error("Tüm uzak modeller başarısız oldu, çevrimdışı mod devrede: %s", "; ".join(errors))
        offline_text = (
            json.dumps(
                {
                    "status": "offline_fallback",
                    "warning": "Aktif API anahtarı bulunamadı veya tüm ücretsiz kotalar dolu.",
                    "errors": errors[:3],
                },
                ensure_ascii=False,
            )
            if expect_json
            else "OMEGA Core Uyarı: Uzak API katmanlarına erişilemedi. .env dosyasındaki GROQ_API_KEY ve GEMINI_API_KEY değerlerini doğrulayın."
        )
        return LLMResult(
            text=offline_text,
            model_used="omega-local-fallback",
            provider="local",
            tokens_used=0,
            used_fallback_offline=True,
        )

    def _call_groq(
        self,
        *,
        spec: ModelSpec,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        expect_json: bool,
        temperature: float,
    ) -> LLMResult:
        assert self._groq_client is not None
        kwargs: dict[str, Any] = {
            "model": spec.model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if expect_json:
            kwargs["response_format"] = {"type": "json_object"}

        response = self._groq_client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content or ""
        usage = getattr(response, "usage", None)
        total_tokens = int(getattr(usage, "total_tokens", 0) or 0)
        return LLMResult(
            text=content.strip(),
            model_used=f"groq/{spec.model_id}",
            provider="groq",
            tokens_used=total_tokens,
        )

    def _call_google(
        self,
        *,
        spec: ModelSpec,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        expect_json: bool,
        temperature: float,
    ) -> LLMResult:
        assert self._google_client is not None
        config_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "max_output_tokens": max_tokens,
            "temperature": temperature,
        }
        if expect_json and "gemma" not in spec.model_id.lower():
            config_kwargs["response_mime_type"] = "application/json"

        response = self._google_client.models.generate_content(
            model=spec.model_id,
            contents=user_prompt,
            config=genai_types.GenerateContentConfig(**config_kwargs),
        )
        content = (response.text or "").strip()
        usage_meta = getattr(response, "usage_metadata", None)
        total_tokens = int(getattr(usage_meta, "total_token_count", 0) or 0)
        return LLMResult(
            text=content,
            model_used=f"google/{spec.model_id}",
            provider="google",
            tokens_used=total_tokens,
        )

    @staticmethod
    def parse_json_safely(raw_text: str, fallback: dict[str, Any]) -> dict[str, Any]:
        """Markdown kod bloklarına sarılı veya ham JSON çıktısını güvenle ayrıştırır."""
        if not raw_text:
            return fallback
        cleaned = raw_text.strip()
        fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
        if fence_match:
            cleaned = fence_match.group(1).strip()
        else:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end != -1 and end > start:
                cleaned = cleaned[start : end + 1]
        try:
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else fallback
        except json.JSONDecodeError:
            return fallback

    def get_provider_status(self) -> dict[str, Any]:
        """Aktif API yapılandırma ve yasaklı model koruma durumunu döndürür."""
        return {
            "groq_configured": self._groq_client is not None,
            "google_configured": self._google_client is not None,
            "forbidden_models": sorted(FORBIDDEN_MODELS),
            "tier1_chain": [f"{m.provider}/{m.model_id}" for m in TIER1_MODELS],
            "tier2_chain": [f"{m.provider}/{m.model_id}" for m in TIER2_MODELS],
        }
