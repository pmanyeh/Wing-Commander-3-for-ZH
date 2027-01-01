// Offline test for the T5 worker. Use an inert player and deterministic
// shutdown requests. No game, audio files, VLC or real-time waits required.
#include <windows.h>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <thread>

struct MUSIC_CLASS { struct { DWORD flags; } header; };
static std::atomic<unsigned> is_Music_Player_Initializing{0};
static std::atomic<int> destroyed{0}, early{0}, lateUpdates{0}, stillPublished{0};
static thread_local MUSIC_CLASS* active;
static thread_local bool duringWait;
struct LibVlc_Music;
static LibVlc_Music* p_Music_Player=nullptr;
struct LibVlc_Music {
    MUSIC_CLASS* state;
    explicit LibVlc_Music(MUSIC_CLASS* s):state(s){}
    void Pause(bool) { assert(state->header.flags&1); }
    bool IsPlaying() const { return true; }
    void Stop() {}
    void Update_Tune() { if (state->header.flags&0x80) ++lateUpdates; }
    ~LibVlc_Music() {
        if (!(state->header.flags&1)) ++early;
        if (p_Music_Player==this) ++stillPublished;
        ++destroyed;
    }
};
namespace wc::transition {
    void mark(const char*,const char*) {}
    struct Phase { explicit Phase(const char*) {} };
}
static void requestStop(DWORD) {
    assert(duringWait);
    InterlockedOr(reinterpret_cast<volatile LONG*>(&active->header.flags),0x80);
}
#define Sleep requestStop
#ifdef TEST_BASELINE
#define Debug_Info_Music(...) ((void)0)
#include "baseline_worker.inc"
#else
#include "diagnostics/MusicWorker.h"
#endif
#undef Sleep

int main() {
#ifndef TEST_BASELINE
    std::atomic<bool> done{false};
    std::thread focus([&] {
        while (!done) {
            wc::music::pause(true);
            wc::music::pause(false);
            std::this_thread::yield();
        }
    });
#endif
    for (int i=0;i<2000;++i) {
        duringWait=(i%2)==0;
        MUSIC_CLASS state{{duringWait ? 0x40UL : 0xc0UL}};
        active=&state;
#ifdef TEST_BASELINE
        Music_Player(active);
#else
        wc::music::run(active);
#endif
        assert(state.header.flags==0xe0 && !is_Music_Player_Initializing);
    }
#ifndef TEST_BASELINE
    done=true;
    focus.join();
#endif
    printf("destroyed=%d early_release=%d published_during_delete=%d update_after_stop=%d\n",
           destroyed.load(),early.load(),stillPublished.load(),lateUpdates.load());
    assert(destroyed==2000 && !p_Music_Player);
#ifdef TEST_BASELINE
    assert(early==2000 && stillPublished==2000 && lateUpdates==1000);
#else
    assert(!early && !stillPublished && !lateUpdates);
#endif
}
