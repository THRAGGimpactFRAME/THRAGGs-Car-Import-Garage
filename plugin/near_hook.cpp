// From VISE (letilav0/VISE, core/src/near_hook.cpp), MIT licence. Changed for RealCarBodies: context == nullptr leaves rdx alone, so functions with up to four arguments can be hooked.
#include "near_hook.hpp"

#include <algorithm>
#include <cstring>
#include <limits>
#include <string_view>

// VISE_NEAR_HOOK_WIN64 comes from near_hook.hpp.
#if VISE_NEAR_HOOK_WIN64
#  ifndef WIN32_LEAN_AND_MEAN
#    define WIN32_LEAN_AND_MEAN
#  endif
#  ifndef NOMINMAX
#    define NOMINMAX
#  endif
#  include <windows.h>
#endif

namespace vise::core {
namespace {

void set_error(std::string* out_error, std::string_view message)
{
    if (out_error != nullptr)
        out_error->assign(message);
}

#if VISE_NEAR_HOOK_WIN64

constexpr std::size_t block_size = 4096u;
constexpr std::size_t stub_offset = 0u;
constexpr std::size_t trampoline_offset = 32u;
// A little under 2 GB either way, so every byte of the block is in rel32 range.
constexpr std::uintptr_t near_range = 0x7FF00000u;

void write_abs_jmp64(uint8_t* dst, std::uintptr_t address) noexcept
{
    // FF 25 00 00 00 00 <u64> : jmp qword ptr [rip + 0]
    dst[0] = 0xFFu;
    dst[1] = 0x25u;
    dst[2] = 0x00u;
    dst[3] = 0x00u;
    dst[4] = 0x00u;
    dst[5] = 0x00u;
    const uint64_t addr64 = static_cast<uint64_t>(address);
    std::memcpy(dst + 6u, &addr64, sizeof(addr64));
}

std::uintptr_t align_down(std::uintptr_t v, std::uintptr_t a) noexcept
{
    return v - (v % a);
}

bool align_up_checked(std::uintptr_t v, std::uintptr_t a, std::uintptr_t& out) noexcept
{
    const std::uintptr_t rem = v % a;
    if (rem == 0u) {
        out = v;
        return true;
    }
    const std::uintptr_t add = a - rem;
    if (v > std::numeric_limits<std::uintptr_t>::max() - add)
        return false;
    out = v + add;
    return true;
}

// Where the last stub went, or what search_below() said. The next search starts there: a VirtualQuery inside the game's own image takes a millisecond
// and more (it counts the whole region), and below the last stub the image has been passed already.
std::atomic<std::uintptr_t> g_last_block{0u};

void* try_alloc_at(std::uintptr_t addr) noexcept
{
    MEMORY_BASIC_INFORMATION mbi{};
    if (VirtualQuery(reinterpret_cast<void*>(addr), &mbi, sizeof(mbi)) == 0)
        return nullptr;
    if (mbi.State != MEM_FREE || mbi.RegionSize < block_size)
        return nullptr;
    return VirtualAlloc(reinterpret_cast<void*>(addr), block_size, MEM_RESERVE | MEM_COMMIT,
                        PAGE_READWRITE);
}

// Allocates block_size bytes within near_range of `target`: first below it,
// nearest first, then above it.
void* alloc_near(std::uintptr_t target) noexcept
{
    SYSTEM_INFO si{};
    GetSystemInfo(&si);
    const std::uintptr_t gran = std::max<std::uintptr_t>(si.dwAllocationGranularity, 4096u);
    const auto app_min = reinterpret_cast<std::uintptr_t>(si.lpMinimumApplicationAddress);
    const auto app_max = reinterpret_cast<std::uintptr_t>(si.lpMaximumApplicationAddress);
    std::uintptr_t min_aligned = 0u;
    if (!align_up_checked(app_min, gran, min_aligned))
        return nullptr;
    const std::uintptr_t lo =
        std::max<std::uintptr_t>(target > near_range ? target - near_range : 0u, min_aligned);
    const std::uintptr_t max_near =
        target <= std::numeric_limits<std::uintptr_t>::max() - near_range
            ? target + near_range
            : std::numeric_limits<std::uintptr_t>::max();
    const std::uintptr_t hi = std::min<std::uintptr_t>(max_near, app_max);

    std::uintptr_t addr = align_down(target, gran);
    if (const std::uintptr_t last = g_last_block.load(std::memory_order_relaxed); last > lo && last < addr)
        addr = last;
    while (addr >= lo && addr - lo >= gran) {
        addr -= gran;
        MEMORY_BASIC_INFORMATION mbi{};
        if (VirtualQuery(reinterpret_cast<void*>(addr), &mbi, sizeof(mbi)) == 0)
            break;
        if (mbi.State == MEM_FREE) {
            if (void* p = try_alloc_at(addr))
                return p;
        } else {
            // Skip the rest of this allocation in one step.
            const auto alloc_base = reinterpret_cast<std::uintptr_t>(mbi.AllocationBase);
            std::uintptr_t next_addr = 0u;
            if (alloc_base != 0u && alloc_base < addr &&
                align_up_checked(alloc_base, gran, next_addr) && next_addr <= addr)
                addr = next_addr;
        }
    }

    if (!align_up_checked(target, gran, addr))
        return nullptr;
    while (hi >= block_size && addr <= hi - block_size) {
        MEMORY_BASIC_INFORMATION mbi{};
        if (VirtualQuery(reinterpret_cast<void*>(addr), &mbi, sizeof(mbi)) == 0)
            break;
        if (mbi.State == MEM_FREE) {
            if (void* p = try_alloc_at(addr))
                return p;
            if (addr > std::numeric_limits<std::uintptr_t>::max() - gran)
                break;
            addr += gran;
        } else {
            const auto base_addr = reinterpret_cast<std::uintptr_t>(mbi.BaseAddress);
            if (mbi.RegionSize > std::numeric_limits<std::uintptr_t>::max() - base_addr)
                break;
            const std::uintptr_t region_end = base_addr + mbi.RegionSize;
            std::uintptr_t next_region = 0u;
            if (!align_up_checked(region_end, gran, next_region))
                break;
            if (addr > std::numeric_limits<std::uintptr_t>::max() - gran)
                break;
            addr = std::max(next_region, addr + gran);
        }
    }
    return nullptr;
}

// Replaces the 8-byte aligned word at `word_addr` if it still holds `expected`.
bool swap_code_word(std::uintptr_t word_addr, uint64_t expected, uint64_t desired) noexcept
{
    DWORD old_prot = 0;
    if (!VirtualProtect(reinterpret_cast<void*>(word_addr), 8u, PAGE_EXECUTE_READWRITE, &old_prot))
        return false;
    const auto prior = static_cast<uint64_t>(InterlockedCompareExchange64(
        reinterpret_cast<volatile LONG64*>(word_addr), static_cast<LONG64>(desired),
        static_cast<LONG64>(expected)));
    DWORD restore_prot = 0;
    (void)VirtualProtect(reinterpret_cast<void*>(word_addr), 8u, old_prot, &restore_prot);
    (void)FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(word_addr), 8u);
    return prior == expected;
}

// The aligned 8-byte word at `word_addr`, read in one access.
uint64_t read_code_word(std::uintptr_t word_addr) noexcept
{
    return *reinterpret_cast<const volatile uint64_t*>(word_addr);
}

// This process's threads, oldest first, with the rights a patch needs. One patch at a time uses it (g_patching). Kept: a later
// patch only asks for the threads made since. Nothing here allocates, so it can also run while the other threads are stopped.
constexpr std::size_t thread_room = 2048u;
constexpr DWORD thread_rights = SYNCHRONIZE | THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_QUERY_LIMITED_INFORMATION;
SRWLOCK g_patching = SRWLOCK_INIT;
HANDLE g_thread[thread_room];
DWORD g_thread_id[thread_room];
std::size_t g_thread_n = 0;
HANDLE g_stopped[thread_room];
std::uintptr_t g_at[thread_room]; // where each stopped thread stands; unknown_place when that can't be read
constexpr std::uintptr_t unknown_place = ~std::uintptr_t{0};
NearHook::Stats g_stats; // under g_patching

using NextThread = LONG(NTAPI*)(HANDLE, HANDLE, ACCESS_MASK, ULONG, ULONG, PHANDLE);

// Adds the threads made since the last time. false: the list is not complete.
bool list_new_threads() noexcept
{
    static const auto next = reinterpret_cast<NextThread>(
        reinterpret_cast<void*>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "NtGetNextThread")));
    if (next == nullptr)
        return false;
    constexpr LONG no_more = static_cast<LONG>(0x8000001Au); // STATUS_NO_MORE_ENTRIES
    HANDLE cursor = g_thread_n != 0u ? g_thread[g_thread_n - 1u] : nullptr;
    HANDLE passed = nullptr; // an ended thread that is only the place to go on from
    bool complete = false;
    for (;;) {
        HANDLE seen = nullptr;
        const LONG status = next(GetCurrentProcess(), cursor, SYNCHRONIZE | THREAD_QUERY_LIMITED_INFORMATION, 0, 0, &seen);
        if (passed != nullptr) {
            (void)CloseHandle(passed);
            passed = nullptr;
        }
        if (status < 0) {
            complete = status == no_more;
            break;
        }
        const DWORD id = GetThreadId(seen);
        const HANDLE thread = id != 0u ? OpenThread(thread_rights, FALSE, id) : nullptr;
        if (thread != nullptr) {
            (void)CloseHandle(seen);
            if (g_thread_n == thread_room) {
                (void)CloseHandle(thread);
                break;
            }
            g_thread[g_thread_n] = thread;
            g_thread_id[g_thread_n++] = id;
            cursor = thread;
        } else if (WaitForSingleObject(seen, 0) == WAIT_OBJECT_0) {
            cursor = passed = seen;
        } else {
            (void)CloseHandle(seen); // a live thread that can't be opened: it could not be stopped
            break;
        }
    }
    return complete;
}

