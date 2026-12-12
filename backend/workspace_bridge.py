"""Google Workspace (Drive, Docs, Gmail Taslak, Calendar Salt-Okunur) köprüsü.

Güvenlik ve Tasarruf İlkeleri:
- Human-in-the-Loop: E-posta gönderme (send) ve Drive dosya silme KESİNLİKLE yoktur.
- Yetki Dağılımı:
  * egabot-Science / egabot-Education -> Drive arama/okuma ve yeni Google Doc oluşturma.
  * egabot-Social / OMEGA-Core -> Calendar okuma ve Gmail taslak (draft) oluşturma.
- Token Tasarrufu: Okunan belgeler en fazla 1.500 karakterle sınırlandırılır.
- Graceful Degradation: credentials.json yoksa sistem çökmez, pasif modda çalışır.
"""

from __future__ import annotations

import base64
import logging
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from backend.config import (
    CREDENTIALS_PATH,
    GOOGLE_SCOPES,
    TOKEN_PATH,
    WORKSPACE_COORD_AGENTS,
    WORKSPACE_DOCS_AGENTS,
    WORKSPACE_EXCERPT_CHARS,
)

logger = logging.getLogger("omega.workspace")

WORKSPACE_TRIGGER_KEYWORDS: tuple[str, ...] = (
    "drive",
    "doc",
    "docs",
    "belge",
    "dosya",
    "pdf",
    "notlarım",
    "notlar",
    "takvim",
    "calendar",
    "sınav",
    "etkinlik",
    "toplantı",
    "mail",
    "e-posta",
    "eposta",
    "gmail",
    "taslak",
    "draft",
)


