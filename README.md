# OMEGA System

MacBook Air M1 (macOS) için tasarlanmış, tarayıcı sekmesi yerine Apple WebKit tabanlı (`pywebview`) yerel masaüstü penceresinde çalışan (`/Applications/OMEGA System.app`), sıfır maliyetli (Free Tier API) ve 0% arka plan yüklü 3B Yapay Zeka Külliyesi ve Çoklu Ajan Yönetim Sistemi.

## Bileşenler

- `desktop_app.py`: Yerel macOS penceresi (PyWebView) ve gömülü FastAPI sunucu yaşam döngüsü yöneticisi.
- `build_mac_app.sh`: `/Applications/OMEGA System.app` paketini (`Info.plist`, başlatıcı ve özel `.icns` OMEGA ikonu) derleyen betik.
- `backend/main.py`: FastAPI yerel API uç noktaları, Workspace OAuth tetikleyici ve statik dosya sunucusu.
- `backend/config.py`: Containment Protocol sert sınırları (16 egabot, 2 katman, 12 parsel) ve token limitleri.
- `backend/database.py`: SQLite veritabanı şeması ve 8 çekirdek egabot + temel binalar tohumlayıcısı.
- `backend/llm_router.py`: Groq ve Google AI Studio çok katmanlı fallback yönlendiricisi (`gemini-3.8-flash` yasaklı).
- `backend/workspace_bridge.py`: Google Drive/Docs okuma, Calendar salt-okunur ve Gmail taslak köprüsü (Human-in-the-Loop).
- `backend/memory_manager.py`: SQLite + Obsidian uyumlu `./memory_vault/<egabot_adi>.md` senkronizasyonu ve 500 satır sıkıştırma.
- `backend/council_engine.py`: `egabot-Forums` ön filtresi ve tek çağrılı Rektörlük Meclisi motoru.
- `backend/catchup_engine.py`: 30 dakikalık zaman farkına göre pasif araştırma ve sosyal mekan (Cami, OMEGA Cafe, OMEGA Restaurant) motoru.
- `frontend/index.html` & `frontend/campus3d.js`: Overwatch/GLaDOS temalı masaüstü HUD ve Three.js 3B Külliye sahnesi.

## Hızlı Başlangıç

```bash
cp .env.example .env
chmod +x build_mac_app.sh
./build_mac_app.sh
```

Kurulum tamamlandığında Spotlight üzerinden **OMEGA System** yazarak veya `/Applications/OMEGA System.app` dosyasına çift tıklayarak uygulamayı başlatabilirsiniz.