// A DLL that goes (the probes of the test build) gives its thread handles back.
struct ThreadsForgotten {
    ~ThreadsForgotten()
    {
        while (g_thread_n != 0u)
            (void)CloseHandle(g_thread[--g_thread_n]);
    }
} g_threads_forgotten;

// Ended threads leave the list, so it does not fill up. The last one stays: the next listing goes on from it.
void forget_ended() noexcept
{
    std::size_t kept = 0u;
    for (std::size_t i = 0; i < g_thread_n; ++i) {
        if (i + 1u < g_thread_n && WaitForSingleObject(g_thread[i], 0) == WAIT_OBJECT_0) {
            (void)CloseHandle(g_thread[i]);
            continue;
        }
        g_thread[kept] = g_thread[i];
        g_thread_id[kept++] = g_thread_id[i];
    }
    g_thread_n = kept;
}

double now_ms() noexcept
{
    LARGE_INTEGER f{}, t{};
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&t);
    return 1000.0 * static_cast<double>(t.QuadPart) / static_cast<double>(f.QuadPart);
}

// Every other thread of the process, suspended while this lives, as Detours
// does around a patch: a thread stopped inside the bytes about to change would
// resume in the middle of the new jump. Nothing is allocated while threads are
// suspended (the handles live in fixed arrays). The caller holds g_patching.
class OtherThreadsSuspended {
public:
    OtherThreadsSuspended() noexcept = default;
    ~OtherThreadsSuspended() noexcept { resume(); }
    OtherThreadsSuspended(const OtherThreadsSuspended&) = delete;
    OtherThreadsSuspended& operator=(const OtherThreadsSuspended&) = delete;

