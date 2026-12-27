# Install upstream dependencies locally. Never include extracted binaries in the ZIP.
install_libs() (
    set -e
    local archive="$1" dest="$2" L n file
    mkdir -p "$WORK/staging" "$dest"
    tar -xJf "$archive" -C "$WORK/staging"
    L="$WORK/staging/Wine Staging.app/Contents/Resources/wine/lib"
    for file in "$L"/*.dylib; do cp -a "$file" "$dest/"; done
    for n in libffi.7 libglib-2.0.0 libgmodule-2.0.0 libgobject-2.0.0 libgstaudio-1.0.0 libgstbase-1.0.0 libgstreamer-1.0.0 \
             libgsttag-1.0.0 libgstvideo-1.0.0 libiconv.2 libintl.8 liborc-0.4.0 libpcre2-8.0 libz.1; do
        [ -e "$dest/$n.dylib" ] || cp -L "$L/GStreamer.framework/Versions/1.0/lib/$n.dylib" "$dest/"
    done
    touch "$dest/.wine-11.21"
)

prepare_dependencies() {
    local stage
    if [ ! -f "$ENGINE_DIR/libs/.wine-11.21" ]; then
        get "Wine 相依函式庫" wine-staging-11.21-macos-x64.tar.xz \
            https://github.com/Gcenx/macOS_Wine_builds/releases/download/11.21/wine-staging-11.21-macos-x64.tar.xz \
            d7bcd5abf4df27aae397a7898aef074fea4a2e0b51e0a55aa9659517bbf9d452
        mkdir -p "$ENGINE_DIR" || fail "無法建立引擎目錄"
        stage=$(mktemp -d "$ENGINE_DIR/libs.XXXXXX") || fail "無法建立函式庫目錄"
        install_libs "$GOT" "$stage"
        [ $? -eq 0 ] || fail "解開 Wine 相依函式庫失敗"
        if [ -d "$ENGINE_DIR/libs" ]; then
            mv "$ENGINE_DIR/libs" "$stage.previous" || fail "無法備份舊函式庫"
        fi
        mv "$stage" "$ENGINE_DIR/libs" || {
            [ ! -d "$stage.previous" ] || mv "$stage.previous" "$ENGINE_DIR/libs"
            fail "無法安裝 Wine 相依函式庫"
        }
    fi
    if [ "$MODE" = installer ]; then
        get "GOG 解壓工具" innoextract-1.9-windows.zip \
            https://github.com/dscharrer/innoextract/releases/download/1.9/innoextract-1.9-windows.zip \
            6989342c9b026a00a72a38f23b62a8e6a22cc5de69805cf47d68ac2fec993065
        ditto -x -k "$GOT" "$WORK/inno" && [ -f "$WORK/inno/innoextract.exe" ] || fail "解開 innoextract 失敗"
    fi
}
