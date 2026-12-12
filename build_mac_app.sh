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
ICON_SVG="${PROJECT_DIR}/assets/omega_icon.svg"

echo "[OMEGA BUILD] Python sanal ortamı hazırlanıyor..."
if [[ ! -d "$VENV_DIR" ]]; then
  python3 -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"
if ! python -c "import webview, fastapi, uvicorn, openai, google.genai" 2>/dev/null; then
  pip install --upgrade pip >/dev/null
  pip install -r "${PROJECT_DIR}/requirements.txt"
fi

if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
  cp "${PROJECT_DIR}/.env.example" "${PROJECT_DIR}/.env"
  echo "[OMEGA BUILD] .env dosyası .env.example üzerinden oluşturuldu."
fi

echo "[OMEGA BUILD] OMEGA logosu (Forums yazısı olmadan) .icns ikonuna dönüştürülüyor..."
TMP_ICON_DIR="$(mktemp -d)"
ICONSET_DIR="${TMP_ICON_DIR}/AppIcon.iconset"
mkdir -p "$ICONSET_DIR"

python3 "${PROJECT_DIR}/assets/generate_icon.py" "${TMP_ICON_DIR}/omega_icon_1024.png"
MASTER_PNG="${TMP_ICON_DIR}/omega_icon_1024.png"

if [[ ! -f "$MASTER_PNG" ]]; then
  echo "[OMEGA BUILD] HATA: OMEGA ikonu üretilemedi."
  rm -rf "$TMP_ICON_DIR"
  exit 1
fi

for px in 16 32 128 256 512; do
  sips -z "$px" "$px" "$MASTER_PNG" --out "${ICONSET_DIR}/icon_${px}x${px}.png" >/dev/null
  px2=$((px * 2))
  sips -z "$px2" "$px2" "$MASTER_PNG" --out "${ICONSET_DIR}/icon_${px}x${px}@2x.png" >/dev/null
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