class WorkspaceBridge:
    """Google Workspace bağlantısını güvenli ve on-demand biçimde yönetir."""

    def __init__(self) -> None:
        self._creds: Credentials | None = None
        self._load_existing_token()

    def _load_existing_token(self) -> None:
        if not CREDENTIALS_PATH.exists():
            self._creds = None
            return
        if TOKEN_PATH.exists():
            try:
                creds = Credentials.from_authorized_user_file(
                    str(TOKEN_PATH), GOOGLE_SCOPES
                )
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                    TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
                if creds and creds.valid:
                    self._creds = creds
            except Exception as exc:
                logger.warning("Mevcut token.json yüklenemedi, pasif modda devam: %s", exc)
                self._creds = None

    @property
    def is_connected(self) -> bool:
        return self._creds is not None and bool(self._creds.valid)

    def get_status(self) -> dict[str, Any]:
        if not CREDENTIALS_PATH.exists():
            return {
                "connected": False,
                "mode": "passive",
                "credentials_present": False,
                "message": "credentials.json bulunamadı; Workspace pasif modda (yerel hafıza aktif).",
            }
        if self.is_connected:
            return {
                "connected": True,
                "mode": "active",
                "credentials_present": True,
                "message": "Google Workspace bağlantısı aktif (Salt-Okunur Takvim / Drive + Gmail Taslak).",
            }
        return {
            "connected": False,
            "mode": "awaiting_oauth",
            "credentials_present": True,
            "message": "credentials.json hazır; OAuth yetkilendirmesi bekleniyor.",
        }

    def trigger_oauth(self) -> dict[str, Any]:
        """Kullanıcı talebiyle yerel OAuth akışını başlatır."""
        if not CREDENTIALS_PATH.exists():
            return {
                "ok": False,
                "message": "Proje kök dizininde credentials.json bulunamadı. README.md rehberini izleyin.",
            }
        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_PATH), GOOGLE_SCOPES
            )
            creds = flow.run_local_server(port=0)
            TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
            self._creds = creds
            return {"ok": True, "message": "Google Workspace OAuth yetkilendirmesi tamamlandı."}
        except Exception as exc:
            logger.error("Workspace OAuth hatası: %s", exc)
            return {"ok": False, "message": f"OAuth başarısız: {exc}"}

    @staticmethod
    def should_query_workspace(prompt: str) -> bool:
        """Gereksiz API çağrısını önlemek için görevde Workspace ihtiyacı olup olmadığını denetler."""
        lowered = prompt.lower()
        return any(kw in lowered for kw in WORKSPACE_TRIGGER_KEYWORDS)

    @staticmethod
    def _truncate_excerpt(text: str, keyword: str = "") -> str:
        cleaned = " ".join(text.split())
        if len(cleaned) <= WORKSPACE_EXCERPT_CHARS:
            return cleaned
        if keyword:
            idx = cleaned.lower().find(keyword.lower())
            if idx != -1:
                half = WORKSPACE_EXCERPT_CHARS // 2
                start = max(0, idx - half)
                end = min(len(cleaned), start + WORKSPACE_EXCERPT_CHARS)
                return cleaned[start:end]
        return cleaned[:WORKSPACE_EXCERPT_CHARS]

    def search_and_read_drive(
        self, agent_name: str, query: str, max_files: int = 2
    ) -> dict[str, Any]:
        """egabot-Science ve egabot-Education için salt-okunur Drive/Docs araması."""
        if agent_name not in WORKSPACE_DOCS_AGENTS:
            return {"ok": False, "error": f"{agent_name} Drive okuma yetkisine sahip değil."}
        if not self.is_connected:
            return {"ok": False, "error": "Workspace pasif modda."}

        try:
            drive_svc = build("drive", "v3", credentials=self._creds, cache_discovery=False)
            safe_q = query.replace("'", "\\'")
            search_q = (
                f"trashed = false and (name contains '{safe_q}' or fullText contains '{safe_q}') "
                "and (mimeType = 'application/vnd.google-apps.document' or mimeType = 'application/pdf')"
            )
            resp = (
                drive_svc.files()
                .list(
                    q=search_q,
                    pageSize=max_files,
                    fields="files(id, name, mimeType, modifiedTime)",
                )
                .execute()
            )
            files = resp.get("files", [])
            items: list[dict[str, str]] = []
            for f in files:
                excerpt = ""
                if f.get("mimeType") == "application/vnd.google-apps.document":
                    raw = (
                        drive_svc.files()
                        .export(fileId=f["id"], mimeType="text/plain")
                        .execute()
                    )
                    text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw)
                    excerpt = self._truncate_excerpt(text, keyword=query)
                else:
                    excerpt = f"[PDF Dosyası: {f.get('name')}]"
                items.append(
                    {
                        "name": str(f.get("name", "")),
                        "mimeType": str(f.get("mimeType", "")),
                        "excerpt": excerpt,
                    }
                )
            return {"ok": True, "items": items}
        except Exception as exc:
            logger.warning("Drive arama hatası: %s", exc)
            return {"ok": False, "error": str(exc)}

    def create_research_doc(
        self, agent_name: str, title: str, content: str
    ) -> dict[str, Any]:
        """egabot-Science ve egabot-Education için yeni araştırma Google Doc oluşturur."""
        if agent_name not in WORKSPACE_DOCS_AGENTS:
            return {"ok": False, "error": f"{agent_name} Google Doc oluşturma yetkisine sahip değil."}
        if not self.is_connected:
            return {"ok": False, "error": "Workspace pasif modda."}

        try:
            docs_svc = build("docs", "v1", credentials=self._creds, cache_discovery=False)
            doc = docs_svc.documents().create(body={"title": title}).execute()
            doc_id = doc["documentId"]
            docs_svc.documents().batchUpdate(
                documentId=doc_id,
                body={
                    "requests": [
                        {
                            "insertText": {
                                "location": {"index": 1},
                                "text": content[:8000],
                            }
                        }
                    ]
                },
            ).execute()
            return {
                "ok": True,
                "document_id": doc_id,
                "url": f"https://docs.google.com/document/d/{doc_id}/edit",
            }
        except Exception as exc:
            logger.warning("Google Doc oluşturma hatası: %s", exc)
            return {"ok": False, "error": str(exc)}

    def get_upcoming_events(
        self, agent_name: str, days: int = 7, max_results: int = 5
    ) -> dict[str, Any]:
        """egabot-Social ve OMEGA-Core için salt-okunur Google Calendar etkinlik listesi."""
        if agent_name not in WORKSPACE_COORD_AGENTS:
            return {"ok": False, "error": f"{agent_name} Takvim okuma yetkisine sahip değil."}
        if not self.is_connected:
            return {"ok": False, "error": "Workspace pasif modda."}

        try:
            cal_svc = build("calendar", "v3", credentials=self._creds, cache_discovery=False)
            now = datetime.now(timezone.utc)
            time_min = now.isoformat()
            time_max = (now + timedelta(days=days)).isoformat()
            events_result = (
                cal_svc.events()
                .list(
                    calendarId="primary",
                    timeMin=time_min,
                    timeMax=time_max,
                    maxResults=max_results,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
            events = [
                {
                    "summary": str(ev.get("summary", "İsimsiz Etkinlik")),
                    "start": str(
                        ev.get("start", {}).get("dateTime")
                        or ev.get("start", {}).get("date", "")
                    ),
                }
                for ev in events_result.get("items", [])
            ]
            return {"ok": True, "events": events}
        except Exception as exc:
            logger.warning("Calendar okuma hatası: %s", exc)
            return {"ok": False, "error": str(exc)}

    def create_gmail_draft(
        self, agent_name: str, to: str, subject: str, body: str
    ) -> dict[str, Any]:
        """Human-in-the-Loop kilidi: YALNIZCA Gmail taslağı oluşturur, asla göndermez."""
        if agent_name not in WORKSPACE_COORD_AGENTS:
            return {"ok": False, "error": f"{agent_name} Gmail taslak yetkisine sahip değil."}
        if not self.is_connected:
            return {"ok": False, "error": "Workspace pasif modda."}

        try:
            gmail_svc = build("gmail", "v1", credentials=self._creds, cache_discovery=False)
            msg = EmailMessage()
            msg["To"] = to
            msg["Subject"] = subject
            msg.set_content(body)
            encoded = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
            draft = (
                gmail_svc.users()
                .drafts()
                .create(userId="me", body={"message": {"raw": encoded}})
                .execute()
            )
            return {"ok": True, "draft_id": draft.get("id", "")}
        except Exception as exc:
            logger.warning("Gmail taslak hatası: %s", exc)
            return {"ok": False, "error": str(exc)}
