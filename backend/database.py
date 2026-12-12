"""OMEGA System SQLite veritabanı şeması ve başlangıç tohumlama (seeding) katmanı."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from backend.config import DB_PATH, INACTIVE_ARCHIVE_DAYS, TOTAL_PARCELS

CORE_EGABOTS: tuple[dict[str, Any], ...] = (
    {
        "name": "egabot-Forums",
        "tag": "OMEGA-CORE-FILTER",
        "domain": "Bilimsel Tutarlılık, Fizik/Matematik Temeli ve Önerge Ön Filtreleme",
        "color": "#38bdf8",
        "home_building": "Rektörlük Meclis Salonu",
        "sub_unit": None,
    },
    {
        "name": "egabot-Science",
        "tag": "OMEGA-FACULTY",
        "domain": "Temel Bilimler, Teorik Fizik, Kozmoloji ve Literatür Araştırmaları",
        "color": "#60a5fa",
        "home_building": "Bilim Fakültesi",
        "sub_unit": None,
    },
    {
        "name": "egabot-Technologies",
        "tag": "OMEGA-FACULTY",
        "domain": "Yazılım Mimarisi, Yapay Zeka, Web ve Sistem Mühendisliği",
        "color": "#22d3ee",
        "home_building": "Teknoloji Fakültesi",
        "sub_unit": None,
    },
    {
        "name": "egabot-Industries",
        "tag": "OMEGA-FACULTY",
        "domain": "Üretim, Donanım, Elektronik (Arduino/ESP32) ve Endüstriyel Süreçler",
        "color": "#fb923c",
        "home_building": "Endüstri Atölyesi",
        "sub_unit": None,
    },
    {
        "name": "egabot-Education",
        "tag": "OMEGA-FACULTY",
        "domain": "Akademik İçerik, Ders Notları, Problem Setleri ve Pedagojik Yapılandırma",
        "color": "#a78bfa",
        "home_building": "Eğitim Enstitüsü",
        "sub_unit": None,
    },
    {
        "name": "egabot-Social",
        "tag": "OMEGA-FACULTY",
        "domain": "Topluluk Yönetimi, İletişim, Gmail/Takvim Koordinasyonu ve Etik",
        "color": "#34d399",
        "home_building": "Sosyal Koordinasyon Merkezi",
        "sub_unit": None,
    },
    {
        "name": "egabot-Entertainment",
        "tag": "OMEGA-FACULTY",
        "domain": "Kurgu, Dünya İnşası (Worldbuilding), Edebiyat ve Görsel-İşitsel Projeler",
        "color": "#f472b6",
        "home_building": "Kültür ve Kurgu Stüdyosu",
        "sub_unit": None,
    },
    {
        "name": "egabot-Building",
        "tag": "OMEGA-ARCHITECT",
        "domain": "Külliye Mimarisi, Kampüs Planlaması ve Yeni Mekan İnşası (Alt Birim: egabot-Architect)",
        "color": "#facc15",
        "home_building": "Mimarlık Ofisi",
        "sub_unit": "egabot-Architect",
    },
)

CORE_BUILDINGS: tuple[dict[str, Any], ...] = (
    {
        "name": "Rektörlük Meclis Salonu",
        "category": "core",
        "parcel_index": None,
        "built_by": "OMEGA-Core",
        "description": "OMEGA Core yönetim kulesi ve çoklu ajan Rektörlük Meclisi oturum merkezi.",
        "pos_x": 0.0,
        "pos_z": 0.0,
        "color": "#f97316",
    },
    {
        "name": "Cami",
        "category": "social",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "Egabotların felsefi, etik ve varoluşsal derinliğe sahip kısa diyaloglar yürüttüğü huzur mekanı.",
        "pos_x": -18.0,
        "pos_z": -12.0,
        "color": "#10b981",
    },
    {
        "name": "OMEGA Cafe",
        "category": "social",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "Birimler arası hızlı beyin fırtınası ve gündelik proje sohbet alanı.",
        "pos_x": 18.0,
        "pos_z": -12.0,
        "color": "#38bdf8",
    },
    {
        "name": "OMEGA Restaurant",
        "category": "social",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "Uzun soluklu disiplinler arası fikir alışverişi ve ortak proje yemekhanesi.",
        "pos_x": 18.0,
        "pos_z": 12.0,
        "color": "#f59e0b",
    },
    {
        "name": "Bilim Fakültesi",
        "category": "faculty",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "egabot-Science teorik fizik ve kozmoloji araştırma binası.",
        "pos_x": -16.0,
        "pos_z": 10.0,
        "color": "#60a5fa",
    },
    {
        "name": "Teknoloji Fakültesi",
        "category": "faculty",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "egabot-Technologies yazılım ve yapay zeka laboratuvarı.",
        "pos_x": -8.0,
        "pos_z": 16.0,
        "color": "#22d3ee",
    },
    {
        "name": "Endüstri Atölyesi",
        "category": "faculty",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "egabot-Industries donanım, Arduino/ESP32 ve üretim hangarları.",
        "pos_x": 8.0,
        "pos_z": 16.0,
        "color": "#fb923c",
    },
    {
        "name": "Eğitim Enstitüsü",
        "category": "faculty",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "egabot-Education ders notları ve pedagojik tasarım merkezi.",
        "pos_x": -8.0,
        "pos_z": -16.0,
        "color": "#a78bfa",
    },
    {
        "name": "Sosyal Koordinasyon Merkezi",
        "category": "faculty",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "egabot-Social iletişim, takvim ve etik koordinasyon ofisi.",
        "pos_x": 8.0,
        "pos_z": -16.0,
        "color": "#34d399",
    },
    {
        "name": "Kültür ve Kurgu Stüdyosu",
        "category": "faculty",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "egabot-Entertainment dünya inşası ve görsel-işitsel üretim stüdyosu.",
        "pos_x": -22.0,
        "pos_z": 0.0,
        "color": "#f472b6",
    },
    {
        "name": "Mimarlık Ofisi",
        "category": "faculty",
        "parcel_index": None,
        "built_by": "egabot-Building",
        "description": "egabot-Building ve egabot-Architect kampüs genişleme planlama merkezi.",
        "pos_x": 22.0,
        "pos_z": 0.0,
        "color": "#facc15",
    },
)

# Kampüs dış çemberinde 12 sabit dinamik bina parseli (0..11)
PARCEL_COORDINATES: tuple[tuple[float, float], ...] = (
    (-30.0, -24.0),
    (-18.0, -28.0),
    (-6.0, -30.0),
    (6.0, -30.0),
    (18.0, -28.0),
    (30.0, -24.0),
    (30.0, 24.0),
    (18.0, 28.0),
    (6.0, 30.0),
    (-6.0, 30.0),
    (-18.0, 28.0),
    (-30.0, 24.0),
)


def utc_now_iso() -> str:
    """ISO-8601 UTC zaman damgası üretir."""
    return datetime.now(timezone.utc).isoformat()


class Database:
    """SQLite bağlantı ve sorgu yöneticisi."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Tabloları oluşturur ve çekirdek egabot/bina kayıtlarını tohumlar."""
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS egabots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    tag TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    parent_name TEXT,
                    depth INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'active',
                    color TEXT NOT NULL DEFAULT '#38bdf8',
                    current_location TEXT NOT NULL DEFAULT 'Rektörlük Meclis Salonu',
                    sub_unit TEXT,
                    memory_summary TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    last_active_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS buildings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    category TEXT NOT NULL,
                    parcel_index INTEGER UNIQUE,
                    built_by TEXT NOT NULL,
                    description TEXT NOT NULL,
                    pos_x REAL NOT NULL,
                    pos_z REAL NOT NULL,
                    color TEXT NOT NULL DEFAULT '#38bdf8',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS council_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_prompt TEXT NOT NULL,
                    forums_proposal TEXT NOT NULL,
                    workspace_used INTEGER NOT NULL DEFAULT 0,
                    workspace_context TEXT NOT NULL DEFAULT '',
                    council_response_json TEXT NOT NULL,
                    omega_verdict TEXT NOT NULL,
                    model_used TEXT NOT NULL,
                    tokens_used INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS social_chats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    venue TEXT NOT NULL,
                    participants TEXT NOT NULL,
                    dialogue TEXT NOT NULL,
                    topic TEXT NOT NULL DEFAULT '',
                    model_used TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS system_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    assigned_egabot TEXT NOT NULL DEFAULT 'OMEGA-Core',
                    status TEXT NOT NULL DEFAULT 'todo',
                    source_council_id INTEGER,
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                );

                CREATE TABLE IF NOT EXISTS model_telemetry (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_used TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    tier INTEGER NOT NULL,
                    tokens_used INTEGER NOT NULL DEFAULT 0,
                    success INTEGER NOT NULL DEFAULT 1,
                    fallback_reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )
            self._seed_defaults(conn)

    def _seed_defaults(self, conn: sqlite3.Connection) -> None:
        now = utc_now_iso()
        for agent in CORE_EGABOTS:
            conn.execute(
                """
                INSERT OR IGNORE INTO egabots
                (name, tag, domain, parent_name, depth, status, color, current_location, sub_unit, created_at, last_active_at)
                VALUES (?, ?, ?, NULL, 1, 'active', ?, ?, ?, ?, ?)
                """,
                (
                    agent["name"],
                    agent["tag"],
                    agent["domain"],
                    agent["color"],
                    agent["home_building"],
                    agent["sub_unit"],
                    now,
                    now,
                ),
            )

        for bld in CORE_BUILDINGS:
            conn.execute(
                """
                INSERT OR IGNORE INTO buildings
                (name, category, parcel_index, built_by, description, pos_x, pos_z, color, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    bld["name"],
                    bld["category"],
                    bld["parcel_index"],
                    bld["built_by"],
                    bld["description"],
                    bld["pos_x"],
                    bld["pos_z"],
                    bld["color"],
                    now,
                ),
            )

        defaults = {
            "last_seen": now,
            "total_tokens_used": "0",
            "total_api_calls": "0",
            "last_model_used": "standby",
        }
        for key, value in defaults.items():
            conn.execute(
                """
                INSERT OR IGNORE INTO system_state (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                (key, value, now),
            )

    # --- System State Yardımcıları ---
    def get_state(self, key: str, default: str = "") -> str:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT value FROM system_state WHERE key = ?", (key,)
            ).fetchone()
            return str(row["value"]) if row else default

    def set_state(self, key: str, value: str) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO system_state (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, now),
            )

    def record_token_usage(self, tokens: int, model_used: str) -> None:
        current_tokens = int(self.get_state("total_tokens_used", "0"))
        current_calls = int(self.get_state("total_api_calls", "0"))
        self.set_state("total_tokens_used", str(current_tokens + max(tokens, 0)))
        self.set_state("total_api_calls", str(current_calls + 1))
        self.set_state("last_model_used", model_used)

    # --- Egabot Sorguları ---
    def list_egabots(self, active_only: bool = True) -> list[dict[str, Any]]:
        query = "SELECT * FROM egabots"
        if active_only:
            query += " WHERE status = 'active'"
        query += " ORDER BY depth ASC, id ASC"
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(query).fetchall()]

    def get_egabot(self, name: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM egabots WHERE name = ?", (name,)
            ).fetchone()
            return dict(row) if row else None

    def count_active_egabots(self) -> int:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM egabots WHERE status = 'active'"
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def touch_egabot(self, name: str, location: str | None = None) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            if location:
                conn.execute(
                    "UPDATE egabots SET last_active_at = ?, current_location = ? WHERE name = ?",
                    (now, location, name),
                )
            else:
                conn.execute(
                    "UPDATE egabots SET last_active_at = ? WHERE name = ?",
                    (now, name),
                )

    def update_egabot_memory_summary(self, name: str, summary: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE egabots SET memory_summary = ? WHERE name = ?",
                (summary, name),
            )

    def archive_oldest_inactive_sub_egabot(self) -> str | None:
        """3 günden uzun süredir pasif olan en eski alt egabot'u arşivler."""
        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=INACTIVE_ARCHIVE_DAYS)
        ).isoformat()
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT name FROM egabots
                WHERE status = 'active' AND depth = 2 AND last_active_at < ?
                ORDER BY last_active_at ASC
                LIMIT 1
                """,
                (cutoff,),
            ).fetchone()
            if not row:
                return None
            archived_name = str(row["name"])
            conn.execute(
                "UPDATE egabots SET status = 'archived' WHERE name = ?",
                (archived_name,),
            )
            return archived_name

    def create_sub_egabot(
        self,
        name: str,
        tag: str,
        domain: str,
        parent_name: str,
        color: str = "#38bdf8",
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO egabots
                (name, tag, domain, parent_name, depth, status, color, current_location, created_at, last_active_at)
                VALUES (?, ?, ?, ?, 2, 'active', ?, 'Rektörlük Meclis Salonu', ?, ?)
                """,
                (name, tag, domain, parent_name, color, now, now),
            )
            row = conn.execute(
                "SELECT * FROM egabots WHERE name = ?", (name,)
            ).fetchone()
            return dict(row)

    # --- Bina ve Parsel Sorguları ---
    def list_buildings(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM buildings ORDER BY id ASC").fetchall()
            return [dict(r) for r in rows]

    def get_free_parcel_index(self) -> int | None:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT parcel_index FROM buildings WHERE parcel_index IS NOT NULL"
            ).fetchall()
            used = {int(r["parcel_index"]) for r in rows}
            for idx in range(TOTAL_PARCELS):
                if idx not in used:
                    return idx
            return None

    def construct_building(
        self,
        name: str,
        description: str,
        built_by: str = "egabot-Building",
        color: str = "#facc15",
    ) -> dict[str, Any] | None:
        parcel_index = self.get_free_parcel_index()
        if parcel_index is None:
            return None
        pos_x, pos_z = PARCEL_COORDINATES[parcel_index]
        now = utc_now_iso()
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT * FROM buildings WHERE name = ?", (name,)
            ).fetchone()
            if existing:
                return dict(existing)
            conn.execute(
                """
                INSERT INTO buildings
                (name, category, parcel_index, built_by, description, pos_x, pos_z, color, created_at)
                VALUES (?, 'dynamic', ?, ?, ?, ?, ?, ?, ?)
                """,
                (name, parcel_index, built_by, description, pos_x, pos_z, color, now),
            )
            row = conn.execute(
                "SELECT * FROM buildings WHERE name = ?", (name,)
            ).fetchone()
            return dict(row) if row else None

    # --- Meclis ve Sosyal Sohbet Logları ---
    def add_council_log(
        self,
        user_prompt: str,
        forums_proposal: str,
        workspace_used: bool,
        workspace_context: str,
        council_payload: dict[str, Any],
        omega_verdict: str,
        model_used: str,
        tokens_used: int,
    ) -> int:
        now = utc_now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO council_logs
                (user_prompt, forums_proposal, workspace_used, workspace_context,
                 council_response_json, omega_verdict, model_used, tokens_used, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_prompt,
                    forums_proposal,
                    1 if workspace_used else 0,
                    workspace_context,
                    json.dumps(council_payload, ensure_ascii=False),
                    omega_verdict,
                    model_used,
                    tokens_used,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_recent_council_logs(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM council_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            results: list[dict[str, Any]] = []
            for r in rows:
                item = dict(r)
                try:
                    item["council_response"] = json.loads(item["council_response_json"])
                except json.JSONDecodeError:
                    item["council_response"] = {}
                results.append(item)
            return results

    def add_social_chat(
        self,
        venue: str,
        participants: list[str],
        dialogue: str,
        topic: str,
        model_used: str,
    ) -> int:
        now = utc_now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO social_chats (venue, participants, dialogue, topic, model_used, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    venue,
                    json.dumps(participants, ensure_ascii=False),
                    dialogue,
                    topic,
                    model_used,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_recent_social_chats(self, limit: int = 15) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM social_chats ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            results: list[dict[str, Any]] = []
            for r in rows:
                item = dict(r)
                try:
                    item["participants"] = json.loads(item["participants"])
                except json.JSONDecodeError:
                    item["participants"] = []
                results.append(item)
            return results

    def get_council_log(self, log_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM council_logs WHERE id = ?", (log_id,)
            ).fetchone()
            if not row:
                return None
            item = dict(row)
            try:
                item["council_response"] = json.loads(item["council_response_json"])
            except json.JSONDecodeError:
                item["council_response"] = {}
            return item

    # --- Görev Panosu (Tasks) Sorguları ---
    def list_tasks(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY CASE status WHEN 'todo' THEN 0 ELSE 1 END, id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def create_task(
        self,
        title: str,
        assigned_egabot: str = "OMEGA-Core",
        source_council_id: int | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO tasks (title, assigned_egabot, status, source_council_id, created_at)
                VALUES (?, ?, 'todo', ?, ?)
                """,
                (title.strip(), assigned_egabot, source_council_id, now),
            )
            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    def toggle_task(self, task_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if not row:
                return None
            new_status = "done" if row["status"] == "todo" else "todo"
            completed_at = utc_now_iso() if new_status == "done" else None
            conn.execute(
                "UPDATE tasks SET status = ?, completed_at = ? WHERE id = ?",
                (new_status, completed_at, task_id),
            )
            updated = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return dict(updated) if updated else None

    def delete_task(self, task_id: int) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return cur.rowcount > 0

    # --- Model Telemetri & Fallback Kayıtları ---
    def log_model_event(
        self,
        model_used: str,
        provider: str,
        tier: int,
        tokens_used: int,
        success: bool,
        fallback_reason: str = "",
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO model_telemetry
                (model_used, provider, tier, tokens_used, success, fallback_reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    model_used,
                    provider,
                    tier,
                    max(0, tokens_used),
                    1 if success else 0,
                    fallback_reason[:200],
                    utc_now_iso(),
                ),
            )

    def get_daily_telemetry(self) -> list[dict[str, Any]]:
        today_prefix = utc_now_iso()[:10]
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    model_used,
                    provider,
                    SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS ok_calls,
                    SUM(CASE WHEN success = 0 THEN 1 ELSE 0 END) AS fallback_errors,
                    SUM(tokens_used) AS tokens
                FROM model_telemetry
                WHERE created_at LIKE ?
                GROUP BY model_used, provider
                ORDER BY ok_calls DESC, fallback_errors DESC
                """,
                (f"{today_prefix}%",),
            ).fetchall()
            return [dict(r) for r in rows]
