"""Check translations and generate the P3 sources in build/ without editing upstream."""
import csv
import json
import shutil
import subprocess
from pathlib import Path

from fontTools.ttLib import TTFont
from callsigns import check_callsigns
from movie_choices import choice_header
from terminal_ui import build_ui
from controller_ui import localize
from loadout import loadout_header
from flight import flight_header
from briefing import briefing_header, jump_header
from instruments import instrument_header
from audit_ui import audit
from phase1 import verify
from stage_ship import ROOT, OUT, GAME, check_game, font_notices, font_path

SRC = OUT / "src"
REF = ROOT / "references"


def replace(path, old, new):
    source = path.read_text(encoding="utf8")
    if source.count(old) != 1:
        raise ValueError(f"Unexpected upstream source in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf8")


def table():
    config = json.loads((ROOT / "config/typography.json").read_text(encoding="utf8"))
    font = Path(config["font"])
    verify(font, config["sha256"])
    menu = config["roles"]["menu"]
    colors = config["choiceColors"]
    with (ROOT / "translations/zh-TW/ship.tsv").open(encoding="utf-8-sig") as file:
        reader = csv.reader(file, delimiter="\t")
        next(reader)
        rows = list(reader)
    with (ROOT / "build/p1/candidates.jsonl").open(encoding="utf8") as file:
        original = [j["en"] for j in map(json.loads, file) if j["kind"] == "titl"]
    if len(rows) != len(set(original)) or set(dict(rows)) != set(original):
        raise ValueError("Ship titles missing, duplicated or unknown")
    with TTFont(font) as ttf:
        cmap = ttf.getBestCmap()
        for en, zh in rows:
            check_callsigns(en, zh)
            if not zh.strip() or any(ord(c) not in cmap for c in zh):
                raise ValueError(f"Missing text or glyph for {en}")
    print(f"{len(rows)} unique titles, {len(original)} source records, all glyphs present")
    quote = lambda s: json.dumps(s, ensure_ascii=False)
    entries = ",\n".join(f"    {{{quote(en)}, L{quote(zh)}}}" for en, zh in rows)
    return f"""#pragma once
constexpr wchar_t shipFont[] = L{quote(str(font_path(config)))};
constexpr wchar_t shipFamily[] = L{quote(config['family'])};
constexpr float referenceHeight = {float(config['reference_height'])}f;
constexpr float menuSize = {float(menu['size'])}f;
constexpr float menuOutline = {float(menu['outline'])}f;
constexpr unsigned menuColor = 0x{menu['color']};
constexpr unsigned choiceAvailable = 0x{colors['available']};
constexpr unsigned choiceSelected = 0x{colors['selected']};
constexpr unsigned choiceUnavailable = 0x{colors['unavailable']};
constexpr struct ShipRow {{ const char* en; const wchar_t* zh; }} shipTable[] = {{
{entries}
}};
"""


def stage_fonts():
    config = json.loads((ROOT / "config/typography.json").read_text(encoding="utf8"))
    for face in (config, config["loadoutSmall"]):
        source = Path(face["font"])
        verify(source, face["sha256"])
        for directory in (OUT, GAME):  # Test executables and WC3W.EXE
            target = directory / font_path(face)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copyfile(source, target)
            verify(target, face["sha256"])
            for notice, relative in font_notices(face):
                shutil.copyfile(notice, directory / relative)


