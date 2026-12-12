"""Obsidian uyumlu Markdown (.md) + SQLite hafıza senkronizasyonu ve üst-alt eğitim motoru."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from backend.config import (
    MAX_TOKENS_PRUNING,
    MEMORY_CONTEXT_LINES,
    MEMORY_MAX_LINES,
    MEMORY_VAULT_DIR,
)
from backend.database import Database, utc_now_iso
from backend.llm_router import LLMRouter

logger = logging.getLogger("omega.memory")


class MemoryManager:
    """Her egabot'un ./memory_vault/<egabot_adi>.md dosyasını ve SQLite özetini yönetir."""

    def __init__(self, db: Database, router: LLMRouter) -> None:
        self.db = db
        self.router = router
        MEMORY_VAULT_DIR.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_filename(egabot_name: str) -> Path:
        safe = "".join(c for c in egabot_name if c.isalnum() or c in ("-", "_"))
        return MEMORY_VAULT_DIR / f"{safe}.md"

    def ensure_vault_file(self, egabot: dict[str, Any]) -> Path:
        """Egabot için Obsidian uyumlu YAML frontmatter içeren .md dosyasını hazırlar."""
        path = self._safe_filename(egabot["name"])
        if not path.exists():
            header = (
                "---\n"
                f"egabot: {egabot['name']}\n"
                f"tag: {egabot['tag']}\n"
                f"parent: {egabot.get('parent_name') or 'OMEGA-Core'}\n"
                f"depth: {egabot.get('depth', 1)}\n"
                f"domain: \"{egabot['domain']}\"\n"
                f"created_at: {egabot.get('created_at', utc_now_iso())}\n"
                "---\n\n"
                f"# {egabot['name']} Hafıza Kayıtları\n\n"
                f"- **Uzmanlık Alanı:** {egabot['domain']}\n"
                f"- **Başlangıç Durumu:** OMEGA Core protokolü ile etkinleştirildi.\n"
            )
            path.write_text(header, encoding="utf-8")
        return path

    def ensure_all_vault_files(self) -> None:
        for agent in self.db.list_egabots(active_only=False):
            self.ensure_vault_file(agent)

    def get_recent_context(
        self, egabot_name: str, max_lines: int = MEMORY_CONTEXT_LINES
    ) -> str:
        """Token tasarrufu için yalnızca ilgili egabot'un son 10 satırlık hafızasını döndürür."""
        path = self._safe_filename(egabot_name)
        if not path.exists():
            agent = self.db.get_egabot(egabot_name)
            if not agent:
                return ""
            self.ensure_vault_file(agent)

        lines = [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("---")
        ]
        # YAML anahtar satırlarını atla, yalnızca içerik satırlarını al
        content_lines = [l for l in lines if l.startswith("-") or l.startswith("#")]
        return "\n".join(content_lines[-max_lines:])

    def append_memory(
        self, egabot_name: str, entry: str, source: str = "council"
    ) -> None:
        """Yeni hafıza kaydını .md dosyasına ve SQLite özetine işler; 500 satırı aşarsa sıkıştırır."""
        agent = self.db.get_egabot(egabot_name)
        if not agent:
            return
        path = self.ensure_vault_file(agent)
        timestamp = utc_now_iso()[:16].replace("T", " ")
        clean_entry = " ".join(entry.strip().split())
        line = f"- [{timestamp} | {source}] {clean_entry}\n"

        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)

        recent_summary = self.get_recent_context(egabot_name, max_lines=5)
        self.db.update_egabot_memory_summary(egabot_name, recent_summary)
        self._prune_if_needed(egabot_name, path)

    def train_sub_egabot(
        self, parent_name: str, child_name: str, synthesized_rules: str
    ) -> None:
        """Üst kademe egabot'un sentezlediği kuralları alt egabot'un hafızasına enjekte eder."""
        clean_rules = " ".join(synthesized_rules.strip().split())
        self.append_memory(
            child_name,
            f"ÜST EĞİTİM ({parent_name}): {clean_rules}",
            source="parent-training",
        )
        self.append_memory(
            parent_name,
            f"Alt birim '{child_name}' oluşturuldu ve başlangıç protokolleriyle eğitildi.",
            source="mentorship",
        )

    def _prune_if_needed(self, egabot_name: str, path: Path) -> None:
        """Hafıza dosyası 500 satırı (~4.000 token) geçtiğinde Katman 2 modelle sıkıştırır."""
        all_lines = path.read_text(encoding="utf-8").splitlines()
        if len(all_lines) <= MEMORY_MAX_LINES:
            return

        logger.info(
            "Memory Pruning tetiklendi | egabot=%s lines=%d", egabot_name, len(all_lines)
        )
        # Frontmatter'ı koru
        frontmatter_end = 0
        if all_lines and all_lines[0].strip() == "---":
            for idx in range(1, len(all_lines)):
                if all_lines[idx].strip() == "---":
                    frontmatter_end = idx + 1
                    break

        header_lines = all_lines[:frontmatter_end]
        body_lines = all_lines[frontmatter_end:]
        old_chunk = "\n".join(body_lines[:-20])[:6000]
        recent_tail = body_lines[-20:]

        res = self.router.generate(
            tier=2,
            system_prompt=(
                "Sen OMEGA System hafıza sıkıştırma protokolüsün. Verilen eski kayıtları "
                "en fazla 10 maddelik öz, bilgi kaybı olmayan Türkçe kurallar ve öğrenimler halinde özetle."
            ),
            user_prompt=f"Egabot: {egabot_name}\nEski kayıtlar:\n{old_chunk}",
            max_tokens=MAX_TOKENS_PRUNING,
            expect_json=False,
            temperature=0.2,
        )

        compressed = (
            "\n".join(header_lines)
            + f"\n\n# {egabot_name} Hafıza Kayıtları (Sıkıştırılmış)\n\n"
            + f"## Sıkıştırılmış Arşiv ({utc_now_iso()[:10]})\n"
            + res.text.strip()
            + "\n\n## Güncel Kayıtlar\n"
            + "\n".join(recent_tail)
            + "\n"
        )
        path.write_text(compressed, encoding="utf-8")
        self.db.update_egabot_memory_summary(
            egabot_name, self.get_recent_context(egabot_name, max_lines=5)
        )
