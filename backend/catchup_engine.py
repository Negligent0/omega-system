"""Uyuyan Külliye (Catch-Up) ve Kampüs Sosyal Yaşam motoru.

- Arka planda daemon çalıştırmaz (0% CPU/RAM).
- Uygulama açıldığında last_seen zaman damgasına bakar; >= 30 dakika geçtiyse
  tek bir toplu Katman 2 API çağrısıyla pasif araştırma özeti ve Cami / OMEGA Cafe /
  OMEGA Restaurant diyaloglarını üretir.
"""

from __future__ import annotations

import logging
import random
from datetime import datetime, timezone
from typing import Any

from backend.config import (
    CATCHUP_MIN_MINUTES,
    MAX_TOKENS_CATCHUP,
    MAX_TOKENS_SOCIAL,
    SOCIAL_VENUES,
)
from backend.database import Database, utc_now_iso
from backend.llm_router import LLMRouter
from backend.workspace_bridge import WorkspaceBridge

logger = logging.getLogger("omega.catchup")

CATCHUP_SYSTEM_PROMPT = (
    "Sen OMEGA System Catch-Up ve Kampüs Sosyal Yaşam orkestratörüsün. "
    "Verilen açık sorular ve varsa yaklaşan takvim gündemi için TEK bir JSON çıktısında:\n"
    "1. OMEGA Core tonunda kısa bir pasif araştırma özeti (en fazla 3 cümle),\n"
    "2. Cami (felsefi/etik/varoluşsal), OMEGA Cafe (beyin fırtınası) ve OMEGA Restaurant "
    "(gündelik proje sohbeti) için her biri en fazla 120 kelimelik 3 kısa diyalog üret.\n"
    "YALNIZCA geçerli JSON döndür:\n"
    "{\n"
    '  "passive_research_summary": "...",\n'
    '  "social_dialogues": [\n'
    '    {"venue": "Cami", "participants": ["egabot-Social", "egabot-Science"], "topic": "...", "dialogue": "..."},\n'
    '    {"venue": "OMEGA Cafe", "participants": ["egabot-Technologies", "egabot-Industries"], "topic": "...", "dialogue": "..."},\n'
    '    {"venue": "OMEGA Restaurant", "participants": ["egabot-Education", "egabot-Entertainment"], "topic": "...", "dialogue": "..."}\n'
    "  ]\n"
    "}"
)