def patch_diagnostics(src):
    errors = src / "errors.cpp"
    fixes = src / "Mod_GeneralFixes.cpp"
    # Both game and VLC threads write to one stream. Forward the original
    # varargs once, without treating an already formatted string as a format.
    replace(errors, "wofstream errors_stream;", """wofstream errors_stream;
static std::recursive_mutex logLock;""")
    replace(errors, '#include "errors.h"', '#include "errors.h"\n#include <mutex>')
    replace(errors, """#ifdef PRINT_DEBUG_INFO
    char msg_buff[260];
    va_list args;
    va_start(args, format);
    vsprintf_s(msg_buff, format, args);
    va_end(args);

    if (Is_Errors_Stream() && (flags & Get_Debug_Flags()))
        errors_stream << msg_buff << endl;""", """    va_list args;
    va_start(args, format);
    LogGameArgs(flags, format, args);
    va_end(args);
}

void LogGameArgs(DWORD flags, const char* format, va_list args) {
#ifdef PRINT_DEBUG_INFO
    if (!format) return;
    std::lock_guard<std::recursive_mutex> guard(logLock);
    if (!(flags & Get_Debug_Flags()) || !Is_Errors_Stream()) return;
    char msg_buff[1024]{};
    _vsnprintf_s(msg_buff, sizeof msg_buff, _TRUNCATE, format, args);
    errors_stream << msg_buff << endl;""")
    replace(errors, "    if (Is_Errors_Stream())\n        errors_stream",
            "    std::lock_guard<std::recursive_mutex> guard(logLock);\n"
            "    if (Is_Errors_Stream())\n        errors_stream")
    replace(src / "errors.h", "#pragma once", """#pragma once
#include <cstdarg>
void LogGameArgs(DWORD flags, const char* format, va_list args);""")
    replace(fixes, "    __Debug_Info(DEBUG_INFO_ERROR, format);", """    va_list args;
    va_start(args, format);
    LogGameArgs(DEBUG_INFO_ERROR, format, args);
    va_end(args);""")
    replace(fixes, '#include "wc3w.h"', '#include "wc3w.h"\n#include "diagnostics/FlightRelease.h"')
    # Both Alcor dumps return to 0x420A24. Instrument just this caller,
    # leaving the allocator, its metadata and all other frees untouched.
    anchor = "    //hijack WC3 Debug info"
    replace(fixes, anchor, """    FuncReplace32(0x420A20, 0x470150 - 0x420A24, (DWORD)&wc::traceFlightRelease);

""" + anchor)


def patch_transition_trace(src):
    movies = src / "Mod_Movies.cpp"
    display = src / "Display_DX11_Functions.cpp"
    view = src / "Mod_Display.cpp"
    fixes = src / "Mod_GeneralFixes.cpp"
    for unit in (movies, display, view, fixes):
        replace(unit, '#include "wc3w.h"', '#include "wc3w.h"\n#include "diagnostics/TransitionTrace.h"')

    def scope(unit, signature, stage, detail='""'):
        replace(unit, signature, signature + f'\n    wc::transition::Phase phase("{stage}", {detail});')

    scope(movies, 'static void Movie_Fade_Out() {', 'fade')
    scope(movies, 'static BOOL Play_HD_Movie_Sequence(char* mve_path, wc::Transit& transit) {', 'hd.sequence')
    scope(movies, 'static BOOL Play_Movie_Sequence(void* p_wc3_movie_class, void* p_sig_movie_class, DWORD sig_movie_flags) {', 'regular.sequence')
    replace(movies, '    if (transit.skip()) return TRUE;', '''    if (transit.skip()) return TRUE;
    wc::transition::begin(scene.c_str());
    wc::transition::Phase phase("hd.movie");''')
    replace(movies, '            wc3_handle_movie(0);', '''            {
                wc::transition::Phase advance("script.advance");
                wc3_handle_movie(0);
            }''')
    replace(movies, '    wc3_message_check_node_remove(wc3_movie_messages);', '''    {
        wc::transition::Phase removeNode("movie.messages.remove");
        wc3_message_check_node_remove(wc3_movie_messages);
    }''')
    replace(movies, '    //clear movie buffers before resetting fade level.',
            '    wc::transition::mark("fade", "clear");\n    //clear movie buffers before resetting fade level.')
    replace(movies, '    Debug_Info_Movie("Play_HD_Movie: Done");',
            '    wc::transition::mark("hd.movie", play_successfull ? "success" : "fallback");\n'
            '    Debug_Info_Movie("Play_HD_Movie: Done");')
    replace(movies, '        play_successfull = wc3_sig_movie_play_sequence(p_sig_movie_class, sig_movie_flags);',
            '        wc::transition::Phase native("native.play");\n'
            '        play_successfull = wc3_sig_movie_play_sequence(p_sig_movie_class, sig_movie_flags);')
    # Instrument the actual delete expression so the end marker includes
    # member destructors and the monitor join. Do not change object lifetimes.
    for unit, count in ((movies, 6), (view, 1)):
        code = unit.read_text(encoding="utf8")
        if code.count("delete pMovie_vlc;") != count:
            raise ValueError(f"Unexpected player lifetime in {unit}")
        unit.write_text(code.replace("delete pMovie_vlc;",
            '{ wc::transition::Phase destroy("player.delete"); delete pMovie_vlc; }'), encoding="utf8")
    code = movies.read_text(encoding="utf8")
    if code.count("        pMovie_vlc->Stop();") != 2:
        raise ValueError("Unexpected movie stop count")
    movies.write_text(code.replace("        pMovie_vlc->Stop();", '''        {
            wc::transition::Phase stop("player.stop");
            pMovie_vlc->Stop();
        }'''), encoding="utf8")
    replace(movies, '        //this needs to be set to null to remove the highlight colour from the talking ships target rect.',
            '        wc::transition::Phase releaseRadio("radio.release");')
    scope(display, 'void Load_Cockpit_HD_Background(const char* cockpit_name) {', 'cockpit.load', 'cockpit_name')
    scope(display, 'void Destroy_Cockpit_HD_Background() {', 'cockpit.destroy')
    scope(view, 'static void __fastcall Set_Space_View_POV1(void* p_space_class) {', 'cockpit.view')
    replace(fixes, '    return wc3_find_file_in_tre(pfile_name);', '''    const char* name = wc::transition::resource(pfile_name);
    wc::transition::Phase lookup(name ? "resource.lookup" : nullptr, name);
    return wc3_find_file_in_tre(pfile_name);''')
    replace(display, '    last_present_type = present_type;', '''    const unsigned transitionId = present_type == PRESENT_TYPE::space
        ? wc::transition::waiting.load() : 0;
    if (transitionId) wc::transition::mark("flight.present", "begin");
    last_present_type = present_type;''')
    replace(display, '    HRESULT hr = g_d3dSwapChain->Present(1, 0);', '''    if (transitionId) wc::transition::mark("flight.present", "submit");
    HRESULT hr = g_d3dSwapChain->Present(1, 0);
    if (transitionId) wc::transition::firstFrame(transitionId, hr);''')
    for call, stage in [('BeginFlightText();', 'flight.text'),
                        ('DrawInstruments(pbuffer_space_2D, buffer_space_2D_pitch);', 'flight.instruments')]:
        anchor = '    ' + call
        replace(view, anchor, '    { wc::transition::Phase overlay(wc::transition::waiting.load() ? "'
                + stage + '" : nullptr); ' + call + ' }')