    // false: a thread could not be listed or suspended; none is left suspended.
    bool suspend() noexcept
    {
        forget_ended();
        if (!list_new_threads())
            return false;
        const DWORD self = GetCurrentThreadId();
        since_ = now_ms();
        std::size_t from = 0u;
        // Again until no thread was made while the ones before were being stopped.
        while (from < g_thread_n) {
            const std::size_t first = count_;
            for (; from < g_thread_n; ++from) {
                const HANDLE thread = g_thread[from];
                if (g_thread_id[from] == self)
                    continue;
                if (SuspendThread(thread) != static_cast<DWORD>(-1)) {
                    g_stopped[count_++] = thread;
                } else if (WaitForSingleObject(thread, 0) != WAIT_OBJECT_0) { // ended ones are left alone
                    resume();
                    return false;
                }
            }
            // GetThreadContext also waits for the suspension to take effect. A
            // thread whose place can't be read counts as inside, unless it has exited.
            for (std::size_t i = first; i < count_; ++i) {
                CONTEXT context{};
                context.ContextFlags = CONTEXT_CONTROL;
                if (GetThreadContext(g_stopped[i], &context))
                    g_at[i] = static_cast<std::uintptr_t>(context.Rip);
                else
                    g_at[i] = WaitForSingleObject(g_stopped[i], 0) == WAIT_OBJECT_0 ? 0u : unknown_place;
            }
            if (!list_new_threads()) {
                resume();
                return false;
            }
        }
        return true;
    }

