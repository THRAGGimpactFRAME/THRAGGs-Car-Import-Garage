// car_host: brings our add-on cars into a runner that knows nothing about them (no change to any runner).
//
// The same DLL in every runner, only its name and folder differ:
//   CNF                      bin/DWrite.dll          (cnf.exe imports it, so it is there before cnf's own code)
//   Tequila native, LMB      mods/car_host.dll       (their own mod loader, before the game's entry point)
//
// Where the cars are: car_host.ini beside the DLL, else the folder car-bodies beside the DLL's folder (its
// startup.env as the installer writes it for LMB, else car-bodies/packs.rpf and car-bodies/vise_addons).
//
// Six steps: (1) VISE's start settings in the environment, (2) our packs.rpf given for the game's, (3) room
// for 500 car models, (4) VISE's "mount the cars now", (5) the game's own image size in its header,
// (6) Z:\settings\vise_addons (VISE's name for the cars folder) led to a real folder.
// Every fixed place in the game is checked byte by byte first; on a difference that step is left out and logged.
// Nothing on the drive is written except the two log files beside this DLL.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <winternl.h>
#include <intrin.h>
#include <atomic>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#ifndef NT_SUCCESS
#define NT_SUCCESS(s) (static_cast<NTSTATUS>(s) >= 0)
#endif

namespace {

// ---------------------------------------------------------------- log
HANDLE g_log = INVALID_HANDLE_VALUE;
ULONGLONG g_start = 0;

void say(const char* form, ...) {
    if (g_log == INVALID_HANDLE_VALUE) return;
    char text[1400];
    const double at = (GetTickCount64() - g_start) / 1000.0;
    int n = _snprintf_s(text, sizeof text, _TRUNCATE, "%9.3f [%5lu] ", at, GetCurrentThreadId());
    if (n < 0) return;
    va_list args;
    va_start(args, form);
    int m = _vsnprintf_s(text + n, sizeof text - n - 2, _TRUNCATE, form, args);
    va_end(args);
    if (m < 0) m = static_cast<int>(std::strlen(text + n));
    n += m;
    while (n > 0 && (text[n - 1] == '\n' || text[n - 1] == '\r')) --n;
    text[n++] = '\r';
    text[n++] = '\n';
    DWORD put = 0;
    WriteFile(g_log, text, static_cast<DWORD>(n), &put, nullptr);
}

// more_models.hpp writes through this name.
void car_bodies_log(const char* form, ...) {
    char text[300];
    va_list args;
    va_start(args, form);
    _vsnprintf_s(text, sizeof text, _TRUNCATE, form, args);
    va_end(args);
    say("%s", text);
}
}  // namespace

#include "more_models.hpp"

namespace {

// ---------------------------------------------------------------- the game (1.0.2.1)
constexpr DWORD kStamp = 0x6AF783D4;
constexpr DWORD kImageSize = 0x0B06D000;
constexpr uintptr_t kEntry = 0x56a1ec8;          // sub rsp,28; call __security_init_cookie; add rsp,28; jmp main
constexpr uintptr_t kPhaseCall = 0x53ebff1;      // in Game_HandleFramePhase: call 53ec0c0(phase)
constexpr uintptr_t kPhaseNote = 0x53ec0c0;
constexpr uintptr_t kPhaseLast = 0x7446510;      // the phase 53ec0c0 noted last
constexpr uintptr_t kState = 0x71273b0;          // short {current, requested, pending}
constexpr uintptr_t kLock = 0x4b40;
constexpr unsigned char kLockOwn[8] = {0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53};

// ---------------------------------------------------------------- settings
constexpr size_t kPath = 600;
wchar_t g_dir[kPath];          // this DLL's folder
wchar_t g_cars[kPath];         // real folder of the added cars (changesets, sdk_addons, resources.tsv ...)
wchar_t g_packs[kPath];        // our packs.rpf
unsigned long long g_want_size = 0, g_want_time = 0;
bool g_capture = true;

wchar_t g_cars_nt[kPath];      // "\??\D:\...\vise_addons"
wchar_t g_packs_nt[kPath];     // "\??\D:\...\packs.rpf"

// ---------------------------------------------------------------- what happened
std::atomic<long> g_packs_given{0}, g_cars_opened{0}, g_cars_missing{0}, g_cars_optional{0}, g_packs_refused{0};
std::atomic<bool> g_armed{false}, g_mounted{false}, g_tried{false}, g_entered{false};
bool g_env_ok = false, g_models_ok = false, g_size_ok = false, g_phase_hooked = false;
const char* g_mount_word = "never reached";

bool readable(const void* at, size_t size) {
    MEMORY_BASIC_INFORMATION m{};
    if (!VirtualQuery(at, &m, sizeof m) || m.State != MEM_COMMIT || (m.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return static_cast<const char*>(at) + size <= static_cast<const char*>(m.BaseAddress) + m.RegionSize;
}

bool is_game(uintptr_t base) {
    if (!base || !readable(reinterpret_cast<void*>(base), 0x1000)) return false;
    const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew <= 0 || dos->e_lfanew > 0x800) return false;
    const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
    return nt->Signature == IMAGE_NT_SIGNATURE && nt->FileHeader.TimeDateStamp == kStamp;
}

bool put(uintptr_t at, const void* bytes, size_t size) {
    DWORD old = 0;
    if (!VirtualProtect(reinterpret_cast<void*>(at), size, PAGE_EXECUTE_READWRITE, &old)) return false;
    std::memcpy(reinterpret_cast<void*>(at), bytes, size);
    VirtualProtect(reinterpret_cast<void*>(at), size, old, &old);
    FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(at), size);
    return true;
}

void hex(char* out, const void* at, int n) {
    static const char d[] = "0123456789abcdef";
    const auto* p = static_cast<const unsigned char*>(at);
    for (int i = 0; i < n; ++i) {
        out[3 * i] = d[p[i] >> 4];
        out[3 * i + 1] = d[p[i] & 15];
        out[3 * i + 2] = ' ';
    }
    out[3 * n - 1] = 0;
}

// A page within reach of a 32-bit jump from `target`, cut into 32-byte slots.
unsigned char* near_slot(uintptr_t target) {
    static unsigned char* pages[4] = {};
    static size_t used[4] = {};
    for (int i = 0; i < 4; ++i) {
        if (pages[i] && used[i] + 64 <= 4096 && std::llabs(static_cast<long long>(reinterpret_cast<uintptr_t>(pages[i]) - target)) < 0x70000000ll) {
            unsigned char* s = pages[i] + used[i];
            used[i] += 64;
            return s;
        }
    }
    SYSTEM_INFO si{};
    GetSystemInfo(&si);
    const uintptr_t gran = si.dwAllocationGranularity;
    const uintptr_t mid = target & ~(gran - 1);
    for (uintptr_t d = gran; d < 0x70000000ull; d += gran) {
        for (int side = 0; side < 2; ++side) {
            if (!side && mid < d + gran) continue;
            const uintptr_t at = side ? mid + d : mid - d;
            MEMORY_BASIC_INFORMATION m{};
            if (!VirtualQuery(reinterpret_cast<void*>(at), &m, sizeof m) || m.State != MEM_FREE) continue;
            auto* p = static_cast<unsigned char*>(VirtualAlloc(reinterpret_cast<void*>(at), 4096, MEM_RESERVE | MEM_COMMIT, PAGE_EXECUTE_READWRITE));
            if (!p) continue;
            for (int i = 0; i < 4; ++i)
                if (!pages[i]) {
                    pages[i] = p;
                    used[i] = 64;
                    return p;
                }
            return p;
        }
    }
    return nullptr;
}

void write_jump(unsigned char* at, const void* to) {   // jmp [rip+0]; dq to
    at[0] = 0xff;
    at[1] = 0x25;
    std::memset(at + 2, 0, 4);
    std::memcpy(at + 6, &to, 8);
}

// Points the E8 call at `site` to `to`, if it calls `expect`. Returns the old target.
bool retarget(uintptr_t site, uintptr_t expect, const void* to, uintptr_t* old_target) {
    const auto* p = reinterpret_cast<const unsigned char*>(site);
    if (!readable(p, 5) || p[0] != 0xe8) return false;
    int32_t rel = 0;
    std::memcpy(&rel, p + 1, 4);
    const uintptr_t target = site + 5 + rel;
    if (expect && target != expect) return false;
    unsigned char* relay = near_slot(site);
    if (!relay) return false;
    write_jump(relay, to);
    const auto now = static_cast<int32_t>(reinterpret_cast<uintptr_t>(relay) - (site + 5));
    *old_target = target;
    return put(site + 1, &now, 4);
}

// ---------------------------------------------------------------- file names (ntdll level: every opening of a file passes here)
using CreateFileFn = NTSTATUS(NTAPI*)(PHANDLE, ACCESS_MASK, POBJECT_ATTRIBUTES, void*, PLARGE_INTEGER, ULONG, ULONG, ULONG, ULONG, PVOID, ULONG);
using OpenFileFn = NTSTATUS(NTAPI*)(PHANDLE, ACCESS_MASK, POBJECT_ATTRIBUTES, void*, ULONG, ULONG);
using QueryFn = NTSTATUS(NTAPI*)(POBJECT_ATTRIBUTES, void*);
using QueryNameFn = NTSTATUS(NTAPI*)(POBJECT_ATTRIBUTES, void*, void*, ULONG, ULONG);
using ProtectFn = NTSTATUS(NTAPI*)(HANDLE, PVOID*, PSIZE_T, ULONG, PULONG);
CreateFileFn real_create = nullptr;
OpenFileFn real_open = nullptr;
QueryFn real_query = nullptr, real_query_full = nullptr;
QueryNameFn real_query_name = nullptr;
ProtectFn real_protect = nullptr;

struct NetInfo {   // FILE_NETWORK_OPEN_INFORMATION
    LARGE_INTEGER created, accessed, written, changed, allocated, end;
    ULONG attributes;
};

wchar_t low(wchar_t c) { return c >= L'A' && c <= L'Z' ? static_cast<wchar_t>(c + 32) : c; }
bool same(const wchar_t* a, const wchar_t* b, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        const wchar_t x = a[i] == L'/' ? L'\\' : low(a[i]), y = b[i] == L'/' ? L'\\' : low(b[i]);
        if (x != y) return false;
    }
    return true;
}