def patch_movie_trace(vlc, header):
    replace(header, '#include "text/RadioClock.h"',
            '#include "text/RadioClock.h"\n#include "diagnostics/MovieTrace.h"')
    replace(header, "    bool skippedMissing = false;", """    bool skippedMissing = false;
    mutable wc::MovieTrace trace;
    std::atomic<bool> pendingNext{false};""")
    replace(header, "        if (next && ended.load() && ended.exchange(false))", """        // Serial mode starts the successor on the game thread after stop.
        if (pendingNext.exchange(false)) {
            mediaPlayer.stop();
            next->Play();
            hasPlayed = true;
            isPlaying = false;
        }
        if (next && ended.load() && ended.exchange(false))""")
    replace(header, "        if (next && !hasPlayed && !next->isError)", """        trace.finish("end");
        if (!trace.preload && next && !hasPlayed) {
            pendingNext = true;
            return;
        }
        if (next && !hasPlayed && !next->isError)""")
    replace(header, "        isPlaying = false;\n        Debug_Info_Error(\"LibVlc_Movie: Error Encountered",
            '        isPlaying = false;\n        trace.finish("error");\n        Debug_Info_Error("LibVlc_Movie: Error Encountered')
    replace(header, '        Debug_Info_Movie("LibVlc_Movie: Stop:',
            '        trace.finish("stop");\n        Debug_Info_Movie("LibVlc_Movie: Stop:')
    replace(header, "        if (next)\n            next->Pause(pause);",
            "        trace.pause(pause);\n        if (next)\n            next->Pause(pause);")
    replace(header, '            InitialiseForPlay_End();\n        }\n        //Debug_Info("lock: %s", path.c_str());',
            '            InitialiseForPlay_End();\n        }\n        ++trace.locks;')
    replace(header, "        Display_Dx_Present(PRESENT_TYPE::movie);\n        lastFrame = GetTickCount();",
            """        ++trace.entered;
        Display_Dx_Present(PRESENT_TYPE::movie);
        const DWORD tick = GetTickCount();
        lastFrame = tick;
        trace.presented(tick);""")
    replace(vlc, "    if (next && !hasPlayed && !next->IsPlaying() && !next->IsError())",
            """    trace.mediaMs = static_cast<LONG>(time_ms);
    if (trace.preload && next && !hasPlayed && !next->IsPlaying() && !next->IsError())""")
    replace(vlc, "    SetMedia(path);\n    isPlaying = mediaPlayer.play();",
            "    trace.setup(path);\n    SetMedia(path);\n    isPlaying = mediaPlayer.play();")
    code = vlc.read_text(encoding="utf8")
    preload = "        if (next)\n            next->InitialiseForPlay_Start();"
    resume = "        mediaPlayer.setPause(false);"
    if code.count(preload) != 2 or code.count(resume) != 2:
        raise ValueError("Unexpected movie handoff")
    vlc.write_text(code.replace(preload, preload.replace("if (next)", "if (trace.preload && next)"))
                   .replace(resume, "        trace.play();\n" + resume), encoding="utf8")


