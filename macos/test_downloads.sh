#!/bin/bash
# Exercise the shipped downloader and unpacking steps in an empty temporary kit.
set -eu
lab=$(mktemp -d)
trap 'rm -rf "${lab:?}"' EXIT
ditto -x -k "$1" "$lab"
cd "$lab"/WC3-ZH-*-macOS
# Run only helpers and preparation, without launching Wine or requiring game data.
awk '
    /^# 1\. / { skip=1; print "MODE=installer"; next }
    /^prepare_dependencies$/ { skip=0 }
    /^if \[ ! -f "\$WINEPREFIX\/system.reg"/ { exit }
    !skip {print}
' 1_安裝.command > check.command
cat >>check.command <<'CHECK'
[ -f "$ENGINE_DIR/libs/.wine-11.21" ] || exit 1
[ -f "$WORK/inno/innoextract.exe" ] || exit 1
[ -f "$PATCH/wc3en.dll" ] || exit 1
[ -f "$ENGINE_DIR/wswine.bundle/lib/wine/x86_64-unix/winemetal.so" ] || exit 1
[ -x "$ENGINE_DIR/wswine.bundle/bin/wine" ] || exit 1
[ -x "$ENGINE_DIR/wswine.bundle/bin/wineserver" ] || exit 1
echo 'PASS: all five verified archives and extracted runtime files'
CHECK
# A 404 must never reach the checksum stage.
mkdir "$lab/mock"
printf '#!/bin/bash\nprintf 404\nexit 22\n' > "$lab/mock/curl"
chmod +x "$lab/mock/curl"
if HOME="$lab" PATH="$lab/mock:$PATH" bash check.command --yes > failure.log 2>&1; then exit 1; fi
cat failure.log
grep -F 'HTTP 404' failure.log
if grep -F '檢查碼不符' failure.log; then exit 1; fi
HOME="$lab" bash check.command --yes