bool real_info(const wchar_t* nt_name, size_t length, NetInfo* out) {
    if (!real_query_full) return false;
    UNICODE_STRING s{static_cast<USHORT>(length * 2), static_cast<USHORT>(length * 2), const_cast<wchar_t*>(nt_name)};
    OBJECT_ATTRIBUTES a{};
    InitializeObjectAttributes(&a, &s, OBJ_CASE_INSENSITIVE, nullptr, nullptr);
    return NT_SUCCESS(real_query_full(&a, out));
}

// Is this the game's own packs.rpf (beside its program, the size and time noted when the cars were made)?
bool stock_packs(const wchar_t* name, size_t length) {
    static SRWLOCK lock = SRWLOCK_INIT;
    static wchar_t seen[4][kPath];
    static bool verdict[4];
    static int count = 0;
    if (length >= kPath) return false;
    AcquireSRWLockExclusive(&lock);
    for (int i = 0; i < count; ++i)
        if (wcslen(seen[i]) == length && same(seen[i], name, length)) {
            const bool v = verdict[i];
            ReleaseSRWLockExclusive(&lock);
            return v;
        }
    wchar_t exe[kPath + 40];
    const size_t dir = length - 9;   // without "packs.rpf"
    std::memcpy(exe, name, dir * 2);
    static const wchar_t tail[] = L"game_scarlett_master.exe";
    std::memcpy(exe + dir, tail, sizeof tail);
    NetInfo info{}, ignored{};
    bool v = false;
    if (real_info(exe, dir + wcslen(tail), &ignored) && real_info(name, length, &info)) {
        const auto when = static_cast<unsigned long long>((info.written.QuadPart - 116444736000000000ll) / 10000000ll);
        v = (!g_want_size || static_cast<unsigned long long>(info.end.QuadPart) == g_want_size) && (!g_want_time || when == g_want_time);
        if (!v) {
            ++g_packs_refused;
            say("step 2 NOT DONE: the game's packs.rpf is %llu bytes, time %llu; the cars were made for %llu bytes, time %llu",
                static_cast<unsigned long long>(info.end.QuadPart), when, g_want_size, g_want_time);
        }
    }
    if (count < 4) {
        std::memcpy(seen[count], name, length * 2);
        seen[count][length] = 0;
        verdict[count++] = v;
    }
    ReleaseSRWLockExclusive(&lock);
    return v;
}

struct Lead {
    OBJECT_ATTRIBUTES attributes;
    UNICODE_STRING name;
    wchar_t text[1100];
    int kind = 0;   // 0 as asked, 1 our packs, 2 the cars folder