def patch_missing_branches(vlc, header, movies):
    # Use the player's existing -1 traversal so gaps never create an errored
    # successor. Preserve the original list indices for subtitles and choices.
    replace(vlc, '#include "libvlc_Movies.h"', '#include "libvlc_Movies.h"\n#include "text/Transit.h"')
    signature = "static BOOL Create_Movie_Path_Name_Branch(const char* movie_name, int branch, std::string* p_retPath) {"
    replace(vlc, signature, signature.replace("p_retPath)", "p_retPath, bool* skippedMissing = nullptr)"))
    replace(vlc, """    if (!p_retPath)
        return FALSE;

    p_retPath->assign(movie_dir);""", """    std::string probe;
    if (!p_retPath) {
        if (!wc::canSkipMissingBranch(movie_name)) return FALSE;
        p_retPath = &probe;
    }

    p_retPath->assign(movie_dir);""")
    replace(vlc, """    if (GetFileAttributesA(p_retPath->c_str()) == INVALID_FILE_ATTRIBUTES)
        return FALSE;

    return TRUE;
}


#if LIBVLC_VERSION_INT""", """    if (GetFileAttributesA(p_retPath->c_str()) == INVALID_FILE_ATTRIBUTES) {
        if (GetLastError() == ERROR_FILE_NOT_FOUND && wc::canSkipMissingBranch(movie_name)) {
            if (skippedMissing) *skippedMissing = true;
            Debug_Info_Error("Movie skip missing: %s -> %s%s%s", movie_name,
                             movie_name_fixed, c_branch, movie_ext.c_str());
            return -1;
        }
        return FALSE;
    }

    return TRUE;
}


#if LIBVLC_VERSION_INT""")
    replace(header, "class LibVlc_Movie {\npublic:", """class LibVlc_Movie {
    bool skippedMissing = false;
public:
    bool SkippedSequence() const { return skippedMissing && branch < 0; }""")
    replace(vlc, "Create_Movie_Path_Name_Branch(movie_name.c_str(), branch, &path);",
            "Create_Movie_Path_Name_Branch(movie_name.c_str(), branch, &path, &skippedMissing);")
    # A completely absent sequence has no frames to fade. The HD caller still
    # runs wc3_handle_movie to advance the script, just as after normal playback.
    create = "    pMovie_vlc = new LibVlc_Movie(movie_name, p_wc3_movie_branch_list, *p_wc3_movie_branch_current_list_num);"
    code = movies.read_text(encoding="utf8")
    if code.count(create) != 2:
        raise ValueError("Unexpected regular/HD sequence setup")
    movies.write_text(code.replace(create, create + """
    if (pMovie_vlc->SkippedSequence()) {
        Debug_Info_Error("Movie skip whole sequence: %s", movie_name.c_str());
        delete pMovie_vlc;
        pMovie_vlc = nullptr;
        return TRUE;
    }"""), encoding="utf8")


