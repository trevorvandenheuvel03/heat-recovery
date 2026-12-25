#!/bin/bash
# Rebuild the Windows installer: pack with electron-builder, trim, then compile the NSIS installer.
set -e
cd "$(dirname "$0")"
rm -rf dist
npx electron-builder --win --x64 --dir 2>&1 | grep -E "icon and version|packaging|⨯" || true
find dist/win-unpacked/locales -name "*.pak" ! -name "en-US.pak" -delete
rm -f dist/win-unpacked/resources/app-update.yml
NS=$(ls -d ~/.cache/electron-builder/nsis-3.0.4.1/nsis-3.0.4.1-*/ | head -1)
NSISDIR="$NS" "$NS/linux/makensis" -V2 -DVERSION="$(node -p "require('./package.json').version")" installer.nsi
ls -la dist/*.exe
