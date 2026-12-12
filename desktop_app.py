"""OMEGA System — Yerel macOS Masaüstü Uygulaması (PyWebView + Gömülü FastAPI).

- Tarayıcı sekmesi veya Electron kullanmaz; macOS yerel Cocoa/WebKit penceresi açar.
- 127.0.0.1 üzerinde boş bir portta FastAPI yerel sunucusunu arka plan iş parçacığında başlatır.
- Pencere kapatıldığında (Cmd+Q veya kapatma düğmesi) sunucu ve tüm işlemler anında sonlanır (0% CPU/RAM).
"""

from __future__ import annotations

import logging
import os
import signal
import socket
import threading
import time
import urllib.request
from typing import Final

import uvicorn
import webview

from backend.main import app as fastapi_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("omega.desktop")

LOCAL_HOST: Final[str] = "127.0.0.1"
WINDOW_TITLE: Final[str] = "OMEGA System — 3B Yapay Zeka Külliyesi"


def find_free_port() -> int:
    """127.0.0.1 üzerinde kullanılabilir rastgele bir boş TCP portu bulur."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((LOCAL_HOST, 0))
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return int(sock.getsockname()[1])


def wait_for_server(url: str, timeout_sec: float = 15.0) -> bool:
    """Yerel FastAPI sunucusu hazır olana kadar /api/health ucunu yoklar."""
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


class LocalServerThread:
    """FastAPI/Uvicorn yaşam döngüsünü masaüstü penceresine bağlayan yönetici."""

    def __init__(self, port: int) -> None:
        self.port = port
        self._config = uvicorn.Config(
            app=fastapi_app,
            host=LOCAL_HOST,
            port=port,
            log_level="warning",
            access_log=False,
        )
        self._server = uvicorn.Server(self._config)
        # Uvicorn'un ana iş parçacığı dışında sinyal yakalamaya çalışmasını engelle
        self._server.install_signal_handlers = lambda: None  # type: ignore[method-assign]
        self._thread = threading.Thread(
            target=self._server.run,
            name="omega-fastapi-server",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        logger.info("Yerel OMEGA Core sunucusu kapatılıyor...")
        self._server.should_exit = True
        self._thread.join(timeout=3.0)


def main() -> None:
    port = find_free_port()
    base_url = f"http://{LOCAL_HOST}:{port}"
    server = LocalServerThread(port=port)
    server.start()

    def _shutdown_handler(*_: object) -> None:
        server.stop()
        os._exit(0)

    signal.signal(signal.SIGINT, _shutdown_handler)
    signal.signal(signal.SIGTERM, _shutdown_handler)

    if not wait_for_server(f"{base_url}/api/health"):
        logger.error("OMEGA Core sunucusu zaman aşımına uğradı.")
        server.stop()
        raise SystemExit(1)

    logger.info("OMEGA System masaüstü penceresi açılıyor -> %s", base_url)
    window = webview.create_window(
        title=WINDOW_TITLE,
        url=base_url,
        width=1440,
        height=900,
        min_size=(1060, 680),
        background_color="#070b11",
        text_select=True,
    )
    window.events.closed += lambda: server.stop()

    try:
        webview.start(debug=False)
    finally:
        server.stop()
        logger.info("OMEGA System tamamen kapatıldı (0%% CPU/RAM).")


if __name__ == "__main__":
    main()