def patch_movies(vlc, header):
    # Keep a missing successor as an error state for native fallback. IsError()
    # checks the whole chain, so use the current node's flag for preloading.
    start = "bool LibVlc_Movie::InitialiseForPlay_Start() {"
    replace(vlc, start, start + """
    if (isError) return false;""")
    replace(vlc, """    Initialise_Subtitles();
    Initialise_Audio();
    while (isPlaying)//play untill InitialiseForPlay_End called.
        Sleep(0);
    return true;""", """    if (isError) return false;
    Initialise_Subtitles();
    Initialise_Audio();
    while (isPlaying && !isError)
        Sleep(0);
    return !isError;""")
    replace(header, """    void on_encountered_error() {
        isError = true;
        Debug_Info_Error("LibVlc_Movie:""","""    void on_encountered_error() {
        isError = true;
        isPlaying = false;
        Debug_Info_Error("LibVlc_Movie:""")
    # A chain can contain many 1080p players in one 32-bit process. VLC 3
    # retains decoder resources at EndReached until the player is stopped.
    # Keep the surface for transitions and free the decoder on the game thread,
    # never from a VLC callback or while the tail of the clip is still playing.
    replace(header, '#include "libvlc_common.h"',
            '#include "libvlc_common.h"\n#include <atomic>\n#include "text/RadioClock.h"')
    replace(header, "    LONG list_num;\n    bool isPlaying;\n    bool hasPlayed;\n    bool isError;\n    bool paused;",
            """    LONG list_num;
    std::atomic<bool> isPlaying{false}, hasPlayed{false}, isError{false};
    std::atomic<bool> ended{false};
    mutable std::atomic<DWORD> lastFrame{0};
    bool paused;""")
    replace(header, "    bool initialised_for_play;\n    float position;\n    bool is_vlc_playing;",
            "    std::atomic<bool> initialised_for_play{false};\n    float position;\n"
            "    std::atomic<bool> is_vlc_playing{false};")
    poll = "bool IsPlaying(MOVIE_STATE* p_movie_state) {"
    replace(header, poll + "\n\n        if (hasPlayed && !isPlaying && next)",
            poll + """
        if (next && ended.load() && ended.exchange(false))
            mediaPlayer.stop();
        // Read in reverse publication order so that a handoff cannot look
        // like a stop between checking the successor and returning.
        const bool playing = isPlaying;
        const bool finished = hasPlayed;
        if (finished && next)""")
    replace(header, "p_movie_state->isPlaying = isPlaying;", "p_movie_state->isPlaying = playing;")
    replace(header, "p_movie_state->hasPlayed = hasPlayed;", "p_movie_state->hasPlayed = finished;")
    tail = "p_movie_state->isError = isError;\n        }\n\n        return "
    replace(header, tail + "isPlaying;", tail + "playing;")
    # Leave evidence in the standard log if audio reaches the end long
    # after the last video callback. Do not log frame-by-frame or store paths.
    replace(header, "        Display_Dx_Present(PRESENT_TYPE::movie);",
            "        Display_Dx_Present(PRESENT_TYPE::movie);\n        lastFrame = GetTickCount();")
    end_log = 'Debug_Info_Movie("LibVlc_Movie: end reached: %s", path.c_str());'
    replace(header, end_log, end_log + r"""
        const DWORD frame = lastFrame.load();
        const DWORD gap = GetTickCount() - frame;
        if (!frame || gap > 1500)
            Debug_Info_Error("Movie video gap: %.40s, last frame age: %lu ms (0 = no frame)",
                path.c_str() + (path.find_last_of("/\\") + 1), frame ? gap : 0UL);""")
    # The gapless handoff normally starts the successor before EndReached.
    # Only start it here if we missed that window (e.g. a very short clip).
    replace(header, """        if (next)
            next->Play();
        isPlaying = false;
        hasPlayed = true;""", """        if (next && !hasPlayed && !next->isError)
            next->Play();
        hasPlayed = true;
        isPlaying = false;
        ended = true;""")
    replace(vlc, "if (next && !next->IsPlaying() && !next->IsError())",
            "if (next && !hasPlayed && !next->IsPlaying() && !next->IsError())")
    replace(vlc, "            isPlaying = false;\n            hasPlayed = true;",
            "            hasPlayed = true;\n            isPlaying = false;")
    replace(vlc, "    mediaPlayer.setMedia(media);\n\n    initialised_for_play = false;",
            '    libvlc_media_add_option(media, ":avcodec-threads=2");\n'
            '    mediaPlayer.setMedia(media);\n\n    initialised_for_play = false;')
    # Keep the sample clock on the player so unload resets it automatically.
    # The inflight player also shares state with VLC callbacks during teardown.
    fields = ("isPlaying", "hasPlayed", "isError", "paused", "play_setup_start",
              "play_setup_complete", "has_audio")
    replace(header, "\n".join(f"    bool {name};" for name in fields),
            "\n".join(f"    std::atomic<bool> {name}{{false}};" for name in fields))
    replace(header, "    bool is_vlc_playing;\n    DrawSurface* surface;",
            "    std::atomic<bool> is_vlc_playing{false};\n    DrawSurface* surface;")
    replace(header, "    bool Check_Play_Time() {", """    wc::flight::RadioClock radioClock;
    const char* RadioPosition(long long& ms) {
        if (HasPlayed()) return nullptr;
        ms = radioClock.position(mediaPlayer.time(), GetTickCount64());
        return path.c_str();
    }
    bool Check_Play_Time() {""")
    anchor = "LibVlc_MovieInflight* pMovie_vlc_Inflight = nullptr;"
    replace(vlc, anchor, anchor + """
const char* CurrentRadioMovie(long long& ms) {
    return pMovie_vlc_Inflight ? pMovie_vlc_Inflight->RadioPosition(ms) : nullptr;
}
""")