    POBJECT_ATTRIBUTES take(POBJECT_ATTRIBUTES in) {
        if (!in || in->RootDirectory || !in->ObjectName || !in->ObjectName->Buffer) return in;
        const wchar_t* s = in->ObjectName->Buffer;
        const size_t n = in->ObjectName->Length / 2;
        if (n < 7 || s[0] != L'\\' || s[1] != L'?' || s[2] != L'?' || s[3] != L'\\' || s[5] != L':') return in;
        static const wchar_t cars_as[] = L"\\??\\Z:\\settings\\vise_addons";
        constexpr size_t cars_n = sizeof cars_as / 2 - 1;
        if (n >= cars_n && same(s, cars_as, cars_n) && (n == cars_n || s[cars_n] == L'\\')) {
            const size_t head = wcslen(g_cars_nt), rest = n - cars_n;
            if (head + rest >= sizeof text / 2) return in;
            std::memcpy(text, g_cars_nt, head * 2);
            std::memcpy(text + head, s + cars_n, rest * 2);
            kind = 2;
            return use(in, head + rest);
        }
        static const wchar_t packs[] = L"\\packs.rpf";
        if (g_packs_nt[0] && n > 16 && same(s + n - 10, packs, 10)) {
            const size_t own = wcslen(g_packs_nt);
            if (n == own && same(s, g_packs_nt, n)) return in;
            if (!stock_packs(s, n)) return in;
            std::memcpy(text, g_packs_nt, own * 2);
            kind = 1;
            return use(in, own);
        }
        return in;
    }

    POBJECT_ATTRIBUTES use(POBJECT_ATTRIBUTES in, size_t length) {
        text[length] = 0;
        name.Buffer = text;
        name.Length = static_cast<USHORT>(length * 2);
        name.MaximumLength = static_cast<USHORT>(length * 2 + 2);
        attributes = *in;
        attributes.ObjectName = &name;
        return &attributes;
    }

    static bool first_time(const wchar_t* s, size_t n) {
        static SRWLOCK lock = SRWLOCK_INIT;
        static unsigned long long seen[1024];
        unsigned long long h = 1469598103934665603ull;
        for (size_t i = 0; i < n; ++i) h = (h ^ low(s[i])) * 1099511628211ull;
        h |= 1;
        bool first = false;
        AcquireSRWLockExclusive(&lock);
        for (unsigned k = 0; k < 1024; ++k) {
            auto& at = seen[(h + k) & 1023];
            if (at == h) break;
            if (!at) {
                at = h;
                first = true;
                break;
            }
        }
        ReleaseSRWLockExclusive(&lock);
        return first;
    }

    void note(NTSTATUS status, POBJECT_ATTRIBUTES asked) {
        if (!kind) return;
        const int asked_n = asked->ObjectName->Length / 2;
        if (kind == 1) {
            if (NT_SUCCESS(status) && g_packs_given.fetch_add(1) == 0)
                say("step 2 OK: our packs.rpf given for %.*ls", asked_n, asked->ObjectName->Buffer);
            else if (!NT_SUCCESS(status))
                say("step 2: our packs.rpf could not be opened: %08lx", status);
            return;
        }
        if (NT_SUCCESS(status)) {
            if (g_cars_opened.fetch_add(1) < 1) say("step 6 OK: %.*ls", asked_n, asked->ObjectName->Buffer);
            return;
        }
        // VISE looks in the cars folder first for many files that only the game has: those are not ours to miss.
        const size_t head = wcslen(g_cars_nt), all = name.Length / 2;
        const wchar_t* rest = text + head;
        const bool car_file = (all > head + 12 && same(rest, L"\\sdk_addons\\", 12)) || (all == head + 14 && same(rest, L"\\resources.tsv", 14)) ||
                              (all == head + 14 && same(rest, L"\\vehicles.lang", 14));
        if (!car_file) {
            g_cars_optional.fetch_add(1);
            return;
        }
        if (first_time(text, all) && g_cars_missing.fetch_add(1) < 40) say("step 6: a file of the cars is missing (%08lx): %ls", status, text + 4);
    }
};

void arm_from_hook();

NTSTATUS NTAPI my_create(PHANDLE h, ACCESS_MASK a, POBJECT_ATTRIBUTES oa, void* io, PLARGE_INTEGER size, ULONG fa, ULONG share,
                         ULONG disposition, ULONG options, PVOID ea, ULONG ea_n) {
    if (!g_entered.load(std::memory_order_relaxed)) arm_from_hook();
    Lead lead;
    const auto status = real_create(h, a, lead.take(oa), io, size, fa, share, disposition, options, ea, ea_n);
    lead.note(status, oa);
    return status;
}
NTSTATUS NTAPI my_open(PHANDLE h, ACCESS_MASK a, POBJECT_ATTRIBUTES oa, void* io, ULONG share, ULONG options) {
    Lead lead;
    const auto status = real_open(h, a, lead.take(oa), io, share, options);
    lead.note(status, oa);
    return status;
}
NTSTATUS NTAPI my_query(POBJECT_ATTRIBUTES oa, void* out) {
    Lead lead;
    const auto status = real_query(lead.take(oa), out);
    lead.note(status, oa);
    return status;
}
NTSTATUS NTAPI my_query_full(POBJECT_ATTRIBUTES oa, void* out) {
    Lead lead;
    const auto status = real_query_full(lead.take(oa), out);
    lead.note(status, oa);
    return status;
}
NTSTATUS NTAPI my_query_name(POBJECT_ATTRIBUTES oa, void* io, void* out, ULONG n, ULONG cls) {
    Lead lead;
    const auto status = real_query_name(lead.take(oa), io, out, n, cls);
    lead.note(status, oa);
    return status;
}
NTSTATUS NTAPI my_protect(HANDLE process, PVOID* at, PSIZE_T size, ULONG protect, PULONG old) {
    const auto status = real_protect(process, at, size, protect, old);
    if (!g_entered.load(std::memory_order_relaxed)) arm_from_hook();
    return status;
}

