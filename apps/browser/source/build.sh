#!/usr/bin/env bash
# ./build.sh           builds the Windows executable with MinGW-w64
# ./build.sh test      builds and runs the native core tests
set -eu
cd "$(dirname "$0")"
if [[ ${1:-} == test ]]; then
  CC=${HOST_CC:-gcc}; CXX=${HOST_CXX:-g++}; OUT=build/core
else
  CC=${CC:-x86_64-w64-mingw32-gcc}; CXX=${CXX:-x86_64-w64-mingw32-g++}; OUT=build/mingw
fi
mkdir -p "$OUT" build/temp
export TMPDIR="$PWD/build/temp" CC CXX OUT
export FLAGS="-DNDEBUG -Os -ffunction-sections -fdata-sections -Ivendor/litehtml/include -Ivendor/litehtml/include/litehtml -Ivendor/litehtml/src/gumbo/include -Ivendor/quickjs"
printf '%s\n' vendor/litehtml/src/*.cpp vendor/litehtml/src/gumbo/*.c vendor/quickjs/*.c | xargs -P "${JOBS:-4}" -n1 bash -c '
file=$0
case "$file" in *.cpp) compiler="$CXX -std=c++17";; *) compiler="$CC -std=gnu11 -Ivendor/litehtml/src/gumbo/include/gumbo";; esac
$compiler $FLAGS -c "$file" -o "$OUT/$(basename "$file").o"'
if [[ ${1:-} == test ]]; then
  "$CXX" $FLAGS -std=c++17 -UNDEBUG -Isrc tests/core.cpp src/script.cpp src/web_history.cpp "$OUT"/*.o -o build/core-tests
  build/core-tests
else
  "$CXX" $FLAGS -std=c++17 -D_WIN32_WINNT=0x0A00 -static -municode -mwindows -s -Wl,--gc-sections,--stack,8388608 -o build/LiteBrowser.exe src/*.cpp "$OUT"/*.o -lgdiplus -lshlwapi -lwinhttp -lpsapi -lcomdlg32 -lole32 -lshell32 -lgdi32 -luser32 -luuid -lbcrypt
  ls -l build/LiteBrowser.exe
fi
