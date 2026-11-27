#!/usr/bin/env bash
# Assemble the AppDir before appimage-builder bundles system dependencies.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APPDIR="$ROOT/AppDir"
mkdir -p \
    "$APPDIR/usr/bin" \
    "$APPDIR/usr/share/applications" \
    "$APPDIR/usr/share/icons/hicolor/256x256/apps" \
    "$APPDIR/usr/libexec/netmod-linux" \
    "$APPDIR/usr/share/netmod"

mkdir -p "$APPDIR/usr/share/netmod/resources"
cp -r "$ROOT/src/netmod_linux" "$APPDIR/usr/share/netmod/"
cp -r "$ROOT/packaging" "$APPDIR/usr/share/netmod/"
cp -r "$ROOT/build/resources/." "$APPDIR/usr/share/netmod/resources/"

# The AppImage entry point must be an ELF binary, not a shell script.
gcc -O2 -Wall -o "$APPDIR/usr/bin/netmod-linux" "$ROOT/packaging/netmod-launcher.c"
install -m 0755 "$ROOT/packaging/netmod-helper" \
    "$APPDIR/usr/libexec/netmod-linux/netmod-helper"
install -m 0644 "$ROOT/packaging/netmod-linux.desktop" \
    "$APPDIR/usr/share/applications/netmod-linux.desktop"

if command -v rsvg-convert >/dev/null 2>&1; then
    rsvg-convert -w 256 -h 256 "$ROOT/assets/netmod-linux.svg" \
        -o "$APPDIR/usr/share/icons/hicolor/256x256/apps/netmod-linux.png"
elif command -v convert >/dev/null 2>&1; then
    convert -background none -resize 256x256 "$ROOT/assets/netmod-linux.svg" \
        "$APPDIR/usr/share/icons/hicolor/256x256/apps/netmod-linux.png"
else
    echo "No SVG converter found; icon will be missing" >&2
fi

find "$APPDIR" -type f | sort | head -n 40