// A system call stub of ntdll: mov r10,rcx; mov eax,N; test byte [7FFE0308],1; jne +3; syscall; ret; int 2E; ret.
// It holds no address relative to itself, so a copy of it works as "the original".
bool hook_stub(const char* name, void* mine, void** original) {
    auto* at = reinterpret_cast<unsigned char*>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), name));
    if (!at) {
        say("file names: %s is not there", name);
        return false;
    }
    unsigned char* slot = near_slot(reinterpret_cast<uintptr_t>(at));
    unsigned char* copy = near_slot(reinterpret_cast<uintptr_t>(at));
    if (!slot || !copy) return false;
    if (at[0] == 0x4c && at[1] == 0x8b && at[2] == 0xd1 && at[3] == 0xb8 && at[18] == 0x0f && at[19] == 0x05) {
        std::memcpy(copy, at, 24);
    } else if (at[0] == 0xe9) {   // somebody was here first: go on to theirs
        int32_t rel = 0;
        std::memcpy(&rel, at + 1, 4);
        write_jump(copy, at + 5 + rel);
        say("file names: %s is hooked already, chained", name);
    } else {
        char b[80];
        hex(b, at, 16);
        say("file names: %s looks different (%s), left alone", name, b);
        return false;
    }
    FlushInstructionCache(GetCurrentProcess(), copy, 32);
    write_jump(slot, mine);
    *original = copy;
    DWORD old = 0;
    if (!VirtualProtect(at, 16, PAGE_EXECUTE_READWRITE, &old)) return false;
    LONG64 eight;
    std::memcpy(&eight, at, 8);
    auto* bytes = reinterpret_cast<unsigned char*>(&eight);
    const auto rel = static_cast<int32_t>(slot - (at + 5));
    bytes[0] = 0xe9;
    std::memcpy(bytes + 1, &rel, 4);
    InterlockedExchange64(reinterpret_cast<volatile LONG64*>(at), eight);
    VirtualProtect(at, 16, old, &old);
    FlushInstructionCache(GetCurrentProcess(), at, 16);
    return true;
}

// ---------------------------------------------------------------- step 4: the mount
uintptr_t g_base = 0;
using NoteFn = void (*)(int);
NoteFn g_note = nullptr;
using VoidFn = void (*)();
VoidFn g_cookie = nullptr;

void site(const char* what, uintptr_t rva, const char* want, int n) {
    char have[64];
    if (!readable(reinterpret_cast<void*>(g_base + rva), n)) {
        say("  %s game+%llx: not readable", what, static_cast<unsigned long long>(rva));
        return;
    }
    hex(have, reinterpret_cast<void*>(g_base + rva), n);
    say("  %s game+%llx: %s (%s)", what, static_cast<unsigned long long>(rva), have,
        std::memcmp(reinterpret_cast<void*>(g_base + rva), want, n) ? "DIFFERS" : "as the game's file");
}

void survey() {
    say("places VISE's mount uses:");
    site("lock", 0x4b40, "\x41\x57\x41\x56\x56\x57\x55\x53", 8);
    site("unlock", 0x4d9dab0, "\x48\x8b\x01\xff\x49\x10\x75\x2a", 8);
    site("device init", 0x165fa50, "\x56\x48\x83\xec\x20\x48\x89\xce", 8);
    site("device set", 0x28cb210, "\x41\x56\x56\x57\x53\x48\x81\xec", 8);
    site("device mount", 0x1fb2210, "\x56\x57\x53\x48\x83\xec\x20\x44", 8);
    site("table", 0x12c5670, "\x41\x57\x41\x56\x41\x55\x41\x54", 8);
    site("device end", 0x57f6c30, "\x48\x8d\x05\xd9\x5b\xb0\x00\x48", 8);
    site("device find", 0x968480, "\xe9\x0b\x00\x00\x00\xcc\xcc\xcc", 8);
}

// VISE's mount compares the game's lock with its first bytes and declines when a runner put a jump there
// (CNF, LMB: a faster lock of the same layout). The copy of those bytes inside vise-vfs.asi is what gets the
// runner's bytes; the game stays as the runner made it.
void lock_for_vise(HMODULE vfs) {
    const auto* lock = reinterpret_cast<const unsigned char*>(g_base + kLock);
    if (!std::memcmp(lock, kLockOwn, 8)) return;
    const bool jump = lock[0] == 0xe9 || (lock[0] == 0xff && lock[1] == 0x25) || ((lock[0] == 0x48 || lock[0] == 0x49) && (lock[1] & 0xf8) == 0xb8);
    if (!jump) {
        say("step 4: the game's lock looks unknown, VISE's check is left as it is");
        return;
    }
    const auto* base = reinterpret_cast<const unsigned char*>(vfs);
    const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + reinterpret_cast<const IMAGE_DOS_HEADER*>(base)->e_lfanew);
    const auto* sec = IMAGE_FIRST_SECTION(nt);
    int done = 0;
    for (unsigned i = 0; i < nt->FileHeader.NumberOfSections; ++i) {
        const auto* p = base + sec[i].VirtualAddress;
        const size_t size = sec[i].Misc.VirtualSize;
        if (size < 8 || !readable(p, 8)) continue;
        for (size_t k = 0; k + 8 <= size; ++k)
            if (p[k] == 0x41 && !std::memcmp(p + k, kLockOwn, 8)) {
                DWORD old = 0;
                auto* at = const_cast<unsigned char*>(p + k);
                if (!VirtualProtect(at, 8, PAGE_EXECUTE_READWRITE, &old)) continue;
                std::memcpy(at, lock, 8);
                VirtualProtect(at, 8, old, &old);
                FlushInstructionCache(GetCurrentProcess(), at, 8);
                ++done;
            }
    }
    say("step 4: the runner has its own lock; VISE's expectation changed in %d place(s)", done);
}

