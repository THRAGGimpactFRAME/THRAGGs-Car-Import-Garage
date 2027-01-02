// More places for car models (Real Car Bodies). The game asks its settings for the size of the
// "CVehicleModelInfo" pool (350, 327 of them its own) in exactly two places: where the pool is made
// (5ABBD20) and where the numbers of the model files are laid out (5CA7E40). Both calls become
// "mov eax, kPlaces". Runs on the title's first thread before its entry point, so before either.
// 500: the game collects vehicle models in lists of 512 (1DB89E0, on the stack, unchecked), so never go above 512.
#pragma once
#include <windows.h>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
namespace more_models {
constexpr uint32_t kPlaces = 500;
struct Site { uintptr_t hash, call; };                       // "mov r8d, CC6D84E1" and the call after it
constexpr Site kSites[] = {{0x5abbd2d, 0x5abbd40}, {0x5ca7ebd, 0x5ca7ecc}};
constexpr uintptr_t kAsk = 0x50cef40;                        // the question itself: (table, size, name, answer if missing)

// Which vehicles go together with a model (what may ride on a car carrier, what a truck pulls): the game keeps
// that in two maps and copies the answer into a list on the caller's stack, {places, used, model...} with 256
// or 64 places, and never looks at "places". Its own cars fit; with 100 more the list runs over the return
// address (crash at F6A075). These two are the same functions, but stop when the list is full.
struct List { uint32_t places, used, id[1]; };
struct Pick { uint32_t id; uint8_t hidden, ready, pad[2]; };
struct Row { uint32_t key, pad[2], count; const Pick* pick; };
struct Group { signed char mark[16]; Row row[16]; };
struct Goes { uint32_t groups, pad0; const Group* group; uint32_t pad1, count; const Pick* pick; };
static_assert(sizeof(Pick) == 8 && sizeof(Row) == 24 && sizeof(Group) == 0x190 && offsetof(Goes, count) == 0x14 && offsetof(Goes, pick) == 0x18);
using Find = const Goes* (*)(uint32_t);
inline Find g_find[2];

inline void collect(const Goes* g, const unsigned char* keys, List* out, bool shown_only) {
    if (!g) return;
    for (uint32_t i = 0; i < g->count && out->used < out->places; ++i)
        if (g->pick[i].ready == 1 && !(shown_only && g->pick[i].hidden)) out->id[out->used++] = g->pick[i].id;
    if (!g->groups) return;
    for (int k = 0; k < 9; ++k) {
        uint32_t key;
        std::memcpy(&key, keys + 8 * k, 4);
        const uint32_t mask = g->groups - 1;
        const Row* row = nullptr;
        for (uint32_t at = (key >> 7) & mask, end = 0; !row && !end; at = (at + 1) & mask) {
            const auto& t = g->group[at];
            for (int i = 0; i < 16 && !row; ++i)
                if (t.mark[i] == static_cast<signed char>(key & 0x7f) && t.row[i].key == key) row = &t.row[i];
            for (int i = 0; i < 16; ++i) end |= t.mark[i] == -128;
        }
        if (!row) continue;
        for (uint32_t i = 0; i < row->count; ++i) {
            const auto& p = row->pick[i];
            if (p.ready != 1 || (shown_only && p.hidden)) continue;
            bool have = false;
            for (uint32_t j = 0; j < out->used && !have; ++j) have = !((out->id[j] ^ p.id) & 0x3fffff);
            if (have) continue;
            if (out->used >= out->places) return;
            out->id[out->used++] = p.id;
        }
    }
}
inline void rides(uint32_t model, const unsigned char* keys, List* out) { collect(g_find[0](model), keys, out, false); }
inline void pulls(uint32_t model, const unsigned char* keys, List* out, bool shown_only) { collect(g_find[1](model), keys, out, shown_only); }
struct Collector { uintptr_t at, call, find; const void* mine; };
inline const Collector kCollectors[2] = {{0x52b2250, 0x52b2266, 0x0f69c70, reinterpret_cast<const void*>(&rides)},
                                         {0x52b1490, 0x52b14a9, 0x04a0870, reinterpret_cast<const void*>(&pulls)}};

inline bool apply(uintptr_t image) {
    constexpr unsigned char name[6] = {0x41, 0xb8, 0xe1, 0x84, 0x6d, 0xcc};
    for (const auto& s : kSites) {                           // both or none
        unsigned char have[6]{}, call[5]{0xe8};
        const auto to = static_cast<int32_t>(static_cast<int64_t>(kAsk) - static_cast<int64_t>(s.call + 5));
        std::memcpy(call + 1, &to, 4);
        SIZE_T n = 0;
        if (!ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(image + s.hash), have, 6, &n) || std::memcmp(have, name, 6) ||
            !ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(image + s.call), have, 5, &n) || std::memcmp(have, call, 5)) {
            car_bodies_log("car bodies: another game version, room for car models not changed\n");
            return false;
        }
    }
    constexpr unsigned char begin[16] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28};
    for (const auto& c : kCollectors) {
        unsigned char have[16]{}, call[5]{0xe8};
        const auto to = static_cast<int32_t>(static_cast<int64_t>(c.find) - static_cast<int64_t>(c.call + 5));
        std::memcpy(call + 1, &to, 4);
        SIZE_T n = 0;
        if (!ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(image + c.at), have, 16, &n) || std::memcmp(have, begin, 16) ||
            !ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(image + c.call), have, 5, &n) || std::memcmp(have, call, 5)) {
            car_bodies_log("car bodies: another game version, room for car models not changed\n");
            return false;
        }
    }
    const auto put = [](uintptr_t where, const void* bytes, size_t size) {
        auto* at = reinterpret_cast<void*>(where);
        DWORD old = 0;
        if (!VirtualProtect(at, size, PAGE_EXECUTE_READWRITE, &old)) return false;
        std::memcpy(at, bytes, size);
        VirtualProtect(at, size, old, &old);
        FlushInstructionCache(GetCurrentProcess(), at, size);
        return true;
    };
    for (int i = 0; i < 2; ++i) {                            // the lists first: more places are only safe with them
        const auto& c = kCollectors[i];
        g_find[i] = reinterpret_cast<Find>(image + c.find);
        unsigned char jump[12] = {0x48, 0xb8, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xe0};   // mov rax, mine; jmp rax
        std::memcpy(jump + 2, &c.mine, 8);
        if (!put(image + c.at, jump, sizeof jump)) return false;
    }
    unsigned char set[5] = {0xb8};
    std::memcpy(set + 1, &kPlaces, 4);
    for (const auto& s : kSites)
        if (!put(image + s.call, set, 5)) return false;
    car_bodies_log("car bodies: room for %u car models\n", kPlaces);
    return true;
}
}  // namespace more_models
