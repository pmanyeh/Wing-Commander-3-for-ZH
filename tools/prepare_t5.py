"""Apply the opt-in T5 lifecycle changes to a private, prepared source tree."""
from pathlib import Path

from prepare_ship import replace, ROOT


def patch_lifecycle(src):
    music = src / "Mod_Music.cpp"
    display = src / "Mod_Display.cpp"
    keyboard = src / "Mod_Keyboard.cpp"
    audio = src / "libvlc_Music.h"
    replace(src / "modifications.h", "extern bool is_Music_Player_Initializing;",
            "#include <atomic>\nextern std::atomic<unsigned> is_Music_Player_Initializing;")
    code = music.read_text(encoding="utf8")
    start = code.index("bool is_Music_Player_Initializing = false;")
    end = code.index("\n}", code.index("static DWORD Music_Player(", start)) + 2
    replace(music, code[start:end], '''#include "diagnostics/TransitionTrace.h"
#include "diagnostics/MusicWorker.h"
std::atomic<unsigned> is_Music_Player_Initializing{0};

static DWORD Music_Player(MUSIC_CLASS* music_class) {
    return wc::music::run(music_class);
}''')
    replace(music, "        if (p_Music_Player)\n            p_Music_Player->Load_Tune_Data(tune_num, music_file);",
            """        std::lock_guard<std::mutex> guard(wc::music::access);
        if (p_Music_Player && tune_num >= 0 && tune_num < NUM_TUNES)
            p_Music_Player->Load_Tune_Data(tune_num, music_file);
        else
            wc::transition::mark("music.load", "unmatched");""")

    # Use the destructor's synchronous VLC 3 stop exactly once on shutdown.
    # A stop callback can also be delivered when no tune is selected.
    replace(audio, '#include "libvlc_common.h"', '#include "libvlc_common.h"\n#include <atomic>')
    replace(audio, "class LibVlc_Music {", """class LibVlc_Music {
    std::atomic<bool> closing{false};""")
    replace(audio, "    ~LibVlc_Music() {", "    ~LibVlc_Music() {\n        closing = true;")
    replace(audio, "    void on_stopped() {\n        if (!paused) {", """    void on_stopped() {
        if (closing) return;
        if (!paused) {
            if (current_tune >= NUM_TUNES) {
                is_playing = false;
                return;
            }""")
    replace(audio, "    void on_end_reached() {", "    void on_end_reached() {\n        if (closing) return;")
    replace(audio, "    void on_play() {", "    void on_play() {\n        if (closing) return;")
    replace(audio, "    bool paused;", "    std::atomic<bool> paused{false};")
    replace(audio, "    bool is_playing;", "    std::atomic<bool> is_playing{false};")
    replace(display, '#include "input_config.h"', '#include "input_config.h"\n#include "diagnostics/MusicWorker.h"')
    for value in ("true", "false"):
        replace(display, f"            if (p_Music_Player)\n                p_Music_Player->Pause({value});",
                f"            wc::music::pause({value});")
    replace(keyboard, '#include "wc3w.h"', '#include "wc3w.h"\n#include "diagnostics/TransitionTrace.h"')
    replace(keyboard, '    //send ALT-X key combo to evoke Exit screen.',
            '    wc::transition::mark("exit.menu", "request");')
    replace(display, '    case WM_CLOSE: {', '''    case WM_CLOSE: {
        wc::transition::Phase closeWindow("window.close");''')
    replace(display, '            wc3_music_thread_class_destructor(*pp_wc3_music_thread_class);',
            '''            {
                wc::transition::Phase stop("music.thread.destroy");
                wc3_music_thread_class_destructor(*pp_wc3_music_thread_class);
            }
            wc::transition::Phase release("music.class.release");''')
    replace(display, 'static bool Display_Exit() {',
            'static bool Display_Exit() {\n    wc::transition::Phase exitDisplay("display.exit");')
    dx = src / "Display_DX11_Functions.cpp"
    replace(dx, 'void Display_Dx_Destroy() {',
            'void Display_Dx_Destroy() {\n    wc::transition::Phase destroy("display.destroy");')
    text = dx.read_text(encoding="utf8")
    start = text.index("void Display_Dx_Destroy() {")
    block = text[start:text.index("\n}", start)]
    traced = block
    for name in ("ResetShipText", "ResetFlightText", "Palette_Destroy", "Surfaces_Destroy", "RenderTargets_Destroy"):
        if block.count(f"\n    {name}();") != 1:
            raise ValueError(name)
        traced = traced.replace(f'\n    {name}();', f'\n    {{ wc::transition::Phase clean("{name}"); {name}(); }}')
    replace(dx, block, traced)

    # Private includes keep the T4 package reproducible with its old labels.
    private = src / "diagnostics"
    private.mkdir(exist_ok=True)
    for name in ("MovieTrace.h", "TransitionTrace.h"):
        text = (ROOT / "src/diagnostics" / name).read_text(encoding="utf8")
        (private / name).write_text(text.replace("T4", "T5"), encoding="utf8")


if __name__ == "__main__":
    import argparse
    import shutil
    from tempfile import TemporaryDirectory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path, help="Prepared T4 C++ sources")
    parser.add_argument("output", type=Path, help="New private T5 C++ source directory")
    args = parser.parse_args()
    if args.output.exists() or args.prepared.resolve() in args.output.resolve().parents:
        parser.error("Use a fresh output directory outside the input tree")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as temp:
        tree = Path(temp) / "src"
        shutil.copytree(args.prepared, tree, ignore=shutil.ignore_patterns(
            "*.obj", "*.dll", "*.res", "*.lib", "*.exp", "*.pdb"))
        patch_lifecycle(tree)
        # Inherit permissions from the output directory, not the temporary one.
        shutil.copytree(tree, args.output)
