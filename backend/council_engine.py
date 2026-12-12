"""OMEGA Core Rektörlük Meclisi motoru.

Akış:
1. egabot-Forums Ön Filtresi (Katman 1) -> Ham fikri bilimsel önergeye dönüştürür.
2. Koşullu Workspace Okuma -> Yalnızca görev açıkça gerektiriyorsa Drive/Calendar sorgulanır.
3. Tek Çağrılı Rektörlük Meclisi (Single-Shot Council, Katman 1, max 1200 token) -> Tüm üyeler tek JSON'da.
4. Containment Protocol -> Alt ajan üretimi (max 16 aktif, derinlik <= 2, 3 gün pasif arşivleme).
5. Dinamik Bina İnşası -> %75+ onay çıkarsa egabot-Building boş 12 parselden birine inşa eder.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from backend.config import (
    BUILDING_APPROVAL_THRESHOLD,
    MAX_ACTIVE_EGABOTS,
    MAX_HIERARCHY_DEPTH,
    MAX_TOKENS_COUNCIL,
    MAX_TOKENS_FORUMS,
    SUB_EGABOT_TAG_PREFIX,
)
from backend.database import Database, utc_now_iso
from backend.llm_router import LLMRouter
from backend.memory_manager import MemoryManager
from backend.workspace_bridge import WorkspaceBridge

logger = logging.getLogger("omega.council")

FORUMS_SYSTEM_PROMPT = (
    "Sen egabot-Forums'sun (OMEGA System bilimsel ön filtre birimi). "
    "Kullanıcının ham fikrini bilimsel tutarlılık, fizik/matematik temeli ve tartışma açıları "
    "bakımından inceleyip Rektörlük Meclisi için kısa bir bilimsel önergeye dönüştür. "
    "YALNIZCA geçerli JSON döndür:\n"
    '{"scientific_proposal": "2-4 cümlelik yapılandırılmış önerge", '
    '"key_angles": ["açı 1", "açı 2"], '
    '"needs_workspace": false, '
    '"workspace_type": "none|drive|calendar|both", '
    '"workspace_query": "varsa kısa arama terimi"}'
)

COUNCIL_SYSTEM_PROMPT = (
    "Sen OMEGA Core'sun (Combine Overwatch ve GLaDOS tonunda: soğukkanlı, stratejik, kurumsal, analitik). "
    "Tek bir JSON yanıtında tüm Rektörlük Meclisi egabotlarının kısa uzmanlık görüşlerini ve OMEGA Core nihai kararını üret. "
    "Gereksiz uzatma yapma. YALNIZCA geçerli JSON döndür:\n"
    "{\n"
    '  "omega_verdict": "OMEGA Core stratejik kararı (Overwatch/GLaDOS tonunda, 2-4 cümle)",\n'
    '  "member_opinions": {"egabot-Science": "...", "egabot-Technologies": "...", ...},\n'
    '  "action_items": ["somut adım 1", "somut adım 2"],\n'
    '  "sub_egabot_proposal": {"needed": false, "name": "egabot-Ornek", "domain": "...", "parent_name": "egabot-Science", "initial_rules": "..."},\n'
    '  "building_proposal": {"needed": false, "name": "Bina Adı", "description": "...", "approval_ratio": 0.0},\n'
    '  "workspace_action": {"type": "none", "agent": "egabot-Science", "title": "", "to": "", "body": ""}\n'
    "}"
)


class CouncilEngine:
    """egabot-Forums ön filtresi + Single-Shot Rektörlük Meclisi orkestratörü."""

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

    def run_council(self, user_prompt: str) -> dict[str, Any]:
        """Kullanıcı görevini tam OMEGA protokolünden geçirir."""
        active_agents = self.db.list_egabots(active_only=True)
        forums_mem = self.memory.get_recent_context("egabot-Forums")

        # 1. ADIM: egabot-Forums Ön Filtresi
        forums_res = self.router.generate(
            tier=1,
            system_prompt=FORUMS_SYSTEM_PROMPT,
            user_prompt=(
                f"Son Hafıza:\n{forums_mem or 'Yok'}\n\n"
                f"Kullanıcı Girdisi:\n{user_prompt}"
            ),
            max_tokens=MAX_TOKENS_FORUMS,
            expect_json=True,
            temperature=0.3,
        )
        forums_data = self.router.parse_json_safely(
            forums_res.text,
            fallback={
                "scientific_proposal": f"Önerge (Doğrudan Aktarım): {user_prompt}",
                "key_angles": ["Teknik fizibilite", "Kaynak verimliliği"],
                "needs_workspace": self.workspace.should_query_workspace(user_prompt),
                "workspace_type": "both"
                if self.workspace.should_query_workspace(user_prompt)
                else "none",
                "workspace_query": user_prompt[:40],
            },
        )
        proposal_text = str(forums_data.get("scientific_proposal", user_prompt))
        self.db.touch_egabot("egabot-Forums", "Rektörlük Meclis Salonu")

        # 2. ADIM: Koşullu Google Workspace Okuma (Tasarruf Kuralı)
        workspace_used = False
        workspace_context_parts: list[str] = []
        wants_ws = bool(forums_data.get("needs_workspace")) or self.workspace.should_query_workspace(user_prompt)

        if wants_ws and self.workspace.is_connected:
            ws_type = str(forums_data.get("workspace_type", "both")).lower()
            ws_query = str(forums_data.get("workspace_query", "")).strip() or user_prompt[:30]

            if ws_type in ("drive", "both"):
                drive_res = self.workspace.search_and_read_drive("egabot-Science", ws_query)
                if drive_res.get("ok") and drive_res.get("items"):
                    workspace_used = True
                    for item in drive_res["items"]:
                        workspace_context_parts.append(
                            f"[Drive: {item['name']}] {item['excerpt']}"
                        )

            if ws_type in ("calendar", "both"):
                cal_res = self.workspace.get_upcoming_events("egabot-Social", days=7)
                if cal_res.get("ok") and cal_res.get("events"):
                    workspace_used = True
                    ev_str = "; ".join(
                        f"{e['summary']} ({e['start']})" for e in cal_res["events"]
                    )
                    workspace_context_parts.append(f"[Takvim (7 gün)] {ev_str}")

        workspace_context = "\n".join(workspace_context_parts)

        # 3. ADIM: Tek Çağrılı Rektörlük Meclisi (Single-Shot Council)
        roster_lines = []
        for ag in active_agents:
            mem_tail = self.memory.get_recent_context(ag["name"], max_lines=3)
            roster_lines.append(
                f"- {ag['name']} (Derinlik {ag['depth']} | {ag['domain']}): {mem_tail or 'Yeni birim'}"
            )

        council_user_prompt = (
            f"Aktif Meclis Üyeleri ({len(active_agents)}/{MAX_ACTIVE_EGABOTS}):\n"
            + "\n".join(roster_lines)
            + f"\n\negabot-Forums Bilimsel Önergesi:\n{proposal_text}\n"
            + (
                f"\nGoogle Workspace Bağlamı:\n{workspace_context}\n"
                if workspace_context
                else ""
            )
            + f"\nKullanıcı Asıl İsteği:\n{user_prompt}"
        )

        council_res = self.router.generate(
            tier=1,
            system_prompt=COUNCIL_SYSTEM_PROMPT,
            user_prompt=council_user_prompt,
            max_tokens=MAX_TOKENS_COUNCIL,
            expect_json=True,
            temperature=0.35,
        )

        default_council = {
            "omega_verdict": (
                "OMEGA Core: Uzak muhakeme katmanı şu an beklemede. "
                "Önerge yerel arşive kaydedildi; API anahtarları doğrulandığında tam sentez yürütülecektir."
            ),
            "member_opinions": {
                "egabot-Forums": proposal_text,
                "egabot-Technologies": "Yerel mimari hazır; aktif model bağlantısı bekleniyor.",
            },
            "action_items": [".env dosyasındaki GROQ_API_KEY ve GEMINI_API_KEY alanlarını kontrol edin."],
            "sub_egabot_proposal": {"needed": False},
            "building_proposal": {"needed": False},
            "workspace_action": {"type": "none"},
        }
        council_data = self.router.parse_json_safely(council_res.text, fallback=default_council)
        omega_verdict = str(council_data.get("omega_verdict", default_council["omega_verdict"]))

        # 4. ADIM: Containment Protocol (Alt Egabot Üretimi)
        spawn_report = self._handle_sub_egabot_proposal(
            council_data.get("sub_egabot_proposal") or {}
        )

        # 5. ADIM: Dinamik Bina İnşası (%75+ Meclis Onayı)
        building_report = self._handle_building_proposal(
            council_data.get("building_proposal") or {}
        )

        # 6. ADIM: Koşullu Workspace Çıktı Aksiyonu (Sadece Doc oluşturma veya Gmail Taslak)
        workspace_action_report = self._handle_workspace_action(
            council_data.get("workspace_action") or {}
        )

        # 7. ADIM: Hafıza Güncelleme & Konum Güncelleme
        opinions = council_data.get("member_opinions") or {}
        if isinstance(opinions, dict):
            for agent_name, opinion in opinions.items():
                if self.db.get_egabot(agent_name):
                    self.db.touch_egabot(agent_name, "Rektörlük Meclis Salonu")
                    self.memory.append_memory(
                        agent_name,
                        f"Konu: {user_prompt[:80]} -> Görüş: {str(opinion)[:220]}",
                        source="council",
                    )

        self.memory.append_memory(
            "egabot-Forums",
            f"Önerge üretildi: {proposal_text[:200]}",
            source="forums-filter",
        )

        total_tokens = forums_res.tokens_used + council_res.tokens_used
        log_id = self.db.add_council_log(
            user_prompt=user_prompt,
            forums_proposal=proposal_text,
            workspace_used=workspace_used,
            workspace_context=workspace_context,
            council_payload=council_data,
            omega_verdict=omega_verdict,
            model_used=council_res.model_used,
            tokens_used=total_tokens,
        )
        self.db.set_state("last_seen", utc_now_iso())

        return {
            "log_id": log_id,
            "forums_proposal": proposal_text,
            "forums_angles": forums_data.get("key_angles", []),
            "workspace_used": workspace_used,
            "omega_verdict": omega_verdict,
            "member_opinions": opinions if isinstance(opinions, dict) else {},
            "action_items": council_data.get("action_items", []),
            "spawn_report": spawn_report,
            "building_report": building_report,
            "workspace_action_report": workspace_action_report,
            "models_used": {
                "forums": forums_res.model_used,
                "council": council_res.model_used,
            },
            "tokens_used": total_tokens,
        }

    def _handle_sub_egabot_proposal(self, proposal: dict[str, Any]) -> dict[str, Any]:
        """Containment Protocol: max 16 aktif, max derinlik 2, OMEGA etiketi, 3 gün pasif arşiv."""
        if not isinstance(proposal, dict) or not proposal.get("needed"):
            return {"created": False}

        raw_name = str(proposal.get("name", "")).strip()
        domain = str(proposal.get("domain", "Özel Araştırma Birimi")).strip()
        parent_name = str(proposal.get("parent_name", "egabot-Science")).strip()
        initial_rules = str(
            proposal.get("initial_rules", "OMEGA Core stratejik disiplin ilkelerine uy.")
        ).strip()

        if not raw_name:
            return {"created": False, "reason": "Geçersiz alt egabot adı."}

        clean_name = re.sub(r"[^A-Za-z0-9_-]", "", raw_name)
        if not clean_name.lower().startswith("egabot-"):
            clean_name = f"egabot-{clean_name}"

        if self.db.get_egabot(clean_name):
            return {"created": False, "reason": f"{clean_name} zaten mevcut."}

        parent = self.db.get_egabot(parent_name)
        if not parent or parent.get("status") != "active":
            return {"created": False, "reason": f"Üst egabot '{parent_name}' bulunamadı."}

        # Sert Sınır: Maksimum derinlik 2 (torun egabot yasak)
        if int(parent["depth"]) >= MAX_HIERARCHY_DEPTH:
            return {
                "created": False,
                "reason": (
                    f"Containment Protocol İhlali: {parent_name} zaten 2. katman alt egabot; "
                    "torun egabot üretilemez."
                ),
            }

        # Sert Sınır: Maksimum 16 aktif egabot
        archived_name: str | None = None
        if self.db.count_active_egabots() >= MAX_ACTIVE_EGABOTS:
            archived_name = self.db.archive_oldest_inactive_sub_egabot()
            if not archived_name:
                return {
                    "created": False,
                    "reason": (
                        "Containment Protocol: 16 aktif egabot kotası dolu ve 3 günden uzun "
                        "süredir pasif alt egabot bulunamadı."
                    ),
                }

        tag = f"{SUB_EGABOT_TAG_PREFIX}-{clean_name.replace('egabot-', '').upper()}"
        created = self.db.create_sub_egabot(
            name=clean_name,
            tag=tag,
            domain=domain,
            parent_name=parent_name,
            color=parent.get("color", "#38bdf8"),
        )
        self.memory.ensure_vault_file(created)
        self.memory.train_sub_egabot(parent_name, clean_name, initial_rules)
        return {
            "created": True,
            "egabot": created,
            "archived_to_free_slot": archived_name,
        }

    def _handle_building_proposal(self, proposal: dict[str, Any]) -> dict[str, Any]:
        """Meclis onayı >= %75 ise egabot-Building boş 12 parselden birine yeni bina inşa eder."""
        if not isinstance(proposal, dict) or not proposal.get("needed"):
            return {"constructed": False}

        try:
            ratio = float(proposal.get("approval_ratio", 0.0))
        except (TypeError, ValueError):
            ratio = 0.0

        name = str(proposal.get("name", "")).strip()
        description = str(proposal.get("description", "Yeni OMEGA araştırma tesisi")).strip()

        if not name or ratio < BUILDING_APPROVAL_THRESHOLD:
            return {
                "constructed": False,
                "reason": f"Onay oranı ({ratio:.0%}) %75 eşiğini karşılamadı.",
            }

        building = self.db.construct_building(
            name=name,
            description=description,
            built_by="egabot-Building",
            color="#facc15",
        )
        if not building:
            return {
                "constructed": False,
                "reason": "Kampüsteki 12 dinamik arsa parselinin tamamı dolu.",
            }

        self.db.touch_egabot("egabot-Building", name)
        self.memory.append_memory(
            "egabot-Building",
            f"Parsel #{building['parcel_index']} üzerine '{name}' inşa edildi (Onay: {ratio:.0%}).",
            source="construction",
        )
        return {"constructed": True, "building": building, "approval_ratio": ratio}

    def _handle_workspace_action(self, action: dict[str, Any]) -> dict[str, Any]:
        """Human-in-the-Loop güvenli Workspace aksiyonları (sadece Doc oluşturma ve Gmail Taslak)."""
        if not isinstance(action, dict) or not self.workspace.is_connected:
            return {"executed": False}

        act_type = str(action.get("type", "none")).lower()
        agent = str(action.get("agent", "egabot-Science"))

        if act_type == "create_doc":
            title = str(action.get("title", "OMEGA Araştırma Raporu")).strip()
            body = str(action.get("body", "")).strip()
            if body:
                res = self.workspace.create_research_doc(agent, title, body)
                return {"executed": bool(res.get("ok")), "type": "create_doc", "result": res}

        if act_type == "create_draft":
            to = str(action.get("to", "")).strip()
            subject = str(action.get("title", "OMEGA Taslak")).strip()
            body = str(action.get("body", "")).strip()
            if to and body:
                res = self.workspace.create_gmail_draft(agent, to, subject, body)
                return {"executed": bool(res.get("ok")), "type": "create_draft", "result": res}

        return {"executed": False}
