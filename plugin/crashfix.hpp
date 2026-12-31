#pragma once
// Places in the game that crash (or free the wrong thing) on data that is no longer right. Game 1.0.2.1; another version is left alone (the first bytes are compared).
//
// 1. Sounds. The crash of 2026-12-26 11:59:12 (0xc0000005 at +0x4de26ae). A sound holds up to 16 numbers of child sounds (+0xB4, 0xFFFF = none). The game turns a number into an
//    address without checking it. In that crash a "none" had lost one bit (0xBFFF), which gave an address 28 MB behind the list. Who cleared the bit is NOT known.
//    Before a sound is updated (0x4DDAB50) or stopped (0x4DE2690) its numbers that no sound can have are set back to "none"; an address outside the list is not stopped at all. Both are
//    counted and logged. Tested by putting 0xBFFF into playing sounds (tools/scratch-crash/probe_audio.cpp, "break"): without this the game goes down at the same place.
// 2. Hidden logos and liveries (pieces.hpp, set_stand_in): the hidden part's place in the list points to another part. When the game throws the file out it destroys what the list
//    points to, so that other part twice and the hidden one never. The real pointers go back just before the list is destroyed (0x4FAFB30).
// 3. Driving data. The crash of 2026-12-26 17:03:50 (0xc0000005 at +0x1c3a4de, also 16:12). Each car model has a file with its driving data; the game keeps a list of them by model name.
//    The files of our cars were copied from the Phoenix and still carry ITS name (compiler/handling_info.py), so the list holds "Phoenix" several times. When one of these files is thrown
//    out, the game takes the entry out by name (0x2E0ED80), maybe that of another file; the entry that stays then points to freed memory, and the next real Phoenix in the traffic
//    crashes the game. Here the entries that stay always keep the files that stay. No longer needed once every car's file carries its own name; harmless then.
// 4. Color sets. The crash of 2026-12-26 20:43:20 (0xc0000005 at +0x32e9768). Each car model has a file <model>_vehicleinfostr.zmt with 33 color sets; ours come from the Phoenix and carry
//    the same 33 numbers (they must: the game's shop list names them once for all these cars). Same fault as 3: a file that is thrown out takes its sets out of the game's list by number
//    (0xED14D0), maybe those of another file; the entry that stays points to freed memory, and the next car whose colors are built reads it. Same cure as 3.
// 5. Dents. The crashes of 2026-12-27 07:07 and 07:59 (0xc0000005 at +0xc17787). A hit on a joint asks for that joint's place in the dent cage (0x47F2E90, asked from one place only). A joint
//    without a place answers 0xFFFF, and the game uses that as a number: 2 MB behind the list, mostly garbage, sometimes nothing. Here such a hit makes no dent at that joint. The builder
//    (compiler/joint_cells.py) makes sure that our cars have no such joint; this is for cars that were built before, and it counts which joints ask ("guards").
#include <windows.h>
#include <atomic>
#include <cstdint>
#include <string>
#include "near_hook.hpp"
#include "pieces.hpp"
#include "who.hpp"
namespace rcb::crashfix {
inline constexpr uintptr_t kKill = 0x04DE2690u, kUpdate = 0x04DDAB50u, kModelGone = 0x04FAFB30u;
inline constexpr uintptr_t kPool = 0x0AB73AA0u, kSlot = 0x0AB73A88u, kBuckets = 0x0AB73A90u;   // sound list: address, size of a sound, number of buckets
inline constexpr uintptr_t kStride = 0x8AD0u, kMax = 0x8AA8u, kSounds = 0x8AB8u;                // in a bucket: how many sounds it can hold, where they are
inline uintptr_t g_game = 0;
inline std::atomic<void*> o_kill{nullptr}, o_update{nullptr}, o_gone{nullptr};
inline std::atomic<uint32_t> kills{0}, repaired{0}, skipped{0}, last_bad{0}, gone{0}, put_back{0}, gone_thread{0};

// 1: a sound of the list, its numbers are right now; 0: no sound of any bucket; -1: the list is not as we know it
inline int mend(uintptr_t s) {
    const auto pool = pieces::at<uintptr_t>(g_game + kPool); const auto size = pieces::at<uint32_t>(g_game + kSlot), n = pieces::at<uint32_t>(g_game + kBuckets);
    if (!pool || size != 0x260 || !n || n > 16) return -1;
    for (uint32_t b = 0; b < n; ++b) {
        const auto k = pool + b * kStride, first = pieces::at<uintptr_t>(k + kSounds); const uint32_t max = pieces::at<uint16_t>(k + kMax);   // 16 bits: another number follows
        if (!max || max > 1400) return -1;
        if (!first || s < first || s >= first + uint64_t(max) * size || (s - first) % size) continue;
        for (int i = 0; i < 16; ++i) { const auto c = reinterpret_cast<volatile SHORT*>(s + 0xB4 + 2 * i); const auto was = static_cast<uint16_t>(*c);
            if (was == 0xFFFF || was < max) continue;
            if (InterlockedCompareExchange16(c, SHORT(-1), static_cast<SHORT>(was)) == static_cast<SHORT>(was)) { last_bad = 1u << 31 | b << 24 | uint32_t(i) << 16 | was; repaired.fetch_add(1, std::memory_order_relaxed); } }
        return 1;
    }
    return 0;
}
inline void __fastcall hk_kill(uintptr_t s) {
    kills.fetch_add(1, std::memory_order_relaxed);
    if (!mend(s)) { skipped.fetch_add(1, std::memory_order_relaxed); return; }
    reinterpret_cast<void(__fastcall*)(uintptr_t)>(o_kill.load(std::memory_order_acquire))(s);
}
inline uint64_t __fastcall hk_update(uintptr_t s, uint32_t a, uintptr_t frame) {   // every playing sound, every round of the audio threads, before anything reads its numbers
    mend(s); return reinterpret_cast<uint64_t(__fastcall*)(uintptr_t, uint32_t, uintptr_t)>(o_update.load(std::memory_order_acquire))(s, a, frame);
}

#ifdef RCB_TEST
inline void* g_way[14]{}; inline std::atomic<int> still_listed{0};   // for tests: who destroys the file, and whether pieces.hpp could still find it then
#endif
using pieces::g_lock;
inline int pieces_tick(double dt) {
    AcquireSRWLockExclusive(&g_lock);
    pieces::tidy();   // the entries of destroyed files go, else the list is full after some cars and nothing more can be hidden
    const int r = pieces::tick(dt); ReleaseSRWLockExclusive(&g_lock); return r;   // tick() answers errors itself, it never leaves early
}
inline void __fastcall hk_gone(uintptr_t x) {   // the list of parts of one model is about to be destroyed
    const auto go = reinterpret_cast<void(__fastcall*)(uintptr_t)>(o_gone.load(std::memory_order_acquire)); gone.fetch_add(1, std::memory_order_relaxed);
    if (!pieces::g_swap_count) return go(x);
    AcquireSRWLockExclusive(&g_lock);
    const auto list = pieces::at<uintptr_t>(x + 8); const uint64_t end = list + 8ull * pieces::at<uint16_t>(x + 0x10);
    for (uint32_t i = 0; i < pieces::g_swap_count && i < pieces::kMaxSwaps; ++i) { const auto w = pieces::g_swaps[i];
        if (w.at < list || w.at >= end || pieces::at<uintptr_t>(w.at) != w.now) continue;
        *reinterpret_cast<volatile uintptr_t*>(w.at) = w.was; gone_thread = GetCurrentThreadId(); put_back.fetch_add(1, std::memory_order_relaxed);
        pieces::g_swaps[i].at = 0;   // this place is gone with the file; pieces_tick() takes the entry out
#ifdef RCB_TEST
        if (!g_way[0]) RtlCaptureStackBackTrace(0, 14, g_way, nullptr);
        pieces::Store st{}; if (pieces::store(st)) for (uint32_t c = 0; c < pieces::g_car_count; ++c) for (const auto k : pieces::g_cars[c].slot) if (k != pieces::kNoSlot) if (const auto d = pieces::drawable(st, k)) pieces::each_part(d, [&](int, uintptr_t m, uint32_t q, uint32_t, uintptr_t) { if (m == x && !q) still_listed.fetch_add(1); });
#endif
    }
    go(x);
    ReleaseSRWLockExclusive(&g_lock);
}

inline constexpr uintptr_t kDataGone = 0x02E0ED80u, kDataList = 0x07C809F8u, kDataBase = 0x0AB83EC0u;   // takes a file out of the list; the list; what its 32-bit places count from
inline std::atomic<void*> o_data{nullptr}; inline std::atomic<uint32_t> data_gone{0}, data_saved{0}, data_strange{0};   // files taken out, wrong entries put right, files that were not in the list
struct Entry { uintptr_t at, file; };                          // an entry: +0x10 the file, +0x20 the model's name; a file: +8 the model's name
inline int same_name(uint64_t name, Entry (&e)[64]) {          // all entries with this name; -1: more than 64 or not as we know it
    const auto r = pieces::at<uintptr_t>(g_game + kDataList), base = pieces::at<uintptr_t>(g_game + kDataBase); if (!r || !base) return -1;
    const auto n = pieces::at<uint32_t>(r + 0x14); const auto list = pieces::at<uintptr_t>(r + 0x18); if (n > pieces::at<uint32_t>(r + 0x10) || (n && !list)) return -1;
    int k = 0; for (uint32_t i = 0; i < n; ++i) if (const auto o = pieces::at<uint32_t>(list + 4ull * i)) if (const auto a = base + o; pieces::at<uint64_t>(a + 0x20) == name) { if (k == 64) return -1; e[k++] = {a, pieces::at<uintptr_t>(a + 0x10)}; }
    return k;
}
inline void __fastcall hk_data(uintptr_t file) {
    const auto go = reinterpret_cast<void(__fastcall*)(uintptr_t)>(o_data.load(std::memory_order_acquire)); const auto name = pieces::at<uint64_t>(file + 8);
    Entry was[64], now[64]; const int n = name ? same_name(name, was) : -1; if (n <= 0) return go(file);
    data_gone.fetch_add(1, std::memory_order_relaxed);
    int own = -1, other = -1; for (int i = 0; i < n; ++i) (was[i].file == file ? own : other) = i;
    if (own < 0) { data_strange.fetch_add(1, std::memory_order_relaxed); return go(file); }
    if (other < 0) return go(file);                            // the only one of its name: nothing to mix up
    const auto put = [](uintptr_t at, uintptr_t v) { *reinterpret_cast<volatile uintptr_t*>(at + 0x10) = v; };
    put(was[own].at, was[other].file);                         // from here on no entry points to the file that goes
    go(file);
    const int m = same_name(name, now); bool stays = false; for (int i = 0; i < m; ++i) stays |= now[i].at == was[own].at; if (!stays) return;   // the game took the right one
    for (int i = 0; i < n; ++i) { bool there = false; for (int k = 0; k < m; ++k) there |= now[k].at == was[i].at; if (!there) { put(was[own].at, was[i].file); data_saved.fetch_add(1, std::memory_order_relaxed); return; } }
}

inline constexpr uintptr_t kSetGone = 0x00ED14D0u, kSetList = 0x085681B0u;   // takes a color set out of the list; the list, built like the one of 3, but the numbers have 32 bits
inline std::atomic<void*> o_set{nullptr}; inline std::atomic<uint32_t> set_gone{0}, set_saved{0}, set_strange{0};
inline int same_set(uint32_t id, Entry (&e)[160]) {
    const auto r = pieces::at<uintptr_t>(g_game + kSetList), base = pieces::at<uintptr_t>(g_game + kDataBase); if (!r || !base) return -1;
    const auto n = pieces::at<uint32_t>(r + 0x14); const auto list = pieces::at<uintptr_t>(r + 0x18); if (n > pieces::at<uint32_t>(r + 0x10) || (n && !list)) return -1;
    int k = 0; for (uint32_t i = 0; i < n; ++i) if (const auto o = pieces::at<uint32_t>(list + 4ull * i)) if (const auto a = base + o; pieces::at<uint32_t>(a + 0x20) == id) { if (k == 160) return -1; e[k++] = {a, pieces::at<uintptr_t>(a + 0x10)}; }
    return k;
}
inline void __fastcall hk_set(uintptr_t set) {
    const auto go = reinterpret_cast<void(__fastcall*)(uintptr_t)>(o_set.load(std::memory_order_acquire)); const auto id = pieces::at<uint32_t>(set + 8);
    Entry was[160], now[160]; const int n = id ? same_set(id, was) : -1; if (n <= 0) return go(set);
    set_gone.fetch_add(1, std::memory_order_relaxed);
    int own = -1, other = -1; for (int i = 0; i < n; ++i) (was[i].file == set ? own : other) = i;
    if (own < 0) { set_strange.fetch_add(1, std::memory_order_relaxed); return go(set); }
    if (other < 0) return go(set);
    const auto put = [](uintptr_t at, uintptr_t v) { *reinterpret_cast<volatile uintptr_t*>(at + 0x10) = v; };
    put(was[own].at, was[other].file);                         // the sets with one number are all alike: until the game is done this one stands for ours
    go(set);
    const int m = same_set(id, now); bool stays = false; for (int i = 0; i < m; ++i) stays |= now[i].at == was[own].at; if (!stays) return;
    for (int i = 0; i < n; ++i) { bool there = false; for (int k = 0; k < m; ++k) there |= now[k].at == was[i].at; if (!there) { put(was[own].at, was[i].file); set_saved.fetch_add(1, std::memory_order_relaxed); return; } }
}

inline constexpr uintptr_t kCellOf = 0x047F2E90u, kDent = 0x00C17450u;
inline std::atomic<void*> o_cell{nullptr}, o_dent{nullptr}; inline std::atomic<uint32_t> dent_asked{0}, dent_none{0}, dent_saved{0}, dent_joint[16]{};   // hits on a joint, on one without a place, dents left out, the last joints (number + 1)
inline uint32_t __fastcall hk_cell(uintptr_t table, uint32_t joint) {
    const auto r = reinterpret_cast<uint32_t(__fastcall*)(uintptr_t, uint32_t)>(o_cell.load(std::memory_order_acquire))(table, joint); dent_asked.fetch_add(1, std::memory_order_relaxed);
    if ((r & 0xFFFF) == 0xFFFF) dent_joint[dent_none.fetch_add(1, std::memory_order_relaxed) % 16] = joint + 1;
    return r;
}
inline void __fastcall hk_dent(uintptr_t car, uint32_t cell, float* deep, float* wide, float x, float y, float z, float w) {
    if ((cell & 0xFFFF) == 0xFFFF) { *deep = 0; *wide = 0; dent_saved.fetch_add(1, std::memory_order_relaxed); return; }   // the game starts with these two zeros as well
    reinterpret_cast<void(__fastcall*)(uintptr_t, uint32_t, float*, float*, float, float, float, float)>(o_dent.load(std::memory_order_acquire))(car, cell, deep, wide, x, y, z, w);
}

inline std::string install(uintptr_t game, vise::core::NearHook::Batch* batch = nullptr) {   // "" = all are in (with a batch: after its commit)
    static bool done = false; if (done) return ""; done = true; if (!game) return "no game"; g_game = game;
    static constexpr uint8_t a[] = {0x56, 0x48, 0x83, 0xec, 0x20, 0x8a, 0x81, 0xfe, 0, 0, 0, 0xf6, 0xd0, 0xa8, 0x03, 0x74, 0x37, 0x48, 0x8b, 0x01, 0x48, 0x89, 0xce, 0x48, 0x8d, 0x0d, 0x32, 0, 0, 0, 0x48, 0x8b, 0x40, 0x78};
    static constexpr uint8_t b[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x8d, 0x05, 0x42, 0x72, 0x64, 0x01, 0x48, 0x89, 0xce, 0x48, 0x89, 0x01, 0x48, 0x8b, 0x49, 0x20, 0x48, 0x85, 0xc9, 0x74, 0x05};
    static constexpr uint8_t c[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x48, 0xc5, 0xf8, 0x29, 0x74, 0x24, 0x30, 0x48, 0x89, 0xce, 0xb9, 0x01, 0, 0, 0, 0x4c, 0x89, 0xc7, 0x89, 0xd3};
    auto* k = new vise::core::NearHook; auto* m = new vise::core::NearHook; auto* u = new vise::core::NearHook; std::string e, all;   // never removed: a thread may be inside at any time
    if (!k->install(reinterpret_cast<void*>(game + kKill), reinterpret_cast<void*>(&hk_kill), nullptr, a, 5, &e, &o_kill, batch)) all = "sounds: " + e + who::changed(game, kKill, a, sizeof a);
    if (!u->install(reinterpret_cast<void*>(game + kUpdate), reinterpret_cast<void*>(&hk_update), nullptr, c, 6, &e, &o_update, batch)) all += (all.empty() ? "" : "; ") + std::string("sound update: ") + e + who::changed(game, kUpdate, c, sizeof c);
    static constexpr uint8_t d[] = {0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x28, 0x48, 0x8b, 0x35, 0x68, 0x1c, 0xe7, 0x04, 0x48, 0x85, 0xf6, 0x0f, 0x84, 0x4c, 0x01, 0, 0, 0x48, 0x8b, 0x41, 0x08}; auto* f = new vise::core::NearHook;
    if (!f->install(reinterpret_cast<void*>(game + kDataGone), reinterpret_cast<void*>(&hk_data), nullptr, d, 5, &e, &o_data, batch)) all += (all.empty() ? "" : "; ") + std::string("driving data: ") + e + who::changed(game, kDataGone, d, sizeof d);
    static constexpr uint8_t s[] = {0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x8b, 0x35, 0xcf, 0x6c, 0x69, 0x07, 0x48, 0x85, 0xf6, 0x0f, 0x84, 0x49, 0x01, 0, 0, 0x8b, 0x41, 0x08, 0x85, 0xc0}; auto* q = new vise::core::NearHook;
    if (!q->install(reinterpret_cast<void*>(game + kSetGone), reinterpret_cast<void*>(&hk_set), nullptr, s, 5, &e, &o_set, batch)) all += (all.empty() ? "" : "; ") + std::string("color sets: ") + e + who::changed(game, kSetGone, s, sizeof s);
    static constexpr uint8_t g[] = {0x89, 0xd0, 0x48, 0x8d, 0x04, 0x40, 0x48, 0xc1, 0xe0, 0x04, 0xf6, 0x04, 0x01, 0x01, 0x74, 0x08, 0x48, 0x01, 0xc1, 0x0f, 0xb7, 0x41, 0x08, 0xc3, 0xb8, 0xff, 0xff, 0, 0, 0xc3}; auto* w = new vise::core::NearHook;
    static constexpr uint8_t h[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xb0, 0x01, 0, 0, 0xc5, 0x78, 0x29, 0x8c, 0x24, 0xa0, 0x01, 0, 0}; auto* x = new vise::core::NearHook;
    if (!x->install(reinterpret_cast<void*>(game + kDent), reinterpret_cast<void*>(&hk_dent), nullptr, h, 6, &e, &o_dent, batch)) all += (all.empty() ? "" : "; ") + std::string("dents: ") + e + who::changed(game, kDent, h, sizeof h);
    if (!w->install(reinterpret_cast<void*>(game + kCellOf), reinterpret_cast<void*>(&hk_cell), nullptr, g, 6, &e, &o_cell, batch)) all += (all.empty() ? "" : "; ") + std::string("dent places: ") + e + who::changed(game, kCellOf, g, sizeof g);
    if (!m->install(reinterpret_cast<void*>(game + kModelGone), reinterpret_cast<void*>(&hk_gone), nullptr, b, 7, &e, &o_gone, batch)) all += (all.empty() ? "" : "; ") + std::string("hidden pieces: ") + e + who::changed(game, kModelGone, b, sizeof b);
    return all;
}
}
