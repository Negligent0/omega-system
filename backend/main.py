"""OMEGA System FastAPI giriş noktası, Workspace OAuth tetikleyici ve 3B arayüz sunucusu."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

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
    version="1.0.0",
    lifespan=lifespan,
)


class CouncilRequest(BaseModel):
    prompt: str = Field(..., min_length=2, max_length=2000)


class CatchUpRequest(BaseModel):
    force: bool = False


class SocialChatRequest(BaseModel):
    venue: str = Field(default="OMEGA Cafe")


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
    """Seçilen egabot'un son 10 satırlık Obsidian hafıza özetini döndürür."""
    agent = db.get_egabot(name)
    if not agent:
        raise HTTPException(status_code=404, detail="Egabot bulunamadı.")
    return {
        "egabot": agent,
        "recent_memory": memory.get_recent_context(name, max_lines=10),
    }


@app.get("/api/workspace/status")
def get_workspace_status() -> dict[str, Any]:
    return workspace.get_status()


@app.post("/api/workspace/auth")
def trigger_workspace_auth() -> dict[str, Any]:
    """Kullanıcı isteğiyle Google Workspace OAuth akışını tetikler."""
    return workspace.trigger_oauth()


app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