def patch_mouse():
    shutil.copyfile(ROOT / "src/input/RelativeMouse.cpp", SRC / "RelativeMouse.cpp")
    mouse = SRC / "Mod_Mouse.cpp"
    display = SRC / "Mod_Display.cpp"
    rotation = SRC / "Mod_ObjectRotation.cpp"
    for path in (mouse, display, rotation):
        replace(path, '#include "pch.h"', '#include "pch.h"\n#include "input/RelativeMouse.h"')
    signature = "static LONG Fix_Space_Mouse_Movement(LONG* p_x, LONG* p_y) {"
    replace(mouse, signature, signature + "\n    if (wc::mouse::steer(p_x, p_y)) return 0;")
    replace(display, "if (last_profile_type != current_pro_type) {",
            "if (last_profile_type != current_pro_type) {\n        wc::mouse::reset();")
    replace(display, "case WM_ACTIVATEAPP:",
            "case WM_ACTIVATEAPP:\n        wc::mouse::reset();")
    # Keep tiny rotations between frames without changing the player's INI
    # or applying the enhanced matrix to other ships.
    replace(rotation, "if (player_matrix_enabled && (void*)(obj_struct[2]) == *pp_wc3_player_obj_struct)",
            "if ((void*)(obj_struct[2]) == *pp_wc3_player_obj_struct &&\n"
            "        (player_matrix_enabled || (*p_wc3_controller_mouse && wc::mouse::relative())))")


def patch_captions(vlc):
    replace(vlc, '#include "libvlc_Movies.h"', '#include "libvlc_Movies.h"\n#include "JumpTable.h"')
    replace(vlc, """            char* text = p_wc3_movie_branch_subtitle[list_num] + 1;
            BYTE text_length = p_wc3_movie_branch_subtitle[list_num][0];""",
            """            const char* record = p_wc3_movie_branch_subtitle[list_num];
            const BYTE text_length = static_cast<BYTE>(record[0]);
            const auto caption = wc::branchCaption(record);
            const char* text = caption.c_str();""")
    replace(vlc, "mediaPlayer.setMarqueeString(libvlc_marquee_Text, text);",
            "mediaPlayer.setMarqueeString(libvlc_marquee_Text, wc::jumpCaption(text));")