    // Whether a suspended thread's next instruction lies in (lo, hi): inside
    // the bytes about to change, past their first.
    bool any_inside(std::uintptr_t lo, std::uintptr_t hi) const noexcept
    {
        for (std::size_t i = 0; i < count_; ++i)
            if (g_at[i] == unknown_place || (g_at[i] > lo && g_at[i] < hi))
                return true;
        return false;
    }

    void resume() noexcept
    {
        if (count_ == 0u)
            return;
        for (std::size_t i = 0; i < count_; ++i)
            (void)ResumeThread(g_stopped[i]);
        const double ms = now_ms() - since_;
        ++g_stats.stops;
        g_stats.threads = static_cast<unsigned>(count_);
        g_stats.stopped_ms += ms;
        g_stats.longest_ms = std::max(g_stats.longest_ms, ms);
        count_ = 0;
    }

private:
    std::size_t count_ = 0;
    double since_ = 0.0;
};

// Install attempts while a thread stays inside the bytes to patch, 1 ms apart.
constexpr int patch_attempts = 50;

#endif // VISE_NEAR_HOOK_WIN64

} // namespace

NearHook::~NearHook() noexcept
{
    (void)uninstall();
}

bool NearHook::install(void* target,
                       void* detour,
                       void* context,
                       std::span<const uint8_t> expected_prologue,
                       std::size_t move_len,
                       std::string* out_error,
                       std::atomic<void*>* out_trampoline,
                       Batch* batch)
{
    if (out_error != nullptr)
        out_error->clear();

    if (installed_ || queued_) {
        set_error(out_error, "near hook is already installed");
        return false;
    }
    if (target == nullptr) {
        set_error(out_error, "near hook target must not be null");
        return false;
    }
    if (detour == nullptr) {
        set_error(out_error, "near hook detour must not be null");
        return false;
    }
    if (target == detour) {
        set_error(out_error, "near hook target and detour must not be the same address");
        return false;
    }
    if (move_len < min_move_len || move_len > max_move_len) {
        set_error(out_error, "near hook move_len must be between 5 and 16 bytes");
        return false;
    }
    if (expected_prologue.size() < move_len || expected_prologue.size() > 64u) {
        set_error(out_error, "near hook expected_prologue must be move_len to 64 bytes");
        return false;
    }
    const auto target_addr = reinterpret_cast<std::uintptr_t>(target);
    const std::uintptr_t word_addr = target_addr & ~static_cast<std::uintptr_t>(7u);
    const std::size_t word_offset = target_addr - word_addr;
    if (word_offset + patch_len > 8u) {
        set_error(out_error, "near hook target's first 5 bytes must lie within one aligned 8-byte word");
        return false;
    }

#if VISE_NEAR_HOOK_WIN64

    // One snapshot: the patched word, read in one access, then the expected
    // bytes. The trampoline and the compare-exchange both come from it, so a
    // change made after it can't slip into either.
    const auto* target_bytes = static_cast<const uint8_t*>(target);
    const uint64_t original_word = read_code_word(word_addr);
    std::array<uint8_t, 64> snapshot{};
    std::memcpy(snapshot.data(), target_bytes, expected_prologue.size());
    uint8_t word_bytes[8];
    std::memcpy(word_bytes, &original_word, sizeof(word_bytes));
    if (std::memcmp(word_bytes + word_offset, snapshot.data(),
                    std::min<std::size_t>(8u - word_offset, expected_prologue.size())) != 0) {
        set_error(out_error, "near hook target changed while it was being read");
        return false;
    }
    if (std::memcmp(snapshot.data(), expected_prologue.data(), expected_prologue.size()) != 0) {
        set_error(out_error, "near hook target prologue does not match expected bytes");
        return false;
    }

    void* block = alloc_near(target_addr);
    if (block == nullptr) {
        set_error(out_error, "no free memory within 2 GB of the near hook target");
        return false;
    }
    g_last_block.store(reinterpret_cast<std::uintptr_t>(block), std::memory_order_relaxed);
    auto* block_bytes = static_cast<uint8_t*>(block);
    const auto stub_addr = reinterpret_cast<std::uintptr_t>(block_bytes + stub_offset);
    const auto disp64 = static_cast<int64_t>(stub_addr) - static_cast<int64_t>(target_addr + patch_len);
    if (disp64 < INT32_MIN || disp64 > INT32_MAX) {
        (void)VirtualFree(block, 0, MEM_RELEASE);
        set_error(out_error, "near hook stub is out of rel32 range");
        return false;
    }

    // Stub: mov rdx, context ; jmp [rip+0] -> detour
    uint8_t* stub = block_bytes + stub_offset;
    stub[0] = 0x48u;
    stub[1] = 0xBAu;
    const uint64_t ctx64 = static_cast<uint64_t>(reinterpret_cast<std::uintptr_t>(context));
    std::memcpy(stub + 2u, &ctx64, sizeof(ctx64));
    write_abs_jmp64(stub + 10u, reinterpret_cast<std::uintptr_t>(detour));
    if (context == nullptr) write_abs_jmp64(stub, reinterpret_cast<std::uintptr_t>(detour));

    // Trampoline: the moved instructions, then jmp [rip+0] -> target + move_len
    uint8_t* tramp = block_bytes + trampoline_offset;
    std::memcpy(tramp, snapshot.data(), move_len);
    write_abs_jmp64(tramp + move_len, target_addr + move_len);

    DWORD block_old_prot = 0;
    if (!VirtualProtect(block, block_size, PAGE_EXECUTE_READ, &block_old_prot)) {
        (void)VirtualFree(block, 0, MEM_RELEASE);
        set_error(out_error, "VirtualProtect failed for near hook stub");
        return false;
    }
    (void)FlushInstructionCache(GetCurrentProcess(), block, block_size);

    word_bytes[word_offset] = 0xE9u; // jmp rel32
    const auto disp32 = static_cast<int32_t>(disp64);
    std::memcpy(word_bytes + word_offset + 1u, &disp32, sizeof(disp32));
    uint64_t patched_word = 0;
    std::memcpy(&patched_word, word_bytes, sizeof(patched_word));

    // The patch itself is commit()'s: with every other thread suspended and
    // none stopped inside the 5 bytes, after the expected bytes are checked
    // again there, so another writer (suspended with the rest) can't have
    // changed them since the snapshot.
    Batch own;
    Batch& into = batch != nullptr ? *batch : own;
    if (into.count_ == Batch::capacity)
        (void)into.commit();
    Batch::Pending& p = into.pending_[into.count_++];
    p = {this, static_cast<uint8_t*>(target), block, tramp, out_trampoline, original_word, patched_word,
         expected_prologue.size(), snapshot};
    queued_ = true;
    return batch != nullptr || own.commit(out_error);
#else
    (void)context;
    (void)out_trampoline;
    (void)batch;
    set_error(out_error, "near hook is only supported on Windows x64");
    return false;
#endif
}

