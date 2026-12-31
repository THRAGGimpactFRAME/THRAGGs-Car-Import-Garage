#pragma once
// Pieces of a car body that can be switched on and off while the game runs: livery layers and logo shapes.
// Every piece is a material of its own. The game draws a part only while bits 8-15 of its material's mask (+0x3C) fit
// the picture being made (0x144EE01D0, asked anew for every part, every frame), so one number per material hides it.
// A car comes in three files (near, middle, far), each with its own list of materials; a piece is found in all of them
// by its place counted from the END of that list ("pieces.py check" prints the numbers of a build). It acts on all cars of the model.
//   pieces::game_base = scarlett::game_image_base();          once
//   pieces::show_piece(model, piece, false);                  hide, remembered for the session
//   pieces::tick(dt);                                         every tick: files that were loaded (again) follow
#include <windows.h>
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <algorithm>
namespace rcb::pieces {
enum Method : int { kMask = 1, kMaskAll = 2, kStandIn = 3 };   // 1: all pictures and shadows, mirrors keep it | 2: mirrors too | 3: the smallest part of the car is drawn in its place
inline uintptr_t game_base = 0;
inline constexpr uintptr_t kStore = 0x0A92E8A0u, kCars = 0x0ABBE8C8u, kCheck = 0x04E91365u;   // list of car files, list of cars, code that names the first (game 1.0.2.1)
inline constexpr uint32_t kNoSlot = ~0u, kLevels = 3, kMaxCars = 128, kMaxOff = 2048, kMaxSwaps = 8192, kMaxMats = 2048, kMaxGone = 4096;   // liveries and areas with "no color" are many materials (30 Dec 2026)
inline constexpr const char* kEnd[kLevels] = {"_hi", "_mid", ""};
struct Car { uint64_t model; char name[56]; uint32_t slot[kLevels], next; double wait; };
struct Off { uint64_t model; uint32_t piece; int method; };
struct Swap { uintptr_t at, was, now; };
inline Car g_cars[kMaxCars]; inline Off g_off[kMaxOff]; inline Swap g_swaps[kMaxSwaps]; inline uint32_t g_car_count = 0, g_off_count = 0, g_swap_count = 0;
inline uint32_t g_sorted = 0;   // so many of g_swaps are in the order of their places (tick sorts them; a change elsewhere sets it to 0)
inline uint32_t swap_at(uintptr_t here) {   // the change at this place, g_swap_count if none
    const auto known = g_sorted < g_swap_count ? g_sorted : g_swap_count; const auto i = uint32_t(std::lower_bound(g_swaps, g_swaps + known, here, [](const Swap& w, uintptr_t a) { return w.at < a; }) - g_swaps);
    if (i < known && g_swaps[i].at == here) return i; uint32_t j = known; while (j < g_swap_count && g_swaps[j].at != here) ++j; return j; }
inline SRWLOCK g_lock = SRWLOCK_INIT;   // the files are destroyed on another thread than the one that hides pieces (crashfix.hpp, hk_gone)
constexpr uintptr_t kDead = ~uintptr_t{0};   // a change that was undone: it keeps its place (so the order stays) until tidy()
inline void tidy() {   // takes the undone ones out and sorts the rest by place
    uint32_t n = 0; for (uint32_t i = 0; i < g_swap_count; ++i) if (g_swaps[i].at && g_swaps[i].now != kDead) g_swaps[n++] = g_swaps[i]; g_swap_count = n;
    const auto by_place = [](const Swap& a, const Swap& b) { return a.at < b.at; }; if (!std::is_sorted(g_swaps, g_swaps + n, by_place)) std::sort(g_swaps, g_swaps + n, by_place); g_sorted = n;
}

template <class T> inline T at(uintptr_t a) { return *reinterpret_cast<const volatile T*>(a); }
template <class T> inline bool put(uintptr_t a, T v) { SIZE_T n = 0; return WriteProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(a), &v, sizeof v, &n) && n == sizeof v; }
inline bool ptr(uintptr_t a) { return a > 0x10000 && a < 0x7FFFFFFFFFFFull && !(a & 7); }

