"""OMEGA System FastAPI giriş noktası, Workspace OAuth tetikleyici ve 3B arayüz sunucusu."""

from __future__ import annotations

import base64
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.agent_tools import AgentTools
from backend.catchup_engine import CatchUpEngine
from backend.config import (
    FRONTEND_DIR,
    MAX_ACTIVE_EGABOTS,
    SOCIAL_VENUES,
    TOTAL_PARCELS,
)
from backend.council_engine import CouncilEngine
from backend.database import PARCEL_COORDINATES, Database, utc_now_iso
from backend.llm_router import LLMRouter
from backend.memory_manager import MemoryManager
from backend.workspace_bridge import WorkspaceBridge

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("omega.main")

db = Database()
router = LLMRouter(db)
workspace = WorkspaceBridge()
memory = MemoryManager(db, router)
council = CouncilEngine(db, router, memory, workspace)
catchup = CatchUpEngine(db, router, workspace)
agent_tools = AgentTools(db, router, memory, workspace)

startup_catchup_result: dict[str, Any] = {}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Uygulama açılışında veritabanını tohumlar, hafıza kasasını eşler ve Catch-Up denetler."""
    global startup_catchup_result
    db.init_db()
    memory.ensure_all_vault_files()
    startup_catchup_result = catchup.run_if_due(force=False)
    logger.info("OMEGA Core çevrimiçi. Catch-Up durumu: %s", startup_catchup_result.get("triggered"))
    yield
    db.set_state("last_seen", utc_now_iso())
    logger.info("OMEGA Core kapatıldı. Tüm süreçler temizlendi (0% arka plan yükü).")


app = FastAPI(
    title="OMEGA System — 3B Yapay Zeka Külliyesi",
    version="1.1.0",
    lifespan=lifespan,
)


class CouncilRequest(BaseModel):
    prompt: str = Field(..., min_length=2, max_length=3500)


class CatchUpRequest(BaseModel):
    force: bool = False


class SocialChatRequest(BaseModel):
    venue: str = Field(default="OMEGA Cafe")


class DirectChatRequest(BaseModel):
    egabot_name: str = Field(..., min_length=2)
    message: str = Field(..., min_length=1, max_length=2500)
    file_name: str = ""
    file_excerpt: str = ""


class ExtractFileRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content_base64: str = Field(..., min_length=1)


class ExportFileRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=160)
    content: str = Field(..., min_length=1, max_length=100000)


class TaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=400)
    assigned_egabot: str = "OMEGA-Core"
    source_council_id: int | None = None


class PinRuleRequest(BaseModel):
    rule: str = Field(..., min_length=3, max_length=400)


class WorkspaceExportRequest(BaseModel):
    log_id: int
    mode: str = Field(..., pattern="^(doc|draft)$")
    to_email: str = ""


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Masaüstü kabuğunun (desktop_app.py) sunucu hazırlığını doğrulaması için uç nokta."""
    return {"status": "ok"}


@app.get("/api/state")
def get_campus_state() -> dict[str, Any]:
    """3B Külliye sahnesi ve Overwatch/GLaDOS HUD için tam sistem durumunu döndürür."""
    egabots = db.list_egabots(active_only=True)
    buildings = db.list_buildings()
    occupied_parcels = {
        int(b["parcel_index"]): b["name"]
        for b in buildings
        if b.get("parcel_index") is not None
    }
    parcels = [
        {
            "index": idx,
            "pos_x": coords[0],
            "pos_z": coords[1],
            "occupied": idx in occupied_parcels,
            "building_name": occupied_parcels.get(idx),
        }
        for idx, coords in enumerate(PARCEL_COORDINATES)
    ]

    return {
        "egabots": egabots,
        "active_count": len(egabots),
        "max_egabots": MAX_ACTIVE_EGABOTS,
        "buildings": buildings,
        "parcels": parcels,
        "total_parcels": TOTAL_PARCELS,
        "occupied_parcels": len(occupied_parcels),
        "council_logs": db.get_recent_council_logs(limit=8),
        "social_chats": db.get_recent_social_chats(limit=12),
        "tasks": db.list_tasks(),
        "telemetry": db.get_daily_telemetry(),
        "workspace": workspace.get_status(),
        "llm": {
            **router.get_provider_status(),
            "total_tokens_used": int(db.get_state("total_tokens_used", "0")),
            "total_api_calls": int(db.get_state("total_api_calls", "0")),
            "last_model_used": db.get_state("last_model_used", "standby"),
            "last_seen": db.get_state("last_seen", ""),
        },
        "startup_catchup": startup_catchup_result,
    }


@app.post("/api/council")
def post_council(req: CouncilRequest) -> dict[str, Any]:
    """Kullanıcı görevini egabot-Forums -> Workspace -> Single-Shot Rektörlük Meclisi hattından geçirir."""
    return council.run_council(req.prompt.strip())


