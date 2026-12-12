#!/usr/bin/env bash
# OMEGA System — Tek Komutla Başlatma ve Kapanınca Tam Temizleme Betiği (0% Arka Plan Yükü)

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

VENV_DIR="$PROJECT_DIR/.venv"
HOST="${OMEGA_HOST:-127.0.0.1}"
PORT="${OMEGA_PORT:-8000}"

cleanup() {
  echo ""
  echo "[OMEGA CORE] Kapatma sinyali alındı. Tüm alt süreçler sonlandırılıyor (0% CPU/RAM)..."
  if [[ -n "${SERVER_PID:-}" ]] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill -TERM "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
  echo "[OMEGA CORE] Külliye uyku moduna alındı."
}

trap cleanup EXIT INT TERM

if [[ ! -d "$VENV_DIR" ]]; then
  echo "[OMEGA CORE] Python sanal ortamı (.venv) oluşturuluyor..."
  python3 -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

if ! python -c "import fastapi, uvicorn, openai, google.genai" 2>/dev/null; then
  echo "[OMEGA CORE] Bağımlılıklar kuruluyor (requirements.txt)..."
  pip install --upgrade pip >/dev/null
  pip install -r requirements.txt
fi

if [[ ! -f ".env" ]]; then
  echo "[OMEGA CORE] UYARI: .env dosyası bulunamadı. .env.example kopyalanıyor..."
  cp .env.example .env
fi

echo "[OMEGA CORE] 3B Yapay Zeka Külliyesi başlatılıyor -> http://${HOST}:${PORT}"
uvicorn backend.main:app --host "$HOST" --port "$PORT" &
SERVER_PID=$!

sleep 1.5
if command -v open >/dev/null 2>&1; then
  open "http://${HOST}:${PORT}" >/dev/null 2>&1 || true
fi

wait "$SERVER_PID"
