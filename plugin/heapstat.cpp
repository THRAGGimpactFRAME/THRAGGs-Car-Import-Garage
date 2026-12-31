// heapstat.cpp: TEST ONLY (practice copy). "probe heapstat.dll": how full the memory of the game's scripts is, looked at every 2 ms, one line every half second into tools/logs/heapstat.txt. Reading only, changes nothing.
// game+ABCE180 pages of 64 KB in all, ABCE1A8 kept back, ABCE188 bytes in use, 7BC49F4[3] clean-ups in one frame (after 10 the game refuses another one and the script gets nothing).
#include <windows.h>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include "natives.hpp"
#include "scarlett_runtime.hpp"
using namespace vise_menu; using vise::NativeHandle;
namespace {
uint64_t rd(uint64_t a) { return *reinterpret_cast<volatile uint64_t*>(a); }
DWORD WINAPI writer(void* b) {
    const auto g = reinterpret_cast<uint64_t>(b); const auto f = std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/heapstat.txt";
    for (;;) { uint64_t lo = ~0ull, hi = 0; uint32_t c[3]{}; for (int i = 0; i < 250; ++i) { const auto u = rd(g + 0xABCE188); lo = (std::min)(lo, u); hi = (std::max)(hi, u); for (int k = 0; k < 3; ++k) { const uint32_t v = *reinterpret_cast<volatile uint32_t*>(g + 0x7BC49F4 + 4 * k); c[k] = (std::max)(c[k], v); } Sleep(2); }
        FILE* o = nullptr; if (_wfopen_s(&o, f.c_str(), L"ab") || !o) continue; SYSTEMTIME s; GetLocalTime(&s);
        fprintf(o, "%02d:%02d:%02d.%03d used %.1f to %.1f MB of %.1f (kept back %.1f) | clean-ups in one frame %u %u %u\n", s.wHour, s.wMinute, s.wSecond, s.wMilliseconds, lo / 1048576., hi / 1048576., rd(g + 0xABCE180) / 16., rd(g + 0xABCE1A8) / 16., c[0], c[1], c[2]); fclose(o); }
}
}
extern "C" __declspec(dllexport) void probe(natives::Invoker&, NativeHandle, NativeHandle, const char*, void (*say)(const char*)) {
    wchar_t mark[64]; swprintf_s(mark, L"Local\\rcb_heapstat_%lu", GetCurrentProcessId()); CreateMutexW(nullptr, FALSE, mark); if (GetLastError() == ERROR_ALREADY_EXISTS) return say("heapstat: already looking");
    HMODULE me{}; GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<LPCWSTR>(&writer), &me);
    CreateThread(nullptr, 0, writer, reinterpret_cast<void*>(scarlett::game_image_base()), 0, nullptr); say("heapstat: looking");
}
