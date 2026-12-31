#pragma once
// A new body is a new car for the game, but its scripts follow a car by its ID (the 16-byte handle). A registered car whose ID is gone is made again by the game, next to ours.
// So the new car takes over the ID of the old one, and the old one gets the new one's: for every script it is the same car. Read from the exe of game 1.0.2.1 (27 Dec 2026):
//   table ID -> note: [game+0x7445E48], groups of 0x190 = 16 marks + 16 x {ID 16, note*}; 0x55AA800(ID*) -> place or -1 (only reads)
//   note of a car (a component): +8 its ID, +0x18 the car; 0x26ADF0(car, 1) -> address of the ID in its note
// All of it is checked for both cars before the first write; anything unexpected = nothing changes.
#include "remove_car.hpp"
namespace rcb::identity {
inline constexpr unsigned char kPlace[] = {0x56, 0x57, 0x8b, 0x15, 0x38, 0xb6, 0xe9, 0x01, 0xb8, 0xff, 0xff, 0xff, 0xff, 0x85, 0xd2, 0x0f, 0x84, 0x57, 0x01, 0x00, 0x00};
inline constexpr unsigned char kNote[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x20, 0x89, 0xd3, 0xe8, 0xa2, 0x11, 0xbd, 0x04, 0x8b, 0x15, 0x10, 0xb0, 0x1d, 0x07};
struct Id { uint64_t lo, hi; bool operator==(const Id& o) const { return lo == o.lo && hi == o.hi; } };
struct Place { uintptr_t slot = 0, note = 0, car = 0; Id id{}; };
inline int find(uintptr_t base, vise::NativeHandle h, Place& p) noexcept {   // 0 = found and all as expected
    alignas(16) Id id{h.lo, h.hi}; p = {}; p.id = id;
    const int at = reinterpret_cast<int (*)(const Id*)>(base + 0x55AA800)(&id); if (at < 0) return 1;
    const auto rows = *reinterpret_cast<const uintptr_t*>(base + 0x7445E48); if (!rows) return 2;
    p.slot = rows + uintptr_t(at >> 4) * 0x190 + 0x10 + uintptr_t(at & 15) * 0x18; if (!(*reinterpret_cast<const Id*>(p.slot) == id)) return 3;
    p.note = *reinterpret_cast<const uintptr_t*>(p.slot + 0x10); if (p.note < 0x10000 || p.note >> 47) return 4;
    if (!(*reinterpret_cast<const Id*>(p.note + 8) == id)) return 5;
    p.car = *reinterpret_cast<const uintptr_t*>(p.note + 0x18); if (p.car < 0x10000 || p.car >> 47 || *reinterpret_cast<const unsigned char*>(p.car + 0x30) != 2) return 6;   // 2 = vehicle
    return reinterpret_cast<uintptr_t (*)(uintptr_t, int)>(base + 0x26ADF0)(p.car, 1) == p.note + 8 ? 0 : 7;
}
inline int exchange_raw(uintptr_t base, vise::NativeHandle a, vise::NativeHandle b) noexcept {
    __try {
        Place x, y; if (const int e = find(base, a, x)) return e; if (const int e = find(base, b, y)) return 10 + e; if (x.note == y.note || x.car == y.car) return 20;
        *reinterpret_cast<Id*>(x.note + 8) = y.id; *reinterpret_cast<Id*>(y.note + 8) = x.id;
        InterlockedExchange64(reinterpret_cast<volatile LONG64*>(x.slot + 0x10), LONG64(y.note)); InterlockedExchange64(reinterpret_cast<volatile LONG64*>(y.slot + 0x10), LONG64(x.note));
        Place u, v; return find(base, a, u) || find(base, b, v) || u.car != y.car || v.car != x.car ? 30 : 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return 99; }
}
// 0 = done: from now on a means the car that b was, and the other way round
inline int exchange(vise::NativeHandle a, vise::NativeHandle b) {
    const auto base = vise_menu::scarlett::game_image_base(); if (!base || !a.valid() || !b.valid() || !same_bytes(base + 0x55AA800, kPlace, sizeof kPlace) || !same_bytes(base + 0x26ADF0, kNote, sizeof kNote)) return 40;
    return exchange_raw(base, a, b);
}
}