def prepare():
    check_game(GAME)
    for name, revision in [("wc3enh", "7be6298a0c1a4a13fc3be51feeafc8961333b85f"),
                           ("libvlcpp", "3f9e8d1546771984be7393f660abe4e96e9a93d4")]:
        result = subprocess.check_output(["git", "-C", REF / name, "rev-parse", "HEAD"], text=True)
        if result.strip() != revision:
            raise ValueError(f"Use {name} at {revision}")
    header = table() + choice_header()
    upstream = REF / "wc3enh/wc3w_en"
    shutil.copytree(upstream, SRC, dirs_exist_ok=True)
    for pattern in ("*.cpp", "*.h"):
        for f in upstream.glob(pattern):
            (SRC / f.name).write_text(f.read_bytes().decode("cp1252"), encoding="utf8", newline="")
    shutil.copyfile(REF / "wc3enh/LICENSE", GAME / "License_Files/wc3enh-MIT.txt")
    shutil.copyfile(ROOT / "src/text/ShipText.cpp", SRC / "ShipText.cpp")
    shutil.copyfile(ROOT / "src/text/FlightText.cpp", SRC / "FlightText.cpp")
    patch_mouse()
    (SRC / "FlightTable.h").write_text(flight_header(), encoding="utf8")
    (SRC / "BriefingTable.h").write_text(briefing_header(), encoding="utf8")
    (SRC / "InstrumentTable.h").write_text(instrument_header(), encoding="utf8")
    (SRC / "JumpTable.h").write_text(jump_header(), encoding="utf8")
    vlc = SRC / "libvlc_Movies.cpp"
    patch_diagnostics(SRC)
    patch_movies(vlc, SRC / "libvlc_Movies.h")
    patch_captions(vlc)
    (SRC / "ShipTable.h").write_text(header, encoding="utf8")
    audit(SRC)
    (SRC / "LoadoutTable.h").write_text(loadout_header(), encoding="utf8")
    stage_fonts()
    build_ui(SRC)
    localize(SRC)
    replace(SRC / "exports.def", "LIBRARY ddraw.dll", "LIBRARY wc3en.dll")
    # The upstream constructor tests this pointer before its first assignment.
    dx = SRC / "Display_DX11.h"
    replace(dx, "UINT numConstantBuffers;", "UINT numConstantBuffers = 0;")
    replace(dx, "ID3D11Buffer** lpd3dConstantBuffers;", "ID3D11Buffer** lpd3dConstantBuffers = nullptr;")
    replace(SRC / "Mod_Display.cpp", "//Joysticks.Update();",
            "extern void InstallShipText();\n    InstallShipText();\n"
            "    extern void InstallFlightText();\n    InstallFlightText();")
    mod = SRC / "Mod_Display.cpp"
    replace(mod, "static BOOL Window_Setup(HWND hwnd) {", """#include "input/GameIme.h"
static bool disableGameIme = false;
static BOOL Window_Setup(HWND hwnd) {
    disableGameIme = ConfigReadInt_InGame(L"WC3_ZH", L"DISABLE_IME", 1) == 1;
    wc::applyGameIme(hwnd, disableGameIme);""")
    replace(mod, "case WM_SETFOCUS:", """case WM_INPUTLANGCHANGE:
        wc::applyGameIme(hwnd, disableGameIme);
        break;
    case WM_SETFOCUS:
        wc::applyGameIme(hwnd, disableGameIme);""")
    replace(mod, "static void Lock_Space_Surfaces() {", "static void Lock_Space_Surfaces() {\n"
            "    extern void BeginFlightText();\n    BeginFlightText();")
    replace(mod, "        surface_space2D->Unlock();",
            "    {\n        extern void DrawInstruments(BYTE*, LONG);\n"
            "        DrawInstruments(pbuffer_space_2D, buffer_space_2D_pitch);\n"
            "        surface_space2D->Unlock();\n    }")
    replace(SRC / "Mod_Keyboard.cpp",
            "wc3_draw_text_to_buff(p_toBuff, x, y, unk1, text_buff, p_pal_offsets);",
            "extern void DrawFlightMenu(DRAW_BUFFER_MAIN*,DWORD,DWORD,DWORD,char*,BYTE*,bool);\n"
            "    DrawFlightMenu(p_toBuff,x,y,unk1,text_buff,p_pal_offsets,"
            "line_num - 1 == vdu_comms_selected_line);")
    replace(mod, "static BYTE* LockSurface() {", """extern void UploadShipText(BYTE*, LONG, int, int);
static BYTE* shipUpload = nullptr;
static BYTE* LockSurface() {""")
    replace(mod, "return (BYTE*)pSurface;", "shipUpload = (BYTE*)pSurface;\n    return shipUpload;")
    replace(mod, "    fBuff += subY * fWidth;", "    shipUpload = pSurface;\n    fBuff += subY * fWidth;")
    code = mod.read_text(encoding="utf8")
    if code.count("surface_gui->Unlock();") != 2:
        raise ValueError("Unexpected GUI upload count")
    full, partial, tail = code.split("surface_gui->Unlock();")
    def upload(rows):
        return (f"UploadShipText(shipUpload, *p_wc3_main_surface_pitch, {rows});\n"
                "    shipUpload = nullptr;\n    surface_gui->Unlock();")
    mod.write_text(full + upload("0, GUI_HEIGHT") + partial + upload("subY, subHeight") + tail,
                   encoding="utf8")
    # GUI and flight staging textures are created with both CPU access flags.
    replace(dx, "pD3DDevContext->Map(pTex_Staging, 0, D3D11_MAP_WRITE, 0, &mappedResource);",
            "pD3DDevContext->Map(pTex_Staging, 0, shipReadback ? D3D11_MAP_READ_WRITE : D3D11_MAP_WRITE, 0, &mappedResource);")
    replace(dx, "class DrawSurface : public BASE_DISPLAY_SURFACE {\npublic:",
            "class DrawSurface : public BASE_DISPLAY_SURFACE {\npublic:\n    bool shipReadback = false;")
    replace(dx, "return staging->Lock(lpSurface, p_lPitch);",
            "extern DrawSurface8_RT *surface_gui, *surface_space2D;\n"
            "        staging->shipReadback = (this == surface_gui || this == surface_space2D);\n"
            "        return staging->Lock(lpSurface, p_lPitch);")
    display = SRC / "Display_DX11_Functions.cpp"
    movies = SRC / "Mod_Movies.cpp"
    patch_missing_branches(vlc, SRC / "libvlc_Movies.h", movies)
    patch_movie_trace(vlc, SRC / "libvlc_Movies.h")
    replace(movies, '#include "configTools.h"', '#include "configTools.h"\n#include "text/Transit.h"')
    signature = "static BOOL Play_HD_Movie(char* mve_path, BYTE fade_out) {"
    replace(movies, signature, signature + """
    std::string scene;
    Get_Movie_Name_From_Path(mve_path, &scene);
    wc::Transit transit(scene, ConfigReadInt_InGame(L"WC3_ZH", L"TRANSIT", 0));
    if (transit.skip()) return TRUE;
""")
    replace(movies, "static BOOL Play_HD_Movie_Sequence(char* mve_path) {",
            "static BOOL Play_HD_Movie_Sequence(char* mve_path, wc::Transit& transit) {")
    replace(movies, "if (Play_HD_Movie_Sequence(mve_path)) {",
            "if (Play_HD_Movie_Sequence(mve_path, transit)) {\n"
            "            if (transit.clicked) exit_flag = TRUE;")
    poll = "            if (!pMovie_vlc->IsPlaying(&movie_state)) {"
    code = movies.read_text(encoding="utf8")
    start = code.index("static BOOL Play_HD_Movie_Sequence(")
    if code[start:].count(poll) != 1:
        raise ValueError("Unexpected HD player loop")
    movies.write_text(code[:start] + code[start:].replace(poll, """            if (transit.interactive() &&
                transit.press(GetForegroundWindow() == GetActiveWindow() && GetActiveWindow(),
                              (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0))
                exit_flag = TRUE;
""" + poll), encoding="utf8")
    replace(movies, "LibVlc_Movie* pMovie_vlc = nullptr;", """extern bool DrawMovieOption(char*, int, bool, const BYTE*, LONG);
extern void ClearMovieOptions();
LibVlc_Movie* pMovie_vlc = nullptr;""")
    # The two base draws and the highlight draw use different embedded palettes.
    signature = "DWORD unk1, char* text_buff, BYTE* p_pal_offsets)"
    common = "static void Movie_Draw_Choice_Text(DRAW_BUFFER_MAIN* p_toBuff, LONG x, LONG y, " + signature
    replace(movies, common, common[:-1] + ", bool highlight = false)")
    highlight = ("static void Movie_Draw_Choice_Text_Highlight(DRAW_BUFFER_MAIN* p_toBuff, DWORD x, DWORD y, "
                 + signature + " {\n\n    Movie_Draw_Choice_Text(p_toBuff, x, y, unk1, text_buff, p_pal_offsets)")
    replace(movies, highlight, highlight[:-1] + ", true)")
    replace(movies, "    LONG text_height = 18;", """    if (pMovie_vlc && DrawMovieOption(text_buff, is_top ? 0 : 1, highlight, p_pal_offsets, movie_height))
        return;
    LONG text_height = 18;""")
    # Clear our overlay whenever the engine erases the native options.
    code = movies.read_text(encoding="utf8")
    if code.count("surface_gui->Clear_Texture(") != 5:
        raise ValueError("Unexpected movie clear paths")
    movies.write_text(code.replace("surface_gui->Clear_Texture(",
        "ClearMovieOptions(), surface_gui->Clear_Texture("), encoding="utf8")
    present = "HRESULT hr = g_d3dSwapChain->Present(1, 0);"
    replace(display, present, "extern void PresentShipText(bool);\n"
            "    extern void PresentMovieOptions();\n"
            "    PresentShipText(present_type == PRESENT_TYPE::gui);\n"
            "    extern void PresentFlightText();\n"
            "    if (present_type == PRESENT_TYPE::space) PresentFlightText();\n"
            "    if (present_type == PRESENT_TYPE::movie) PresentMovieOptions();\n    " + present)
    replace(display, "void Display_Dx_Destroy() {", "void Display_Dx_Destroy() {\n"
            "    extern void ResetShipText();\n    ResetShipText();\n"
            "    extern void ResetFlightText();\n    ResetFlightText();")
    patch_transition_trace(SRC)


if __name__ == "__main__":
    prepare()
