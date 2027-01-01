#pragma once
#include <atomic>
#include <memory>
#include <mutex>

// The worker owns its player. Other threads may borrow the published
// pointer only inside this lock. VLC callbacks never acquire the lock.
namespace wc::music {
inline std::mutex access;

inline void pause(bool paused) {
    std::lock_guard<std::mutex> guard(access);
    if (p_Music_Player) p_Music_Player->Pause(paused);
}

inline DWORD run(MUSIC_CLASS* state) {
    ++is_Music_Player_Initializing;
    transition::mark("music.worker", "start");
    auto player = std::make_unique<LibVlc_Music>(state);
    // Keep the original DWORD layout and flags shared with the game.
    auto flags = reinterpret_cast<volatile LONG*>(&state->header.flags);
    {
        std::lock_guard<std::mutex> guard(access);
        p_Music_Player = player.get();
        InterlockedOr(flags, 0x21);
    }
    while (!(*flags & 0xC0)) Sleep(64);
    --is_Music_Player_Initializing;
    transition::mark("music.worker", "ready");
    while (!(*flags & 0x80)) {
        Sleep(64);
        std::lock_guard<std::mutex> guard(access);
        if (!(*flags & 0x80) && p_Music_Player == player.get())
            player->Update_Tune();
    }
    {
        std::lock_guard<std::mutex> guard(access);
        if (p_Music_Player == player.get()) p_Music_Player = nullptr;
    }
    // stop() can synchronously invoke on_stopped. Keep the game state
    // alive until the player and its callback registrations are gone.
    {
        transition::Phase phase("music.dispose");
        player.reset();
    }
    transition::mark("music.worker", "release");
    InterlockedAnd(flags, ~1L);
    return 0;
}
}
