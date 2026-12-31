#pragma once
// Turn signals of our own cars: which side signals now, and whether the lamp is lit at this moment.
// The game keeps one bit per light group in the car's light part (the "owner" record of lamps.hpp) and a running light animation for each lamp that blinks.
// Its own ticking sound is made from the first half of that animation, so the lamps here are lit in the same half: same rate and same beat on every car.
// Hazard lights are a group of their own that also sets left and right. All of it works for the player, for drivers in traffic and for scripts (game 1.0.2.1).
#include "lamps.hpp"
#include "remove_car.hpp"
namespace rcb {
constexpr uint32_t kLeftGroup = 0xE91D4563u, kRightGroup = 0xF9C8D7FCu, kHazardGroup = 0x45497C0Du;
constexpr int kSideLeft = 4, kSideRight = 8, kSideLit = 16;   // in LookModel.lit, next to 1 brakes and 2 reverses
inline int light_group(uintptr_t game, uint32_t hash) {       // number of the group's bit
    const auto n = at<uint32_t>(game + 0x763B514); const auto list = at<uintptr_t>(game + 0x763B528); if (!list || n > 64) return -1;
    for (uint32_t i = 0; i < n; ++i) if (at<uint32_t>(list + 4ull * i) == hash) return static_cast<int>(i);
    return -1;
}
inline bool signal_functions(uintptr_t game) {
    static const unsigned char kAnim[] = {0xb8, 0x11, 0x05, 0x00, 0x00, 0x48, 0x8d, 0x15, 0x24, 0xff, 0xb1, 0x05, 0xc4, 0xe2, 0x78, 0xf7, 0xc1, 0x4c, 0x69, 0xc0, 0x38, 0x02, 0x00, 0x00};
    static const unsigned char kPhase[] = {0x56, 0x57, 0x55, 0x53, 0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00, 0xc5, 0x78, 0x29, 0x44, 0x24, 0x70, 0xc5, 0xf8, 0x29, 0x7c, 0x24, 0x60};
    static int ok = -1; if (ok < 0 && game) ok = same_bytes(game + 0x509F480, kAnim, sizeof kAnim) && same_bytes(game + 0x4EC3CF0, kPhase, sizeof kPhase); return ok == 1;
}
inline int g_turn_force = -1;   // test (turnforce): 1 left, 2 right, 4 lit, without a blink
inline int signals_of(uintptr_t game, const LampPools& p, const LampCar& c) {   // kSideLeft, kSideRight, and kSideLit while the lamps shine
    const auto slot = at<uint16_t>(p.index + 2ull * (51ull * c.index + 0x1C)); if (slot == 0xFFFF) return 0;
    const auto e = p.cars + c.index * 0x100ull, o = p.owners + slot * 0xF0ull; if (at<uintptr_t>(o) != p.base + 0x06544BB0u || (at<uintptr_t>(o + 8) & ~uintptr_t(15)) != e) return 0;
    const auto state = at<uint64_t>(o + 0x20); const int left = light_group(game, kLeftGroup), right = light_group(game, kRightGroup), both = light_group(game, kHazardGroup);
    const auto on = [&](int bit) { return bit >= 0 && (state >> bit & 1); };
    if (g_turn_force >= 0) return (g_turn_force & 1 ? kSideLeft : 0) | (g_turn_force & 2 ? kSideRight : 0) | (g_turn_force & 4 ? kSideLit : 0);
    const int sides = (on(left) || on(both) ? kSideLeft : 0) | (on(right) || on(both) ? kSideRight : 0); if (!sides) return 0;
    if (signal_functions(game)) if (const auto a = reinterpret_cast<uintptr_t (*)(uint32_t)>(game + 0x509F480)(c.ecs)) {
        const auto n = at<uint32_t>(a + 0x14); const auto list = at<uintptr_t>(a + 0x18);
        if (list && n <= 128) for (uint32_t k = 0; k < n; ++k) { const auto r = list + 0x28ull * k; if (const int g = at<uint32_t>(r + 0x14) & 0x7F; (g != left && g != right) || !at<uintptr_t>(r)) continue;
            float v[4]{}; reinterpret_cast<void (*)(uintptr_t, float*)>(game + 0x4EC3CF0)(r, v); return sides | (v[0] < .5f ? kSideLit : 0); }
    }
    return sides | (GetTickCount64() % 775 < 388 ? kSideLit : 0);   // no animation (a car without lamps of the game's own): the usual rate
}
}
