"""OMEGA System merkezi yapılandırma, sert sınırlar ve model yönlendirme sabitleri."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from dotenv import load_dotenv

BASE_DIR: Final[Path] = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

BACKEND_DIR: Final[Path] = BASE_DIR / "backend"
FRONTEND_DIR: Final[Path] = BASE_DIR / "frontend"
MEMORY_VAULT_DIR: Final[Path] = BASE_DIR / "memory_vault"

DB_PATH: Final[Path] = BASE_DIR / os.getenv("OMEGA_DB_PATH", "omega_system.db")
CREDENTIALS_PATH: Final[Path] = BASE_DIR / "credentials.json"
TOKEN_PATH: Final[Path] = BASE_DIR / "token.json"

HOST: Final[str] = os.getenv("OMEGA_HOST", "127.0.0.1")
PORT: Final[int] = int(os.getenv("OMEGA_PORT", "8000"))

# --- Containment Protocol Sert Sınırları ---
MAX_ACTIVE_EGABOTS: Final[int] = 16
MAX_HIERARCHY_DEPTH: Final[int] = 2  # 1: Ana egabot, 2: Alt egabot (torun yasak)
INACTIVE_ARCHIVE_DAYS: Final[int] = 3
SUB_EGABOT_TAG_PREFIX: Final[str] = "OMEGA"

# --- Kampüs ve Dinamik Bina Sınırları ---
TOTAL_PARCELS: Final[int] = 12
BUILDING_APPROVAL_THRESHOLD: Final[float] = 0.75

# --- Hafıza ve Token Tasarrufu Sınırları ---
MEMORY_MAX_LINES: Final[int] = 500
MEMORY_CONTEXT_LINES: Final[int] = 10
WORKSPACE_EXCERPT_CHARS: Final[int] = 1500

# --- Catch-Up (Uyuyan Külliye) Sınırları ---
CATCHUP_MIN_MINUTES: Final[int] = 30
SOCIAL_CHAT_MAX_WORDS: Final[int] = 120

# --- Görev Bazlı max_tokens Limitleri ---
MAX_TOKENS_COUNCIL: Final[int] = 1200
MAX_TOKENS_FORUMS: Final[int] = 600
MAX_TOKENS_SOCIAL: Final[int] = 250
MAX_TOKENS_PRUNING: Final[int] = 500
MAX_TOKENS_CATCHUP: Final[int] = 900

# --- Kritik Kota Koruması ---
# Kullanıcının OMEGA Forums otomasyonu gemini-3.8-flash kotasını kullanmaktadır.
FORBIDDEN_MODELS: Final[frozenset[str]] = frozenset({"gemini-3.8-flash"})

# --- Sosyal Mekanlar ---
SOCIAL_VENUES: Final[tuple[str, ...]] = ("Cami", "OMEGA Cafe", "OMEGA Restaurant")

# --- Google Workspace Yetki Sınırları ---
WORKSPACE_DOCS_AGENTS: Final[frozenset[str]] = frozenset(
    {"egabot-Science", "egabot-Education"}
)
WORKSPACE_COORD_AGENTS: Final[frozenset[str]] = frozenset(
    {"egabot-Social", "OMEGA-Core"}
)
GOOGLE_SCOPES: Final[list[str]] = [
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]


@dataclass(frozen=True)
class ModelSpec:
    """Fallback zincirindeki tek bir LLM hedefini tanımlar."""

    provider: str  # "groq" veya "google"
    model_id: str
    tpm_limit: int
    rpd_limit: int


# Katman 1: Ağır Muhakeme (egabot-Forums Filtresi ve Rektörlük Meclisi)
TIER1_MODELS: Final[tuple[ModelSpec, ...]] = (
    ModelSpec(provider="groq", model_id="openai/gpt-oss-120b", tpm_limit=8000, rpd_limit=1000),
    ModelSpec(provider="groq", model_id="qwen/qwen3.8-27b", tpm_limit=8000, rpd_limit=1000),
    ModelSpec(provider="google", model_id="gemma-4-31b-it", tpm_limit=30000, rpd_limit=14400),
    ModelSpec(provider="google", model_id="gemini-3.5-flash-lite", tpm_limit=30000, rpd_limit=500),
)

# Katman 2: Hafif Görevler (Cami/Kafe Sohbetleri, Hafıza Sıkıştırma, Catch-Up)
TIER2_MODELS: Final[tuple[ModelSpec, ...]] = (
    ModelSpec(provider="google", model_id="gemma-4-31b-it", tpm_limit=30000, rpd_limit=14400),
    ModelSpec(provider="groq", model_id="openai/gpt-oss-20b", tpm_limit=8000, rpd_limit=1000),
    ModelSpec(provider="google", model_id="gemini-3.5-flash-lite", tpm_limit=30000, rpd_limit=500),
)


def get_api_keys() -> tuple[str, str]:
    """GROQ ve GEMINI API anahtarlarını döndürür."""
    return (
        os.getenv("GROQ_API_KEY", "").strip(),
        os.getenv("GEMINI_API_KEY", "").strip(),
    )
