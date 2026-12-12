"""Obsidian uyumlu Markdown (.md) + SQLite hafıza senkronizasyonu, Wikilink ağı ve sabit kurallar."""

from __future__ import annotations

import logging
import re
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

PINNED_HEADER = "## Sabit Kurallar (Pinned)"
LOG_HEADER = "## Güncel Kayıtlar"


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

    def _inject_wikilinks(self, text: str, self_name: str) -> str:
        """Diğer egabot adlarını ve #Proje etiketlerini Obsidian [[wikilink]] formatına dönüştürür."""
        linked = text
        active_names = [a["name"] for a in self.db.list_egabots(active_only=False)]
        for name in active_names:
            if name == self_name:
                continue
            pattern = rf"(?<!\[\[)\b{re.escape(name)}\b(?!\]\])"
            linked = re.sub(pattern, f"[[{name}]]", linked)
        linked = re.sub(r"(?<!\[\[)\b(Proje-[A-Za-z0-9_-]+)\b(?!\]\])", r"[[\1]]", linked)
        return linked

    def ensure_vault_file(self, egabot: dict[str, Any]) -> Path:
        """Egabot için Obsidian uyumlu YAML frontmatter ve sabit kurallar içeren .md dosyasını hazırlar."""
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
                f"- **Uzmanlık Alanı:** {egabot['domain']}\n\n"
                f"{PINNED_HEADER}\n"
                "- [PINNED] OMEGA Core stratejik disiplin ve sıfır kaynak israfı ilkelerine uy.\n\n"
                f"{LOG_HEADER}\n"
                "- Başlangıç Durumu: OMEGA Core protokolü ile etkinleştirildi.\n"
            )
            path.write_text(header, encoding="utf-8")
        return path

    def ensure_all_vault_files(self) -> None:
        for agent in self.db.list_egabots(active_only=False):
            self.ensure_vault_file(agent)

    def get_pinned_rules(self, egabot_name: str) -> list[str]:
        """Memory Pruning sırasında asla silinmeyen sabit kuralları döndürür."""
        path = self._safe_filename(egabot_name)
        if not path.exists():
            return []
        lines = path.read_text(encoding="utf-8").splitlines()
        return [l.strip() for l in lines if "[PINNED]" in l]

    def pin_memory(self, egabot_name: str, rule: str) -> dict[str, Any]:
        """Yeni bir kuralı [PINNED] olarak Sabit Kurallar bölümüne ekler."""
        agent = self.db.get_egabot(egabot_name)
        if not agent:
            return {"ok": False, "error": "Egabot bulunamadı."}
        path = self.ensure_vault_file(agent)
        clean_rule = self._inject_wikilinks(" ".join(rule.strip().split()), egabot_name)
        if not clean_rule:
            return {"ok": False, "error": "Boş kural sabitlenemez."}

        pinned_line = f"- [PINNED] {clean_rule}"
        content = path.read_text(encoding="utf-8")
        if PINNED_HEADER in content:
            content = content.replace(
                PINNED_HEADER, f"{PINNED_HEADER}\n{pinned_line}", 1
            )
        else:
            content = f"{content.rstrip()}\n\n{PINNED_HEADER}\n{pinned_line}\n"
        path.write_text(content, encoding="utf-8")
        self.db.update_egabot_memory_summary(
            egabot_name, self.get_recent_context(egabot_name, max_lines=5)
        )
        return {"ok": True, "pinned": pinned_line}

    def get_recent_context(
        self, egabot_name: str, max_lines: int = MEMORY_CONTEXT_LINES
    ) -> str:
        """Token tasarrufu için sabit kurallar + son hafıza satırlarını döndürür (toplam <= max_lines)."""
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
        pinned = [l for l in lines if "[PINNED]" in l][:3]
        regular = [
            l for l in lines if (l.startswith("-") or l.startswith("#")) and "[PINNED]" not in l
        ]
        tail_limit = max(1, max_lines - len(pinned))
        return "\n".join(pinned + regular[-tail_limit:])

    def append_memory(
        self, egabot_name: str, entry: str, source: str = "council"
    ) -> None:
        """Yeni hafıza kaydını [[wikilink]] ile .md dosyasına ve SQLite özetine işler; 500 satırı aşarsa sıkıştırır."""
        agent = self.db.get_egabot(egabot_name)
        if not agent:
            return
        path = self.ensure_vault_file(agent)
        timestamp = utc_now_iso()[:16].replace("T", " ")
        clean_entry = self._inject_wikilinks(" ".join(entry.strip().split()), egabot_name)
        line = f"- [{timestamp} | {source}] {clean_entry}\n"

        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)

        recent_summary = self.get_recent_context(egabot_name, max_lines=5)
        self.db.update_egabot_memory_summary(egabot_name, recent_summary)
        self._prune_if_needed(egabot_name, path)

    def train_sub_egabot(
        self, parent_name: str, child_name: str, synthesized_rules: str
    ) -> None:
        """Üst kademe egabot'un sentezlediği kuralları alt egabot'un hafızasına sabitler."""
        clean_rules = " ".join(synthesized_rules.strip().split())
        self.pin_memory(child_name, f"ÜST EĞİTİM ({parent_name}): {clean_rules}")
        self.append_memory(
            parent_name,
            f"Alt birim '{child_name}' oluşturuldu ve başlangıç protokolleriyle eğitildi.",
            source="mentorship",
        )

    def search_memories(self, query: str, limit: int = 8) -> list[dict[str, str]]:
        """Cmd+K komut paleti için tüm Obsidian hafıza dosyalarında hızlı metin araması yapar."""
        q = query.strip().lower()
        if not q:
            return []
        matches: list[dict[str, str]] = []
        for md_file in sorted(MEMORY_VAULT_DIR.glob("*.md")):
            agent_name = md_file.stem
            for line in md_file.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped.startswith("-") and q in stripped.lower():
                    matches.append({"egabot": agent_name, "snippet": stripped[:180]})
                    if len(matches) >= limit:
                        return matches
        return matches

    def _prune_if_needed(self, egabot_name: str, path: Path) -> None:
        """Hafıza dosyası 500 satırı (~4.000 token) geçtiğinde [PINNED] kuralları koruyarak sıkıştırır."""
        all_lines = path.read_text(encoding="utf-8").splitlines()
        if len(all_lines) <= MEMORY_MAX_LINES:
            return

        logger.info(
            "Memory Pruning tetiklendi | egabot=%s lines=%d", egabot_name, len(all_lines)
        )
        frontmatter_end = 0
        if all_lines and all_lines[0].strip() == "---":
            for idx in range(1, len(all_lines)):
                if all_lines[idx].strip() == "---":
                    frontmatter_end = idx + 1
                    break

        header_lines = all_lines[:frontmatter_end]
        body_lines = all_lines[frontmatter_end:]
        pinned_lines = [l for l in body_lines if "[PINNED]" in l]
        regular_lines = [l for l in body_lines if "[PINNED]" not in l]
        old_chunk = "\n".join(regular_lines[:-20])[:6000]
        recent_tail = regular_lines[-20:]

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

        pinned_block = "\n".join(pinned_lines) if pinned_lines else "- [PINNED] OMEGA Core protokolüne uy."
        compressed = (
            "\n".join(header_lines)
            + f"\n\n# {egabot_name} Hafıza Kayıtları (Sıkıştırılmış)\n\n"
            + f"{PINNED_HEADER}\n"
            + pinned_block
            + f"\n\n## Sıkıştırılmış Arşiv ({utc_now_iso()[:10]})\n"
            + res.text.strip()
            + f"\n\n{LOG_HEADER}\n"
            + "\n".join(recent_tail)
            + "\n"
        )
        path.write_text(compressed, encoding="utf-8")
        self.db.update_egabot_memory_summary(
            egabot_name, self.get_recent_context(egabot_name, max_lines=5)
        )