@app.post("/api/direct-chat")
def post_direct_chat(req: DirectChatRequest) -> dict[str, Any]:
    """Tek bir uzman egabot ile düşük token'lı (Katman 2) 1:1 oturum yürütür."""
    res = agent_tools.direct_chat(
        egabot_name=req.egabot_name,
        message=req.message,
        file_name=req.file_name,
        file_excerpt=req.file_excerpt,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Hata"))
    return res


@app.post("/api/extract-file")
def post_extract_file(req: ExtractFileRequest) -> dict[str, Any]:
    """Sürükle-bırak PDF/kod/metin dosyasından en fazla 1.800 karakterlik özeti çıkarır."""
    try:
        raw_bytes = base64.b64decode(req.content_base64)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Geçersiz base64 verisi: {exc}") from exc
    return agent_tools.extract_file_excerpt(req.filename, raw_bytes)


@app.post("/api/export-file")
def post_export_file(req: ExportFileRequest) -> dict[str, Any]:
    """Human-in-the-Loop onayıyla üretilen kodu/notu ./exports/ dizinine kaydeder."""
    res = agent_tools.save_approved_export(req.filename, req.content)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Kaydedilemedi"))
    return res


@app.post("/api/catchup")
def post_catchup(req: CatchUpRequest) -> dict[str, Any]:
    """Catch-Up motorunu manuel veya süre eşiğiyle çalıştırır."""
    return catchup.run_if_due(force=req.force)


@app.post("/api/social")
def post_social(req: SocialChatRequest) -> dict[str, Any]:
    """Cami, OMEGA Cafe veya OMEGA Restaurant için anlık kısa sosyal diyalog üretir."""
    if req.venue not in SOCIAL_VENUES:
        raise HTTPException(
            status_code=400,
            detail=f"Geçersiz mekan. İzin verilenler: {', '.join(SOCIAL_VENUES)}",
        )
    return catchup.generate_venue_chat(req.venue)


@app.get("/api/egabots/{name}/memory")
def get_egabot_memory(name: str) -> dict[str, Any]:
    """Seçilen egabot'un son 10 satırlık Obsidian hafıza özetini ve sabit kurallarını döndürür."""
    agent = db.get_egabot(name)
    if not agent:
        raise HTTPException(status_code=404, detail="Egabot bulunamadı.")
    return {
        "egabot": agent,
        "pinned_rules": memory.get_pinned_rules(name),
        "recent_memory": memory.get_recent_context(name, max_lines=10),
    }


@app.post("/api/egabots/{name}/pin")
def post_pin_rule(name: str, req: PinRuleRequest) -> dict[str, Any]:
    """Egabot hafızasına Memory Pruning sırasında silinmeyen sabit kural ekler."""
    res = memory.pin_memory(name, req.rule)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Sabitlenemedi"))
    return res


@app.get("/api/tasks")
def get_tasks() -> list[dict[str, Any]]:
    return db.list_tasks()


@app.post("/api/tasks")
def post_task(req: TaskCreateRequest) -> dict[str, Any]:
    return db.create_task(req.title, req.assigned_egabot, req.source_council_id)


@app.post("/api/tasks/{task_id}/toggle")
def post_toggle_task(task_id: int) -> dict[str, Any]:
    updated = db.toggle_task(task_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Görev bulunamadı.")
    if updated["status"] == "done" and db.get_egabot(updated["assigned_egabot"]):
        memory.append_memory(
            updated["assigned_egabot"],
            f"Görev tamamlandı: {updated['title']}",
            source="task-done",
        )
    return updated


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int) -> dict[str, bool]:
    if not db.delete_task(task_id):
        raise HTTPException(status_code=404, detail="Görev bulunamadı.")
    return {"deleted": True}


@app.get("/api/search")
def search_campus(q: str = "") -> dict[str, Any]:
    """Cmd+K komut paleti için binalar, egabotlar, görevler ve Obsidian hafızasında arama yapar."""
    ql = q.strip().lower()
    egabots = [
        a for a in db.list_egabots(active_only=True)
        if not ql or ql in a["name"].lower() or ql in a["domain"].lower()
    ]
    buildings = [
        b for b in db.list_buildings()
        if not ql or ql in b["name"].lower() or ql in b["description"].lower()
    ]
    memories = memory.search_memories(q, limit=6) if ql else []
    return {"egabots": egabots[:6], "buildings": buildings[:6], "memories": memories}


@app.get("/api/telemetry")
def get_telemetry() -> dict[str, Any]:
    return {"daily": db.get_daily_telemetry(), "providers": router.get_provider_status()}


@app.get("/api/workspace/status")
def get_workspace_status() -> dict[str, Any]:
    return workspace.get_status()


@app.post("/api/workspace/auth")
def trigger_workspace_auth() -> dict[str, Any]:
    """Kullanıcı isteğiyle Google Workspace OAuth akışını tetikler."""
    return workspace.trigger_oauth()


@app.post("/api/workspace/briefing")
def post_workspace_briefing() -> dict[str, Any]:
    return agent_tools.run_weekly_briefing()


@app.post("/api/workspace/export")
def post_workspace_export(req: WorkspaceExportRequest) -> dict[str, Any]:
    return agent_tools.export_council_to_workspace(req.log_id, req.mode, req.to_email)


app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