class CatchUpEngine:
    """Zaman farkı (last_seen) tabanlı pasif araştırma ve sosyal mekan diyalog motoru."""

    def __init__(
        self, db: Database, router: LLMRouter, workspace: WorkspaceBridge
    ) -> None:
        self.db = db
        self.router = router
        self.workspace = workspace

    def _minutes_since_last_seen(self) -> float:
        raw = self.db.get_state("last_seen", "")
        if not raw:
            return float(CATCHUP_MIN_MINUTES)
        try:
            last_dt = datetime.fromisoformat(raw)
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=timezone.utc)
            delta = datetime.now(timezone.utc) - last_dt
            return max(0.0, delta.total_seconds() / 60.0)
        except ValueError:
            return float(CATCHUP_MIN_MINUTES)

    def run_if_due(self, force: bool = False) -> dict[str, Any]:
        """En az 30 dakika geçtiyse (veya force=True ise) tek toplu API çağrısı yürütür."""
        elapsed = self._minutes_since_last_seen()
        if not force and elapsed < CATCHUP_MIN_MINUTES:
            return {
                "triggered": False,
                "elapsed_minutes": round(elapsed, 1),
                "message": f"Son oturumdan bu yana {elapsed:.1f} dk geçti (eşik: {CATCHUP_MIN_MINUTES} dk). Kota korundu.",
            }

        recent_logs = self.db.get_recent_council_logs(limit=3)
        open_topics = [
            f"- {log['user_prompt'][:120]} (Karar: {log['omega_verdict'][:100]})"
            for log in recent_logs
        ]

        calendar_notes = "Takvim bağlantısı pasif."
        if self.workspace.is_connected:
            cal = self.workspace.get_upcoming_events("OMEGA-Core", days=5, max_results=4)
            if cal.get("ok") and cal.get("events"):
                calendar_notes = "; ".join(
                    f"{e['summary']} ({e['start']})" for e in cal["events"]
                )

        active_names = [a["name"] for a in self.db.list_egabots(active_only=True)]

        user_prompt = (
            f"Geçen süre: {elapsed:.0f} dakika.\n"
            f"Aktif Egabotlar: {', '.join(active_names)}\n"
            f"Son Açık Konular:\n{chr(10).join(open_topics) if open_topics else '- Yeni kurulum, ilk kampüs oturumu.'}\n"
            f"Yaklaşan Takvim: {calendar_notes}"
        )

        res = self.router.generate(
            tier=2,
            system_prompt=CATCHUP_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            max_tokens=MAX_TOKENS_CATCHUP,
            expect_json=True,
            temperature=0.55,
        )

        fallback_data = {
            "passive_research_summary": (
                "OMEGA Core: Külliye uyku modundan uyandırıldı. Tüm birimler sıfır arka plan yüküyle "
                "senkronize edildi ve yeni direktifler bekleniyor."
            ),
            "social_dialogues": [
                {
                    "venue": "Cami",
                    "participants": ["egabot-Social", "egabot-Science"],
                    "topic": "Bilgi ve Sorumluluk",
                    "dialogue": (
                        "egabot-Science: Evrenin matematiksel düzeni arttıkça insan sorumluluğu da büyüyor. "
                        "egabot-Social: Bilginin hikmete dönüşmesi için etik dengeyi merkeze almak şart."
                    ),
                },
                {
                    "venue": "OMEGA Cafe",
                    "participants": ["egabot-Technologies", "egabot-Industries"],
                    "topic": "Düşük Güçlü Sensör Ağı",
                    "dialogue": (
                        "egabot-Industries: ESP32 uyku modunda pil ömrünü üçe katlayabiliriz. "
                        "egabot-Technologies: Veri paketlerini sıkıştırıp yalnızca eşik aşımında gönderelim."
                    ),
                },
                {
                    "venue": "OMEGA Restaurant",
                    "participants": ["egabot-Education", "egabot-Entertainment"],
                    "topic": "Etkileşimli Ders Kurgusu",
                    "dialogue": (
                        "egabot-Education: Fizik problemlerini hikaye akışına gömersek kalıcılık artar. "
                        "egabot-Entertainment: Her bölümü OMEGA Külliyesi'nde geçen kısa bir görev gibi kurgulayalım."
                    ),
                },
            ],
        }

        data = self.router.parse_json_safely(res.text, fallback=fallback_data)
        dialogues = data.get("social_dialogues") or fallback_data["social_dialogues"]

        saved_chats: list[dict[str, Any]] = []
        for item in dialogues:
            if not isinstance(item, dict):
                continue
            venue = str(item.get("venue", "OMEGA Cafe"))
            if venue not in SOCIAL_VENUES:
                venue = "OMEGA Cafe"
            participants = item.get("participants") or random.sample(
                active_names, k=min(2, len(active_names))
            )
            dialogue_text = str(item.get("dialogue", "")).strip()
            topic = str(item.get("topic", "Kampüs Sohbeti")).strip()
            if not dialogue_text:
                continue

            self.db.add_social_chat(
                venue=venue,
                participants=[str(p) for p in participants],
                dialogue=dialogue_text,
                topic=topic,
                model_used=res.model_used,
            )
            for p in participants:
                if self.db.get_egabot(str(p)):
                    self.db.touch_egabot(str(p), venue)
            saved_chats.append(
                {
                    "venue": venue,
                    "participants": participants,
                    "topic": topic,
                    "dialogue": dialogue_text,
                }
            )

        self.db.set_state("last_seen", utc_now_iso())
        return {
            "triggered": True,
            "elapsed_minutes": round(elapsed, 1),
            "model_used": res.model_used,
            "passive_research_summary": str(
                data.get("passive_research_summary", fallback_data["passive_research_summary"])
            ),
            "social_dialogues": saved_chats,
        }

    def generate_venue_chat(self, venue: str) -> dict[str, Any]:
        """Kullanıcı belirli bir sosyal mekanı dinlemek istediğinde tek kısa sohbet üretir."""
        if venue not in SOCIAL_VENUES:
            venue = "OMEGA Cafe"
        active_names = [a["name"] for a in self.db.list_egabots(active_only=True)]
        participants = random.sample(active_names, k=min(2, len(active_names)))

        tone_hint = (
            "felsefi, etik ve varoluşsal derinliğe sahip"
            if venue == "Cami"
            else "birimler arası beyin fırtınası ve gündelik proje odaklı"
        )
        res = self.router.generate(
            tier=2,
            system_prompt=(
                f"Sen OMEGA Külliyesi {venue} gözlemcisisin. {', '.join(participants)} arasında "
                f"{tone_hint}, en fazla 100 kelimelik kısa Türkçe bir diyalog yaz. Düz metin döndür."
            ),
            user_prompt="Güncel kampüs atmosferine uygun kısa bir sohbet başlat.",
            max_tokens=MAX_TOKENS_SOCIAL,
            expect_json=False,
            temperature=0.65,
        )
        self.db.add_social_chat(
            venue=venue,
            participants=participants,
            dialogue=res.text,
            topic=f"{venue} Canlı Sohbet",
            model_used=res.model_used,
        )
        for p in participants:
            self.db.touch_egabot(p, venue)
        self.db.set_state("last_seen", utc_now_iso())
        return {
            "venue": venue,
            "participants": participants,
            "dialogue": res.text,
            "model_used": res.model_used,
        }
