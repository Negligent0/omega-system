#!/usr/bin/env bash
# OMEGA System — /Applications/OMEGA System.app Yerel macOS Uygulama Derleyicisi
# Electron veya tarayıcı kullanmaz; Apple Cocoa/WebKit (PyWebView) tabanlıdır.

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

APP_NAME="OMEGA System"
APP_BUNDLE="/Applications/${APP_NAME}.app"
CONTENTS_DIR="${APP_BUNDLE}/Contents"
MACOS_DIR="${CONTENTS_DIR}/MacOS"
RESOURCES_DIR="${CONTENTS_DIR}/Resources"
VENV_DIR="${PROJECT_DIR}/.venv"

echo "[OMEGA BUILD] Python sanal ortamı hazırlanıyor..."
if [[ ! -d "$VENV_DIR" ]]; then
  python3 -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"
pip install --upgrade pip >/dev/null
pip install -r "${PROJECT_DIR}/requirements.txt"

if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
  cp "${PROJECT_DIR}/.env.example" "${PROJECT_DIR}/.env"
  echo "[OMEGA BUILD] .env dosyası .env.example üzerinden oluşturuldu."
fi

echo "[OMEGA BUILD] Özel OMEGA vektörel uygulama ikonu (.icns) üretiliyor..."
TMP_ICON_DIR="$(mktemp -d)"
ICONSET_DIR="${TMP_ICON_DIR}/AppIcon.iconset"
mkdir -p "$ICONSET_DIR"

# 1024x1024 yüksek çözünürlüklü OMEGA (Overwatch/Aperture temalı) PNG ikonu üret
python3 - "${TMP_ICON_DIR}/omega_1024.png" << 'PYEOF'
import math
import struct
import sys
import zlib

out_path = sys.argv[1]
size = 1024
cx = cy = size / 2.0

def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + chunk_type + data + struct.pack("!I", crc)

rows = bytearray()
for y in range(size):
    rows.append(0)
    dy = y - cy
    for x in range(size):
        dx = x - cx
        dist = math.hypot(dx, dy)
        # Yuvarlatılmış macOS ikon maskesi (squircle yaklaşımı)
        ax, ay = abs(dx) / 460.0, abs(dy) / 460.0
        squircle = (ax ** 5 + ay ** 5) ** 0.2
        if squircle > 1.0:
            rows.extend((0, 0, 0, 0))
            continue

        # Arka plan: derin Overwatch obsidian gradyanı
        r, g, b, a = 10, 16, 28, 255
        if dist < 440:
            t = 1.0 - dist / 440.0
            r = int(10 + 14 * t)
            g = int(16 + 26 * t)
            b = int(28 + 44 * t)

        # Dış cyan halka
        if 355 <= dist <= 385:
            r, g, b = 56, 189, 248

        # Orta amber Omega (Ω) halkası (alt boşluklu)
        angle = math.atan2(dy, dx)
        in_bottom_gap = (0.35 * math.pi < angle < 0.65 * math.pi)
        if 200 <= dist <= 275 and not in_bottom_gap:
            r, g, b = 249, 115, 22

        # Omega (Ω) alt ayakları
        if 210 <= dy <= 285 and ((75 <= abs(dx) <= 275)):
            r, g, b = 249, 115, 22

        # Merkez çekirdek parıltısı (GLaDOS/Overwatch gözü)
        if dist < 68:
            r, g, b = 251, 146, 60
        if dist < 34:
            r, g, b = 248, 250, 252

        rows.extend((r, g, b, a))

ihdr = struct.pack("!IIBBBBB", size, size, 8, 6, 0, 0, 0)
idat = zlib.compress(bytes(rows), level=6)
png_bytes = (
    b"\x89PNG\r\n\x1a\n"
    + png_chunk(b"IHDR", ihdr)
    + png_chunk(b"IDAT", idat)
    + png_chunk(b"IEND", b"")
)
with open(out_path, "wb") as f:
    f.write(png_bytes)
PYEOF

for px in 16 32 128 256 512; do
  sips -z "$px" "$px" "${TMP_ICON_DIR}/omega_1024.png" --out "${ICONSET_DIR}/icon_${px}x${px}.png" >/dev/null
  px2=$((px * 2))
  sips -z "$px2" "$px2" "${TMP_ICON_DIR}/omega_1024.png" --out "${ICONSET_DIR}/icon_${px}x${px}@2x.png" >/dev/null
done

iconutil -c icns "$ICONSET_DIR" -o "${TMP_ICON_DIR}/AppIcon.icns"

echo "[OMEGA BUILD] ${APP_BUNDLE} paketi oluşturuluyor..."
rm -rf "$APP_BUNDLE"
mkdir -p "$MACOS_DIR" "$RESOURCES_DIR"
cp "${TMP_ICON_DIR}/AppIcon.icns" "${RESOURCES_DIR}/AppIcon.icns"
rm -rf "$TMP_ICON_DIR"

cat > "${CONTENTS_DIR}/Info.plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>${APP_NAME}</string>
  <key>CFBundleDisplayName</key>
  <string>${APP_NAME}</string>
  <key>CFBundleIdentifier</key>
  <string>com.omega.system.campus</string>
  <key>CFBundleVersion</key>
  <string>1.0.0</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0.0</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleExecutable</key>
  <string>${APP_NAME}</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>LSMinimumSystemVersion</key>
  <string>12.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
EOF

cat > "${MACOS_DIR}/${APP_NAME}" << EOF
#!/usr/bin/env bash
set -euo pipefail
cd "${PROJECT_DIR}"
exec "${VENV_DIR}/bin/python" "${PROJECT_DIR}/desktop_app.py"
EOF

chmod +x "${MACOS_DIR}/${APP_NAME}"
touch "$APP_BUNDLE"

echo "[OMEGA BUILD] Tamamlandı! '${APP_BUNDLE}' hazır."
echo "[OMEGA BUILD] Spotlight'tan 'OMEGA System' yazarak veya Applications klasöründen çift tıklayarak açabilirsiniz."
