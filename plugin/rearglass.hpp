#pragma once
// Rear door windows of our own four-door cars (made by compiler/more_glass.py). They break by themselves when they are shot or smashed. The Phoenix has no such windows, so two things are missing in the game:
// 1. It knows no way for them to slide and marks them "rolled down" as soon as such a car appears: then they can't break. They never slide, so here they are always marked as closed again.
//    This is the call behind the game's own ROLL_UP_WINDOW; it leaves broken windows alone.
// 2. In a crash the game breaks the four windows it knows of a Phoenix, all at once. When a front door window and a screen break together, the rear window on that side breaks with them,
//    with the call behind the game's own SMASH_VEHICLE_WINDOW: its shards, its sound.
// Uses the car list of lamps.hpp and the panes of lids.hpp. Game 1.0.2.1; on any other version nothing is done.
#include "lids.hpp"
#include "remove_car.hpp"
namespace rcb::rearglass {
inline int closed = 0, smashed = 0, errors = 0;
struct Car { uint32_t ecs = 0; uint8_t broken = 0; ULONGLONG when[4]{}, seen = 0; };   // the game's own four: 0 left front, 1 right front, 2 windscreen, 3 rear
inline Car g_cars[32];
inline bool known(uintptr_t game) {
    static const unsigned char kRoll[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x85, 0xc9, 0x74, 0x4c, 0x8b, 0x89, 0x9c, 0x00, 0x00, 0x00, 0x44, 0x89, 0xce, 0x44, 0x89, 0xc7, 0x89, 0xd3};
    static const unsigned char kPart[] = {0x89, 0xc8, 0x25, 0x00, 0x00, 0x3e, 0x00, 0x3d, 0x00, 0x00, 0x04, 0x00, 0x75, 0x23, 0x81, 0xe1, 0xff, 0xff, 0x01, 0x00, 0x0f, 0xaf, 0x0d};
    static const unsigned char kSmash[] = {0x48, 0x81, 0xec, 0x88, 0x00, 0x00, 0x00, 0x4c, 0x8b, 0x94, 0x24, 0xb0, 0x00, 0x00, 0x00, 0x4c, 0x8d, 0x5c, 0x24, 0x40, 0x44, 0x8b, 0x84, 0x24, 0xb8, 0x00, 0x00, 0x00, 0x8b, 0x84, 0x24, 0xc0};
    static const unsigned char kGone[] = {0x89, 0xc8, 0x25, 0x00, 0x00, 0x3e, 0x00, 0x3d, 0x00, 0x00, 0x04, 0x00, 0x75, 0x33, 0x81, 0xe1, 0xff, 0xff, 0x01, 0x00};
    static const unsigned char kBody[] = {0xb8, 0x11, 0x05, 0x00, 0x00, 0x48, 0x8d, 0x15};
    static const unsigned char kGroup[] = {0x56, 0x57, 0x48, 0x83, 0xec, 0x28, 0x66, 0xbf, 0xff, 0xff, 0x83, 0xfa, 0xff, 0x74, 0x76, 0x48, 0x8b, 0x41, 0x08, 0x48, 0x89, 0xce};
    static int ok = -1; if (ok < 0 && game) ok = same_bytes(game + 0x5AAC780, kRoll, sizeof kRoll) && same_bytes(game + 0x4F1BF10, kPart, sizeof kPart) && same_bytes(game + 0x2B89070, kSmash, sizeof kSmash)
        && same_bytes(game + 0x4DB7A10, kGone, sizeof kGone) && same_bytes(game + 0x4E25990, kBody, sizeof kBody) && same_bytes(game + 0x4EC0F30, kGroup, sizeof kGroup); return ok == 1;
}
inline bool broken(uintptr_t game, uint32_t ecs, int part) {   // the test IS_VEHICLE_WINDOW_INTACT makes, without "rolled down". part: 0x51 windscreen, 0x52 rear, 0x53 left front, 0x54 right front, 0x55 and 0x56 the rear doors
    const auto gone = reinterpret_cast<uintptr_t (*)(uint32_t)>(game + 0x4DB7A10)(ecs), body = reinterpret_cast<uintptr_t (*)(uint32_t)>(game + 0x4E25990)(ecs); if (!gone || !body) return false;
    const auto bits = at<uintptr_t>(gone + 0x128); if (!bits) return false; const auto g = reinterpret_cast<int16_t (*)(uintptr_t, int32_t)>(game + 0x4EC0F30)(body, part); return g >= 0 && (at<uint32_t>(bits + 4ull * (g >> 5)) >> (g & 31) & 1);
}
inline void smash(uintptr_t game, uintptr_t car, int part) {
    alignas(16) float none[4]{};
    reinterpret_cast<void (*)(uintptr_t, int32_t, float, uint8_t, const float*, int32_t, uint32_t)>(game + 0x2B89070)(car, part, at<float>(game + 0xAAEC040), 0, none, 9, 0x1FFFF); ++smashed;   // the same values as SMASH_VEHICLE_WINDOW
}
inline int crashed(uintptr_t game, uint32_t ecs) {   // sides whose windows were just broken by a crash: 1 left, 2 right. A shot breaks one window or two, but not a screen and a door window within half a second
    const auto now = GetTickCount64(); Car* c = nullptr; for (auto& x : g_cars) if (x.ecs == ecs) c = &x;
    uint8_t b = 0; static const int kPart[4] = {0x53, 0x54, 0x51, 0x52}; for (int k = 0; k < 4; ++k) if (broken(game, ecs, kPart[k])) b |= uint8_t(1 << k);
    if (!c || now - c->seen > 5000) { if (!c) c = std::min_element(std::begin(g_cars), std::end(g_cars), [](const Car& x, const Car& y) { return x.seen < y.seen; }); *c = Car{}; c->ecs = ecs; c->broken = b; c->seen = now; return 0; }   // first look: what is broken already stays as it is
    for (int k = 0; k < 4; ++k) if ((b & ~c->broken) >> k & 1) c->when[k] = now; else if (!(b >> k & 1)) c->when[k] = 0;
    c->broken = b; c->seen = now; const auto fresh = [&](int k) { return c->when[k] && now - c->when[k] < 500; }; if (!fresh(2) && !fresh(3)) return 0;
    return (fresh(0) ? 1 : 0) | (fresh(1) ? 2 : 0);
}
inline int tick(uintptr_t game) {   // every tick, on the game's own thread; below 0: something is not as expected
    if (errors > 3 || lids::all.empty() || !g_lamp_count || !known(game)) return 0;
    __try {
        LampPools p{}; if (!lamp_pools(p, game)) return -1; int n = 0;
        for (int i = 0; i < g_lamp_count; ++i) {
            const auto& c = g_lamp_cars[i]; int sides = -1;
            for (size_t k = 0, m = lids::all.size(); k < m; ++k) {
                const auto& l = lids::all[k]; if (l.pane < 0 || (l.role != 1 && l.role != 2) || !lids::find(p, c, k)) continue;
                const auto part = reinterpret_cast<uintptr_t (*)(uint32_t)>(game + 0x4F1BF10)(c.ecs); if (!part) continue;
                const int window = l.role == 1 ? 2 : 3; const auto car = p.cars + c.index * 0x100ull;   // the game's numbers: 2 left rear, 3 right rear
                if (at<uint8_t>(part + 0x4C0 + 0x5E - (0x53 + window)) == 1) { reinterpret_cast<void (*)(uintptr_t, uint8_t, int32_t, uint8_t)>(game + 0x5AAC780)(car, 1, window, 0); ++n; ++closed; }
                if (sides < 0) sides = crashed(game, c.ecs);
                if ((sides & l.role) && !broken(game, c.ecs, 0x53 + window)) smash(game, car, 0x53 + window), ++n;
            }
        }
        return n;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return ++errors, -2; }
}
}
