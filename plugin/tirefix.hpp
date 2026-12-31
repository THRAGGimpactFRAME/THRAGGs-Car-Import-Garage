// tirefix.hpp: a wheel without a rim part keeps its tire open (game 1.0.2.1, found 28 Dec 2026, tools/scratch-rims/game/FINDINGS.md).
// The game (image+0xAFF260) sets the tire's inner edge = radius of the rim / half height of the rim's mesh. All its rims are unit meshes, half height .5; for a wheel without a rim part it loads the
// constant 1.0 (image+0x5FC6ED8) at +0xAFF622, and the tire closes to a third. Right behind that 1.0 stands a .5, so one byte of the address makes it load that one: AE becomes B2.
// All code around it and both numbers are compared first; if anything differs, nothing is changed and all cars keep a rim part of the game (rims.inc).
#pragma once
#include <windows.h>
#include <atomic>
#include <cstdint>
#include <cstring>
#include "who.hpp"
namespace rcb::tirefix {
inline constexpr uint32_t kByte = 0xAFF626, kOne = 0x5FC6ED8, kHalf = 0x5FC6EDC; inline constexpr uint8_t kOld = 0xAE, kNew = 0xB2;
inline constexpr uint8_t kA[] = {0xE8, 0x1E, 0x02, 0x00, 0x00, 0x48, 0x85, 0xC0, 0x0F, 0x84, 0xB7, 0x01, 0x00, 0x00};   // +AFF45D
inline constexpr uint8_t kB[] = {0xC5, 0xFA, 0x10, 0x40, 0x48, 0xC4, 0xE2, 0x79, 0x18, 0x0D, 0xD3, 0x7A, 0x4C, 0x05, 0xC5, 0xFA, 0x5C, 0x40, 0x38, 0xC5, 0xF8, 0x54, 0xC1, 0xC5, 0xFA, 0x59, 0x05, 0x52, 0x7A, 0x4C, 0x05};   // +AFF46B
inline constexpr uint8_t kC[] = {0xC5, 0xFA, 0x10, 0x05, kOld, 0x78, 0x4C, 0x05, 0xE9, 0x5B, 0xFE, 0xFF, 0xFF};   // +AFF622
enum State : int { kWaiting = 0, kIn = 1, kOther = -1, kLocked = -2 };
inline std::atomic<bool> wanted{false};   // is there a car with rims of its own in the list? Without one the game stays as it is: the byte counts for every vehicle without a rim part, also the game's
inline std::atomic<int> state{kWaiting}; inline std::atomic<int> at_ms{-1};   // at_ms: how long after the start of the plugin; -1 = only at the first tick
inline int look(uintptr_t game) {   // 1 = as the game made it, 2 = done already, 0 = not what we know
    __try {
        const auto is = [&](uint32_t at, const uint8_t* b, size_t n) { return !std::memcmp(reinterpret_cast<const void*>(game + at), b, n); }; const uint8_t now = *reinterpret_cast<const volatile uint8_t*>(game + kByte);
        if (!is(0xAFF45D, kA, sizeof kA) || !is(0xAFF46B, kB, sizeof kB) || !is(0xAFF622, kC, 4) || !is(0xAFF627, kC + 5, sizeof kC - 5) || (now != kOld && now != kNew)) return 0;
        if (*reinterpret_cast<const float*>(game + kOne) != 1.f || *reinterpret_cast<const float*>(game + kHalf) != .5f) return 0; return now == kNew ? 2 : 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}
inline int change(uintptr_t game) {
    const int was = look(game); if (was != 1) return was == 2 ? kIn : kOther; auto* at = reinterpret_cast<void*>(game + kByte);
    DWORD old = 0, o = 0; if (!VirtualProtect(at, 1, PAGE_EXECUTE_READWRITE, &old)) return kLocked; *static_cast<volatile uint8_t*>(at) = kNew;   // one byte: a thread that runs here loads the old number or the new one
    VirtualProtect(at, 1, old, &o); FlushInstructionCache(GetCurrentProcess(), at, 1); return look(game) == 2 ? kIn : kLocked;
}
inline SRWLOCK g_lock = SRWLOCK_INIT;
inline int put_in(uintptr_t game, bool last) {   // tried from the start on, while the game's code is still being loaded; last: the first tick, now it is there or it is another version
    AcquireSRWLockExclusive(&g_lock); int s = state; if (s == kWaiting && game && (last || look(game))) { s = change(game); state = s; } ReleaseSRWLockExclusive(&g_lock); return s;
}
inline const char* words(int s) { return s == kIn ? "in" : s == kOther ? "another game version or another mod is there" : s == kLocked ? "the place can't be written" : "not tried yet"; }
inline std::string who_there(uintptr_t game) { return state != kOther ? std::string() : who::changed(game, 0xAFF45D, kA, sizeof kA) + who::changed(game, 0xAFF46B, kB, sizeof kB) + who::changed(game, 0xAFF622, kC, 4); }   // for the log
}
