// From VISE (letilav0/VISE, core/include/vise/near_hook.hpp), MIT licence. Changed for RealCarBodies: context == nullptr leaves rdx alone, so functions with up to four arguments can be hooked.
#pragma once

#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>

// NearHook only installs on Windows x64; elsewhere install() fails, and the
// fields only that build uses are left out.
#if defined(_WIN32) && (defined(_M_X64) || defined(__x86_64__))
#  define VISE_NEAR_HOOK_WIN64 1
#else
#  define VISE_NEAR_HOOK_WIN64 0
#endif

namespace vise::core {

// Clean-room x64 hook for game functions whose first 14 bytes can't move to a
// trampoline unchanged (a RIP-relative jump close to the start, for example),
// so InlineHook can't take them. It patches a 5-byte `jmp rel32` to a stub
// allocated within +-2 GB of the target. The stub loads `context` into rdx and
// jumps to the detour, so the detour runs as detour(rcx, context): the target
// must take at most one argument (rcx), as GTA 6 native handlers do.
//
// The first `move_len` bytes (5 to 16) move to the trampoline, which then jumps
// back to target + move_len. They must be whole instructions with no
// RIP-relative operand, and nothing may jump into them; the caller checks this
// against the disassembly (the profile's prologue bytes pin it).
//
// RealCarBodies: stopping all threads is what costs time (about 280 in this game), not the patch. So the list of the
// threads is made with NtGetNextThread (this process only) before anything is stopped, and it is kept, so the next patch only asks
// for new ones. It was made with a Toolhelp snapshot of every thread of the PC (7,500), walked while the threads were already stopped:
// 55 ms for each hook. A Batch stops the threads once for all the hooks asked for in it.
//
// The 5 patched bytes are written with one atomic 8-byte compare-exchange, so
// they must lie within one aligned 8-byte word. The process's other threads are
// suspended while it is written, and install retries (50 times, each after a
// Sleep(1), so up to about 0.8 s at the default timer resolution; then fails)
// while one of them is stopped inside those 5 bytes, where it would
// resume in the middle of the jump. If a live thread can't be suspended,
// install fails. The threads are listed again after stopping, until no new one turns up. Uninstall restores only those 5 bytes, and only while they still
// hold this hook's jump. The stub memory is never freed: a thread may still be
// inside the detour or trampoline after uninstall.
class NearHook {
public:
    static constexpr std::size_t patch_len = 5u;
    static constexpr std::size_t min_move_len = 5u;
    static constexpr std::size_t max_move_len = 16u;

    NearHook() noexcept = default;
    ~NearHook() noexcept;

    NearHook(const NearHook&) = delete;
    NearHook& operator=(const NearHook&) = delete;

    // Hooks asked for with a batch are checked and built at once, but put in only by commit() (at the latest when the batch ends),
    // with the other threads stopped one time. Until then installed() is false and out_trampoline is not set. They go in in the
    // order they were asked for; when one can't, none of those after it goes in either. The hooks must live until then.
    class Batch;

    // Lists this process's threads ahead of time (any thread, optional), so that the first patch has less to do.
    static void list_threads() noexcept;

    // Stubs are looked for below this address from now on. Given the base of the image whose functions are hooked, the
    // search never asks about the image itself: in the game that one question takes milliseconds.
    static void search_below(const void* at) noexcept;

    // What the patches since the last call did: hooks put in, threads stopped, for how long in all and at most at once.
    struct Stats { unsigned hooks = 0, stops = 0, threads = 0; double stopped_ms = 0, longest_ms = 0; };
    static Stats take_stats() noexcept;

    // expected_prologue: the bytes the target must start with (at least
    // move_len of them, at most 64); nothing is changed if they differ.
    // out_trampoline, if given, receives the trampoline before the patch goes
    // live, so a detour that runs at once can already call it; uninstall
    // leaves it set, since a thread may still be on its way through.
    bool install(void* target,
                 void* detour,
                 void* context,
                 std::span<const uint8_t> expected_prologue,
                 std::size_t move_len,
                 std::string* out_error = nullptr,
                 std::atomic<void*>* out_trampoline = nullptr,
                 Batch* batch = nullptr);

    bool uninstall() noexcept;

    void* trampoline() const noexcept;
    bool installed() const noexcept;

private:
    void* target_ = nullptr;
    void* trampoline_ = nullptr;
#if VISE_NEAR_HOOK_WIN64
    void* block_ = nullptr;
    uint64_t original_word_ = 0;
    uint64_t patched_word_ = 0;
#endif
    bool installed_ = false;
    bool queued_ = false;
};

class NearHook::Batch {
public:
    static constexpr std::size_t capacity = 32u;

    Batch() noexcept = default;
    ~Batch() { commit(); }
    Batch(const Batch&) = delete;
    Batch& operator=(const Batch&) = delete;

    // true: every queued hook is in now (also when none was queued).
    bool commit(std::string* out_error = nullptr);

private:
    friend class NearHook;
    struct Pending {
        NearHook* hook;
        uint8_t* target;
        void* block;
        uint8_t* trampoline;
        std::atomic<void*>* out_trampoline;
        uint64_t original_word, patched_word;
        std::size_t expected_len;
        std::array<uint8_t, 64> expected;
    };
    std::array<Pending, capacity> pending_{};
    std::size_t count_ = 0;
};

} // namespace vise::core
