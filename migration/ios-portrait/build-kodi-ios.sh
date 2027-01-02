#!/usr/bin/env bash
# Build Kodi 21.3-Omega for iPhoneOS with the r11 portrait patch (rotation, partly visible rows take taps) and export only the main executable.
# Usage: build-kodi-ios.sh <work-dir> <out-dir>
set -euo pipefail
WORK=$1; OUT=$2
HERE=$(cd "$(dirname "$0")" && pwd)
TAG=21.3-Omega
COMMIT=$(python3 -c "import json;print(json.load(open('$HERE/source-lock.json'))['commit'])")
mkdir -p "$WORK" "$OUT"
SRC=$WORK/xbmc; DEPS=$WORK/depends; BUILD=$WORK/build
if [ ! -d "$SRC/.git" ]; then
  git clone --quiet --depth 1 --branch "$TAG" https://github.com/xbmc/xbmc.git "$SRC"
fi
test "$(git -C "$SRC" rev-parse HEAD)" = "$COMMIT" || { echo "Kodi tag $TAG moved"; exit 1; }
# A restored cache holds a previously patched tree; start from the pinned tag each time.
git -C "$SRC" checkout --quiet -- xbmc tools/depends
# The files our patch adds are not the tag's, so the line above leaves them there from the last build.
awk '/^--- \/dev\/null/{getline; sub(/^\+\+\+ b\//,""); sub(/\r$/,""); print}' "$HERE/kodi-21.3-portrait.patch" | while read -r f; do rm -f "$SRC/$f"; done
git -C "$SRC" apply --check "$HERE/kodi-21.3-portrait.patch"
git -C "$SRC" apply "$HERE/kodi-21.3-portrait.patch"
# iPads turn as they are held: this app only, Android builds from the patch above too.
python3 -B "$HERE/ipad_turn.py" "$SRC"
# Kodi's own player leaves the server alone while the film goes to a TV: this app only.
python3 -B "$HERE/read_hold.py" "$SRC"
python3 -B "$HERE/../../scripts/test_seek_release.py" --source-tree "$SRC"
JOBS=$(getconf _NPROCESSORS_ONLN)
cd "$SRC/tools/depends"
# Kodi's FFmpeg skips MKV attachment data (performance 1B.1). A restored depends cache built without that patch must
# rebuild FFmpeg: drop its build state and the "depends built" marker once per patch version.
FF_MARK="$DEPS/.ffmpeg-mkv-skip-$(shasum -a 256 "$HERE/kodi-21.3-portrait.patch" | cut -c1-12)"
if [ -f "$DEPS/.depends-built" ] && ! ls "$DEPS"/.ffmpeg-mkv-skip-* >/dev/null 2>&1; then
  rm -f "$DEPS/.depends-built"
  rm -rf "$SRC"/tools/depends/target/ffmpeg/.build-* "$SRC"/tools/depends/target/ffmpeg/.installed-*
  find "$SRC/tools/depends/target/ffmpeg" -mindepth 1 -maxdepth 1 -type d -exec rm -rf {} +
fi
[ -f "$DEPS/.depends-built" ] || ./bootstrap
[ -f "$DEPS/.depends-built" ] || ./configure --host=aarch64-apple-darwin --with-platform=ios --disable-debug --prefix="$DEPS" > "$WORK/configure.log" 2>&1 || { tail -50 "$WORK/configure.log"; exit 1; }
if [ ! -f "$DEPS/.depends-built" ]; then
  if ! make -j"$JOBS" > "$WORK/depends.log" 2>&1; then
    # Parallel output interleaves; rerun the failing part on one job so the real error is last.
    grep -n "\*\*\* \[\|error:\|Error [0-9]" "$WORK/depends.log" | grep -v "/Help/" | head -40
    make -j1 > "$WORK/depends-j1.log" 2>&1 || { grep -v "Installing: " "$WORK/depends-j1.log" | tail -150; exit 1; }
  fi
  touch "$DEPS/.depends-built"
  touch "$FF_MARK"
fi
make -C "$SRC/tools/depends/target/cmakebuildsys" BUILD_DIR="$BUILD" > "$WORK/cmake.log" 2>&1 || { tail -80 "$WORK/cmake.log"; exit 1; }
cd "$BUILD"
if ! xcodebuild -config Release -target kodi -jobs "$JOBS" -sdk iphoneos CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO > "$WORK/xcode.log" 2>&1; then
  grep -n "error:" "$WORK/xcode.log" | head -60; tail -40 "$WORK/xcode.log"; exit 1
fi
APP=$(find "$BUILD" -path '*Release-iphoneos/Kodi.app' -type d | head -1)
test -n "$APP" && test -f "$APP/Kodi"
cp "$APP/Kodi" "$OUT/Kodi"
otool -L "$OUT/Kodi" > "$OUT/Kodi.dylibs.txt"
lipo -info "$OUT/Kodi"
( cd "$OUT" && shasum -a 256 Kodi > Kodi.sha256 )
shasum -a 256 "$HERE/kodi-21.3-portrait.patch" | cut -d' ' -f1 > "$OUT/patch.sha256"
shasum -a 256 "$HERE/ipad_turn.py" | cut -d' ' -f1 > "$OUT/ipad-turn.sha256"
shasum -a 256 "$HERE/read_hold.py" | cut -d' ' -f1 > "$OUT/read-hold.sha256"
echo "$COMMIT" > "$OUT/kodi-commit.txt"
cat "$OUT/Kodi.sha256"
