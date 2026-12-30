#!/bin/bash
# Builds dist/Than.app and dist/than-mac.zip. Run it on a Mac, after: pip install . pyinstaller pillow
#
# It has to be a real app: a script that starts Python gets no menu bar icon.
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')

rm -rf build/mac dist/Than.app dist/than-mac.zip
pyinstaller --noconfirm --log-level WARN --windowed --name Than --icon "$PWD/than/assets/than.png" \
    --osx-bundle-identifier io.github.btbach25.than --paths "$PWD" --add-data "$PWD/than/assets:than/assets" \
    --distpath dist --workpath build/mac --specpath build/mac than/bundle.py

plist=dist/Than.app/Contents/Info.plist
plutil -replace LSUIElement -bool true "$plist"
plutil -replace CFBundleShortVersionString -string "$version" "$plist"
plutil -replace LSMinimumSystemVersion -string 14.0 "$plist"
codesign --force --deep --sign - dist/Than.app  # changing the plist breaks the signature, and Apple chips need one
ditto -c -k --keepParent dist/Than.app dist/than-mac.zip
