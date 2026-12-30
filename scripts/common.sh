# Shared paths and helpers for the Mac scripts. The program folder has no spaces, so Claude Code can call it.
APP_DIR="$HOME/Library/Than"
PYTHON="$APP_DIR/venv/bin/python"
BUNDLE="$HOME/Applications/Than.app"
LOGIN_ITEM="$HOME/Library/LaunchAgents/than-pet.plist"

fail() {
    echo
    echo "$1" >&2
    exit 1
}

# The Claude app keeps Than's small notify server running. It holds no data, so just stop it.
wait_than_closed() {
    pkill -U "$(id -u)" -f "than\.claude\.mcp" || true
    while pgrep -U "$(id -u)" -f -- "-m than$" >/dev/null; do
        echo "Than is running. Right-click the dragon and choose Quit."
        [ -t 0 ] || exit 1
        read -r -p "Then press Return here "
    done
}
