# OMEGA System

3B Yapay Zeka Külliyesi ve Çoklu Ajan Yönetim Sistemi (macOS / Apple Silicon).

## Bileşenler

- `backend/main.py`: FastAPI giriş noktası ve statik 3B arayüz sunucusu.
- `backend/config.py`: Containment Protocol sert sınırları (16 egabot, 2 katman, 12 parsel) ve token limitleri.
- `backend/database.py`: SQLite veritabanı şeması ve 8 çekirdek egabot + temel binalar tohumlayıcısı.
- `backend/llm_router.py`: Groq ve Google AI Studio çok katmanlı fallback yönlendiricisi (`gemini-3.8-flash` yasaklı).
- `backend/workspace_bridge.py`: Google Drive/Docs okuma, Calendar salt-okunur ve Gmail taslak köprüsü.
- `backend/memory_manager.py`: SQLite + Obsidian uyumlu `./memory_vault/<egabot_adi>.md` senkronizasyonu ve 500 satır sıkıştırma.
- `backend/council_engine.py`: `egabot-Forums` ön filtresi ve tek çağrılı Rektörlük Meclisi motoru.
- `backend/catchup_engine.py`: 30 dakikalık zaman farkına göre pasif araştırma ve sosyal mekan (Cami, OMEGA Cafe, OMEGA Restaurant) motoru.
- `frontend/index.html` & `frontend/campus3d.js`: Overwatch/GLaDOS temalı HUD ve Three.js 3B Külliye sahnesi.

## Hızlı Başlangıç

```bash
cp .env.example .env
./start_omega.sh
```
