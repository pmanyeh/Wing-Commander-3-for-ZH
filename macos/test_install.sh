#!/bin/bash
# Synthetic profiles only. Inject failures at each rename in the real installer.
set -eu
cd "$(dirname "$0")"
for script in *.sh package/*.command package/runtime/tools/*.sh; do bash -n "$script"; done
source package/runtime/tools/swap.sh
lab=$(mktemp -d)
trap 'rm -rf "${lab:?}"' EXIT
ditto() { cp -R "$1" "$2"; }
mv() {
    calls=$((calls + 1))
    if [ "$calls" = "$fault" ] || [ "$calls" = "$second" ]; then return 1; fi
    command mv "$@"
}
fixture() {
    calls=0; SWAPPING=0; second=0
    TX="$lab/$1/stage"; ENDIR="$lab/$1/English Game"; ZHDIR="$lab/$1/中文版"
    mkdir -p "$TX/en" "$TX/zh"
    for lang in en zh; do echo new > "$TX/$lang/WC3W.EXE"; done
    if [ "$2" = reinstall ]; then
        for dir in "$ENDIR" "$ZHDIR"; do
            mkdir -p "$dir/controllers"
            echo old > "$dir/WC3W.EXE"
            for file in 00000001.WSG WSG_NDX.WSG wc3w_en.ini controllers/a.joy SFOSAVED.DAT; do
                echo "$dir" > "$dir/$file"
            done
        done
        preserve_profile "$ENDIR" "$TX/en"
        preserve_profile "$ZHDIR" "$TX/zh"
    fi
}
for fault in 0 1 2 3 4; do
    fixture "upgrade$fault" reinstall
    if swap_pair; then
        [ "$fault" = 0 ] && [ "$SWAPPING" = 0 ] || exit 1
        expected=new
    else
        [ "$fault" != 0 ] && [ "$SWAPPING" = 1 ] || exit 1
        rollback_pair
        expected=old
    fi
    for dir in "$ENDIR" "$ZHDIR"; do
        [ "$(cat "$dir/WC3W.EXE")" = "$expected" ]
        for file in 00000001.WSG WSG_NDX.WSG wc3w_en.ini controllers/a.joy SFOSAVED.DAT; do
            [ "$(cat "$dir/$file")" = "$dir" ]
        done
    done
done
for fault in 0 1 2; do
    fixture "fresh$fault" fresh
    if swap_pair; then
        [ "$fault" = 0 ] && [ -f "$ENDIR/WC3W.EXE" ] && [ -f "$ZHDIR/WC3W.EXE" ] || exit 1
    else
        [ "$fault" != 0 ] || exit 1
        rollback_pair
        [ ! -e "$ENDIR" ] && [ ! -e "$ZHDIR" ] || exit 1
    fi
done
fixture retained reinstall
fault=4; second=5
if swap_pair || rollback_pair; then exit 1; fi
[ "$(cat "$TX/old-zh/00000001.WSG")" = "$ZHDIR" ]
[ "$(cat "$ENDIR/WSG_NDX.WSG")" = "$ENDIR" ]
echo 'PASS: 9 install, rollback and recovery cases'