bool NearHook::Batch::commit(std::string* out_error)
{
    if (out_error != nullptr)
        out_error->clear();
    if (count_ == 0u)
        return true;
#if VISE_NEAR_HOOK_WIN64
    const char* failure = "";
    std::size_t done = 0u;
    AcquireSRWLockExclusive(&g_patching);
    bool give_up = false;
    for (int attempt = 0; attempt < patch_attempts && done < count_ && !give_up; ++attempt) {
        OtherThreadsSuspended others;
        if (!others.suspend()) {
            failure = "the process's threads could not be suspended for the patch";
            break;
        }
        for (; done < count_; ++done) {
            const Pending& p = pending_[done];
            const auto target_addr = reinterpret_cast<std::uintptr_t>(p.target);
            if (others.any_inside(target_addr, target_addr + patch_len)) {
                failure = "a thread stayed inside the near hook target's first 5 bytes";
                break; // again from this one, after the threads have moved on
            }
            if (std::memcmp(p.target, p.expected.data(), p.expected_len) != 0) {
                failure = "near hook target changed while it was being patched";
                give_up = true;
                break;
            }
            void* const previous_trampoline =
                p.out_trampoline != nullptr ? p.out_trampoline->load(std::memory_order_acquire) : nullptr;
            if (p.out_trampoline != nullptr)
                p.out_trampoline->store(p.trampoline, std::memory_order_release);
            if (!swap_code_word(target_addr & ~static_cast<std::uintptr_t>(7u), p.original_word, p.patched_word)) {
                if (p.out_trampoline != nullptr)
                    p.out_trampoline->store(previous_trampoline, std::memory_order_release);
                failure = "near hook target changed while it was being patched";
                give_up = true;
                break;
            }
            NearHook& h = *p.hook;
            h.target_ = p.target;
            h.block_ = p.block;
            h.trampoline_ = p.trampoline;
            h.original_word_ = p.original_word;
            h.patched_word_ = p.patched_word;
            h.installed_ = true;
            h.queued_ = false;
            ++g_stats.hooks;
        }
        others.resume();
        if (done < count_ && !give_up)
            Sleep(1);
    }
    ReleaseSRWLockExclusive(&g_patching);
    const bool all = done == count_;
    for (std::size_t i = done; i < count_; ++i) {
        (void)VirtualFree(pending_[i].block, 0, MEM_RELEASE);
        pending_[i].hook->queued_ = false;
    }
    count_ = 0u;
    if (!all)
        set_error(out_error, failure);
    return all;
#else
    return false;
#endif
}

