#!/usr/bin/env bash
# Build Kodi 21.3's core library (libkodi.so) for Android with the iPhone app's shared changes, and export only that library.
# Everything else in the app stays the hash-pinned official APK, as on the iPhone (migration/ios-portrait/build-kodi-ios.sh).
# Usage: build-kodi-android.sh <work-dir> <out-dir> <abi> <base checkout> <sdk-dir> <ndk-dir>
set -euo pipefail
unset LIBRARY      # Python's configure would name its library after it, and then nothing makes libpython3.11.a (run 53062565628)
WORK=$1; OUT=$2; ABI=$3; BASE=$(cd "$4" && pwd); SDK=$5; NDK=$6
HERE=$(cd "$(dirname "$0")" && pwd)
PATCH=$BASE/migration/ios-portrait/kodi-21.3-portrait.patch
COMMIT=$(python3 -c "import json;print(json.load(open('$BASE/migration/ios-portrait/source-lock.json'))['commit'])")
case $ABI in
  arm64-v8a) HOST=aarch64-linux-android ;;
  x86) HOST=i686-linux-android ;;
  *) echo "No build for $ABI"; exit 1 ;;
esac
mkdir -p "$WORK" "$OUT"
SRC=$WORK/xbmc; DEPS=$WORK/depends; BUILD=$WORK/build
JOBS=$(getconf _NPROCESSORS_ONLN)
[ -d "$SRC/.git" ] || git clone --quiet --depth 1 --branch 21.3-Omega https://github.com/xbmc/xbmc.git "$SRC"
test "$(git -C "$SRC" rev-parse HEAD)" = "$COMMIT" || { echo "Kodi's tag moved"; exit 1; }
git -C "$SRC" checkout --quiet -- xbmc tools/depends/target/ffmpeg
git -C "$SRC" clean -fdq xbmc
python3 -B "$HERE/patch_source.py" "$SRC" "$PATCH"
python3 -B "$BASE/scripts/test_seek_release.py" --source-tree "$SRC"
# FFmpeg's own build unpacks its source anew: our change follows right after
sed -i "s#^\tcd \$(PLATFORM); cp ../CMakeLists.txt ./\$#&\n\tpython3 -B $HERE/patch_ffmpeg.py \$(PLATFORM)/libavformat/hls.c#" "$SRC/tools/depends/target/ffmpeg/Makefile"
grep -q patch_ffmpeg.py "$SRC/tools/depends/target/ffmpeg/Makefile"
cd "$SRC/tools/depends"
./bootstrap > "$WORK/bootstrap.log" 2>&1 || { tail -30 "$WORK/bootstrap.log"; exit 1; }
./configure --host=$HOST --disable-debug --with-sdk-path="$SDK" --with-ndk-path="$NDK" --with-tarballs="$WORK/tarballs" --prefix="$DEPS" > "$WORK/configure.log" 2>&1 || { tail -50 "$WORK/configure.log"; exit 1; }
if [ ! -f "$DEPS/.depends-built" ]; then
  if ! make -j"$JOBS" > "$WORK/depends.log" 2>&1; then
    # Parallel output interleaves: run the failing part again on one job, so the real error is last.
    grep -nE "\*\*\* \[|error:|Error [0-9]" "$WORK/depends.log" | head -40
    make -j1 > "$WORK/depends-j1.log" 2>&1 || { tail -120 "$WORK/depends-j1.log"; exit 1; }
  fi
  touch "$DEPS/.depends-built"
  cp "$HERE/patch_ffmpeg.py" "$DEPS/.ffmpeg-change"
elif ! cmp -s "$HERE/patch_ffmpeg.py" "$DEPS/.ffmpeg-change"; then
  # The stored libraries hold FFmpeg without this change: build that one again.
  make -C target/ffmpeg distclean > /dev/null
  make -C target/ffmpeg -j"$JOBS" > "$WORK/ffmpeg.log" 2>&1 || { tail -60 "$WORK/ffmpeg.log"; exit 1; }
  cp "$HERE/patch_ffmpeg.py" "$DEPS/.ffmpeg-change"
fi
grep -q "the clock steps back" "$(find "$DEPS" -name libavformat.a | head -1)" || { echo "FFmpeg was built without our change"; exit 1; }
make -C "$SRC/tools/depends/target/cmakebuildsys" BUILD_DIR="$BUILD" > "$WORK/cmake.log" 2>&1 || { tail -80 "$WORK/cmake.log"; exit 1; }
# -k: every file that does not compile is named in one run
if ! make -k -C "$BUILD" -j"$JOBS" kodi > "$WORK/kodi.log" 2>&1; then
  grep -nE "error:|\*\*\* \[" "$WORK/kodi.log" | head -60; tail -40 "$WORK/kodi.log"; exit 1
fi
LIBRARY=$(find "$BUILD" -name libkodi.so -type f | head -1)
test -n "$LIBRARY"
BIN=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin
"$BIN/llvm-strip" --strip-unneeded -o "$OUT/libkodi.so" "$LIBRARY"
"$BIN/llvm-readelf" -d "$OUT/libkodi.so" | grep -E "NEEDED|SONAME" | tee "$OUT/libraries.txt"
( cd "$OUT" && sha256sum libkodi.so | tee libkodi.so.sha256 )
sha256sum "$PATCH" "$HERE/patch_source.py" | cut -d' ' -f1 > "$OUT/patch.sha256"
echo "$COMMIT" > "$OUT/kodi-commit.txt"
ls -l "$OUT"
