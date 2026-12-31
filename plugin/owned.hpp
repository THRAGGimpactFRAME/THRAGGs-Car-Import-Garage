// owned.hpp: the shop's page "UNREGISTERED VEHICLE" for our cars (game 1.0.2.1).
// A registered car of the game = an item in the player's inventory (this is what the save keeps) + a tie on the physical car: inventory number and GUID of that item.
// Scripts read the tie with 0x55B7A478431ADA8F. A car made by our swap has no tie, so it counts as a car from the street every time.
// NOTHING here writes to an inventory, makes an item or sets a tie: an item with one of our models in the save would be left without its model when the mod is gone.
//   marks:  two flags on the physical car only: "has been owned by the player" on, "stolen" off. Both natives are the game's own; they die with the car.
//   watch:  follows five questions of the scripts and logs those about the car I sit in: shows which one comes right before the page.
//   answer: 0 = the game's own answer. 1 = inside the shop building the tie of our car reads "player's inventory, item kGuid". 2 = everywhere (only to test).
//           kGuid belongs to no item: whatever the script then asks about it, the game finds nothing, so no real car of the player can be changed through it.
#pragma once
#include <algorithm>
#include <cstdio>
#include <iterator>
#include <utility>
#include <string>
#include <fstream>
#include <filesystem>
#include <span>
#include "variants.hpp"
namespace rcb::owned {
constexpr uint64_t kSetOwned = 0x12C6863A44A5C057ULL, kSetStolen = 0x200DA36593CD037EULL, kInventoryOf = 0x5C09919CEC2DCB5DULL;   // the first two (vehicle, bool), the last one (ped) -> int
constexpr uint32_t kGuid[4] = {0x52434201u, 0x4F574E45u, 0x44434152u, 0x00000001u};
inline std::atomic<int> answer{0};
inline std::atomic<bool> ours{false}, inside{false};    // the car in shop::car_lo/hi has one of our bodies; it stands in a building
inline std::atomic<int32_t> inventory{0};               // the player's; 0 or -1 = not known: then nothing is answered
struct Seen { char what; int32_t was, now; uint32_t from; bool in; };
inline Seen seen[128]; inline std::atomic<uint32_t> seen_n{0};
inline std::atomic<bool> watch{false};
inline std::atomic<uint32_t> count[5]{};
inline std::atomic<void*> o_tie{nullptr}, o_stolen{nullptr}, o_last{nullptr}, o_spec{nullptr}, o_item{nullptr};
inline void note(char w, int32_t was, int32_t now, uint32_t from = 0) { if (watch) seen[seen_n++ & 127] = {w, was, now, from, inside.load()}; }
inline uint64_t* args(void* c) { return *static_cast<uint64_t**>(c); }
inline int32_t result(void* c) { __try { return *reinterpret_cast<int32_t*>(static_cast<uint64_t**>(c)[1]); } __except (EXCEPTION_EXECUTE_HANDLER) { return -2; } }
inline bool about_mine(void* c) { __try { return shop::my_car(args(c)); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
inline void real(std::atomic<void*>& o, void* c) { reinterpret_cast<void (*)(void*)>(o.load())(c); }
inline void tie_answer(void* c) {
    __try {
        auto* a = args(c); auto* inv = reinterpret_cast<int32_t*>(a[2]); auto* guid = reinterpret_cast<uint32_t*>(a[3]); if (!inv) return;
        const int32_t was = *inv, mine = inventory; const int how = answer;
        const bool say_yes = ours && (was == 0 || was == -1) && mine != 0 && mine != -1 && guid && (how == 2 || (how == 1 && inside));
        if (say_yes) { memcpy(guid, kGuid, sizeof kGuid); *inv = mine; }
        note('T', was, *inv, guid ? guid[0] : 0);
    } __except (EXCEPTION_EXECUTE_HANDLER) { answer = 0; }
}
inline void other(void* c, char w) { if (!watch || !inside) return; __try { auto* a = args(c); note(w, int32_t(a[0]), w == 't' && a[2] > 0x10000 ? *reinterpret_cast<int32_t*>(a[2]) : result(c)); } __except (EXCEPTION_EXECUTE_HANDLER) {} }   // the same questions about something else, in the shop only (test)
inline void hk_tie(void* c) { const bool m = about_mine(c); real(o_tie, c); if (m) { ++count[0]; tie_answer(c); } else other(c, 't'); }
inline void hk_stolen(void* c) { const bool m = about_mine(c); real(o_stolen, c); if (m) { ++count[1]; const int32_t r = result(c); note('S', r, r); } }
inline void hk_last(void* c) { const bool m = about_mine(c); real(o_last, c); if (m) { ++count[2]; const int32_t r = result(c); note('O', r, r); } else other(c, 'o'); }
inline void hk_spec(void* c) { const bool m = about_mine(c); real(o_spec, c); if (m) { ++count[3]; const int32_t r = result(c); note('V', r, r); } }
inline bool our_guid(void* c, int i) { __try { const auto* g = reinterpret_cast<const uint32_t*>(args(c)[i]); return g && uint64_t(g) > 0x10000 && !memcmp(g, kGuid, sizeof kGuid); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
inline void hk_item(void* c) { const bool m = answer && our_guid(c, 1); real(o_item, c); if (m) { ++count[4]; const int32_t r = result(c); note('I', r, r); } }   // was the made-up item looked up?
inline std::string hook(vise::core::NearHook::Batch* batch = nullptr) {   // "" = in; another game version changes nothing. Only the first ten bytes move: push, push, sub, cmp (whole instructions, nothing relative)
    static vise::core::NearHook h[5]; static bool done = false; if (done) return ""; std::string e;
    static constexpr uint8_t p38[] = {0x56,0x57,0x48,0x83,0xEC,0x38,0x83,0x79,0x10,0x00}, p48[] = {0x56,0x57,0x48,0x83,0xEC,0x48,0x83,0x79,0x10,0x00}, p28[] = {0x56,0x57,0x48,0x83,0xEC,0x28,0x83,0x79,0x10,0x00};
    static constexpr uint8_t body[] = {0x56,0x57,0x53,0x48,0x83,0xEC,0x30,0xC7,0x02,0x00,0x00,0x00,0x00,0x4C,0x89,0xC7};
    struct { uint32_t at; const uint8_t* b; void* to; std::atomic<void*>* o; } const w[] = {
        {0x03E85C80, p38, reinterpret_cast<void*>(&hk_tie), &o_tie}, {0x04A8A8A0, p38, reinterpret_cast<void*>(&hk_stolen), &o_stolen}, {0x03C0A530, p48, reinterpret_cast<void*>(&hk_last), &o_last},
        {0x04A829C0, p38, reinterpret_cast<void*>(&hk_spec), &o_spec}, {0x03E8A4B0, p28, reinterpret_cast<void*>(&hk_item), &o_item}};
    if (!shop::bytes_at(0x020A1880, body, sizeof body)) return "another game version";
    for (const auto& x : w) if (!shop::bytes_at(x.at, x.b, 10)) return "another game version or another mod is there" + who::changed(reinterpret_cast<uintptr_t>(shop::base()), x.at, x.b, 10);
    for (int i = 0; i < 5; ++i) if (!h[i].installed() && !h[i].install(shop::base() + w[i].at, w[i].to, nullptr, std::span<const uint8_t>(w[i].b, 10), 6, &e, w[i].o, batch)) return "question " + std::to_string(i) + ": " + e;
    done = true; return "";
}
// The marks, on the physical car only. Call = the plugin's inv.call: (native, vehicle, bool)
template <class Inv, class V> void marks(Inv& inv, const V& v) { inv.template call<void>(kSetOwned, v, true); inv.template call<void>(kSetStolen, v, false); }
// A car from the street has a tracker, a part in the slot "tracker": with a "standard tracker" the mod shops keep their door shut ("Register it at a Pay 'n' Spray", 27 Dec). Off our cars it goes; the serial number (note 0x45EEBD7D "vehicleserialnumber") stays. true = one was there
constexpr uint32_t kTracker = 0x8C570222u;
// The factory lettering of a game car is a part as well. All our bodies are built from the '77 Phoenix, so "PHOENIX" stood on hood and fenders once the bodies could carry the game's liveries (27 Dec). Many game cars leave this slot empty.
constexpr uint32_t kBadges = 0x2B768E01u;
template <class Inv, class V> bool take_off(Inv& inv, const V& v, uint32_t slot) { const auto part = inv.template call<uint32_t>(0x5F92584040AFFA8BULL, v, slot); if (!part || part == ~0u) return false; inv.template call<void>(0xBAF45734DD937C4EULL, v, part); return true; }
template <class Inv, class V> bool untrack(Inv& inv, const V& v) { return take_off(inv, v, kTracker); }
// The page itself ("You don't currently own this vehicle so any money spent on it may be lost") comes for every car that is not in the game's saved list, also for the game's own cars.
// Nothing is written into that list. For our cars "Continue" is pressed by itself: the game's accept key (its "sprint" key in lmb.toml), only while this game is in front and the player has no control.
inline WORD accept_scan(const std::filesystem::path& toml) {
    int vk = VK_LSHIFT; std::ifstream f(toml); std::string l;
    while (std::getline(f, l)) { const auto a = l.find_first_not_of(" \t"); if (a == std::string::npos || l.compare(a, 6, "sprint") || (l.size() > a + 6 && l[a + 6] != ' ' && l[a + 6] != '=')) continue;
        const auto q = l.find('"', a), e = q == std::string::npos ? q : l.find('"', q + 1); if (e == std::string::npos) break; const auto n = l.substr(q + 1, e - q - 1);
        static constexpr std::pair<const char*, int> names[] = {{"SHIFT", VK_LSHIFT}, {"LSHIFT", VK_LSHIFT}, {"CTRL", VK_LCONTROL}, {"LCTRL", VK_LCONTROL}, {"ALT", VK_LMENU}, {"SPACE", VK_SPACE}, {"ENTER", VK_RETURN}, {"TAB", VK_TAB}, {"CAPSLOCK", VK_CAPITAL}};
        for (const auto& [k, v] : names) if (n == k) vk = v; if (n.size() == 1 && isalnum(uint8_t(n[0]))) vk = toupper(uint8_t(n[0])); break; }
    return WORD(MapVirtualKeyW(vk, MAPVK_VK_TO_VSC));
}
inline void key(WORD scan, bool down) { INPUT i{}; i.type = INPUT_KEYBOARD; i.ki.wScan = scan; i.ki.dwFlags = KEYEVENTF_SCANCODE | (down ? 0u : DWORD(KEYEVENTF_KEYUP)); SendInput(1, &i, sizeof i); }
// When the page is up and when it is gone: this page has its own number, kPage. The game puts a callback on it the moment it comes up and takes it off with "Continue" or "Back" (seen on 27 Dec).
// So one press is enough, and none can reach the menu behind it (there it would open or buy something).
constexpr uint32_t kPage = 0x6BAD79F2u;
inline std::atomic<uint64_t> up{0}; inline std::atomic<void*> o_page[2]{};
inline uint32_t page_of(void* c) { __try { return uint32_t(args(c)[0]); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } }
inline void hk_page_on(void* c) { const auto p = page_of(c); note('R', int32_t(p), 0); if (p == kPage) up = GetTickCount64(); real(o_page[0], c); }
inline void hk_page_off(void* c) { const auto p = page_of(c); note('U', int32_t(p), 0); if (p == kPage) up = 0; real(o_page[1], c); }
inline std::string page_hook(vise::core::NearHook::Batch* batch = nullptr) {   // "" = in; another game version: nothing is hooked, nothing is ever pressed
    static vise::core::NearHook h[2]; std::string e; static constexpr uint8_t p[] = {0x56,0x57,0x48,0x83,0xEC,0x28,0x83,0x79,0x10,0x00};
    struct { uint32_t at; void* to; } const w[] = {{0x044CE510, reinterpret_cast<void*>(&hk_page_off)}, {0x044CCF90, reinterpret_cast<void*>(&hk_page_on)}};   // "gone" first: "up" alone must never be in
    for (const auto& x : w) if (!shop::bytes_at(x.at, p, sizeof p)) return "another game version or another mod is there" + who::changed(reinterpret_cast<uintptr_t>(shop::base()), x.at, p, sizeof p);
    for (int i = 0; i < 2; ++i) if (!h[i].install(shop::base() + w[i].at, w[i].to, nullptr, std::span<const uint8_t>(p, 10), 6, &e, &o_page[1 - i], batch)) return e;
    return "";
}
#ifdef RCB_TEST   // who ties cars to items and what is ordered from the inventory
struct Wrote { char what; uint64_t a[4], w[14]; }; inline Wrote wrote[64]; inline std::atomic<uint32_t> wrote_n{0}; inline std::atomic<void*> o_write{nullptr}, o_order{nullptr};
inline void keep_words(void* c, char what, int at) { __try { auto& x = wrote[wrote_n++ & 63]; x = {}; x.what = what; const auto* a = args(c); for (int i = 0; i < 4; ++i) x.a[i] = i <= at ? a[i] : 0; const auto* g = reinterpret_cast<const uint64_t*>(a[at]); if (uint64_t(g) > 0x10000) for (int i = 0; i < (what == 'W' ? 2 : 14); ++i) x.w[i] = g[i]; } __except (EXCEPTION_EXECUTE_HANDLER) {} }
inline void hk_write(void* c) { keep_words(c, 'W', 3); real(o_write, c); }
inline void hk_order(void* c) { keep_words(c, 'C', 1); real(o_order, c); }
inline std::string write_hook(vise::core::NearHook::Batch* batch = nullptr) { static vise::core::NearHook h[2]; std::string e; static constexpr uint8_t p[] = {0x56,0x57,0x48,0x83,0xEC,0x38,0x83,0x79,0x10,0x00}, q[] = {0x56,0x48,0x83,0xEC,0x30,0x83,0x79,0x10,0x00,0x48,0x89,0xCE};
    if (!h[0].install(shop::base() + 0x03E90980, reinterpret_cast<void*>(&hk_write), nullptr, std::span<const uint8_t>(p, 10), 6, &e, &o_write, batch)) return e;
    if (!h[1].install(shop::base() + 0x03E89820, reinterpret_cast<void*>(&hk_order), nullptr, std::span<const uint8_t>(q, 12), 5, &e, &o_order, batch)) return e; return ""; }
inline std::string wrote_words() { static uint32_t at = 0; std::string t; const uint32_t n = wrote_n; if (n - at > 64) at = n - 64; for (; at != n; ++at) { const auto& x = wrote[at & 63]; char b[64]; t += t.empty() ? "" : "\n"; t += x.what == 'W' ? "tie written:" : "order:"; for (auto v : x.a) { snprintf(b, sizeof b, " %llx", static_cast<unsigned long long>(v)); t += b; } t += " |"; for (int i = 0; i < (x.what == 'W' ? 2 : 14); ++i) { snprintf(b, sizeof b, " %llx", static_cast<unsigned long long>(x.w[i])); t += b; } } return t; }
#endif
inline std::atomic<int> press_max{3};
inline std::string go_on(bool here, bool control, WORD scan) {   // every quarter of a second; here = a car of ours stands in a building
    static bool down = false; static int n = 0; static uint64_t of = 0; if (down) { key(scan, false); down = false; }
    const uint64_t u = up; if (u != of) { const int k = n; n = 0; of = u; if (!u && k) return "register page: continued by itself, " + std::to_string(k) + " x"; }
    if (!here || control || !u || n >= press_max || GetTickCount64() - u > 8000u || GetTickCount64() - u < 400u + 1500u * unsigned(n)) return "";
    DWORD id = 0; if (const auto w = GetForegroundWindow()) GetWindowThreadProcessId(w, &id); if (id != GetCurrentProcessId()) return "";
    ++n; key(scan, true); down = true; return "";
}
inline std::string words() {   // the new lines of the log; "" = nothing new
    static uint32_t at = 0; std::string t; const uint32_t n = seen_n; if (n - at > 128) at = n - 128;
    for (; at != n; ++at) { const auto& e = seen[at & 127]; char b[96]; snprintf(b, sizeof b, "%s%c%s %08x>%08x", t.empty() ? "" : "| ", e.what, e.in ? "*" : "", unsigned(e.was), unsigned(e.now)); t += b; if (e.what == 'T') { snprintf(b, sizeof b, " guid %08x", e.from); t += b; } t += ' '; }
    return t;
}
}  // namespace rcb::owned