int call_mount(int (*mount)(uintptr_t), DWORD* fault) {
    __try {
        return mount(g_base);
    } __except (*fault = GetExceptionCode(), EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
}

void report_vise() {
    wchar_t file[kPath + 40];
    _snwprintf_s(file, _TRUNCATE, L"%ls\\car_host_vise.txt", g_dir);
    HANDLE f = CreateFileW(file, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
    if (f == INVALID_HANDLE_VALUE) return;
    static char text[1 << 20];   // the runner may write here too: the end of the file is what counts
    DWORD got = 0;
    LARGE_INTEGER length{};
    if (GetFileSizeEx(f, &length) && length.QuadPart > static_cast<long long>(sizeof text - 1)) {
        LARGE_INTEGER from{};
        from.QuadPart = length.QuadPart - (sizeof text - 1);
        SetFilePointerEx(f, from, nullptr, FILE_BEGIN);
    }
    ReadFile(f, text, sizeof text - 1, &got, nullptr);
    CloseHandle(f);
    text[got] = 0;
    int fragments = 0;
    bool complete = false;
    for (char* line = text; line && *line;) {
        char* end = std::strchr(line, '\n');
        if (end) *end = 0;
        if (std::strstr(line, "VISE_FRAGMENT ")) ++fragments;
        if (std::strstr(line, "VISE_EARLY_FRAGMENTS")) {
            say("VISE says: %s", line);
            complete = std::strstr(line, "complete=1") != nullptr;
        }
        line = end ? end + 1 : nullptr;
    }
    say("VISE registered %d car file(s)", fragments);
    if (complete) g_mount_word = "OK, all car files registered";
    else if (g_mounted) g_mount_word = "folder mounted, car files NOT all registered (see VISE's lines)";
}

void summary(const char* when) {
    say("---- the six steps (%s) ----", when);
    say("1 settings      %s", g_env_ok ? "OK" : "NOT DONE");
    say("2 packs.rpf     %s (given %ld time(s))", g_packs_given ? "OK" : g_packs_refused ? "NOT DONE: the game's file is another one" : "NOT SEEN: the game's packs.rpf was not opened through here", g_packs_given.load());
    say("3 car places    %s", g_models_ok ? "OK, 500" : "NOT DONE");
    say("4 mount         %s", g_mount_word);
    say("5 image size    %s", g_size_ok ? "OK" : "NOT DONE");
    say("6 cars folder   %s (%ld opened, %ld files of the cars missing, %ld other look-ups empty)", !g_cars_opened ? "NOT SEEN" : g_cars_missing ? "FILES MISSING" : "OK",
        g_cars_opened.load(), g_cars_missing.load(), g_cars_optional.load());
}

bool exists(const wchar_t* path, bool folder);

// VISE loads its parts itself, long before the engine's moment (seen: seconds before). The game's own thread waits
// here, so the wait is short, and what is wrong is said in words.
constexpr DWORD kWaitForVise = 5000;

HMODULE vise_vfs_module(HMODULE core) {
    if (HMODULE seen = GetModuleHandleW(L"vise-vfs.asi")) return seen;
    wchar_t dir[kPath], probe[kPath + 40];
    const DWORD n = GetModuleFileNameW(core, dir, kPath);
    if (!n || n >= kPath) return nullptr;
    if (wchar_t* cut = wcsrchr(dir, L'\\')) *cut = 0;
    _snwprintf_s(probe, _TRUNCATE, L"%ls\\profiles\\*.json", dir);
    WIN32_FIND_DATAW found{};
    const HANDLE h = FindFirstFileW(probe, &found);
    const bool profiles = h != INVALID_HANDLE_VALUE;
    if (profiles) FindClose(h);
    // Without its profiles VISE knows no game and loads nothing ("known builds: none" in vise.log).
    const ULONGLONG from = GetTickCount64(), until = from + (profiles ? kWaitForVise : 500);
    HMODULE seen = nullptr;
    while (!(seen = GetModuleHandleW(L"vise-vfs.asi")) && GetTickCount64() < until) Sleep(5);
    if (seen) {
        say("step 4: waited %llu ms for VISE", GetTickCount64() - from);
        return seen;
    }
    _snwprintf_s(probe, _TRUNCATE, L"%ls\\plugins\\vise-vfs.asi", dir);
    if (!profiles)
        g_mount_word = "NOT DONE: VISE has no game profiles (folder \"profiles\" beside vise_core.dll). Install VISE again (Tequila: Mods, Installed, VISE off and on)";
    else if (!exists(probe, false))
        g_mount_word = "NOT DONE: plugins\\vise-vfs.asi is missing. Install VISE again (Tequila: Mods, Installed, VISE off and on)";
    else
        g_mount_word = "NOT DONE: VISE had not loaded vise-vfs.asi when the game needed it. Look into vise.log beside vise_core.dll";
    say("step 4: %s", g_mount_word);
    say("step 4: VISE is in %ls", dir);
    return nullptr;
}

void mount_now() {
    survey();
    const HMODULE core = GetModuleHandleW(L"vise_core.dll");
    if (!core) {
        g_mount_word = "NOT DONE: VISE is not loaded. Install it and switch it on (Tequila: Mods, Installed, VISE)";
        say("step 4: %s", g_mount_word);
        return;
    }
    const HMODULE seen = vise_vfs_module(core);
    if (!seen) return;
    wchar_t where[kPath];
    const DWORD n = GetModuleFileNameW(seen, where, kPath);
    HMODULE vfs = n && n < kPath ? LoadLibraryW(where) : nullptr;   // waits until its start has finished
    const auto mount = vfs ? reinterpret_cast<int (*)(uintptr_t)>(GetProcAddress(vfs, "vise_vfs_private_mount_1021")) : nullptr;
    if (!mount) {
        g_mount_word = "NOT DONE: this VISE is too old (vise-vfs.asi has no startup mount; 1.2.2 and 1.2.6 have it)";
        say("step 4: %s (%ls)", g_mount_word, where);
        return;
    }
    say("step 4: %ls", where);
    lock_for_vise(vfs);
    DWORD fault = 0;
    const int r = call_mount(mount, &fault);
    if (r == 1) {
        g_mounted = true;
        g_mount_word = "folder mounted";
    } else if (r == -1) {
        g_mount_word = "NOT DONE: the mount crashed (caught)";
        say("step 4: exception %08lx", fault);
    } else {
        g_mount_word = "NOT DONE: VISE declined (see the places above)";
    }
    say("step 4: vise_vfs_private_mount_1021 returned %d", r);
    report_vise();
}

// The engine's own moment: the first new phase while it changes to state 2 and nothing else is pending,
// reached from Game_Main through Game_RunFrameDefault (as VISE's adapter for LMB and Tequila does it).
void phase_detour(int phase) {
    if (!g_tried.load(std::memory_order_relaxed)) {
        const auto* state = reinterpret_cast<const short*>(g_base + kState);
        const auto* sp = reinterpret_cast<const uintptr_t*>(_AddressOfReturnAddress());
        if (state[0] == 2 && state[1] == 2 && state[2] == -1 && phase != *reinterpret_cast<const int*>(g_base + kPhaseLast)) {
            const auto a = sp[0] - g_base, b = sp[8] - g_base;
            const bool near_chain = a == 0x53ebff6 && (b == 0x53ebf3a || b == 0x53ebf66);
            static int noted = 0;
            if (noted++ < 4)
                say("step 4: state 2 reached, phase %d, chain %llx %llx %llx %llx", phase, static_cast<unsigned long long>(a),
                    static_cast<unsigned long long>(b), static_cast<unsigned long long>(sp[18] - g_base), static_cast<unsigned long long>(sp[24] - g_base));
            if (near_chain && sp[18] - g_base == 0x661f0) {
                if (!g_tried.exchange(true)) {
                    mount_now();
                    if (!g_mounted) say("the cars are NOT in the game this time: do not load a save that has them on your own cars");
                    summary("right after the mount");
                }
            }
        }
    }
    g_note(phase);
}

// ---------------------------------------------------------------- at the game's entry (its first thread, before its own code)
void original_size() {
    auto* nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(g_base + reinterpret_cast<const IMAGE_DOS_HEADER*>(g_base)->e_lfanew);
    auto& size = nt->OptionalHeader.SizeOfImage;
    const DWORD had = size;
    if (size > kImageSize) {
        DWORD old = 0;
        if (VirtualProtect(&size, sizeof size, PAGE_READWRITE, &old)) {
            size = kImageSize;
            VirtualProtect(&size, sizeof size, old, &old);
        }
    }
    g_size_ok = size == kImageSize;
    say("step 5 %s: image size %lx%s", g_size_ok ? "OK" : "NOT DONE", size, had != size ? " (put back)" : "");
}

DWORD WINAPI watch(void*) {
    Sleep(90000);
    summary("90 s after the game started");
    if (!g_tried) {
        const auto* state = reinterpret_cast<const short*>(g_base + kState);
        say("step 4: its moment has not come; the game's state is %d %d %d", state[0], state[1], state[2]);
    }
    for (int i = 0; i < 20; ++i) {
        Sleep(60000);
        static long told = 0;
        if (g_cars_missing != told) {
            told = g_cars_missing;
            say("cars folder: %ld files of the cars missing", told);
        }
    }
    return 0;
}

// CNF only: what has to run before the game's first instruction. cnf-early.dll lies beside this DLL there
// (Wardrobe Studio's archives must be in place before the game opens common.rpf); elsewhere it is absent.
void early_mods() {
    wchar_t path[kPath + 32];
    _snwprintf_s(path, _TRUNCATE, L"%ls\\cnf-early.dll", g_dir);
    if (GetFileAttributesW(path) == INVALID_FILE_ATTRIBUTES) return;
    const HMODULE m = LoadLibraryW(path);
    const auto run = m ? reinterpret_cast<void (*)()>(GetProcAddress(m, "cnf_early")) : nullptr;
    if (run) run();
    say("early mods: %s", run ? "cnf-early.dll ran (mods/cnf-early.log)" : "cnf-early.dll could not be used");
}

// CNF only: truekeys 0.7.1 (keyboard and mouse) lies beside this DLL as avrt.dll. It waits at the same entry point and
// only takes it while the bytes are the game's own, so beside us it would never start: we call its start ourselves, as
// its own entry code does (crates/runtime/src/cnf.rs, on_entry). CNF_NO_TRUEKEYS (any value) keeps it off.
void start_truekeys() {
    wchar_t path[kPath + 32], off[4];
    _snwprintf_s(path, _TRUNCATE, L"%ls\\avrt.dll", g_dir);
    if (GetFileAttributesW(path) == INVALID_FILE_ATTRIBUTES) return;
    if (GetEnvironmentVariableW(L"CNF_NO_TRUEKEYS", off, 4)) return say("truekeys: switched off (CNF_NO_TRUEKEYS)");
    const HMODULE m = LoadLibraryW(path);
    const auto run = m ? reinterpret_cast<void (*)(uintptr_t)>(GetProcAddress(m, "truekeys_start")) : nullptr;
    auto* dir = m ? reinterpret_cast<volatile uint32_t*>(GetProcAddress(m, "TRUEKEYS_IMPORT_DIR")) : nullptr;
    if (!run || !dir) return say("truekeys: avrt.dll beside us is not truekeys' file for CNF");
    __try {
        dir[0] = 0x06791ab4;        // the game's import directory as in its file (1.0.2.1)
        dir[1] = 0x564;
        run(g_base);
        say("truekeys: started (its own files: truekeys-status.txt, truekeys.log)");
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        say("truekeys: failed with exception %08lx", GetExceptionCode());
    }
}

void on_start() {
    g_entered = true;
    say("the game's first thread is at its entry (image %llx)", static_cast<unsigned long long>(g_base));
    say("VISE now: vise_core %s, vise-vfs %s", GetModuleHandleW(L"vise_core.dll") ? "loaded" : "not loaded", GetModuleHandleW(L"vise-vfs.asi") ? "loaded" : "not yet");
    __try {
        g_models_ok = more_models::apply(g_base);
        say("step 3 %s", g_models_ok ? "OK: room for 500 car models" : "NOT DONE");
        original_size();
        early_mods();
        start_truekeys();
        uintptr_t old = 0;
        g_note = reinterpret_cast<NoteFn>(g_base + kPhaseNote);
        g_phase_hooked = retarget(g_base + kPhaseCall, g_base + kPhaseNote, reinterpret_cast<const void*>(&phase_detour), &old);
        if (g_phase_hooked) say("step 4: waiting for the engine's moment (call at game+%llx redirected)", static_cast<unsigned long long>(kPhaseCall));
        else {
            g_mount_word = "NOT DONE: the place of the moment looks different";
            say("step 4: %s", g_mount_word);
            site("moment", kPhaseCall, "\xe8\xca\x00\x00\x00", 5);
        }
        site("lock", 0x4b40, "\x41\x57\x41\x56\x56\x57\x55\x53", 8);
        CloseHandle(CreateThread(nullptr, 0, watch, nullptr, 0, nullptr));
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        say("a step at the entry failed with exception %08lx", GetExceptionCode());
    }
    g_cookie();
}

bool arm(uintptr_t base) {
    // entry: 48 83 ec 28 | e8 0b 00 00 00 | 48 83 c4 28
    static const unsigned char before[4] = {0x48, 0x83, 0xec, 0x28}, call[5] = {0xe8, 0x0b, 0, 0, 0}, after[4] = {0x48, 0x83, 0xc4, 0x28};
    const auto* p = reinterpret_cast<const unsigned char*>(base + kEntry);
    if (readable(p, 16) && p[0] == 0xff && p[1] == 0x25 && !*reinterpret_cast<const int*>(p + 2)) {     // truekeys was here first: its jump out, start_truekeys() starts it
        HMODULE who = nullptr;
        const auto to = *reinterpret_cast<void* const*>(p + 6);
        DWORD was = 0;
        static const unsigned char stock[14] = {0x48, 0x83, 0xec, 0x28, 0xe8, 0x0b, 0, 0, 0, 0x48, 0x83, 0xc4, 0x28, 0xe9};
        if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, static_cast<LPCWSTR>(to), &who)
            && GetProcAddress(who, "truekeys_start") && VirtualProtect(reinterpret_cast<void*>(base + kEntry), 14, PAGE_EXECUTE_READWRITE, &was)) {
            std::memcpy(reinterpret_cast<void*>(base + kEntry), stock, 14);
            VirtualProtect(reinterpret_cast<void*>(base + kEntry), 14, was, &was);
            FlushInstructionCache(GetCurrentProcess(), p, 14);
            say("truekeys had taken the entry first: put back, we start it");
        }
    }
    if (!readable(p, 16) || std::memcmp(p + 4, call, 5) || std::memcmp(p + 9, after, 4)) return false;
    if (std::memcmp(p, before, 4)) say("note: something else sits at the game's entry too");
    g_base = base;
    uintptr_t old = 0;
    g_cookie = reinterpret_cast<VoidFn>(base + kEntry + 0x14);
    if (!retarget(base + kEntry + 4, base + kEntry + 0x14, reinterpret_cast<const void*>(&on_start), &old)) return false;
    say("the game is mapped at %llx, its entry is marked", static_cast<unsigned long long>(base));
    return true;
}

