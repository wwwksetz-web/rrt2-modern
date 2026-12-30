#!/usr/bin/env bash
# Builds dist/Railroad Tycoon II.exe from target/release/rrt2.exe (needs Inno Setup 6).
# Besides the game it holds the licences and the exact source code (GPL).
set -euo pipefail
cd "$(dirname "$0")/.."
exe=target/release/rrt2.exe
[[ -f "$exe" ]] || { echo "missing $exe: run cargo build --release -p rt2-game first" >&2; exit 1; }
version="$(sed -n '/^\[workspace\.package\]/,/^\[/ s/^version = "\([0-9.]*\)".*/\1/p' Cargo.toml)"
stage=dist/stage
rm -rf "$stage"
mkdir -p "$stage/licenses"
cp "$exe" "$stage/"
cp LICENSE README.md "$stage/licenses/"
cp assets/maps/README.md "$stage/licenses/maps.md"
cp assets/fonts/OFL-*.txt "$stage/licenses/"
if compgen -G "assets/music/*.mp3" >/dev/null; then
    mkdir -p "$stage/music"
    cp assets/music/*.mp3 "$stage/music/"
fi
git archive --format=zip -o "$stage/licenses/source.zip" HEAD
iscc=""
for c in "/c/Program Files (x86)/Inno Setup 6/ISCC.exe" "/c/Program Files/Inno Setup 6/ISCC.exe" "${LOCALAPPDATA:-}/Programs/Inno Setup 6/ISCC.exe"; do
    [[ -z "$iscc" && -f "$c" ]] && iscc="$c"
done
if [[ -z "$iscc" && -n "${CI:-}" ]]; then
    choco install innosetup -y --no-progress >/dev/null
    iscc="/c/Program Files (x86)/Inno Setup 6/ISCC.exe"
fi
[[ -f "$iscc" ]] || { echo "Inno Setup 6 not found" >&2; exit 1; }
MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' "$iscc" /Q "/DAppVersion=$version" \
    "/DStageDir=$(cygpath -w "$PWD/$stage")" "/DOutputDir=$(cygpath -w "$PWD/dist")" \
    "$(cygpath -w packaging/windows/installer.iss)"
ls -l dist/*.exe
