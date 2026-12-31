#pragma once
// Takes a car out of the world for good. DELETE_VEHICLE and its relatives do nothing for plugins: they only accept the script that owns the car,
// and the script a plugin runs in does not count as one (its state byte is 7). This does what DELETE_VEHICLE does after that check:
// it puts the car on the list that the game's main loop clears (game 1.0.2.1, function 0x1409EA7E0, called from 86 places in the game).
// Both functions are compared byte by byte first, so another game version simply gets "false".
#include "natives.hpp"
#include "scarlett_runtime.hpp"
#include <windows.h>
#include <cstring>
namespace rcb {
inline constexpr unsigned char kFind[] = {0x56, 0x48, 0x83, 0xec, 0x20, 0xe8, 0x56, 0x71, 0x0e, 0x00, 0x48, 0x85, 0xc0, 0x74, 0x1e, 0x48, 0x89, 0xc6, 0x48, 0x8b, 0x00, 0xba, 0x14, 0x96, 0x38, 0xb1};
inline constexpr unsigned char kDrop[] = {0x56, 0x48, 0x83, 0xec, 0x20, 0x48, 0x89, 0xce, 0x8b, 0x89, 0x9c, 0x00, 0x00, 0x00, 0xe8, 0x4d, 0xbb, 0x3c, 0x04, 0x48, 0x85, 0xc0, 0x74, 0x12, 0xf0, 0x0f, 0xba, 0xa8, 0xa4, 0x06, 0x00, 0x00};
inline bool same_bytes(uintptr_t at, const unsigned char* want, size_t n) { unsigned char got[32]{}; SIZE_T k = 0; return n <= sizeof got && ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(at), got, n, &k) && k == n && !std::memcmp(got, want, n); }
// Another mod may have put its own jump (e9 .. .. .. .. cc cc cc) at the start of the function; calling it then goes through that mod, as for the game itself. The rest must still match.
inline bool same_start(uintptr_t at, const unsigned char* want, size_t n) { unsigned char got[32]{}; SIZE_T k = 0; return same_bytes(at, want, n) || (n == sizeof got && ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(at), got, n, &k) && k == n && got[0] == 0xe9 && !std::memcmp(got + 8, want + 8, n - 8)); }
inline bool queue_removal(uintptr_t find, uintptr_t drop, vise::NativeHandle car) noexcept {
    alignas(16) vise::NativeHandle copy = car;
    __try {
        const auto entity = reinterpret_cast<uintptr_t (*)(const vise::NativeHandle*)>(find)(&copy);
        if (!entity || *reinterpret_cast<const unsigned char*>(entity + 0x30) != 2) return false;   // 2 = vehicle
        return reinterpret_cast<bool (*)(uintptr_t)>(drop)(entity);
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
// For tests: the car as the game keeps it, and removal by that address (same checks).
inline uintptr_t entity_of_raw(uintptr_t find, vise::NativeHandle car) noexcept { alignas(16) vise::NativeHandle copy = car; __try { return reinterpret_cast<uintptr_t (*)(const vise::NativeHandle*)>(find)(&copy); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } }
inline bool drop_raw(uintptr_t drop, uintptr_t entity) noexcept { __try { return *reinterpret_cast<const unsigned char*>(entity + 0x30) == 2 && reinterpret_cast<bool (*)(uintptr_t)>(drop)(entity); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
// The caller makes sure that nobody sits in the car.
inline bool remove_car(vise::NativeHandle car) {
    const uintptr_t base = vise_menu::scarlett::game_image_base();
    if (!base || !car.valid() || !same_bytes(base + 0x350170, kFind, sizeof kFind) || !same_start(base + 0x9EA7E0, kDrop, sizeof kDrop)) return false;
    return queue_removal(base + 0x350170, base + 0x9EA7E0, car);
}
inline bool known_game(uintptr_t base) { return base && same_bytes(base + 0x350170, kFind, sizeof kFind) && same_start(base + 0x9EA7E0, kDrop, sizeof kDrop); }
inline uintptr_t entity_of(vise::NativeHandle car) { const auto base = vise_menu::scarlett::game_image_base(); return car.valid() && known_game(base) ? entity_of_raw(base + 0x350170, car) : 0; }
inline bool remove_entity(uintptr_t entity) { const auto base = vise_menu::scarlett::game_image_base(); return known_game(base) && drop_raw(base + 0x9EA7E0, entity); }
}