void arm_from_hook() {
    // Marked already: until the game is at its entry, only a jump written over the mark needs another look. truekeys
    // writes one when its own VirtualProtect for it is the call we marked on; the one it makes afterwards lands here.
    if (g_armed && *reinterpret_cast<const unsigned char*>(g_base + kEntry) != 0xff) return;
    static std::atomic<bool> busy{false};
    if (busy.exchange(true)) return;
    const auto last = GetLastError();
    uintptr_t base = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
    if (!is_game(base)) base = is_game(0x140000000ull) ? 0x140000000ull : 0;
    if (base && arm(base)) g_armed = true;
    SetLastError(last);
    busy = false;
}

// ---------------------------------------------------------------- start
bool exists(const wchar_t* path, bool folder) {
    const DWORD a = GetFileAttributesW(path);
    return a != INVALID_FILE_ATTRIBUTES && (((a & FILE_ATTRIBUTE_DIRECTORY) != 0) == folder);
}

void value(const wchar_t* ini, const wchar_t* key, wchar_t* out, DWORD size) {
    GetPrivateProfileStringW(L"car_host", key, L"", out, size, ini);
    wchar_t wide[kPath * 2];
    const DWORD n = ExpandEnvironmentStringsW(out, wide, static_cast<DWORD>(sizeof wide / sizeof wide[0]));
    if (n && n <= size) wcscpy_s(out, size, wide);
    size_t k = wcslen(out);
    while (k && (out[k - 1] == L'\\' || out[k - 1] == L'/' || out[k - 1] == L' ')) out[--k] = 0;
    for (wchar_t* p = out; *p; ++p)
        if (*p == L'/') *p = L'\\';
}

