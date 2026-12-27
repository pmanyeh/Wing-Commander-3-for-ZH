# All renames stay inside drive_c. A failed rollback leaves the transaction
# directory intact. Never reuse it, even after an interrupted installation.
restore_one() {
    local live="$1" staged="$2" backup="$3"
    if [ ! -e "$staged" ] && [ -d "$live" ]; then
        mv "$live" "$staged" || return 1
    fi
    if [ -d "$backup" ]; then
        [ ! -e "$live" ] && mv "$backup" "$live" || return 1
    fi
    return 0
}

rollback_pair() {
    local failed=0
    restore_one "$ZHDIR" "$TX/zh" "$TX/old-zh" || failed=1
    restore_one "$ENDIR" "$TX/en" "$TX/old-en" || failed=1
    return "$failed"
}

swap_pair() {
    local dir
    for dir in "$ENDIR" "$ZHDIR" "$TX/en" "$TX/zh"; do
        [ ! -L "$dir" ] && { [ ! -e "$dir" ] || [ -d "$dir" ]; } || return 1
    done
    [ -f "$TX/en/WC3W.EXE" ] && [ -f "$TX/zh/WC3W.EXE" ] || return 1
    [ ! -e "$TX/old-en" ] && [ ! -e "$TX/old-zh" ] || return 1
    SWAPPING=1
    if [ -d "$ENDIR" ]; then mv "$ENDIR" "$TX/old-en" || return 1; fi
    if [ -d "$ZHDIR" ]; then mv "$ZHDIR" "$TX/old-zh" || return 1; fi
    mv "$TX/en" "$ENDIR" && mv "$TX/zh" "$ZHDIR" || return 1
    [ -f "$ENDIR/WC3W.EXE" ] && [ -f "$ZHDIR/WC3W.EXE" ] || return 1
    SWAPPING=0
}

preserve_profile() {
    local old="$1" target="$2" f
    [ -d "$old" ] || return 0
    for f in "$old"/*.[Ww][Ss][Gg] "$old"/*.[Ii][Nn][Ii] "$old/SFOSAVED.DAT"; do
        [ ! -f "$f" ] || cp -p "$f" "$target/" || return 1
    done
    [ ! -d "$old/controllers" ] || ditto "$old/controllers" "$target/controllers"
}
