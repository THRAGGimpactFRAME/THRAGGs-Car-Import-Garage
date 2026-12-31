#pragma once
// Lamps of the Modded Bodies cars. They are built from the Phoenix, so the game gives them its old warm headlights,
// and the Forge menu sets the flare size of added cars to 0 again and again. Here each lamp of our own cars gets a
// flare and the colors of a modern car (values read from the game's own Jugular). Only the lamp records of those cars
// are written, never the shared settings. Same places and checks as suppress_addon_coronas() of Vise Forge.
#include <windows.h>
#include <cstdint>
#include <cstddef>
namespace rcb {
struct LampTune { float flare = 0.f; bool on = true, white = true; };   // no flare dots: the game draws them where the Phoenix has its lamps, not in the lamps of our cars; the lamps glow by themselves
struct LampCar { uint32_t index, ecs; };
inline LampCar g_lamp_cars[24]; inline int g_lamp_count = 0; inline double g_lamp_scan = 0;
template <class T> inline T at(uintptr_t a) { return *reinterpret_cast<const volatile T*>(a); }
template <class T> inline void put(uintptr_t a, T v) { *reinterpret_cast<volatile T*>(a) = v; }
struct LampPools { uintptr_t base, cars, car_slots, lights, light_slots, index, owners; uint32_t capacity, light_capacity; };
inline bool lamp_pools(LampPools& p, uintptr_t game) {   // game: where the game's own program lies (the runner is another one); false on any other game version
    p.base = game; if (!p.base) return false;
    const auto v = at<uintptr_t>(p.base + 0x0ABBE8C8u), l = at<uintptr_t>(p.base + 0x09FD66A8u), c = at<uintptr_t>(p.base + 0x0ABBE000u); if (!v || !l || !c) return false;
    p.cars = at<uintptr_t>(v); p.capacity = at<uint32_t>(v + 12); p.car_slots = at<uintptr_t>(v + 0x28); p.lights = at<uintptr_t>(l); p.light_capacity = at<uint32_t>(l + 12); p.light_slots = at<uintptr_t>(l + 0x28);
    p.index = at<uintptr_t>(p.base + 0x0ABBDFF0u); p.owners = at<uintptr_t>(c + 0x1C0);
    return at<uint32_t>(v + 8) == 0x100 && at<uint32_t>(v + 0x30) == 0x1FFFF && p.capacity && p.capacity <= 16384 && at<uint32_t>(l + 8) == 0x130 && at<uint32_t>(l + 0x30) == 0x1FFFF && p.light_capacity && p.light_capacity <= 0x1FFFF
        && at<uint32_t>(p.base + 0x0ABBDFE4u) == 51 && at<uintptr_t>(c + 0x1C8) == 0xF0 && p.cars && p.car_slots && p.lights && p.light_slots && p.index && p.owners;
}
inline bool lamp_car(const LampPools& p, uint32_t i, uint32_t ecs) { return (at<uint32_t>(p.car_slots + 4ull * i) & 0x1FFFF) == 0x1FFFF && at<uint32_t>(p.cars + i * 0x100ull + 0x9C) == ecs; }
inline void lamp_scan(const LampPools& p, const uint64_t* models, size_t count) {
    g_lamp_count = 0;
    for (uint32_t i = 0; i < p.capacity && g_lamp_count < 24; ++i) {
        if ((at<uint32_t>(p.car_slots + 4ull * i) & 0x1FFFF) != 0x1FFFF) continue;
        const auto e = p.cars + i * 0x100ull, m = at<uintptr_t>(e + 0x20); const auto ecs = at<uint32_t>(e + 0x9C); if (!m || (ecs & 0x3E0000) != 0x40000 || (ecs & 0x1FFFF) != i) continue;
        const auto name = at<uint64_t>(m + 0x60); for (size_t k = 0; k < count; ++k) if (models[k] == name) { g_lamp_cars[g_lamp_count++] = {i, ecs}; break; }
    }
}
// Every car that exists now, by direct reads: hundredths of a millisecond for the whole list. The checked reads (ReadProcessMemory) that were used for it before,
// for empty places too, took 1 to 13 ms, up to seven times a second: that was a hitch (found 27 Dec 2026).
struct PoolCar { uintptr_t at; uint32_t index; uint64_t model; };
inline int pool_cars(uintptr_t game, PoolCar* out, int room) {   // -1: not readable
    int n = 0;
    __try {
        LampPools p{}; if (!lamp_pools(p, game)) return -1;
        for (uint32_t i = 0; i < p.capacity && n < room; ++i) {
            if ((at<uint32_t>(p.car_slots + 4ull * i) & 0x1FFFF) != 0x1FFFF) continue;
            const auto e = p.cars + i * 0x100ull; if (at<uint8_t>(e + 0x30) != 2) continue;
            const auto m = at<uintptr_t>(e + 0x20); if (m < 0x10000 || m > 0x7FFFFFFFFFFFull) continue;
            const auto name = at<uint64_t>(m + 0x60); out[n] = {e, i, name}; ++n;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return n; }   // a car went away in this moment: the rest follows next time
    return n;
}
inline int lamp_write(const LampPools& p, const LampCar& c, const LampTune& t) {
    if (!lamp_car(p, c.index, c.ecs)) return 0;
    const auto e = p.cars + c.index * 0x100ull; const auto slot = at<uint16_t>(p.index + 2ull * (51ull * c.index + 0x1C)); if (slot == 0xFFFF) return 0;
    const auto o = p.owners + slot * 0xF0ull; const auto list = at<uintptr_t>(o + 0x80); const auto cap = at<uint32_t>(o + 0x78), n = at<uint32_t>(o + 0x7C); int done = 0;
    if (at<uintptr_t>(o) != p.base + 0x06544BB0u || (at<uintptr_t>(o + 8) & ~uintptr_t(15)) != e || n > cap || cap > 256 || !list) return 0;
    for (uint32_t k = 0; k < n; ++k) {
        const auto l = at<uintptr_t>(list + 8ull * k); if (l < p.lights || (l - p.lights) % 0x130) continue;
        const auto j = (l - p.lights) / 0x130; if (j >= p.light_capacity || (at<uint32_t>(p.light_slots + 4 * j) & 0x1FFFF) != 0x1FFFF) continue;
        const auto group = at<uint32_t>(l + 0xA0) >> 22 & 7; const auto rgb = at<uint32_t>(l + 0x3C);
        if (t.on && (group <= 1 || t.flare == 0) && at<float>(l + 0xA8) != t.flare) { put(l + 0xA8, t.flare); ++done; }
        if (!t.white) continue;
        if (rgb == 0xFF268BFFu) { put(l + 0x3C, 0xFFFFBB8Cu); put(l + 0x2C, 22000.f); }        // headlight: warm bulb -> white
        else if (rgb == 0xFF2692FFu) { put(l + 0x3C, 0xFFD8E5FFu); put(l + 0x2C, .015f); }      // license plate; soft: the joint now lies close over the paint, .33 burned a spot into it
        else if (rgb == 0xFF050DFFu) { put(l + 0x3C, 0xFF0502FFu); put(l + 0x2C, at<float>(l + 0x2C) * 3.f); }   // red lamps
    }
    return done;
}
inline int lamps(uintptr_t game, const uint64_t* models, size_t count, double dt, const LampTune& t) {   // every tick; answers how many flares had to be set again
    int done = 0;
    __try {
        LampPools p{}; if (!lamp_pools(p, game)) return -1;
        if ((g_lamp_scan -= dt) <= 0) { g_lamp_scan = .25; lamp_scan(p, models, count); }
        for (int i = 0; i < g_lamp_count; ++i) done += lamp_write(p, g_lamp_cars[i], t);
    } __except (EXCEPTION_EXECUTE_HANDLER) { g_lamp_count = 0; g_lamp_scan = 5; return -2; }
    return done;
}
}