// A path of car_host.ini may be written from the DLL's folder ("..\car-bodies\packs.rpf").
void full(wchar_t* path) {
    if (!path[0]) return;
    wchar_t joined[kPath * 2], out[kPath];
    const bool rooted = path[1] == L':' || (path[0] == L'\\' && path[1] == L'\\');
    _snwprintf_s(joined, _TRUNCATE, rooted ? L"%.0ls%ls" : L"%ls\\%ls", g_dir, path);
    const DWORD n = GetFullPathNameW(joined, kPath, out, nullptr);
    if (n && n < kPath) wcscpy_s(path, kPath, out);
}

void find_bodies(wchar_t* out) {
    static const wchar_t* const where[] = {L"car-bodies", L"..\\car-bodies", L"..\\native\\car-bodies"};
    for (const auto* w : where) {
        wchar_t folder[kPath], probe[kPath + 40];
        wcscpy_s(folder, w);
        full(folder);
        _snwprintf_s(probe, _TRUNCATE, L"%ls\\startup.env", folder);
        bool there = exists(probe, false);
        _snwprintf_s(probe, _TRUNCATE, L"%ls\\packs.rpf", folder);
        if (there || exists(probe, false)) {
            wcscpy_s(out, kPath, folder);
            return;
        }
    }
}

