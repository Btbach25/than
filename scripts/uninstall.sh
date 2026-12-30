#!/bin/bash
# Removes Than: Claude links, the login item, the app and the program.
set -eu
cd "$(dirname "$0")/.."
. scripts/common.sh
wait_than_closed

# Remove the links before the program, or Claude would keep calling a missing command.
if [ -x "$PYTHON" ]; then
    "$PYTHON" -c 'from than.claude.connect import Outcome, disconnect; raise SystemExit(disconnect() is not Outcome.OK)' ||
        fail "Than could not be removed from Claude's settings. Close Claude and run this again."
fi
rm -f "$LOGIN_ITEM"
rm -rf "$BUNDLE" "$APP_DIR"

echo "Than was removed."
echo "Settings and logs are still in ~/Library/Application Support/Than. Delete them if you no longer need them."
