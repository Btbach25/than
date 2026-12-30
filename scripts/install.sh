#!/bin/bash
# Installs Than for the current user, without an administrator password. Run it again to update.
set -eu
cd "$(dirname "$0")/.."
. scripts/common.sh

find_python() {
    local found
    for found in python3.13 python3.12 python3.11 python3.14 python3 \
        /opt/homebrew/bin/python3 /usr/local/bin/python3 \
        /Library/Frameworks/Python.framework/Versions/Current/bin/python3; do
        # /usr/bin/python3 without Apple's developer tools only opens an install dialog
        if [ "$(command -v "$found")" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
        if "$found" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2>/dev/null; then
            command -v "$found"
            return
        fi
    done
}

python=$(find_python)
[ -n "$python" ] || fail "Python 3.11 or newer is missing. Get it at https://www.python.org/downloads/macos/ and run this file again."
wait_than_closed

echo "[1/3] Preparing the install folder"
mkdir -p "$APP_DIR"
"$python" -m venv --clear "$APP_DIR/venv" || fail "Could not create the install folder."

echo "[2/3] Downloading and installing libraries, about 100 MB the first time"
"$PYTHON" -m pip install --disable-pip-version-check --no-warn-script-location . ||
    fail "The install failed. Check your connection and try again. The error is a few lines up."

echo "[3/3] Creating the app"
version=$("$PYTHON" -c 'import than; print(than.__version__)')
rm -rf "$BUNDLE"
mkdir -p "$BUNDLE/Contents/MacOS" "$BUNDLE/Contents/Resources"
sips -s format icns than/assets/than.png --out "$BUNDLE/Contents/Resources/Than.icns" >/dev/null
# A script has no architecture of its own, so macOS would run it, and Python, under Rosetta on Apple chips.
arch=$("$PYTHON" -c 'import platform; print(platform.machine())')
cat >"$BUNDLE/Contents/MacOS/Than" <<LAUNCHER
#!/bin/bash
exec /usr/bin/arch -$arch "\$HOME/Library/Than/venv/bin/python" -m than
LAUNCHER
chmod +x "$BUNDLE/Contents/MacOS/Than"
cat >"$BUNDLE/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key><string>Than</string>
    <key>CFBundleIconFile</key><string>Than</string>
    <key>CFBundleIdentifier</key><string>than-pet</string>
    <key>CFBundleName</key><string>Than</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>$version</string>
    <key>LSArchitecturePriority</key><array><string>$arch</string></array>
    <key>LSRequiresNativeExecution</key><true/>
    <key>LSUIElement</key><true/>
    <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST

echo
echo "Done! Than is in the Applications folder of your home folder. You can delete the extracted folder."
[ "${1:-}" = --no-launch ] || open "$BUNDLE"