// car-bodies/startup.env (UTF-8, NAME=value; %BIN% = the folder that holds car-bodies) fills what car_host.ini left open.
void read_startup(const wchar_t* bodies, wchar_t* original, size_t original_room) {
    wchar_t file[kPath + 40], bin[kPath];
    _snwprintf_s(file, _TRUNCATE, L"%ls\\startup.env", bodies);
    wcscpy_s(bin, bodies);
    if (wchar_t* cut = wcsrchr(bin, L'\\')) *cut = 0;
    HANDLE f = CreateFileW(file, GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    if (f == INVALID_HANDLE_VALUE) return;
    static char text[8192];
    DWORD got = 0;
    ReadFile(f, text, sizeof text - 1, &got, nullptr);
    CloseHandle(f);
    text[got] = 0;
    for (char* line = text; line && *line;) {
        char* end = std::strchr(line, '\n');
        if (end) *end = 0;
        if (!std::strncmp(line, "\xef\xbb\xbf", 3)) line += 3;
        char* eq = std::strchr(line, '=');
        if (eq && line[0] != '#') {
            *eq = 0;
            wchar_t raw[kPath], v[kPath];
            if (!MultiByteToWideChar(CP_UTF8, 0, eq + 1, -1, raw, kPath)) raw[0] = 0;
            size_t n = wcslen(raw);
            while (n && (raw[n - 1] == L'\r' || raw[n - 1] == L' ')) raw[--n] = 0;
            if (!wcsncmp(raw, L"%BIN%", 5)) _snwprintf_s(v, _TRUNCATE, L"%ls%ls", bin, raw + 5);
            else wcscpy_s(v, raw);
            if (!std::strcmp(line, "VEHICLE_FORGE_STARTUP_ARCHIVE") && !g_packs[0]) wcscpy_s(g_packs, v);
            if (!std::strcmp(line, "VEHICLE_FORGE_STARTUP_ORIGINAL") && !original[0]) wcsncpy_s(original, original_room, v, _TRUNCATE);
            if (!std::strcmp(line, "VISE_STARTUP_RESOURCES") && !g_cars[0]) {
                wcscpy_s(g_cars, v);
                if (wchar_t* cut = wcsrchr(g_cars, L'\\')) *cut = 0;
            }
        }
        line = end ? end + 1 : nullptr;
    }
}

void begin(HMODULE self) {
    g_start = GetTickCount64();
    wchar_t me[kPath];
    if (!GetModuleFileNameW(self, me, kPath)) return;
    wcscpy_s(g_dir, me);
    wchar_t* cut = wcsrchr(g_dir, L'\\');
    if (!cut) return;
    *cut = 0;
    wchar_t file[kPath + 40], exe[kPath];
    _snwprintf_s(file, _TRUNCATE, L"%ls\\car_host.log", g_dir);
    g_log = CreateFileW(file, GENERIC_WRITE, FILE_SHARE_READ, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    GetModuleFileNameW(nullptr, exe, kPath);
    SYSTEMTIME t{};
    GetLocalTime(&t);
    say("car_host built " __DATE__ " " __TIME__ "; %04u-%02u-%02u %02u:%02u:%02u", t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond);
    say("loaded as %ls into %ls", me, exe);

    wchar_t bodies[kPath] = L"", original[80] = L"", flag[8] = L"";
    _snwprintf_s(file, _TRUNCATE, L"%ls\\car_host.ini", g_dir);
    if (exists(file, false)) {
        value(file, L"cars", g_cars, kPath);
        value(file, L"packs", g_packs, kPath);
        value(file, L"original", original, 80);
        value(file, L"capture", flag, 8);
        wchar_t off[8];
        value(file, L"off", off, 8);
        if (off[0] == L'1') {
            say("turned off in car_host.ini: nothing is done");
            return;
        }
        full(g_cars);
        full(g_packs);
    }
    g_capture = flag[0] != L'0';
    if (GetEnvironmentVariableW(L"CAR_HOST_OFF", nullptr, 0)) {
        say("turned off: nothing is done");
        return;
    }
    if (GetEnvironmentVariableW(L"VISE_NOTIFY_ONLY", nullptr, 0) || GetEnvironmentVariableW(L"VISE_PRIVATE_STARTUP_ADDONS", nullptr, 0)) {
        say("this runner brings the cars itself (its start settings are there): standing aside");
        return;
    }
    find_bodies(bodies);
    if (bodies[0]) read_startup(bodies, original, 80);
    if (bodies[0] && !g_cars[0]) _snwprintf_s(g_cars, _TRUNCATE, L"%ls\\vise_addons", bodies);
    if (bodies[0] && !g_packs[0]) _snwprintf_s(g_packs, _TRUNCATE, L"%ls\\packs.rpf", bodies);
    if (!g_cars[0]) {
        say("no cars: neither car_host.ini nor a folder car-bodies near %ls: nothing is done", g_dir);
        return;
    }
    swscanf_s(original, L"%llu:%llu", &g_want_size, &g_want_time);
    wchar_t labels[kPath + 24], list[kPath + 24];
    _snwprintf_s(labels, _TRUNCATE, L"%ls\\vehicles.lang", g_cars);
    _snwprintf_s(list, _TRUNCATE, L"%ls\\resources.tsv", g_cars);
    if (!g_cars[0] || !exists(list, false)) {
        say("cars folder has no resources.tsv (%ls): nothing is done", g_cars);
        return;
    }
    if (!g_packs[0] || !exists(g_packs, false)) {
        say("our packs.rpf is missing (%ls): nothing is done", g_packs);
        return;
    }
    _snwprintf_s(g_cars_nt, _TRUNCATE, L"\\??\\%ls", g_cars);
    _snwprintf_s(g_packs_nt, _TRUNCATE, L"\\??\\%ls", g_packs);
    say("cars folder %ls", g_cars);
    say("our packs   %ls", g_packs);

    g_env_ok = SetEnvironmentVariableW(L"VISE_PRIVATE_EARLY_FRAGMENTS", L"1") && SetEnvironmentVariableW(L"VISE_PRIVATE_EARLY_INFO", L"1") &&
               SetEnvironmentVariableW(L"VISE_STARTUP_RESOURCES", list) && SetEnvironmentVariableW(L"VISE_VEHICLE_LABELS", labels);
    say("step 1 %s", g_env_ok ? "OK: VISE's start settings are set" : "NOT DONE");

    // VISE's mount reports on stderr, which a window program does not have: into a file, read after the mount.
    // Its modules take the handle when they load, which is later than this.
    if (g_capture) {
        wchar_t err[kPath + 40];
        _snwprintf_s(err, _TRUNCATE, L"%ls\\car_host_vise.txt", g_dir);
        HANDLE h = CreateFileW(err, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (h != INVALID_HANDLE_VALUE) SetStdHandle(STD_ERROR_HANDLE, h);
    }

    HMODULE keep = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<LPCWSTR>(&begin), &keep);

    const bool open_ok = hook_stub("NtOpenFile", reinterpret_cast<void*>(&my_open), reinterpret_cast<void**>(&real_open));
    const bool full_ok = hook_stub("NtQueryFullAttributesFile", reinterpret_cast<void*>(&my_query_full), reinterpret_cast<void**>(&real_query_full));
    const bool attr_ok = hook_stub("NtQueryAttributesFile", reinterpret_cast<void*>(&my_query), reinterpret_cast<void**>(&real_query));
    if (GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "NtQueryInformationByName"))
        hook_stub("NtQueryInformationByName", reinterpret_cast<void*>(&my_query_name), reinterpret_cast<void**>(&real_query_name));
    const bool create_ok = hook_stub("NtCreateFile", reinterpret_cast<void*>(&my_create), reinterpret_cast<void**>(&real_create));
    say("file names are watched: %s", open_ok && full_ok && attr_ok && create_ok ? "all" : "NOT all, see above");

    // LMB and Tequila: the game is the program itself. CNF maps it later; the hook on page protection sees that.
    const auto exe_base = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
    if (is_game(exe_base) && arm(exe_base)) g_armed = true;
    if (!g_armed) hook_stub("NtProtectVirtualMemory", reinterpret_cast<void*>(&my_protect), reinterpret_cast<void**>(&real_protect));
}

}  // namespace

BOOL WINAPI DllMain(HINSTANCE self, DWORD why, LPVOID) {
    if (why == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(self);
        begin(self);
    }
    return TRUE;
}

// ---------------------------------------------------------------- as DWrite.dll: its one function, passed on to Windows'
extern "C" HRESULT WINAPI car_host_dwrite(int type, const void* iid, void** factory) {
    using Fn = HRESULT(WINAPI*)(int, const void*, void**);
    static std::atomic<Fn> real{nullptr};
    Fn f = real.load();
    if (!f) {
        wchar_t path[MAX_PATH + 16];
        const UINT n = GetSystemDirectoryW(path, MAX_PATH);
        if (!n || n >= MAX_PATH) return E_FAIL;
        wcscat_s(path, L"\\DWrite.dll");
        const HMODULE m = LoadLibraryW(path);
        f = m ? reinterpret_cast<Fn>(GetProcAddress(m, "DWriteCreateFactory")) : nullptr;
        if (!f) return E_FAIL;
        real = f;
    }
    return f(type, iid, factory);
}
#pragma comment(linker, "/export:DWriteCreateFactory=car_host_dwrite")
