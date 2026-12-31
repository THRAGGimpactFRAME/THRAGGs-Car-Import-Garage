#pragma once
// The engine sound (and all else in a car's sound settings) of the GTA 6 car a body belongs to. Game 1.0.2.1; another version is left alone (the first bytes are compared).
// The game looks for a car's settings by a name a script may have forced (+0x62c of its sound object), then by its model's name, then takes one fixed default. Our models are in no list,
// so all of them got the default. Here the lookup of our models gives what the game's own search finds for their GTA 6 car. Nothing is written into the game's data: the caller stores the
// answer as always, so a sound object that is used again for another car asks again and keeps nothing of ours. Switch: "enginesound|on" in modded_bodies.txt; without it nothing is hooked.
// "sound|<model>|<game car>" (launcher, page Audio): this body takes the sound settings of that car of the game instead. Both are model hashes, hex. row() reads the line; call it before install().
#include <windows.h>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdlib>
#include <iterator>
#include <string>
#include <vector>
#include "near_hook.hpp"
#include "remove_car.hpp"
#include "who.hpp"
namespace rcb::engine_sound {
inline constexpr uintptr_t kLook = 0x0DEF480u, kFind = 0x0258B20u, kLists = 0x764E3A0u;   // settings of a car's sound object; search by 64-bit name; the list of sound data
struct Pair { uint64_t model, car; };
inline Pair g_pairs[600]{}; inline size_t g_count = 0;                                     // sorted, filled before the hook goes in, never changed after
inline uintptr_t g_game = 0; inline std::atomic<void*> o_look{nullptr};
inline std::atomic<uint32_t> given{0}, missing{0}, forced{0}, thread{0}, threads{0};        // cars that got theirs; game car not in the list; a script had its own wish; where it runs
inline std::string state = "off";
inline std::vector<Pair> g_wish;                                                          // "sound|" lines: {our model, the game car it is to sound like}; the last one of a model wins
inline bool row(const std::vector<std::string>& c) {                                       // true: the line was one of ours
    if (c.empty() || c[0] != "sound") return false; if (c.size() < 3) return true;
    const uint64_t m = std::strtoull(c[1].c_str(), nullptr, 16), car = std::strtoull(c[2].c_str(), nullptr, 16); if (!m || !car) return true;
    for (auto& w : g_wish) if (w.model == m) { w.car = car; return true; }
    if (g_wish.size() < std::size(g_pairs)) g_wish.push_back({m, car}); return true;
}
inline void wishes(std::vector<Pair>& pairs) {   // the chosen sounds take the place of the usual ones; a body without a car of the game gets a place of its own
    for (const auto& w : g_wish) { bool there = false; for (auto& p : pairs) if (p.model == w.model) { p.car = w.car; there = true; } if (!there && pairs.size() < std::size(g_pairs)) pairs.push_back(w); }
}

inline uintptr_t __fastcall hk_look(uintptr_t s, uint32_t usual) {
    const auto go = reinterpret_cast<uintptr_t(__fastcall*)(uintptr_t, uint32_t)>(o_look.load(std::memory_order_acquire));
    const bool wish = *reinterpret_cast<const uint32_t*>(s + 0x62C) != 0;                  // read before: the game clears it in there
    const auto found = go(s, usual); if (!found) return found;                             // the game's sound data is not ready
    const auto car = *reinterpret_cast<const uintptr_t*>(s + 0xB0), info = *reinterpret_cast<const uintptr_t*>(car + 0x20); const auto model = *reinterpret_cast<const uint64_t*>(info + 0x60);   // the game has just read the same three
    const auto end = g_pairs + g_count, at = std::lower_bound(g_pairs, end, model, [](const Pair& p, uint64_t m) { return p.model < m; }); if (at == end || at->model != model) return found;
    if (wish) { forced.fetch_add(1, std::memory_order_relaxed); return found; }
    if (const auto t = GetCurrentThreadId(); thread.exchange(t, std::memory_order_relaxed) != t) threads.fetch_add(1, std::memory_order_relaxed);
    const auto lists = *reinterpret_cast<const uintptr_t*>(g_game + kLists); const auto own = lists ? reinterpret_cast<uintptr_t(__fastcall*)(uintptr_t, uint64_t, uint32_t)>(g_game + kFind)(lists, at->car, 9) : 0;
    (own ? given : missing).fetch_add(1, std::memory_order_relaxed); return own ? own : found;
}
inline std::string install(uintptr_t game, std::vector<Pair> pairs, vise::core::NearHook::Batch* batch = nullptr) {   // "" = in (with a batch: after its commit)
    static bool done = false; if (done) return ""; done = true; if (!game) return state = "no game"; wishes(pairs); if (pairs.empty() || pairs.size() > std::size(g_pairs)) return state = "no cars, or too many";
    static constexpr uint8_t a[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x30, 0x80, 0x3d, 0xc4, 0x27, 0xc4, 0x09, 0x01, 0x0f, 0x85, 0x8f, 0, 0, 0, 0x8b, 0xb9, 0x2c, 0x06, 0, 0}, b[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x20, 0x44, 0x89, 0xc6, 0x48, 0x89, 0xcf};
    if (!same_bytes(game + kFind, b, sizeof b) || !same_bytes(game + kLook, a, sizeof a)) return state = "another game version or another mod is there" + who::changed(game, kFind, b, sizeof b) + who::changed(game, kLook, a, sizeof a);
    std::sort(pairs.begin(), pairs.end(), [](const Pair& x, const Pair& y) { return x.model < y.model; }); std::copy(pairs.begin(), pairs.end(), g_pairs); g_count = pairs.size(); g_game = game;
    auto* k = new vise::core::NearHook; std::string e;                  // never removed: a thread may be inside at any time
    if (!k->install(reinterpret_cast<void*>(game + kLook), reinterpret_cast<void*>(&hk_look), nullptr, a, 7, &e, &o_look, batch)) return state = "not possible: " + e;
    state = "on"; return "";
}
}
