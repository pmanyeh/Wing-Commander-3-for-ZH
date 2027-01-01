#pragma once
#include <atomic>
#include <cstring>

namespace wc::transition {
// Only the diagnostic launcher opts in. Keep all state independent of the
// game's allocator, decoder objects and DirectX surfaces.
inline bool enabled() {
    static const bool value = GetEnvironmentVariableA("WC3_ZH_T4", nullptr, 0) != 0;
    return value;
}
inline std::atomic<unsigned> serial{0}, waiting{0}, lookups{0};

inline void mark(const char* stage, const char* event, const char* detail="") {
    if (!enabled()) return;
    Debug_Info_Error("T4 #%u %s %s tick=%lu tid=%lu %.48s", serial.load(), stage,
                     event, GetTickCount(), GetCurrentThreadId(), detail);
}

inline void begin(const char* scene) {
    if (!enabled()) return;
    waiting = ++serial;
    lookups = 0;
    mark("scene", "start", scene);
}

struct Phase {
    const char* stage;
    explicit Phase(const char* label, const char* detail="") : stage(label) {
        if (stage) mark(stage, "begin", detail);
    }
    ~Phase() { if (stage) mark(stage, "end"); }
};

// Bound resource logging even when a movie returns to a menu. Never include
// full paths or hold the file name beyond the lookup.
inline const char* resource(const char* path) {
    if (!waiting || lookups.load() >= 12 || lookups.fetch_add(1) >= 12) return nullptr;
    const char* slash = std::strrchr(path, '\\');
    const char* name = slash ? slash+1 : path;
    slash = std::strrchr(name, '/');
    return slash ? slash+1 : name;
}

inline void firstFrame(unsigned id, HRESULT result) {
    if (FAILED(result)) {
        mark("flight.present", "failed");
        return;
    }
    if (waiting.compare_exchange_strong(id, 0))
        mark("flight.present", "end");
}
}
