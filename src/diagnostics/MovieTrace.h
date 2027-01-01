#pragma once
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>

namespace wc {
// The T4 launcher passes this only to its game process. Normal launches
// retain the original overlapping playback and never start a monitor.
inline int traceMode() {
    char value[2]{};
    if (GetEnvironmentVariableA("WC3_ZH_T4", value, sizeof value) != 1) return -1;
    return value[0]=='0' ? 0 : value[0]=='1' ? 1 : -1;
}

class MovieTrace {
    const int mode = traceMode();
    std::thread worker;
    std::condition_variable wake;
    std::mutex mutex;
    std::atomic<bool> done{false}, paused{false};
    std::atomic<DWORD> startTick{0}, returnedAt{0};
    std::string name;

    void watch() {
        bool stalled=false;
        DWORD lastReport=0;
        std::unique_lock<std::mutex> guard(mutex);
        while (!wake.wait_for(guard, std::chrono::milliseconds(250), [this]{return done.load();})) {
            if (paused) { stalled=false; continue; }
            DWORD start=startTick.load();
            if (!start) continue;
            DWORD last=returnedAt.load(), now=GetTickCount();
            DWORD gap=now-(last && LONG(last-start)>=0 ? last : start);
            bool late=gap>=1500;
            if (late==stalled && now-lastReport<2000) continue;
            MEMORYSTATUSEX mem{};
            mem.dwLength=sizeof mem;
            long available=GlobalMemoryStatusEx(&mem) ? long(mem.ullAvailVirtual>>20) : -1L;
            Debug_Info_Error("T4 %s %s tick=%lu media_ms=%ld lock=%lu present=%lu returned=%lu last_ms=%ld gap_ms=%lu freeVA_MiB=%ld",
                name.c_str(), late ? "stall" : stalled ? "resumed" : "sample", now,
                mediaMs.load(), locks.load(), entered.load(), returned.load(), lastMs.load(), gap, available);
            stalled=late;
            lastReport=now;
        }
    }
public:
    const bool preload = mode!=0;
    std::atomic<LONG> mediaMs{-1}, lastMs{-1};
    std::atomic<DWORD> locks{0}, entered{0}, returned{0};
    void setup(const std::string& path) {
        if (mode<0) return;
        name=path.substr(path.find_last_of("/\\")+1);
        Debug_Info_Error("T4 setup %s preload=%d tick=%lu", name.c_str(), mode, GetTickCount());
    }
    void play() {
        if (mode<0 || done || worker.joinable()) return;
        startTick=GetTickCount();
        Debug_Info_Error("T4 play %s tick=%lu", name.c_str(), startTick.load());
        try { worker=std::thread(&MovieTrace::watch,this); }
        catch (const std::system_error&) { Debug_Info_Error("T4 monitor unavailable"); }
    }
    void pause(bool value) {
        if (!value && startTick) startTick=GetTickCount();
        paused=value;
    }
    void presented(DWORD tick) {
        lastMs=mediaMs.load();
        returnedAt=tick;
        ++returned;
    }
    void finish(const char* reason) {
        if (mode<0 || done.exchange(true)) return;
        wake.notify_one();
        if (!name.empty())
            Debug_Info_Error("T4 %s %s tick=%lu media_ms=%ld returned=%lu",reason,name.c_str(),
                             GetTickCount(),mediaMs.load(),returned.load());
    }
    ~MovieTrace() {
        finish("close");
        if (worker.joinable()) worker.join();
    }
};
}