// ---- the car files that are loaded ----
struct Store { uintptr_t base, used; uint32_t stride, count; };
inline bool store(Store& s) {
    static constexpr uint8_t code[7] = {0x48, 0x8D, 0x0D, 0x34, 0xD5, 0xA9, 0x05};
    if (!game_base) return false;
    for (int i = 0; i < 7; ++i) if (at<uint8_t>(game_base + kCheck + i) != code[i]) return false;   // another game version
    const auto p = game_base + kStore; s = {at<uintptr_t>(p + 0x38), at<uintptr_t>(p + 0x60), at<uint32_t>(p + 0x40), at<uint32_t>(p + 0x44)};
    return ptr(s.base) && s.used > 0x10000 && s.stride >= 8 && s.stride <= 0x100 && s.count && s.count < 0x3FFFFF;
}
inline uintptr_t drawable(const Store& s, uint32_t i) {   // 0 while the file is not loaded
    if (i >= s.count || !(at<uint8_t>(s.used + (i >> 3)) >> (i & 7) & 1)) return 0;
    const auto f = at<uintptr_t>(s.base + uint64_t(i) * s.stride); if (!ptr(f)) return 0;
    const auto d = at<uintptr_t>(f + 0x18); return ptr(d) ? d : 0;
}
inline bool named(uintptr_t d, const char* name, const char* end) {   // "<name><end>.#ft"
    auto p = at<uintptr_t>(d + 0xA8); if (p < 0x10000 || p > 0x7FFFFFFFFFFFull) return false;
    const char* const all[3] = {name, end, ".#ft"}; for (const char* part : all) for (; *part; ++part, ++p) if (at<char>(p) != *part) return false;
    return !at<char>(p);
}
struct Materials { uintptr_t list; uint32_t count; };
inline bool materials(uintptr_t d, Materials& m) {
    const auto g = at<uintptr_t>(d + 0x10); if (!ptr(g)) return false;
    m = {at<uintptr_t>(g + 0x10), at<uint16_t>(g + 0x18)}; return ptr(m.list) && m.count && m.count <= 2048;
}
inline bool good_mask(uint32_t v) { const auto b = v & 0xFF; return !(v >> 16) && b && !(b & (b - 1)); }

