#pragma once
// The 16 tint slots of ONE car (game 1.0.2.1). The game keeps no list of them on the car: each time it builds the car's color table (car made, painted, part added)
// 0x145516C80(palette part C of the car, car, work block S) collects them from the parts on the car into S+0xF04 (16 x color, red in the lowest byte, 0xAABBGGRR), and
// 0x143775B90 then writes slot n into the last word (+0x60) of row n of the table for the graphics card. So wishes are laid over that work block, right after the game has
// filled it, and the car is marked with the game's own "colors changed" function 0x140676490: the game builds and uploads the table itself. They last as long as the car.
// Tint of our glass: rgb = how much of each color the glass swallows, alpha = how milky it is; light let through = exp(-(2.5 alpha + 7.5 rgb)); glass_tint() makes the value.
// PARTS: every point of a paint surface has a part number 0-255; work+0xE00 says which row of the table that part uses. set_part() gives a part a row of its own: a copy of
// the row it had, with a plain paint in it, and a second hook on 0x1437766A0 (writes one row: 3 layers of 0x4C bytes, color = second word of each) puts the exact color in.
// The slots are seen in the game (2026-12-26), the parts not yet. The hooks run on whatever thread builds the table: only plain memory and a lock are used there.
#include "lamps.hpp"
#include "remove_car.hpp"
#include "near_hook.hpp"
#include <atomic>
#include <cmath>
#include <string>
#include "who.hpp"
namespace rcb::tints {
constexpr uint32_t kBuild = 0x05516C80u, kMark = 0x00676490u, kFind = 0x00350170u, kList = 0x08FE1188u, kHeap = 0x0AB83EC0u, kRow = 0x037766A0u, kPaints = 0x0A922F70u;
constexpr int kParts = 48; constexpr uint16_t kSign = 0xC0DE;
struct Wish { uint8_t part, on, exact; uint16_t paint; uint32_t color; };   // paint: place in the game's paint list; exact: color (0xAABBGGRR as the table wants it) goes over it
struct Car { uint32_t ecs, wanted; uint64_t model; uint32_t want[16], game[16], rows, rows_now, builds, used; unsigned char row_of[256]; Wish part[kParts]; uint32_t extra; };   // wanted: bit n = slot n is ours; game/rows: what the game had made itself; row_of: part number -> row
struct State { SRWLOCK lock; uint32_t clock; Car car[64]; };
using Build = uintptr_t (*)(uintptr_t, uintptr_t, uintptr_t);
inline State g_own{}; inline State* g_state = &g_own; inline std::atomic<void*> g_real{nullptr}, g_real_row{nullptr};
using Row = void (*)(uintptr_t, uintptr_t, uintptr_t, uint32_t, uintptr_t, uintptr_t, uintptr_t, uintptr_t);
constexpr uint32_t color(float r, float g, float b, float a) {
    const auto x = [](float v) { return static_cast<uint32_t>((v < 0 ? 0.f : v > 1 ? 1.f : v) * 255.f + .5f); }; return x(r) | x(g) << 8 | x(b) << 16 | x(a) << 24; }
inline bool is_car(uintptr_t e, uint32_t& ecs, uint64_t& model) {
    if (!e || at<uint8_t>(e + 0x30) != 2) return false; ecs = at<uint32_t>(e + 0x9C); const auto m = at<uintptr_t>(e + 0x20); model = m ? at<uint64_t>(m + 0x60) : 0; return (ecs & 0x3E0000u) == 0x40000u && m; }
inline Car* find(State& s, uint32_t ecs, uint64_t model, bool make) {   // lock held for writing when make is set. A number used again by another model starts empty
    for (auto& c : s.car) if (c.used && c.ecs == ecs && c.model == model) { if (make) c.used = ++s.clock; return &c; }
    if (!make) return nullptr;
    Car* o = nullptr; for (auto& c : s.car) if (!c.used || c.ecs == ecs) { o = &c; break; }
    if (!o) for (auto& c : s.car) if (!c.wanted && !c.extra && (!o || c.used < o->used)) o = &c;       // cars with wishes stay longest
    if (!o) { o = s.car; for (auto& c : s.car) if (c.used < o->used) o = &c; }
    *o = {}; o->ecs = ecs; o->model = model; o->used = ++s.clock; return o;
}
inline void overlay(State& s, uintptr_t e, uintptr_t work) {
    uint32_t ecs = 0; uint64_t model = 0; if (!work || !is_car(e, ecs, model)) return;
    auto rows = at<uint32_t>(work + 0xF00); if (rows > 256) return;
    auto* c = find(s, ecs, model, true); c->rows = rows; ++c->builds;
    for (int i = 0; i < 16; ++i) c->game[i] = at<uint32_t>(work + 0xF04 + 4 * i);
    for (int i = 0; i < 256; ++i) c->row_of[i] = at<unsigned char>(work + 0xE00 + i);
    if (rows && c->extra) {   // rows of our own behind the game's. The unused end of the lists carries the exact colors to hk_row: entry 255 = sign, number, first row; 254, 253.. = color
        const auto list = [&](int k, uint32_t i) { return work + 0x200u * k + 2 * i; }; uint32_t n = 0; const auto first = rows;
        for (const auto& w : c->part) if (w.on && rows + n + 2 < 255) {
            const uint32_t from = at<unsigned char>(work + 0xE00 + w.part), to = first + n; if (from >= first || to + n + 3 > 255) continue;
            for (int k = 0; k < 5; ++k) put(list(k, to), at<uint16_t>(list(k, from))); for (int k = 0xA00; k < 0xE00; k += 0x100) put(work + k + to, at<unsigned char>(work + k + from));
            put(list(0, to), w.paint); put(work + 0xE00 + w.part, static_cast<unsigned char>(to));
            const auto e2 = 254 - n; put(list(0, e2), static_cast<uint16_t>(w.color)); put(list(1, e2), static_cast<uint16_t>(w.color >> 16)); put(list(2, e2), static_cast<uint16_t>(w.exact)); ++n; }
        if (n) { put(list(0, 255), kSign); put(list(1, 255), static_cast<uint16_t>(n)); put(list(2, 255), static_cast<uint16_t>(first)); put(list(3, 255), static_cast<uint16_t>(~kSign)); rows += n; }
    }
    if (rows) for (uint32_t i = 0; i < 16; ++i) if (c->wanted >> i & 1) { put(work + 0xF04 + 4 * i, c->want[i]); if (rows <= i) rows = i + 1; }   // a slot is only sent along with a row of its own
    put(work + 0xF00, rows); c->rows_now = rows;
}
inline uintptr_t hk_build(uintptr_t palette, uintptr_t e, uintptr_t work) {
    const auto r = reinterpret_cast<Build>(g_real.load())(palette, e, work);
    auto& s = *g_state; AcquireSRWLockExclusive(&s.lock); __try { overlay(s, e, work); } __except (EXCEPTION_EXECUTE_HANDLER) {} ReleaseSRWLockExclusive(&s.lock); return r;
}
inline void over_row(uintptr_t work, uint32_t row, uintptr_t table) {   // table: the memory that goes to the graphics card, only written, never read
    if (!work || !table || at<uint16_t>(work + 510) != kSign || at<uint16_t>(work + 0x600 + 510) != static_cast<uint16_t>(~kSign)) return;
    const uint32_t n = at<uint16_t>(work + 0x200 + 510), first = at<uint16_t>(work + 0x400 + 510); if (row < first || row >= first + n || n > kParts) return;
    const auto e = work + 2 * (254 - (row - first)); if (!at<uint16_t>(e + 0x400)) return; const auto c = at<uint16_t>(e) | static_cast<uint32_t>(at<uint16_t>(e + 0x200)) << 16;
    for (int k = 0; k < 3; ++k) put(table + row * 0xE4u + k * 0x4Cu + 4, c);
}
inline void hk_row(uintptr_t a, uintptr_t work, uintptr_t b, uint32_t row, uintptr_t c, uintptr_t d, uintptr_t flags, uintptr_t table) {
    reinterpret_cast<Row>(g_real_row.load())(a, work, b, row, c, d, flags, table); __try { over_row(work, row & 255, table); } __except (EXCEPTION_EXECUTE_HANDLER) {}
}
inline std::string hook_rows(uintptr_t game, vise::core::NearHook::Batch* batch = nullptr) {   // the second hook, only for set_part()
    static vise::core::NearHook* h = nullptr; if (h) return ""; if (!game) return "no game";
    static const unsigned char a[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x81, 0xec, 0x68, 0x01, 0x00, 0x00, 0xc5, 0x78, 0x29, 0xbc, 0x24, 0x50, 0x01, 0x00, 0x00};
    if (!same_bytes(game + kRow, a, sizeof a)) return "another game version or another mod is there (rows)" + who::changed(game, kRow, a, sizeof a);
    auto* n = new vise::core::NearHook; std::string e; if (!n->install(reinterpret_cast<void*>(game + kRow), reinterpret_cast<void*>(&hk_row), nullptr, a, 6, &e, &g_real_row, batch)) { delete n; return e; }
    h = n; return "";
}
inline std::string hook(uintptr_t game, vise::core::NearHook::Batch* batch = nullptr) {   // once, "" = in. Another game version or another mod at that place: nothing is changed
    static vise::core::NearHook* h = nullptr; if (h) return ""; if (!game) return "no game";
    static const unsigned char a[] = {0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x28, 0x48, 0x8d, 0x6c, 0x24, 0x20, 0x48, 0x89, 0xcf};
    static const unsigned char b[] = {0x48, 0x83, 0xec, 0x28, 0x48, 0x83, 0xe1, 0xf0, 0x8b, 0x89, 0x9c, 0x00, 0x00, 0x00, 0xe8, 0xad, 0x1c, 0x7f, 0x04, 0x48, 0x85, 0xc0};
    if (!same_bytes(game + kBuild, a, sizeof a) || !same_bytes(game + kMark, b, sizeof b)) return "another game version or another mod is there" + who::changed(game, kBuild, a, sizeof a) + who::changed(game, kMark, b, sizeof b);
    auto* n = new vise::core::NearHook; std::string e; if (!n->install(reinterpret_cast<void*>(game + kBuild), reinterpret_cast<void*>(&hk_build), nullptr, a, 5, &e, &g_real, batch)) { delete n; return e; }
    h = n; return "";
}
// The rest is for the plugin's own tick (game thread), with a car that exists.
inline uintptr_t entity(uintptr_t game, vise::NativeHandle car) {
    static const unsigned char f[] = {0x56, 0x48, 0x83, 0xec, 0x20, 0xe8, 0x56, 0x71, 0x0e, 0x00}; if (!car.valid() || !same_bytes(game + kFind, f, sizeof f)) return 0;
    alignas(16) uint64_t h[2] = {car.lo, car.hi}; uint32_t ecs = 0; uint64_t m = 0;
    __try { const auto e = reinterpret_cast<uintptr_t (*)(const void*)>(game + kFind)(h); return is_car(e, ecs, m) ? e : 0; } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}
inline bool rebuild(uintptr_t game, uintptr_t e) {   // the game builds this car's color table again, within a frame or two
    static const unsigned char b[] = {0x48, 0x83, 0xec, 0x28, 0x48, 0x83, 0xe1, 0xf0, 0x8b, 0x89, 0x9c, 0x00, 0x00, 0x00, 0xe8, 0xad, 0x1c, 0x7f, 0x04}; if (!e || !same_bytes(game + kMark, b, sizeof b)) return false;
    __try { reinterpret_cast<void (*)(uintptr_t)>(game + kMark)(e); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
inline bool change(uintptr_t e, uint32_t mask, const uint32_t* colors) {   // colors == nullptr gives the slots back to the game
    __try { uint32_t ecs = 0; uint64_t model = 0; if (!is_car(e, ecs, model)) return false;
        auto& s = *g_state; AcquireSRWLockExclusive(&s.lock); auto* c = find(s, ecs, model, true); for (int i = 0; i < 16; ++i) if (mask >> i & 1) { c->want[i] = colors ? colors[i] : 0; c->wanted = colors ? c->wanted | 1u << i : c->wanted & ~(1u << i); }
        ReleaseSRWLockExclusive(&s.lock); return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
inline bool set(uintptr_t game, vise::NativeHandle car, uint32_t mask, const uint32_t* colors) { const auto e = g_real ? entity(game, car) : 0; return e && change(e, mask & 0xFFFFu, colors) && rebuild(game, e); }
inline bool set(uintptr_t game, vise::NativeHandle car, int slot, uint32_t c) { uint32_t v[16]{}; if (slot < 0 || slot > 15) return false; v[slot] = c; return set(game, car, 1u << slot, v); }
inline bool clear(uintptr_t game, vise::NativeHandle car, uint32_t mask = 0xFFFFu) { return set(game, car, mask, nullptr); }
inline bool get_raw(uintptr_t e, Car& out) { __try { uint32_t ecs = 0; uint64_t m = 0; if (!is_car(e, ecs, m)) return false; auto& s = *g_state; AcquireSRWLockShared(&s.lock); const auto* c = find(s, ecs, m, false); if (c) out = *c; ReleaseSRWLockShared(&s.lock); return c != nullptr; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
inline bool get(uintptr_t game, vise::NativeHandle car, Car& out) { return get_raw(entity(game, car), out); }   // false until the car's table was built once with the hook in (rebuild() asks for it)
// PARTS. The game's paint list: n = its length, 0 = not readable.
struct Paint { uint32_t name, shop, table; int32_t picture; };   // shop: 0xAABBGGRR as the menus show it; table: as the graphics card gets it; picture -1 = plain color
inline uint32_t paints(uintptr_t game) { __try { const auto l = at<uintptr_t>(game + kPaints); const auto n = l ? at<uint32_t>(l + 0x14) : 0; return n <= 8192 && l && at<uintptr_t>(l + 0x18) ? n : 0; } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } }
inline bool paint(uintptr_t game, uint32_t i, Paint& p) {
    __try { const auto l = at<uintptr_t>(game + kPaints), heap = at<uintptr_t>(game + kHeap); const auto o = at<uint32_t>(at<uintptr_t>(l + 0x18) + 4ull * i); if (!o) return false; const auto m = at<uintptr_t>(heap + o + 0x10); if (!m) return false;
        p = {at<uint32_t>(heap + o + 0x20), at<uint32_t>(m + 0x14), at<uint32_t>(heap + o + 0x2C), at<int32_t>(m + 0x0C)}; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
inline unsigned char linear(unsigned v) { const float c = float(v & 255) / 255; return static_cast<unsigned char>((c <= .04045f ? c / 12.92f : std::pow((c + .055f) / 1.055f, 2.4f)) * 255 + .5f); }
inline int color_kind(uintptr_t game) {   // does the table take the menu's numbers as they are (1) or as light (2)? Asked from the game's own plain paints; 0 = neither
    static int kind = -1; if (kind >= 0) return kind; const auto n = paints(game); if (!n) return 0; int same = 0, light = 0, all = 0; Paint p{};
    for (uint32_t i = 0; i < n; ++i) if (paint(game, i, p) && p.picture == -1) { ++all; const auto near_ = [&](bool l) { for (int k = 0; k < 24; k += 8) { const int w = l ? linear(p.shop >> k) : int(p.shop >> k & 255); if (std::abs(w - int(p.table >> k & 255)) > 2) return false; } return true; }; same += near_(false); light += near_(true); }
    return kind = !all ? 0 : same * 10 > all * 9 ? 1 : light * 10 > all * 9 ? 2 : 0;
}
inline int find_paint(uintptr_t game, uint32_t name) { Paint p{}; for (uint32_t i = 0, n = paints(game); i < n; ++i) if (paint(game, i, p) && p.name == name) return int(i); return -1; }
inline int nearest(uintptr_t game, uint32_t rgb) {   // the plain paint closest to 0xRRGGBB
    Paint p{}; int best = -1; long d = 1L << 30; for (uint32_t i = 0, n = paints(game); i < n; ++i) if (paint(game, i, p) && p.picture == -1) { const long r = long(p.shop & 255) - long(rgb >> 16 & 255), g = long(p.shop >> 8 & 255) - long(rgb >> 8 & 255), b = long(p.shop >> 16 & 255) - long(rgb & 255), e = r * r + g * g + b * b; if (e < d) { d = e; best = int(i); } }
    return best; }
inline bool wish(uintptr_t e, int part, const Wish* w) {   // w == nullptr: back to the game's; part -1: all
    __try { uint32_t ecs = 0; uint64_t model = 0; if (!is_car(e, ecs, model)) return false; bool done = false; auto& s = *g_state; AcquireSRWLockExclusive(&s.lock); auto* c = find(s, ecs, model, true);
        if (!w) { for (auto& x : c->part) if (part < 0 || x.part == part) x = {}; done = true; }
        else { Wish* o = nullptr; for (auto& x : c->part) if (x.on && x.part == part) o = &x; if (!o) for (auto& x : c->part) if (!x.on) { o = &x; break; } if (o) { *o = *w; done = true; } }
        c->extra = 0; for (const auto& x : c->part) c->extra += x.on; ReleaseSRWLockExclusive(&s.lock); return done;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
// Color of one part number of THIS car, live. rgb 0xRRGGBB. like = 0: plain paint, else the name of a paint in the game's list whose surface (gloss, flakes) is kept under our color.
// again = false: more parts follow, only the last one asks the game to build the table.
inline bool set_part(uintptr_t game, vise::NativeHandle car, int part, uint32_t rgb, uint32_t like = 0, bool again = true) {
    if (!g_real || !g_real_row || part < 0 || part > 255) return false; const auto e = entity(game, car); if (!e) return false; const int i = like ? find_paint(game, like) : nearest(game, rgb); if (i < 0) return false;
    const auto f = [&](int k) -> uint32_t { const auto v = rgb >> k & 255; return color_kind(game) == 2 ? linear(v) : v; }; const Wish w{static_cast<uint8_t>(part), 1, 1, static_cast<uint16_t>(i), 0xFF000000u | f(0) << 16 | f(8) << 8 | f(16)}; return wish(e, part, &w) && (!again || rebuild(game, e)); }
inline bool set_part_like(uintptr_t game, vise::NativeHandle car, int part, uint32_t name, bool again = true) {   // exactly this paint of the game's list, also one with a picture (color shift)
    if (!g_real || part < 0 || part > 255) return false; const auto e = entity(game, car); const int i = find_paint(game, name); if (!e || i < 0) return false; const Wish w{static_cast<uint8_t>(part), 1, 0, static_cast<uint16_t>(i), 0}; return wish(e, part, &w) && (!again || rebuild(game, e)); }
inline bool clear_part(uintptr_t game, vise::NativeHandle car, int part = -1) { const auto e = g_real ? entity(game, car) : 0; return e && wish(e, part, nullptr) && rebuild(game, e); }
// Value of a glass slot: dark 0-1 = part of the light that is held back, r g b = color of the light that comes through (white = gray glass). cover = coverage of the pane's own picture.
inline uint32_t glass_tint(float dark, float r = 1, float g = 1, float b = 1, float cover = 1, float milk = .004f) {
    const auto x = [&](float c) { float t = (1 - dark) * c; t = 1 - (1 - t) / (cover > .05f ? cover : .05f); return t > .0005f ? (-std::log(t) - .01f) / 7.5f : 1.f; }; return color(x(r), x(g), x(b), milk); }
}