void NearHook::list_threads() noexcept
{
#if VISE_NEAR_HOOK_WIN64
    AcquireSRWLockExclusive(&g_patching);
    (void)list_new_threads(); // a patch asks again and fails then if the list is not complete
    ReleaseSRWLockExclusive(&g_patching);
#endif
}

void NearHook::search_below(const void* at) noexcept
{
#if VISE_NEAR_HOOK_WIN64
    g_last_block.store(reinterpret_cast<std::uintptr_t>(at), std::memory_order_relaxed);
#else
    (void)at;
#endif
}

NearHook::Stats NearHook::take_stats() noexcept
{
    Stats out;
#if VISE_NEAR_HOOK_WIN64
    AcquireSRWLockExclusive(&g_patching);
    out = g_stats;
    g_stats = {};
    ReleaseSRWLockExclusive(&g_patching);
#endif
    return out;
}

bool NearHook::uninstall() noexcept
{
    if (!installed_ || target_ == nullptr)
        return false;

#if VISE_NEAR_HOOK_WIN64
    // Restores only this hook's 5 bytes, as long as they still hold its jump,
    // and keeps what another writer put in the rest of the word.
    const auto target_addr = reinterpret_cast<std::uintptr_t>(target_);
    const std::uintptr_t word_addr = target_addr & ~static_cast<std::uintptr_t>(7u);
    const std::size_t word_offset = target_addr - word_addr;
    uint8_t ours[8];
    uint8_t original[8];
    std::memcpy(ours, &patched_word_, sizeof(ours));
    std::memcpy(original, &original_word_, sizeof(original));
    bool restored = false;
    for (int attempt = 0; attempt < 8 && !restored; ++attempt) {
        const uint64_t current = read_code_word(word_addr);
        uint8_t bytes[8];
        std::memcpy(bytes, &current, sizeof(bytes));
        if (std::memcmp(bytes + word_offset, ours + word_offset, patch_len) != 0)
            return false; // no longer this hook's jump
        std::memcpy(bytes + word_offset, original + word_offset, patch_len);
        uint64_t desired = 0;
        std::memcpy(&desired, bytes, sizeof(desired));
        restored = swap_code_word(word_addr, current, desired);
    }
    if (!restored)
        return false;

    // block_ stays allocated on purpose: see the class comment.
    target_ = nullptr;
    block_ = nullptr;
    trampoline_ = nullptr;
    original_word_ = 0;
    patched_word_ = 0;
    installed_ = false;
    return true;
#else
    return false;
#endif
}

void* NearHook::trampoline() const noexcept
{
    return trampoline_;
}

bool NearHook::installed() const noexcept
{
    return installed_;
}

} // namespace vise::core