template <class F> inline void each_car(F&& use) {   // the archetype and the shown drawable of every car
    const auto v = at<uintptr_t>(game_base + kCars); if (!ptr(v) || at<uint32_t>(v + 8) != 0x100 || at<uint32_t>(v + 0x30) != 0x1FFFF) return;
    const auto cars = at<uintptr_t>(v), slots = at<uintptr_t>(v + 0x28); const auto n = at<uint32_t>(v + 12); if (!ptr(cars) || !slots || n > 16384) return;
    for (uint32_t i = 0; i < n; ++i) { if ((at<uint32_t>(slots + 4ull * i) & 0x1FFFF) != 0x1FFFF) continue;
        const auto e = cars + i * 0x100ull, a = at<uintptr_t>(e + 0x20), r = at<uintptr_t>(e + 0x28); if (ptr(a)) use(a, ptr(r) ? at<uintptr_t>(r + 8) : 0); }
}
inline Car* car_of(uint64_t model) {
    for (uint32_t i = 0; i < g_car_count; ++i) if (g_cars[i].model == model) return &g_cars[i];
    if (g_car_count == kMaxCars) return nullptr;
    auto& c = g_cars[g_car_count++]; c = {model, {}, {kNoSlot, kNoSlot, kNoSlot}, 0, 0}; return &c;
}
inline bool learn(const Store& s, Car& c) {   // name and far file from a car of the model that stands in the world
    each_car([&](uintptr_t a, uintptr_t) {
        if (c.name[0] || at<uint64_t>(a + 0x60) != c.model || (at<uint8_t>(a + 0x84) & 7) != 1) return;
        const auto i = at<uint32_t>(a + 0x58) & 0x3FFFFF; const auto d = drawable(s, i); if (!d) return;
        const auto p = at<uintptr_t>(d + 0xA8); char n[56]{}; if (p < 0x10000) return;
        for (int k = 0; k < 55; ++k) { const char x = at<char>(p + k); if (x == '.' || !x) break; n[k] = x; }
        if (!n[0] || !named(d, n, "")) return;
        std::memcpy(c.name, n, sizeof n); c.slot[2] = i; });
    return c.name[0] != 0;
}
inline void seek(const Store& s, Car& c, uint32_t steps) {   // near and middle file: by name, a few thousand places at a time
    if (c.slot[0] != kNoSlot && c.slot[1] != kNoSlot) return;
    for (; steps; --steps) { if (c.next >= s.count) { c.next = 0; c.wait = .5; return; }
        const auto i = c.next++; const auto d = drawable(s, i); if (!d) continue;
        for (uint32_t l = 0; l < 2; ++l) if (c.slot[l] == kNoSlot && named(d, c.name, kEnd[l])) c.slot[l] = i; }
}
inline int loaded(const Store& s, Car& c, uintptr_t (&d)[8]) {   // all drawables of the model that are in memory now
    int n = 0;
    for (uint32_t l = 0; l < kLevels; ++l) { if (c.slot[l] == kNoSlot) continue; const auto x = drawable(s, c.slot[l]); if (!x) continue;
        if (named(x, c.name, kEnd[l])) d[n++] = x; else c.slot[l] = kNoSlot; }
    each_car([&](uintptr_t a, uintptr_t x) {   // and what the cars show, should it come from elsewhere
        if (n == 8 || !ptr(x) || at<uint64_t>(a + 0x60) != c.model) return; for (int i = 0; i < n; ++i) if (d[i] == x) return;
        for (const char* e : kEnd) if (named(x, c.name, e)) { d[n++] = x; return; } });
    return n;
}

// ---- the parts of a drawable ----
template <class F> inline void each_part(uintptr_t d, F&& use) {   // use(level, model, place in the model, material number, box or 0)
    for (int l = 0; l < 4; ++l) { const auto L = at<uintptr_t>(d + 0x50 + 8ull * l); if (!ptr(L)) continue;
        const auto M = at<uintptr_t>(L); const auto n = at<uint16_t>(L + 8); if (!ptr(M) || n > 64) continue;
        for (uint32_t m = 0; m < n; ++m) { const auto x = at<uintptr_t>(M + 8ull * m); if (!ptr(x)) continue;
            const auto parts = at<uint16_t>(x + 0x36); const auto g = at<uintptr_t>(x + 8), k = at<uintptr_t>(x + 0x20), b = at<uintptr_t>(x + 0x18); if (!ptr(g) || k < 0x10000 || parts > 4096) continue;
            for (uint32_t i = 0; i < parts; ++i) use(l, x, i, at<uint16_t>(k + 2ull * i), ptr(b) ? b + 32ull * (parts > 1 ? i + 1 : 0) : 0); } }
}
inline uint32_t triangles(uintptr_t part) { const auto h = ptr(part) ? at<uintptr_t>(part + 0x40) : 0; return ptr(h) ? at<uint32_t>(h + 0xA) & 0x7FFFFF : 0; }

