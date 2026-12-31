// wheelturn.hpp: the right wheels of our cars turn the right way (game 1.0.2.1, found 29 Dec 2026).
// When a car is made, image+0x5EF7C0 (rcx = the wheel, rdx = its switches, r8 = the model's data) asks image+0x5EFB60 whether the model's name is in the game's list of cars that can be tuned
// (g_CVehicleResourceDefinitionStore) and then turns on switch 0x200 in the wheel's +0x1198. Our names are not in that list, so our wheels never got it. Here they get it.
#pragma once
#include <windows.h>
#include <atomic>
#include <cstdint>
#include <span>
#include <string>
#include "near_hook.hpp"
#include "pieces.hpp"
#include "who.hpp"
namespace rcb::wheelturn {
inline constexpr uint32_t kPlace = 0x5EF7C0; inline constexpr uint64_t kTuned = 0x200;
inline constexpr uint8_t kFirst[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0xB8, 0xFE, 0xFF, 0x00, 0x00, 0x48, 0x89, 0xCE};   // push, push, sub, mov, mov: whole instructions, nothing relative
inline constexpr int kMax = 512; inline std::atomic<uint64_t> models[kMax]{}; inline std::atomic<int> count{0};   // our cars; cars are made on other threads too
inline std::atomic<void*> o_flags{nullptr}; inline std::atomic<uint32_t> asked{0}, given{0}, old{0}; inline std::atomic<bool> on{true};
inline void add(uint64_t m) { const int n = count; for (int i = 0; i < n; ++i) if (models[i] == m) return; if (n < kMax && m) { models[n] = m; count = n + 1; } }
inline bool ours(uintptr_t wheel) {
    __try { const auto car = *reinterpret_cast<const uintptr_t*>(wheel + 0x1160); const auto type = car ? *reinterpret_cast<const uintptr_t*>(car + 0x20) : 0; if (!type) return false;
        const auto m = *reinterpret_cast<const uint64_t*>(type + 0x60); for (int i = 0, n = count; i < n; ++i) if (models[i].load(std::memory_order_relaxed) == m) return true; return false;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
// Cars built before 29 Dec 2026 carry a correction of their own (size -1 at the right wheel joints): with the switch as well their own right rims would face inwards. They stay as they were until they are built again.
inline bool old_file(uintptr_t data) {   // data as image+0x4F485A0 takes it: the car's skeleton, its data at +0x18, the joints (0x50 bytes each, size at +0x20) at +0x28, how many at +0x6C
    __try {
        const auto q = [](uintptr_t a) { return *reinterpret_cast<const uintptr_t*>(a); }; if (!data) return true; auto from = data; uintptr_t sk = 0;
        if (const auto x = q(data + 0x170)) { from = q(x + 0x100); if (!q(from + 0x1A0)) { const auto y = q(x + 0x468) ? q(x + 0x468) : q(x + 0x4A0); if (!y) return true; from = q(y + 0x100); } } else if (!q(data + 0x1A0)) return true;
        sk = q(from + 0x178); const auto d = q(sk + 0x18), joints = q(d + 0x28); const int n = *reinterpret_cast<const uint16_t*>(d + 0x6C);
        for (int i = 0; i < n; ++i) if (*reinterpret_cast<const float*>(joints + 0x50ull * i + 0x20) < -.5f) return true; return false;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return true; }
}
inline void __fastcall hk_flags(uintptr_t wheel, uint64_t flags, uintptr_t data) {
    asked.fetch_add(1, std::memory_order_relaxed); if (on && ours(wheel)) { if (old_file(data)) old.fetch_add(1, std::memory_order_relaxed); else { flags |= kTuned; given.fetch_add(1, std::memory_order_relaxed); } }
    reinterpret_cast<void(__fastcall*)(uintptr_t, uint64_t, uintptr_t)>(o_flags.load(std::memory_order_acquire))(wheel, flags, data);
}
inline std::string hook(uintptr_t game) {   // once, "" = in; another game version or another mod at that place: nothing is changed
    static vise::core::NearHook h; std::string e; const auto at = reinterpret_cast<uint8_t*>(game + kPlace); uint8_t got[sizeof kFirst]{}; SIZE_T k = 0;
    if (!game || !ReadProcessMemory(GetCurrentProcess(), at, got, sizeof got, &k) || std::memcmp(got, kFirst, sizeof got)) return "another game version or another mod is there" + who::changed(game, kPlace, kFirst, sizeof kFirst);
    return h.install(at, reinterpret_cast<void*>(&hk_flags), nullptr, std::span<const uint8_t>(kFirst, sizeof kFirst), 6, &e, &o_flags) ? "" : e;
}
}
