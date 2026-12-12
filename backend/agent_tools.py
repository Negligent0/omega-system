"""1:1 Uzman Sohbeti, Sürükle-Bırak Belge Okuyucu, Onaylı Dosya Üretimi ve Workspace Kısayolları."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from backend.config import BASE_DIR, WORKSPACE_EXCERPT_CHARS
from backend.database import Database, utc_now_iso
from backend.llm_router import LLMRouter
from backend.memory_manager import MemoryManager
from backend.workspace_bridge import WorkspaceBridge

logger = logging.getLogger("omega.agent_tools")

EXPORTS_DIR = BASE_DIR / "exports"
MAX_DIRECT_CHAT_TOKENS = 550
MAX_FILE_EXCERPT_CHARS = 1800

DIRECT_CHAT_SYSTEM_TEMPLATE = (
    "Sen {name} birimisindir (OMEGA System). Uzmanlık alanın: {domain}. "
    "Kullanıcı seninle birebir (1:1) hızlı çalışma oturumu başlattı. "
    "Soğukkanlı, net, teknik ve uygulanabilir yanıt ver. "
    "Eğer kullanıcı kod, şema notu veya belge taslağı istiyorsa bunu JSON içindeki 'suggested_file' "
    "alanına koy (aksi halde null bırak). YALNIZCA geçerli JSON döndür:\n"
    '{{"reply": "kısa ve net yanıt", '
    '"suggested_file": {{"filename": "ornek.py", "content": "..."}} veya null}}'
)


class AgentTools:
    """Birebir uzman oturumu, yerel dosya okuma, onaylı dışa aktarım ve Workspace kısayolları."""

    def __init__(
        self,
        db: Database,
        router: LLMRouter,
        memory: MemoryManager,
        workspace: WorkspaceBridge,
    ) -> None:
        self.db = db
        self.router = router
        self.memory = memory
        self.workspace = workspace
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    def direct_chat(
        self,
        egabot_name: str,
        message: str,
        file_name: str = "",
        file_excerpt: str = "",
    ) -> dict[str, Any]:
        """Tek bir egabot ile Katman 2 (token tasarruflu) 1:1 uzman oturumu yürütür."""
        agent = self.db.get_egabot(egabot_name)
        if not agent:
            return {"ok": False, "error": f"'{egabot_name}' bulunamadı."}

        recent_mem = self.memory.get_recent_context(egabot_name)
        file_block = ""
        if file_excerpt.strip():
            trimmed = file_excerpt.strip()[:MAX_FILE_EXCERPT_CHARS]
            file_block = f"\n\nEklenen Dosya ({file_name or 'belge'}):\n{trimmed}"

        res = self.router.generate(
            tier=2,
            system_prompt=DIRECT_CHAT_SYSTEM_TEMPLATE.format(
                name=agent["name"], domain=agent["domain"]
            ),
            user_prompt=(
                f"Hafıza Özeti:\n{recent_mem or 'Yok'}\n\n"
                f"Kullanıcı Mesajı:\n{message.strip()}{file_block}"
            ),
            max_tokens=MAX_DIRECT_CHAT_TOKENS,
            expect_json=True,
            temperature=0.35,
        )

        parsed = self.router.parse_json_safely(
            res.text,
            fallback={"reply": res.text, "suggested_file": None},
        )
        reply = str(parsed.get("reply") or res.text).strip()
        suggested_file = parsed.get("suggested_file")
        if not isinstance(suggested_file, dict) or not suggested_file.get("filename"):
            suggested_file = None

        self.db.touch_egabot(egabot_name)
        self.memory.append_memory(
            egabot_name,
            f"1:1 Oturum: {message[:70]} -> {reply[:180]}",
            source="direct-1to1",
        )
        self.db.set_state("last_seen", utc_now_iso())

        return {
            "ok": True,
            "egabot": egabot_name,
            "reply": reply,
            "suggested_file": suggested_file,
            "model_used": res.model_used,
            "tokens_used": res.tokens_used,
        }

    @staticmethod
    def extract_file_excerpt(filename: str, raw_bytes: bytes) -> dict[str, Any]:
        """Sürükle-bırak PDF, kod (.py/.ino/.js) veya metin dosyasından en fazla 1.800 karakter çıkarır."""
        ext = Path(filename).suffix.lower()
        text = ""

        if ext == ".pdf":
            try:
                from pypdf import PdfReader  # type: ignore[import-not-found]
                import io

                reader = PdfReader(io.BytesIO(raw_bytes))
                parts = [page.extract_text() or "" for page in reader.pages[:4]]
                text = "\n".join(parts)
            except Exception:
                # pypdf kurulu değilse PDF içindeki okunabilir metin akışlarını güvenli ayıkla
                decoded = raw_bytes.decode("latin-1", errors="ignore")
                chunks = re.findall(r"\(([^()]{4,200})\)", decoded)
                text = " ".join(chunks[:80])
                if not text.strip():
                    text = (
                        f"[PDF dosyası: {filename} ({len(raw_bytes)} bayt). "
                        "Tam PDF metin çıkarımı için .venv içine 'pip install pypdf' ekleyebilirsiniz.]"
                    )
        else:
            text = raw_bytes.decode("utf-8", errors="ignore")

        cleaned = text.strip()
        truncated = len(cleaned) > MAX_FILE_EXCERPT_CHARS
        excerpt = cleaned[:MAX_FILE_EXCERPT_CHARS]
        return {
            "ok": True,
            "filename": Path(filename).name,
            "chars_total": len(cleaned),
            "chars_used": len(excerpt),
            "truncated": truncated,
            "excerpt": excerpt,
        }

    @staticmethod
    def save_approved_export(filename: str, content: str) -> dict[str, Any]:
        """Human-in-the-Loop onayıyla üretilen kodu/raporu güvenli ./exports/ klasörüne yazar."""
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name)
        if not safe_name or safe_name.startswith("."):
            safe_name = "omega_export.md"
        target = (EXPORTS_DIR / safe_name).resolve()
        if not str(target).startswith(str(EXPORTS_DIR.resolve())):
            return {"ok": False, "error": "Geçersiz dosya yolu."}
        target.write_text(content, encoding="utf-8")
        return {
            "ok": True,
            "filename": safe_name,
            "path": str(target),
        }

    def run_weekly_briefing(self) -> dict[str, Any]:
        """Google Calendar yaklaşan etkinliklerinden tek tıkla haftalık OMEGA brifingi üretir."""
        if not self.workspace.is_connected:
            return {
                "ok": False,
                "message": "Workspace pasif modda. Haftalık brifing için önce Workspace Bağla ile OAuth yapın.",
            }
        cal = self.workspace.get_upcoming_events("OMEGA-Core", days=7, max_results=10)
        if not cal.get("ok"):
            return {"ok": False, "message": f"Takvim okunamadı: {cal.get('error')}"}

        events = cal.get("events", [])
        ev_text = (
            "\n".join(f"- {e['summary']} ({e['start']})" for e in events)
            if events
            else "Önümüzdeki 7 gün içinde kayıtlı etkinlik yok."
        )
        res = self.router.generate(
            tier=2,
            system_prompt=(
                "Sen OMEGA Core ve egabot-Social koordinatörüsün. Verilen 7 günlük takvimden "
                "en fazla 5 maddelik stratejik, soğukkanlı bir haftalık brifing ve öncelik önerisi çıkar."
            ),
            user_prompt=f"7 Günlük Takvim:\n{ev_text[:WORKSPACE_EXCERPT_CHARS]}",
            max_tokens=400,
            expect_json=False,
            temperature=0.3,
        )
        return {
            "ok": True,
            "events_count": len(events),
            "briefing": res.text,
            "model_used": res.model_used,
        }

    def export_council_to_workspace(
        self, log_id: int, mode: str, to_email: str = ""
    ) -> dict[str, Any]:
        """Mevcut bir meclis kararını tek tıkla Google Doc veya Gmail Taslak (asla göndermez) yapar."""
        if not self.workspace.is_connected:
            return {"ok": False, "message": "Google Workspace bağlı değil (pasif mod)."}

        log = self.db.get_council_log(log_id)
        if not log:
            return {"ok": False, "message": "Meclis kaydı bulunamadı."}

        title = f"OMEGA Meclis Raporu #{log_id}"
        body = (
            f"OMEGA CORE KARARI:\n{log['omega_verdict']}\n\n"
            f"FORUMS ÖNERGESİ:\n{log['forums_proposal']}\n\n"
            f"KULLANICI GÖREVİ:\n{log['user_prompt']}\n"
        )

        if mode == "doc":
            res = self.workspace.create_research_doc("egabot-Science", title, body)
            return {
                "ok": bool(res.get("ok")),
                "message": f"Google Doc oluşturuldu: {res.get('url')}"
                if res.get("ok")
                else str(res.get("error")),
                "result": res,
            }

        if mode == "draft":
            recipient = to_email.strip() or "me"
            res = self.workspace.create_gmail_draft("egabot-Social", recipient, title, body)
            return {
                "ok": bool(res.get("ok")),
                "message": "Gmail Taslağı kaydedildi (Human-in-the-Loop: gönderilmedi)."
                if res.get("ok")
                else str(res.get("error")),
                "result": res,
            }

        return {"ok": False, "message": "Geçersiz aktarım modu (doc veya draft olmalı)."}