// ---- switching ----
inline bool set_mask(const Materials& m, uint32_t k, bool on, int method) {
    const auto s = at<uintptr_t>(m.list + 8ull * k); if (!ptr(s)) return false;
    const auto now = at<uint32_t>(s + 0x3C); uint32_t all = 0;   // what a normal material of this car has in bits 8-15 (the first ones belong to the game's own car)
    for (uint32_t i = 0; i < m.count && i < 8; ++i) { const auto x = at<uintptr_t>(m.list + 8ull * i); if (i != k && ptr(x) && good_mask(at<uint32_t>(x + 0x3C))) all |= at<uint32_t>(x + 0x3C) & 0xFF00; }
    if (!good_mask(now) || !(all & 0x100)) return false;   // not what we know: leave it alone
    const uint32_t i = swap_at(s + 0x3C);
    const bool shown = (now & 0xDF00) != 0, ours = i < g_swap_count && g_swaps[i].now == now;
    if (on) { if (shown) return true; const auto was = ours ? uint32_t(g_swaps[i].was) : (now & 0xFF) | all; if (i < g_swap_count) g_swaps[i].now = kDead; return put(s + 0x3C, was); }
    const uint32_t was = shown || !ours ? now : uint32_t(g_swaps[i].was), want = method == kMaskAll ? now & 0xFF : now & 0x20FF;
    if (want == now) return true;
    if (i == kMaxSwaps) return false;
    g_swaps[i] = {s + 0x3C, was, want}; if (i == g_swap_count) ++g_swap_count;   // the value of before, for showing it again
    return put(s + 0x3C, want);
}
// Second way, without masks: the part's place in the list points to the smallest other part of the same model. All materials that are off are done in one walk, and no part that is off
// ever stands in for another one (it would be drawn there): also one that was chosen as stand-in before it went off itself.
inline bool stand_ins(uintptr_t d, const uint64_t* off) {
    const auto is_off = [&](uint32_t mat) { return mat < kMaxMats && (off[mat >> 6] >> (mat & 63) & 1); };
    static uintptr_t gone[kMaxGone]; uint32_t ng = 0;   // the own shapes of all parts that are off
    each_part(d, [&](int, uintptr_t x, uint32_t i, uint32_t mat, uintptr_t) {
        if (!is_off(mat) || ng >= kMaxGone) return; const auto here = at<uintptr_t>(x + 8) + 8ull * i, now = at<uintptr_t>(here); const auto j = swap_at(here);
        gone[ng++] = j < g_swap_count && g_swaps[j].now == now ? g_swaps[j].was : now; });
    std::sort(gone, gone + ng);
    bool ok = true;
    each_part(d, [&](int, uintptr_t x, uint32_t i, uint32_t mat, uintptr_t) {
        if (!is_off(mat)) { const auto here = at<uintptr_t>(x + 8) + 8ull * i; const auto j = swap_at(here);   // on again: its own shape back
            if (j < g_swap_count && g_swaps[j].now == at<uintptr_t>(here)) { ok &= put(here, g_swaps[j].was); g_swaps[j].now = kDead; } return; }
        const auto g = at<uintptr_t>(x + 8), ids = at<uintptr_t>(x + 0x20), here = g + 8ull * i, now = at<uintptr_t>(here); const auto j = swap_at(here);
        const bool ours = j < g_swap_count && g_swaps[j].now == now;
        if (ours && !std::binary_search(gone, gone + ng, now)) return;
        uint32_t least = ~0u; uintptr_t best = 0; const auto n = at<uint16_t>(x + 0x36);
        for (uint32_t q = 0; q < n; ++q) if (!is_off(at<uint16_t>(ids + 2ull * q))) { const auto p = at<uintptr_t>(g + 8ull * q); const auto t = triangles(p); if (t && t < least && !std::binary_search(gone, gone + ng, p)) { least = t; best = p; } }
        if (!best || least > 64 || j >= kMaxSwaps) { ok = false; return; }   // no small part: would be seen
        g_swaps[j] = {here, ours ? g_swaps[j].was : now, best}; if (j == g_swap_count) ++g_swap_count;
        ok &= put(here, best); });
    return ok;
}
inline bool hide_all(uintptr_t d, uint64_t model) {   // everything of this model that is off, in one loaded file
    Materials m{}; if (!materials(d, m)) return false;
    uint64_t off[kMaxMats / 64]{}; bool ok = true;
    for (uint32_t i = 0; i < g_off_count; ++i) if (g_off[i].model == model && g_off[i].piece < m.count) { const auto k = m.count - 1 - g_off[i].piece;
        if (g_off[i].method == kStandIn) { if (k < kMaxMats) off[k >> 6] |= 1ull << (k & 63); } else ok &= set_mask(m, k, false, g_off[i].method); }
    ok &= stand_ins(d, off);   // also with nothing off: parts that are on again get their shape back
    return ok;
}
// piece: 0 = the last material of the car, 1 = the one before... Answer: in how many loaded files it is done (1 to 3); 0: none is
// loaded now, tick() does it later; -1: another game version or no game; -2: memory could not be read; -3: too many pieces.
// Many pieces of one car at once (a livery, the areas with "no color"): each loaded file is walked only once.
struct Want { uint32_t piece; bool on; };
inline int set_pieces_locked(uint64_t model, const Want* list, uint32_t count, int method) {   // only through set_pieces
    bool full = false; static bool undo[kMaxMats]; std::memset(undo, 0, sizeof undo);
    for (uint32_t w = 0; w < count; ++w) { const auto [piece, on] = list[w];
        uint32_t i = 0; while (i < g_off_count && !(g_off[i].model == model && g_off[i].piece == piece)) ++i;
        bool again = on;   // shown again, or hidden in another way than before: that one is undone first
        if (on) { if (i < g_off_count) g_off[i] = g_off[--g_off_count]; } else if (i < g_off_count) { again = g_off[i].method != method; g_off[i].method = method; } else if (g_off_count < kMaxOff) g_off[g_off_count++] = {model, piece, method}; else full = true;
        if (again && piece < kMaxMats) undo[piece] = true; }
    __try {
        Store s{}; if (!store(s)) return -1;
        auto* c = car_of(model); if (!c) return -3;
        if (!c->name[0] && !learn(s, *c)) return full ? -3 : 0;
        if (c->wait <= 0) { c->next = 0; seek(s, *c, s.count + 1); } uintptr_t d[8]{}; const int n = loaded(s, *c, d);   // a car that is nowhere: tick() looks on
        tidy(); int done = 0;
        for (int k = 0; k < n; ++k) { Materials m{}; if (!materials(d[k], m)) continue; bool ok = true;
            for (uint32_t p = 0; p < m.count && p < kMaxMats; ++p) if (undo[p]) ok &= set_mask(m, m.count - 1 - p, true, method);
            done += int(hide_all(d[k], model) && ok); }
        return full ? -3 : done;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -2; }
}
inline int set_pieces(uint64_t model, const Want* list, uint32_t count, int method) { AcquireSRWLockExclusive(&g_lock); const int r = set_pieces_locked(model, list, count, method); ReleaseSRWLockExclusive(&g_lock); return r; }
inline int show_piece(uint64_t model, uint32_t piece, bool on, int method = kMask) { const Want w{piece, on}; return set_pieces(model, &w, 1, method); }
// Shows one of several pieces and hides the others (a list of liveries, or of logos); pick -1: none. Answer as above, the worst one.
inline int choose_piece(uint64_t model, const uint32_t* list, int count, int pick, int method = kMask) {
    int worst = 3; for (int i = 0; i < count; ++i) { const int r = show_piece(model, list[i], i == pick, method); if (r < worst) worst = r; } return count ? worst : 0;
}
inline int tick(double dt) {   // every tick; cheap (a few dozen reads); 0, or -1/-2 as above
    if (!g_off_count) return 0;   // nothing is off: set_pieces gave everything back
    __try {
        Store s{}; if (!store(s)) return -1;
        tidy();
        for (uint32_t i = 0; i < g_car_count; ++i) { auto& c = g_cars[i]; bool off = false; for (uint32_t k = 0; k < g_off_count; ++k) off |= g_off[k].model == c.model; if (!off) continue;
            if ((c.wait -= dt) <= 0) { if (c.name[0]) seek(s, c, 4096); else { learn(s, c); c.wait = .1; } }
            if (!c.name[0]) continue; uintptr_t d[8]{}; const int n = loaded(s, c, d);
            for (int k = 0; k < n; ++k) hide_all(d[k], c.model); }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -2; }
    return 0;
}
}
