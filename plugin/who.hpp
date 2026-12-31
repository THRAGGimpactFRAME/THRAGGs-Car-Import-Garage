// who.hpp: who sits at an address of the game. When a hook is refused because the first bytes are not the game's, the jump that is there is followed, and the log says the file name of the module behind it.
// Only reading, and every read goes through ReadProcessMemory: an address that is gone gives an answer, never a crash. Nothing is changed.
#pragma once
#include <windows.h>
#include <cstdint>
#include <cstring>
#include <format>
#include <string>
namespace rcb::who {
inline bool read(uintptr_t at, void* to, size_t n) { SIZE_T k = 0; return at > 0x10000 && ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<const void*>(at), to, n, &k) && k == n; }
inline bool in_image(uintptr_t image, uintptr_t at) {   // the runner loads the game itself, so Windows may not know it as a module
    uint32_t pe = 0, size = 0; return image && read(image + 0x3C, &pe, 4) && pe < 0x1000 && read(image + pe + 0x50, &size, 4) && at >= image && at - image < size;
}
inline std::string module_at(uintptr_t game, uintptr_t at) {   // file name + place in it; no folder: the log may be shared
    if (in_image(game, at)) return std::format("the game itself (game+0x{:x})", at - game);
    HMODULE m{}; wchar_t w[MAX_PATH]{}; if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, reinterpret_cast<LPCWSTR>(at), &m) || !m) return "memory without a file";
    const DWORD n = GetModuleFileNameW(m, w, MAX_PATH); if (!n || n >= MAX_PATH) return "a module without a name"; const wchar_t* name = w; for (const wchar_t* p = w; *p; ++p) if (*p == L'\\' || *p == L'/') name = p + 1;
    char t[MAX_PATH * 3]{}; if (!WideCharToMultiByte(CP_UTF8, 0, name, -1, t, int(sizeof t), nullptr, nullptr)) return "a module without a name"; return std::format("{}+0x{:x}", t, at - reinterpret_cast<uintptr_t>(m));
}
inline uintptr_t jump(uintptr_t at) {   // where the code at this address jumps to with its first step, 0 = no jump
    uint8_t b[24]{}; size_t n = 0; for (const size_t k : {size_t{24}, size_t{16}, size_t{14}, size_t{5}, size_t{2}}) if (read(at, b, k)) { n = k; break; }   // less at the end of a page
    const auto far_to = [&](size_t i) -> uintptr_t { uint64_t to = 0; std::memcpy(&to, b + i, 8); return uintptr_t(to); };
    size_t i = 0; if (n >= 12 && b[0] == 0x48 && b[1] == 0xB8 && b[10] == 0xFF && b[11] == 0xE0) return far_to(2);                       // mov rax, X; jmp rax
    if (n >= 14 && b[0] == 0x49 && (b[1] == 0xBA || b[1] == 0xBB) && b[10] == 0x41 && b[11] == 0xFF && b[12] == b[1] + 0x28) return far_to(2);   // the same with r10, r11
    if (n >= 16 && b[0] == 0x48 && b[1] == 0xBA) i = 10;                                                                                // VISE's small piece in between: mov rdx, X, then the jump
    int32_t d = 0; if (n >= i + 5 && b[i] == 0xE9) { std::memcpy(&d, b + i + 1, 4); return at + i + 5 + intptr_t{d}; }
    if (n >= i + 2 && b[i] == 0xEB) return at + i + 2 + intptr_t{static_cast<int8_t>(b[i + 1])};
    if (n >= i + 6 && b[i] == 0xFF && b[i + 1] == 0x25) { std::memcpy(&d, b + i + 2, 4); uint64_t to = 0; return read(at + i + 6 + intptr_t{d}, &to, 8) ? uintptr_t(to) : 0; }
    return 0;
}
inline std::string sits(uintptr_t game, uintptr_t at) {
    uint8_t b[8]{}; if (!read(at, b, sizeof b)) return "can't be read"; uintptr_t to = at; int hops = 0; for (; hops < 8; ++hops) { const auto next = jump(to); if (!next || next == to) break; to = next; }
    if (!hops) { std::string t = "no jump there, first bytes"; for (const auto x : b) t += std::format(" {:02x}", x); return t; }
    return std::format("jumps to {}", module_at(game, to));
}
inline std::string changed(uintptr_t game, uintptr_t place, const uint8_t* want, size_t n) {   // "" = the bytes are the game's own; else a piece for the log
    uint8_t got[64]{}; if (!game || n > sizeof got || (read(game + place, got, n) && !std::memcmp(got, want, n))) return ""; return std::format(" [game+0x{:x} is changed: {}]", place, sits(game, game + place));
}
}
