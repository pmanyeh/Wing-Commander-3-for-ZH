#pragma once

namespace wc {
// The original no-argument call releases the flight workspace. Never inspect
// or free the block ourselves. A missing end marker helps locate a crash.
inline void __cdecl traceFlightRelease() {
    static unsigned sequence = 0;
    const unsigned id = ++sequence;
    MEMORYSTATUSEX memory{};
    memory.dwLength = sizeof memory;
    const long available = GlobalMemoryStatusEx(&memory)
        ? static_cast<long>(memory.ullAvailVirtual >> 20) : -1L;
    const DWORD start = GetTickCount();
    Debug_Info_Error("Flight release #%u begin tick=%lu freeVA_MiB=%ld", id, start, available);
    reinterpret_cast<void (__cdecl *)()>(0x470150)();
    Debug_Info_Error("Flight release #%u end elapsed_ms=%lu", id, GetTickCount() - start);
}
}
