// stance.hpp: ride height, wheel tilt (camber) and track width of ONE car while the game runs. Game 1.0.2.1. Nothing shared is written: only this car's own wheels.
// The method and the places come from VI-Stance and VISE 1.2.6 (vehicle_handling.cpp), both MIT; checked here against the exe (1 Jan 2027):
//   height: image+24F1DD0 (runtime, metres) writes the raise and works out the springs again. The game's own hydraulics call the same function for each wheel (4AA1B90, 4A04C60).
//   tilt and width: the first matrix of the wheel's pose (wheel+C60+slot*90, its directions 30h before), then bit 8 at wheel+1199: the game's wheel update (24F1B40) builds the wheel again and clears the bit.
// Each number is always worked out from how the game had it ("stock"), so nothing adds up. Something else than ours in there (repair, a kit, another wheel) is the new stock.
#pragma once
#include <windows.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
namespace rcb::stance {
struct Want { float height[2]{}, tilt[2]{}, track[2]{}; bool none() const { for (int k = 0; k < 2; ++k) if (height[k] != 0 || tilt[k] != 0 || track[k] != 0) return false; return true; }   // front, rear: metres, + = higher; degrees, + = top inwards; metres on each side, + = wider
    bool operator==(const Want& o) const { return !std::memcmp(this, &o, sizeof o); } };
struct Basis { float m[12]; };   // three directions, each with a fourth number that stays as it is
struct Calls { uintptr_t (*wheels)(uint32_t ecs); uintptr_t (*wheel)(uintptr_t part, uint32_t which); void (*raise)(uintptr_t runtime, float metres); void (*look)(uintptr_t pose, float metres); };
struct Wheel { uintptr_t at = 0, run = 0; float h0 = 0, x0 = 0, h = 0, x = 0; Basis b0{}, b{}; float h1 = 0, x1 = 0; Basis b1{}; };   // 0: stock; h, x, b: what we wrote; h1, x1, b1: the first stock we saw
struct State { uintptr_t car = 0; uint32_t ecs = 0; bool known = false, touched = false; Wheel w[4]; Want has; int resets = 0; };
enum Answer : int { kRight = 0, kChanged = 1, kNotNow = -1, kFault = -2 };
inline constexpr uint32_t kWhich[4] = {30, 31, 32, 33};   // left front, right front, left rear, right rear
inline constexpr float kHeightMost = .12f, kTiltMost = 15.f, kTrackMost = .10f;
inline float limit(float v, float most) { return std::isfinite(v) ? (v < -most ? -most : v > most ? most : v) : 0.f; }
inline Basis turned(const Basis& s, float degrees_in, bool left) {   // about the car's long axis (x right, y ahead, z up); in: the top of the wheel goes towards the car
    Basis o = s; const float a = degrees_in * 3.14159265358979f / 180.f * (left ? 1.f : -1.f), c = std::cos(a), n = std::sin(a); if (degrees_in == 0) return o;
    for (int r = 0; r < 3; ++r) { const float x = s.m[4 * r], z = s.m[4 * r + 2]; o.m[4 * r] = c * x + n * z; o.m[4 * r + 2] = c * z - n * x; } return o;
}
inline bool sound(const Basis& b) { for (int r = 0; r < 3; ++r) { float l = 0; for (int k = 0; k < 3; ++k) { const float v = b.m[4 * r + k]; if (!std::isfinite(v) || std::fabs(v) > 5) return false; l += v * v; } if (l < .0625f || l > 16) return false; } return true; }
inline float away(const Basis& a, const Basis& b) { float d = 0; for (int i = 0; i < 12; ++i) if (i % 4 != 3) d = (std::max)(d, std::fabs(a.m[i] - b.m[i])); return d; }
template <class T> inline T get(uintptr_t a) { return *reinterpret_cast<const volatile T*>(a); }
template <class T> inline void set(uintptr_t a, T v) { *reinterpret_cast<volatile T*>(a) = v; }
inline Basis basis_at(uintptr_t a) { Basis b; std::memcpy(&b, reinterpret_cast<const void*>(a), sizeof b); return b; }
inline bool pointer(uintptr_t a) { return a >= 0x10000 && a <= 0x7FFFFFFFFFFFull && !(a & 7); }
inline bool plain(uintptr_t a) { return a >= 0x10000 && a <= 0x7FFFFFFFFFFFull && !(a & 3); }   // the pose list stands on steps of 4, not 8 (seen in the game, 1 Jan)
// What is there now against what we wrote: true = it is ours. Else it became the new stock, but only when it is nearer to the old stock than to ours: so a value that only moved a little can't be added up again and again.
inline bool ours(float now, float& stock, float& put, float first, float room) {
    if (std::fabs(now - put) < .0005f) return true; if (std::fabs(now - put) < std::fabs(now - stock) || std::fabs(now - first) > room) { return true; } stock = now; put = now; return false;
}
inline uintptr_t pose(uintptr_t w) { const auto cap = get<uint32_t>(w + 0xC10), n = get<uint32_t>(w + 0xC14), slot = get<uint32_t>(w + 0x1010); return cap == 7 && n && n <= 7 && slot < n && plain(get<uintptr_t>(w + 0xC08)) ? w + 0xC60 + slot * 0x90ull : 0; }   // place of x; its directions are 0x30 before
inline int apply_raw(const Calls& f, uintptr_t car, uint32_t ecs, State& s, const Want& want) {
    const auto part = f.wheels(ecs); if (!pointer(part) || get<uint32_t>(part + 0x94) != 4) return kNotNow; if (get<uint32_t>(part + 0x10) & 1) return kNotNow;   // bit 0: the game's hydraulics hold the car down right now
    uintptr_t at[4]{}, run[4]{}, x_at[4]{}; float h[4]{}, x[4]{}; Basis b[4]{};
    for (int i = 0; i < 4; ++i) {   // everything is read and checked before anything is written
        const auto w = at[i] = f.wheel(part, kWhich[i]); if (!pointer(w) || get<uintptr_t>(w + 0x1160) != car) return kNotNow; const auto r = run[i] = get<uintptr_t>(w + 0x1180); if (!pointer(r) || !pointer(get<uintptr_t>(r + 8))) return kNotNow;
        for (int k = 0; k < i; ++k) if (at[k] == w || run[k] == r) return kNotNow; if (!(x_at[i] = pose(w))) return kNotNow;
        h[i] = get<float>(r + 0x48); x[i] = get<float>(x_at[i]); b[i] = basis_at(x_at[i] - 0x30); const float base = get<float>(get<uintptr_t>(r + 8) + 0x9C), more = get<float>(r + 0x4C);
        if (!std::isfinite(h[i]) || std::fabs(h[i]) > 1 || !std::isfinite(x[i]) || std::fabs(x[i]) > 5 || !sound(b[i]) || !std::isfinite(base) || !std::isfinite(more)) return kNotNow; }
    bool same = s.known && s.car == car && s.ecs == ecs; for (int i = 0; i < 4; ++i) same &= s.w[i].at == at[i] && s.w[i].run == run[i];
    if (!same) { s = {}; s.car = car; s.ecs = ecs; s.known = true; for (int i = 0; i < 4; ++i) { auto& q = s.w[i]; q.at = at[i]; q.run = run[i]; q.h0 = q.h = q.h1 = h[i]; q.x0 = q.x = q.x1 = x[i]; q.b0 = q.b = q.b1 = b[i]; } }
    int done = 0;
    for (int i = 0; i < 4; ++i) { auto& q = s.w[i]; const bool left = !(i & 1); const int axle = i >> 1; bool mine = ours(h[i], q.h0, q.h, q.h1, .3f); mine &= ours(x[i], q.x0, q.x, q.x1, .3f);
        if (const float d = away(b[i], q.b); d > .002f && away(b[i], q.b0) <= d && away(b[i], q.b1) < .3f) { q.b0 = q.b = b[i]; mine = false; } if (!mine) ++s.resets;
        const float h_to = q.h0 + limit(want.height[axle], kHeightMost), x_to = q.x0 + (left ? -1.f : 1.f) * limit(want.track[axle], kTrackMost); const Basis b_to = turned(q.b0, limit(want.tilt[axle], kTiltMost), left);
        if (std::fabs(h_to - q.h) > .0002f && std::fabs(h_to) <= 1) { const float all = get<float>(get<uintptr_t>(q.run + 8) + 0x9C) + h_to + get<float>(q.run + 0x4C); f.raise(q.run, h_to); f.look(q.at + 0xC00, all); q.h = h_to; ++done; }
        const bool turn = away(b_to, q.b) > .0002f, move = std::fabs(x_to - q.x) > .0002f;
        if (turn) for (int k = 0; k < 12; ++k) if (k % 4 != 3) set(x_at[i] - 0x30 + 4ull * k, b_to.m[k]); if (turn) q.b = b_to; if (move) { set(x_at[i], x_to); q.x = x_to; }
        if (turn || move) { set(q.at + 0x1199, uint8_t(get<uint8_t>(q.at + 0x1199) | 8)); ++done; } }
    s.has = want; s.touched = !want.none(); return done ? kChanged : kRight;
}
inline int apply(const Calls& f, uintptr_t car, uint32_t ecs, State& s, const Want& want) { __try { return apply_raw(f, car, ecs, s, want); } __except (EXCEPTION_EXECUTE_HANDLER) { return kFault; } }
struct Seen { float height = 0, place = 0, tilt = 0; bool ok = false; };   // mm, mm, degrees inwards: what the wheels have right now, for the test build
inline void look(const Calls& f, uint32_t ecs, Seen (&out)[4]) {
    __try { const auto part = f.wheels(ecs); if (!pointer(part)) return; for (int i = 0; i < 4; ++i) { const auto w = f.wheel(part, kWhich[i]); if (!pointer(w)) continue; const auto r = get<uintptr_t>(w + 0x1180), x = pose(w); if (!pointer(r) || !x) continue; const Basis b = basis_at(x - 0x30);
        int up = 0; for (int k = 1; k < 3; ++k) if (std::fabs(b.m[4 * k + 2]) > std::fabs(b.m[4 * up + 2])) up = k; const float way = b.m[4 * up + 2] < 0 ? -1.f : 1.f; out[i] = {get<float>(r + 0x48) * 1000, get<float>(x) * 1000, std::atan2(way * b.m[4 * up], way * b.m[4 * up + 2]) * 57.29578f * (i & 1 ? -1.f : 1.f), true}; } } __except (EXCEPTION_EXECUTE_HANDLER) {}
}
struct Mark { uint32_t at; uint8_t n; uint8_t b[16]; };
inline constexpr Mark kMarks[] = {{0x0515D910, 12, {0x89, 0xC8, 0x25, 0x00, 0x00, 0x3E, 0x00, 0x3D, 0x00, 0x00, 0x04, 0x00}}, {0x0552ACC0, 12, {0x41, 0x89, 0xD0, 0x41, 0x8D, 0x40, 0xE2, 0x83, 0xF8, 0x15, 0x77, 0x21}}, {0x024F1DD0, 10, {0xC5, 0xFA, 0x11, 0x49, 0x48, 0xE9, 0xE6, 0xFC, 0xD1, 0x02}},
    {0x053D5CF0, 16, {0x56, 0x48, 0x83, 0xEC, 0x40, 0xC5, 0xF8, 0x29, 0x7C, 0x24, 0x30, 0xC5, 0xF8, 0x29, 0x74, 0x24}}, {0x05125B00, 12, {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48}}, {0x04F527C0, 12, {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53}}, {0x024F1B40, 12, {0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x81}}};
inline uint32_t unknown_place(uintptr_t game) {   // 0: all code is as we know it
    for (const auto& m : kMarks) { uint8_t got[16]{}; SIZE_T k = 0; if (!game || !ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<const void*>(game + m.at), got, m.n, &k) || k != m.n || std::memcmp(got, m.b, m.n)) return m.at; } return 0;
}
inline Calls calls(uintptr_t game) { return {reinterpret_cast<uintptr_t (*)(uint32_t)>(game + 0x0515D910), reinterpret_cast<uintptr_t (*)(uintptr_t, uint32_t)>(game + 0x0552ACC0), reinterpret_cast<void (*)(uintptr_t, float)>(game + 0x024F1DD0), reinterpret_cast<void (*)(uintptr_t, float)>(game + 0x053D5CF0)}; }
}
