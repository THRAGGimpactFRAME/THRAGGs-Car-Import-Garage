// variants.hpp: a section of our own ("Variants") in the game's car mod shop, next to Pro Builds and Wheel Kits.
// The shop's pages are a data tree in the item database (game 1.0.2.1); a new page is a new node in it. See tools/scratch-modshop/REPORT.md.
#pragma once
#include "carry.hpp"
#include <bitset>
#include <windows.h>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <iterator>
#include <string>
#include "scarlett_runtime.hpp"
#ifdef RCB_PLUGIN
#include "near_hook.hpp"
#include "who.hpp"
#include "standins.h"
#include "tirefix.hpp"
#include "wheelturn.hpp"
#endif
namespace rcb::shop {
inline uint8_t* base() { static uint8_t* const b = reinterpret_cast<uint8_t*>(vise_menu::scarlett::game_image_base()); return b; }   // the game's image, not the runner's
struct Entry { uint32_t item, type, z0, shop, z1, link; };
struct Node { uint32_t key, type, flags, extra; uint8_t flag, pad[7]; Node** kids; uint16_t n, cap; uint32_t p1; Entry* ents; uint16_t nEnts, capEnts; uint32_t p2; };
struct Root { uint32_t hash, p; Node** kids; uint16_t n, cap; uint32_t p1; Entry* ents; uint16_t nEnts, capEnts; uint32_t p2; };
struct Pair { uint32_t item, section; };
struct Shop { uint32_t hash, p; Pair* pairs; uint16_t n, cap; uint32_t p1; };
struct Db { uint8_t head[0x10]; Root* roots; uint16_t nRoots, c0; uint32_t p0; Shop* shops; uint16_t nShops, c1; uint32_t p1; };
static_assert(sizeof(Node) == 0x38 && sizeof(Root) == 0x28 && sizeof(Shop) == 0x18);
constexpr uint32_t kRoots[] = {0x497F3BBEu, 0x676BDEECu}, kPage = 0x3CCEB8F5u, kKits = 0x0169856Bu, kBodyKit = 0xE88F7115u, kRacePrep = 0xE1351513u, kTile = 0xEBA902A9u /* the game's own word "Variants" */, kSlot = 0xAC5BE2FCu, kTileType = 0x5AB69BD4u;
constexpr uint64_t kTextSet = 0x5649534554584C31ull, kTextClear = 0x5649534554584C30ull, kTextGet = 0x5649534554584C47ull;   // VISE: words of a label the game already has
inline Db* db() { __try { return base() ? *reinterpret_cast<Db**>(base() + 0x0ABB8E50) : nullptr; } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; } }
inline bool bytes_at(uint32_t at, const uint8_t* b, size_t n) { __try { return base() && !memcmp(base() + at, b, n); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
inline Node* kid(Node** k, unsigned n, uint32_t key) { for (unsigned i = 0; k && i < n; ++i) if (k[i] && k[i]->key == key) return k[i]; return nullptr; }
inline Root* root(Db* d, uint32_t h) { for (unsigned i = 0; d && d->roots && i < d->nRoots; ++i) if (d->roots[i].hash == h) return &d->roots[i]; return nullptr; }
inline Node* kits(Db* d, uint32_t h) { Root* r = root(d, h); Node* p = r ? kid(r->kids, r->n, kPage) : nullptr; return p ? kid(p->kids, p->n, kKits) : nullptr; }
struct Block { Node tile, leaf; Node* one[1]; Node* all[32]; };
inline int add_tile_raw(uint32_t slot, uint32_t like, uint32_t tile = kTile) {   // 1 = there now, 0 = shop data not loaded, -1 = not as expected
    Db* d = db(); if (!d) return 0;
    int good = 0;
    for (const auto h : kRoots) {
        Node* tab = kits(d, h); if (!tab) continue;
        if (Node* t = kid(tab->kids, tab->n, tile)) { if (t->n == 1) t->kids[0]->key = slot; ++good; continue; }
        Node* o = kid(tab->kids, tab->n, like); if (!o || o->type != kTileType || o->n != 1 || !o->kids || !o->kids[0] || tab->n > 30) return -1;
        auto* b = static_cast<Block*>(VirtualAlloc(nullptr, sizeof(Block), MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)); if (!b) return -1;
        b->leaf = *o->kids[0]; b->leaf.key = slot; b->tile = *o; b->tile.key = tile; b->one[0] = &b->leaf; b->tile.kids = b->one;
        b->tile.ents = nullptr; b->tile.nEnts = b->tile.capEnts = 0;
        memcpy(b->all, tab->kids, tab->n * sizeof(Node*)); b->all[tab->n] = &b->tile;
        tab->kids = b->all; tab->cap = ++tab->n; ++good;
    }
    return good ? 1 : -1;
}
inline void drop_tile_raw() { Db* d = db(); for (const auto h : kRoots) if (Node* tab = kits(d, h); tab && tab->n && tab->kids[tab->n - 1] && tab->kids[tab->n - 1]->key == kTile) tab->cap = --tab->n; }   // the list stays ours, one shorter
inline int add_tile(uint32_t slot = kSlot, uint32_t like = kBodyKit, bool drop = false, uint32_t tile = kTile) {
    __try { reinterpret_cast<void (*)(void*)>(base() + 0x4B40)(base() + 0x0AAD44E0); int r = -1; __try { if (drop) { drop_tile_raw(); r = 0; } else r = add_tile_raw(slot, like, tile); } __finally { reinterpret_cast<void (*)(void*)>(base() + 0x04D9DAB0)(base() + 0x0AAD44E0); } return r; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -2; }
}

// ---- the list of rows and the choice ----
#ifdef RCB_PLUGIN
}  // namespace rcb::shop
#include "ownbody.hpp"
namespace rcb::shop {
// Our pages: "Variants" and the others (livery, logo, colors, lights...). Each has a slot number and a tile of its own. For the car in the shop each page
// gets as many rows as it needs; a row = a stand-in (a real part that fits every car) and a text.
inline constexpr unsigned kRows = 40, kP = 96 /* with the game's own up to 30 tiles they must fit in Tab::all */, kParts = unsigned(std::size(kStandIns));
static_assert(kParts == kWholeN + kFrontN + kRearN && std::size(kWords) > kP + 100);   // words: a tile each, then one for each different text of the rows and sentences
inline constexpr uint32_t slot_of(unsigned p) { return kSlot + p; }
// The words of tiles, rows and sentences. Borrowed (until 29 Dec 2026): texts the game has, given back after each visit (kWords). Own: numbers of our own, joaat("rcb_shop_text_000") and so on, that the game does not know;
// VISE::_TEXT_SET gives them words and keeps a copy for the whole session, so nothing has to be given back. text_way_now() in modded_bodies.cpp decides which. Number 0 is never shown: it is there to try the call.
inline constexpr unsigned kWordN = unsigned(std::size(kWords)), kOwnN = 420;   // borrowed texts; numbers of our own (VISE keeps 512). The two car names are kWordN - 1 and - 2 in both
struct OwnWords { uint32_t at[kOwnN]; };
inline constexpr OwnWords kOwn = [] { OwnWords w{};
    for (unsigned i = 0; i < kOwnN; ++i) { uint32_t x = 0; const auto add = [&x](char c) { x += static_cast<uint8_t>(c); x += x << 10; x ^= x >> 6; }; for (const char* s = "rcb_shop_text_"; *s; ++s) add(*s);
        add(static_cast<char>('0' + i / 100)); add(static_cast<char>('0' + i / 10 % 10)); add(static_cast<char>('0' + i % 10)); x += x << 3; x ^= x >> 11; x += x << 15; w.at[i] = x; } return w; }();
static_assert(kWordN < kOwnN && kOwnN < 1000 && [] { for (unsigned i = 0; i < kOwnN; ++i) { const auto x = kOwn.at[i]; if (!x || x == kTile || x >> 16 == 0x4C41u /* VISE's own numbers */) return false; for (unsigned k = 0; k < i; ++k) if (x == kOwn.at[k]) return false; for (unsigned k = 0; k < kWordN; ++k) if (x == kWords[k]) return false; } return true; }());
inline std::atomic<int> text_way{0};         // 1 own, -1 borrowed, 0 not decided yet
inline uint32_t word_of(unsigned i) { return text_way > 0 ? kOwn.at[i < kOwnN ? i : kOwnN - 1] : kWords[i < kWordN ? i : kWordN - 1]; }
inline uint32_t tile_of(unsigned p) { return p ? word_of(p) : kTile; }
inline std::atomic<unsigned> built{0};       // how often our tiles were made: once more = the game loaded its shop data again
struct Page { uint16_t part[kRows]; uint32_t label[kRows + 1]; };   // the last label is the sentence below; written before "rows"
inline Page pages[kP];
struct Out { uint32_t cap, count; uint8_t** items; };
struct Row { std::atomic<int> v{-1}; };
inline std::atomic<unsigned> rows[kP]{};     // how many rows each page has for the car in the shop
inline Row worn_row[kP], bought_row[kP];     // the row the car has now; the last row bought in this visit
// Looking at a row: the shop puts its part on once, and on going back sets the car to what it was without a word.
// What was bought stays on and is put on a second time when the car drives out (seen 2026-12-26).
inline std::atomic<int> put_page{0}, put_row{-1};   // the row whose part is on the car right now, looked at or bought; -1 again when the part is gone
inline std::atomic<bool> put_check{false};   // the part of put_row was put on just now: see watch_rows()
inline std::atomic<uint8_t> owner[kParts]{};   // stand-ins bought in this visit (number of the page + 1): they must come off again, and no other page may use them
inline bool bought(unsigned i) { return owner[i] != 0; }
inline std::atomic<bool> in_list[kParts]{};     // the stand-in was in the car's real list the last time the shop copied it, and not only because it was looked at
inline std::atomic<uint32_t> asked{0};       // the page a part comes from: the shop asks for the worn part of a slot before it puts one on
inline std::atomic<uint64_t> car_lo{0}, car_hi{0};   // the car I sit in; parts of other cars do not count
inline thread_local bool mine = false;       // the question comes from this plugin
inline std::atomic<bool> live{false};        // off = every call goes straight through
inline std::atomic<int> open{-1};            // the page of ours that was listed last
inline std::atomic<int> viewed{-1};          // the page of ours that is really open: the shop lists it, then asks for the worn part; scrolling past or going back only lists
inline int page_of(uint32_t slot) { for (unsigned p = 0; p < kP; ++p) if (slot_of(p) == slot && rows[p]) return int(p); return -1; }
inline const StandIn& stand_in(int p, int r) { return kStandIns[pages[p].part[r]]; }
struct Tab { uint16_t n; Node tile[kP], leaf[kP]; Node* one[kP]; Node* all[128]; }; static_assert(30 + kP <= 128);
inline uint8_t tile_order[kP]{}; inline bool ordered = false;   // the order of our tiles in the shop, filled by the plugin; without it: as the pages are numbered
inline Tab tabs[2];
inline int show_tiles_raw(const std::bitset<kP>& want) {     // our tiles behind the game's own in "Pro Builds"; bit p of want = page p. 1 = there, 0 = shop data not loaded, -1 = not as expected
    Db* d = db(); if (!d) return 0; int good = 0;
    for (int i = 0; i < 2; ++i) { Node* tab = kits(d, kRoots[i]); if (!tab) continue; auto& t = tabs[i];
        if (tab->kids != t.all) {
            Node* o = kid(tab->kids, tab->n, kBodyKit); if (!o || o->type != kTileType || o->n != 1 || !o->kids || !o->kids[0] || tab->n > 30) return -1;
            t.n = tab->n; memcpy(t.all, tab->kids, tab->n * sizeof(Node*));
            for (unsigned p = 0; p < kP; ++p) { t.leaf[p] = *o->kids[0]; t.leaf[p].key = slot_of(p); t.tile[p] = *o; t.tile[p].key = tile_of(p); t.one[p] = &t.leaf[p]; t.tile[p].kids = &t.one[p]; t.tile[p].ents = nullptr; t.tile[p].nEnts = t.tile[p].capEnts = 0; } ++built; }
        uint16_t n = t.n; for (unsigned i2 = 0; i2 < kP; ++i2) if (const unsigned p = ordered ? tile_order[i2] : i2; want[p]) { t.tile[p].key = tile_of(p); t.all[n++] = &t.tile[p]; }
        tab->kids = t.all; tab->cap = tab->n = n; ++good; }
    return good ? 1 : -1;
}
inline int show_tiles(const std::bitset<kP>& want) {
    __try { reinterpret_cast<void (*)(void*)>(base() + 0x4B40)(base() + 0x0AAD44E0); int r = -1; __try { r = show_tiles_raw(want); } __finally { reinterpret_cast<void (*)(void*)>(base() + 0x04D9DAB0)(base() + 0x0AAD44E0); } return r; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -2; }
}
struct Event { uint8_t what; uint32_t a, b; int32_t r; };   // for the log of the test build
inline Event events[1024]; inline std::atomic<uint32_t> event_n{0};
inline std::atomic<bool> watch{false};
inline void note(uint8_t w, uint32_t a, uint32_t b, int32_t r) { if (watch) events[event_n++ & 1023] = {w, a, b, r}; }
inline int row_of(int p, uint32_t item) { if (p >= 0) for (unsigned i = 0; i < rows[p]; ++i) if (stand_in(p, i).part == item) return int(i); return -1; }
// While our page is open the stand-ins carry the names of the variants; after that they are as the game made them.
struct Lent { uint8_t* entry[2]; uint32_t* text[2]; };
inline Lent lent[kRows];   // only touched by the game's script thread
constexpr uint64_t kMask = 0x0000FFFFFFFFFFFFull, kAllShops = 0x00000FFFFFFFFFFFull;
inline uint8_t* part_of(uint32_t item) { return reinterpret_cast<uint8_t* (*)(void*, uint32_t)>(base() + 0x01A1FCE0)(*reinterpret_cast<void**>(base() + 0x0AB83EB8), item); }
inline void give_back() {
    for (auto& e : lent) { if (!e.entry[0]) continue;
        for (int k = 0; k < 2; ++k) if (e.entry[k]) *reinterpret_cast<uint32_t**>(e.entry[k] + 8) = e.text[k];
        e = {}; }
}
inline uint8_t* data_of(unsigned i) {
    auto* rec = part_of(kStandIns[i].part); auto* data = rec ? *reinterpret_cast<uint8_t**>(rec + 0x10) : nullptr;
    return data && *reinterpret_cast<uint32_t*>(data + 8) == kStandIns[i].part && *reinterpret_cast<uint32_t*>(data + 0x10) == kStandIns[i].product ? data : nullptr;
}
// A shop sells only the parts marked for its kind, and it looks at that when the CAR is made, not when it drives in (seen 2026-12-26). So the tints get the mark
// for every kind of shop once, right after the game has loaded its list. Their own pages (tints, window stickers) then show more to buy in every shop.
inline unsigned sell_everywhere() { unsigned n = 0; for (unsigned i = 0; i < kParts; ++i) if (auto* d = data_of(i)) { auto& m = *reinterpret_cast<uint64_t*>(d + 0x40); if ((m & kMask) != kAllShops) m = (m & ~kMask) | kAllShops; ++n; } return n; }
// Your own registered cars are made while the game still loads, before the first tick: there the shop left out the rows whose part it does not sell itself (2026-12-28, the registered Jugular
// lost "Original Jugular" and nothing could be bought). So a thread of its own does it as soon as the list is loaded; it only reads and sets that one mark.
inline std::atomic<int> early_ms{-1};
inline unsigned sell_safe() { __try { return *reinterpret_cast<void**>(base() + 0x0AB83EB8) ? sell_everywhere() : 0; } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } }
inline void sell_early() {
    static constexpr uint8_t p[] = {0x56,0x85,0xD2,0x0F,0x84,0x90,0x00,0x00,0x00,0x80,0x79,0x20,0x01}; const auto t0 = GetTickCount64(); while (!vise_menu::scarlett::game_image_base()) { if (GetTickCount64() - t0 > 900000) return; Sleep(250); }   // base() keeps its first answer for good: never ask it before the game is there
    for (int again = 0; !live && GetTickCount64() - t0 < 900000; Sleep(100)) { if (tirefix::wanted && tirefix::state == tirefix::kWaiting && tirefix::put_in(reinterpret_cast<uintptr_t>(base()), false) == tirefix::kIn) tirefix::at_ms = int(GetTickCount64() - t0); /* before the first car of ours is made */ if (!bytes_at(0x01A1FCE0, p, sizeof p)) continue; if (sell_safe() < kParts) { again = 0; continue; } if (++again == 1) early_ms = int(GetTickCount64() - t0); }   // stays on it until the first tick: the list may be loaded a second time
}
inline bool lend(int p, unsigned r) {
    const unsigned i = pages[p].part[r]; if (!data_of(i)) return false;
    auto* t = *reinterpret_cast<uint8_t**>(base() + 0x0ABB75A0); if (!t) return false;
    auto* a = *reinterpret_cast<uint8_t**>(t + 0x110); unsigned lo = 0, hi = *reinterpret_cast<uint16_t*>(t + 0x118);
    while (lo < hi) { const unsigned m = (lo + hi) / 2; if (*reinterpret_cast<uint32_t*>(a + m * 0x30ull) < kStandIns[i].product) lo = m + 1; else hi = m; }
    a += lo * 0x30ull; if (lo >= *reinterpret_cast<uint16_t*>(t + 0x118) || *reinterpret_cast<uint32_t*>(a) != kStandIns[i].product) return false;
    Lent e{};
    auto* q = *reinterpret_cast<uint8_t**>(a + 0x10); const unsigned n = *reinterpret_cast<uint16_t*>(a + 0x18);
    for (unsigned j = 0; q && j < n; ++j, q += 24) { const uint32_t kind = *reinterpret_cast<uint32_t*>(q); const int k = kind == 0x73186832u ? 0 : kind == 0x1e32a1bbu ? 1 : -1; if (k >= 0) { e.entry[k] = q; e.text[k] = *reinterpret_cast<uint32_t**>(q + 8); } }
    if (!e.entry[0]) return false;
    for (int k = 0; k < 2; ++k) if (e.entry[k]) *reinterpret_cast<uint32_t**>(e.entry[k] + 8) = &pages[p].label[k ? kRows : r];
    lent[r] = e; return true;
}
inline bool lend_safe(int p, unsigned r) { __try { return lend(p, r); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
inline bool give_back_safe() { __try { give_back(); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
inline std::atomic<void*> o_items{nullptr}, o_add{nullptr}, o_worn{nullptr}, o_slot{nullptr}, o_list{nullptr};
// Pages that color a part of what another page colors ("all squares" and the squares): the shop copies the parts in the moment of a purchase, so the others must be right in that same moment (seen 28 Dec
// with real keys: a square said "Original Color, Applied" after "all" was bought red, and its old sign, put on for real, kept the row you look at off the car).
inline int (*parent_of)(int) = nullptr;
inline std::atomic<bool> mixed[kP]{};       // an "all" page whose pieces have different colors: no row of it is "Applied"
inline std::atomic<bool> was_sign[kParts]{};   // signs the shop's copy got in this visit: such a part is no other row and never goes on the car
inline std::atomic<uint32_t> bought_n{0}, bought_at[kP]{};   // the order of the purchases: a later one wins over an earlier one
// A row that sets other pages with it (a curated livery sets the livery and its colors; a livery of one's own ends the curated one): filled with the rows. -2 = that page stays, -1 = no row of it is "Applied" any more
inline std::atomic<int> also_page[2]{-1, -1}; inline int8_t also_row[2][kRows][kP];
// What a later purchase took off the screen this way was bought all the same: at driving out it counts, in its order (a curated livery writes over a color bought before it, and the other way round)
struct Gone { int page, row; uint32_t at; }; inline constexpr unsigned kGoneN = 64; inline Gone covered[kGoneN]; inline std::atomic<uint32_t> covered_n{0};
inline void keep_covered(int p, int r) { const uint32_t n = covered_n; if (r >= 0 && n < kGoneN) { covered[n] = {p, r, bought_at[p]}; covered_n = n + 1; } }
inline std::atomic<uint32_t> copies{0}, in_copy[kParts]{};   // how often the shop copied the list; the last copy each part was in
inline int now_row(int p) { return put_row >= 0 && put_page == p ? put_row.load() : mixed[p] ? -1 : bought_row[p].v >= 0 ? bought_row[p].v.load() : worn_row[p].v.load(); }   // the row the shop should show as "Applied"
// The part that stands for the row the car has (bought or saved), one for each page. No other page uses it (refresh), so the shop can always tell whose it is.
inline std::atomic<bool> indoors{false}; inline bool try_signs = true, try_spares = true;   // test build: "signs 0 1"
// The shop's script copies the parts of the car while it still drives in, before the car counts as inside (2026-12-28: right on the first visit, "Not owned" on the second). So its script gets our signs at any time.
inline std::atomic<bool> scripts_ok{false}; inline std::atomic<uint32_t> shop_script{0x9866AF61};
inline uint32_t script_now() {   // the name of the game script that asks; 0 = none (GET_HASH_OF_THIS_SCRIPT_NAME, 20F36C0)
    if (!scripts_ok) return 0;
    __try { uint32_t id = 0; reinterpret_cast<void (*)(uint32_t*)>(base() + 0x04F61E80)(&id); const auto* t = reinterpret_cast<const uint8_t* (*)(uint32_t)>(base() + 0x04F61F30)(id); return t ? *reinterpret_cast<const uint32_t*>(t + 0x2B8) : 0; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}
inline uint32_t script_name(uint32_t id) {   // the name of the script that runs in this thread; 0 = none
    __try { const auto* t = reinterpret_cast<const uint8_t* (*)(uint32_t)>(base() + 0x04F61F30)(id); return t ? *reinterpret_cast<const uint32_t*>(t + 0x2B8) : 0; } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}
inline bool in_shop() { return scripts_ok ? script_now() == shop_script : indoors.load(); }   // another script (5b5eeffe) reads the parts all the time, in there too: it gets the real list
inline uint32_t base_part(int p) { if (mixed[p]) return 0; const int r = bought_row[p].v >= 0 ? bought_row[p].v.load() : worn_row[p].v.load(); return r >= 0 && r < int(rows[p]) ? stand_in(p, r).part : 0; }
inline int sign_of(uint32_t item) { if (live && !mine && item) for (int p = 0; p < int(kP); ++p) if (rows[p] && base_part(p) == item) return in_shop() ? p : -1; return -1; }
// While we are in the shop such a part is missing on the game's own page (hk_items). These ten the game does not sell anyway (only sell_everywhere made them ready), so they come first.
inline constexpr auto& kSpare = rcb::carry::kNeverSold;   // carry.hpp
inline std::atomic<uint32_t> on_car[4]{};   // what the car really wears in the four places: never a stand-in
// A registered car (28 Dec): its parts are items in the player's inventory. The shop leaves out the rows with one of the ten above there, so such a car gets none of them.
inline std::atomic<bool> registered{false};
inline constexpr uint32_t kOdd[] = {0xc4223a48, 0x00c2ad42, 0x6bbe2c26, 0x65b62a69, 0x372ea58b, 0x476f76da};   // the shop writes "Part of Ultimate Edition" under these, never "Not owned" (seen 28 Dec, all 181 looked at)
inline bool no_go(unsigned i) { for (const uint32_t w : kOdd) if (kStandIns[i].part == w) return true; if (registered) for (const uint32_t w : kSpare) if (kStandIns[i].part == w) return true; return false; }
inline bool really_on(unsigned i) { for (auto& x : on_car) if (x == kStandIns[i].part) return true; return false; }
// The pages that show the whole car (Variants, Custom Livery) share only 14 parts, and one page's sign can't be another page's row. With 13 or more rows, or many variants and a livery page too, they ran out and a wrong
// row said "Applied" (28 Dec, tools/scratch-rims/plugin-rims/scratch/signs.cpp). Such a page takes its parts from the big group at the front window, as it always did from 15 rows on.
inline bool tight(size_t n, size_t liveries) { return n > 12 || (liveries && n + liveries > 7); }
inline void spare_first() {   // right after the rows were made
    if (registered) return;
    bool given[kParts]{};
    for (int p = 0; p < int(kP); ++p) { const int r = worn_row[p].v; if (r < 0 || r >= int(rows[p])) continue; auto& q = pages[p]; const auto& now = stand_in(p, r); bool done = false;
        for (const uint32_t w : kSpare) for (unsigned j = 0; j < kParts && !done; ++j) { if (kStandIns[j].part != w || given[j] || really_on(j) || kStandIns[j].rank != now.rank || kStandIns[j].slot != now.slot) continue;
            for (unsigned k = 0; k < rows[p]; ++k) if (q.part[k] == j) q.part[k] = q.part[r];
            q.part[r] = uint16_t(j); given[j] = done = true; } }
}
inline void refresh(int p) {   // pages share the stand-ins: one that was bought on another page makes room for a free one of the same price and place
    auto& q = pages[p]; const unsigned n = rows[p];
    bool taken[kParts]; for (unsigned i = 0; i < kParts; ++i) taken[i] = (was_sign[i] && kStandIns[i].part != base_part(p)) || (owner[i] && owner[i] != p + 1) || (owner[i] && in_list[i] && kStandIns[i].part != base_part(p)) || really_on(i) || no_go(i);   // also what other pages show as "Applied" (hk_list), bought or not
    for (int o = 0; o < int(kP); ++o) if (const uint32_t w = o != p && rows[o] ? base_part(o) : 0) for (unsigned i = 0; i < kParts; ++i) if (kStandIns[i].part == w) taken[i] = true;
    const int now = open; const auto seen = [&](unsigned i) { return now >= 0 && now != p && row_of(now, kStandIns[i].part) >= 0; };   // a row of the page that is open right now: the shop would file this sign under that page (28 Dec)
    for (unsigned r = 0; r < n; ++r) { const unsigned i = q.part[r]; const bool clash = kStandIns[i].part == base_part(p) && seen(i); if (!taken[i] && !clash) continue;
        for (int turn = 0; turn < (taken[i] ? 4 : 2); ++turn) { const bool same_place = !(turn & 1), away = turn < 2; bool done = false;
            for (unsigned j = 0; j < kParts && !done; ++j) { if (owner[j] || taken[j] || no_go(j) || (away && seen(j)) || kStandIns[j].rank != kStandIns[i].rank || (same_place && kStandIns[j].slot != kStandIns[i].slot)) continue;
                bool used = false; for (unsigned k = 0; k < n; ++k) used |= q.part[k] == j;
                if (!used) q.part[r] = uint16_t(j), done = true; }
            if (done) break; }
        // Many purchases in one visit (the Trackhawk's seven squares change with each other): every free part was a sign once, and the row would keep the sign of another page and say "Applied". So a sign that nobody
        // bought and that is no longer in the shop's copy is used again, the one that left it first.
        if (q.part[r] == i && taken[i]) { int best = -1; for (unsigned j = 0; j < kParts; ++j) { if (!was_sign[j] || owner[j] || in_copy[j] >= copies || really_on(j) || no_go(j) || seen(j) || kStandIns[j].rank != kStandIns[i].rank || (best >= 0 && in_copy[j] >= in_copy[best])) continue;
                bool used = false; for (unsigned k = 0; k < n; ++k) used |= q.part[k] == j; for (int o = 0; o < int(kP) && !used; ++o) used = rows[o] && base_part(o) == kStandIns[j].part; if (!used) best = int(j); }
            if (best >= 0) q.part[r] = uint16_t(best); } }
}
inline std::atomic<uint32_t> adds{0}; inline std::atomic<uint64_t> listed{0};   // parts the shop put on my car so far (the first ones: its menu opens); when it last asked for a list of parts
inline std::atomic<unsigned> row_asks{0};       // rows of the open list the shop has asked about
// While the car drives in the shop lists all its pages, some sixty in a row, and makes its catalog of them; a registered car gets only rows whose part is in there. So our signs are left out of
// the game's own pages only when the player opens one (one or two lists), not then (28 Dec: "Original Jugular" was missing on the registered Jugular).
inline std::atomic<int> in_a_row{0};
// "Rims" (rims.inc): the model's own rims, or the game's. A rim bought on one of the game's own pages ("Rim Style") counts as "the game's" here.
inline constexpr uint32_t kRimPlaces[] = {0x5fbd8e4d /*rims*/, 0xcd3c05e8 /*rear*/, 0xbb36e0ee /*front*/};
inline std::atomic<int> rim_page{-1}, rim_pick{-1};      // the page (row 0 the model's own, row 1 the game's), -1 = this car has none; the row bought there last, -1 = none or a rim of the game after it
inline std::atomic<uint32_t> rim_over[3]{};   // the rim parts of the game that were on the car when its own rims were chosen
inline std::atomic<bool> rim_sold{false}, rim_later{false};   // something about the rims was bought in this visit; registered cars: the page changes when the player leaves "Rim Style"
inline std::atomic<uint32_t> rim_try{0};      // the rim of the game that is on only because "Game Rims" is being looked at (rims_try): never a purchase
inline std::atomic<int64_t> rim_asked{0};
inline bool rim_place(uint32_t slot) { for (const uint32_t s : kRimPlaces) if (s == slot) return true; return false; }
inline uint32_t on_now(uint32_t slot); inline int row_shown(int p);
inline void rims_are_games() {
    const int p = rim_page; if (p < 0 || rows[p] != 2) return; rim_sold = true; rim_try = 0; rim_pick = -1; if (row_shown(p) == 1) return;
    if (put_page == p) { put_row = -1; put_check = false; } for (unsigned g = 0; g < kParts; ++g) if (owner[g] == p + 1) was_sign[g] = true;   // "Original Rims" bought before: its sign is still on the car and the shop puts it on again with every look, which would count as bought once more
    bought_row[p].v = 1; refresh(p);   // no sign was put on for this row, so it has no owner
}
inline int64_t clock_now() { LARGE_INTEGER t; QueryPerformanceCounter(&t); return t.QuadPart; }
inline int64_t one_ms() { static const int64_t ms = [] { LARGE_INTEGER f; QueryPerformanceFrequency(&f); return f.QuadPart / 1000; }(); return ms; }
// Intakes of a registered car. In the player's items it is its game car (a Toros, a Schafter ...), and the check of a purchase refuses the intakes of the car our bodies are built from (the Phoenix): BUY did nothing
// (reported in play). The game car has intakes of its own, but nothing of them can be seen on our engines. So the shop offers, sells and saves those,
// and the car wears the one of the Phoenix that belongs to the same step. Whoever asks about my car hears the sold one, so no part of the Phoenix gets into the save.
inline constexpr uint32_t kAirSlot = 0xba5dedee; inline std::atomic<unsigned> air_n{0}; inline uint32_t air_sold[8]{}, air_shown[8]{};
inline uint32_t air_to_show(uint32_t item) { for (unsigned i = 0, n = air_n; i < n; ++i) if (air_sold[i] == item) return air_shown[i]; return item; }
inline uint32_t air_to_sell(uint32_t item) { for (unsigned i = 0, n = air_n; i < n; ++i) if (air_shown[i] == item) return air_sold[i]; return item; }
inline void hk_items(uint32_t veh, uint32_t slot, void* filter, Out* out) {
    { const uint64_t t = GetTickCount64(); in_a_row = t - listed < 150 ? in_a_row + 1 : 0; listed = t; }
    if (rim_later && !rim_place(slot) && in_shop()) { rim_later = false; rims_are_games(); }
    if (open.exchange(-1) >= 0) give_back_safe();
    viewed = -1; row_asks = 0; const int p = live ? page_of(slot) : -1;
    if (live && out && own::no_rows(veh, slot)) { out->count = 0; note('L', slot, 1, 0); return; }
    if (p < 0) { reinterpret_cast<void (*)(uint32_t, uint32_t, void*, Out*)>(o_items.load())(veh, slot, filter, out);
        if (live && !mine && out && slot == kAirSlot && air_n && own::ecs && veh == own::ecs) { unsigned n = 0; for (unsigned i = 0; i < air_n && n < out->cap; ++i) if (auto* e = part_of(air_sold[i])) out->items[n++] = e; out->count = n; }
        if (live && out && (slot == kLights || slot == kFrontWindow || slot == kRearWindow) && in_a_row < 8 && in_shop()) { unsigned n = 0; const unsigned all = out->count; for (unsigned i = 0; i < all; ++i) { bool sign = false; for (int o = 0; o < int(kP) && !sign; ++o) if (const uint32_t w = rows[o] ? base_part(o) : 0) sign = part_of(w) == out->items[i]; if (!sign) out->items[n++] = out->items[i]; } out->count = n; }   // the game's own page of these parts: the few that are our signs now would say "Applied"
        note('L', slot, 0, out ? int32_t(out->count) : -1); return; }
    if (const uint32_t s = script_now()) shop_script = s;   // only the shop asks for a page of ours
    refresh(p); unsigned n = 0; for (unsigned r = 0; r < rows[p] && n < out->cap; ++r) if (lend_safe(p, r)) out->items[n++] = part_of(stand_in(p, r).part);
    out->count = n; open = p; note('L', slot, 0, int32_t(n));
}
inline int row_shown(int p) { return bought_row[p].v >= 0 ? bought_row[p].v.load() : worn_row[p].v.load(); }
inline void sold(int p, int r) {
    if (p == rim_page) { rim_sold = true; rim_later = false; rim_pick = r; for (int k = 0; k < 3; ++k) rim_over[k] = r ? 0 : on_now(kRimPlaces[k]); }
    if (p == also_page[0]) keep_covered(p, bought_row[p].v);   // a second curated livery: the colors of the first one that the second leaves alone stay
    bought_row[p].v = r; mixed[p] = false; owner[pages[p].part[r]] = uint8_t(p + 1); bought_at[p] = ++bought_n;
    for (int i = 0; i < 2; ++i) if (p == also_page[i] && r >= 0 && r < int(kRows)) for (int o = 0; o < int(kP); ++o) if (const int x = also_row[i][r][o]; x != -2 && o != p && rows[o]) { keep_covered(o, bought_row[o].v); bought_row[o].v = -1; worn_row[o].v = x; mixed[o] = x < 0; refresh(o); }
    if (!parent_of) return;
    for (int o = 0; o < int(kP); ++o) if (rows[o] && parent_of(o) == p) { bought_row[o].v = -1; worn_row[o].v = r; refresh(o); }   // "all" bought after a single one counts for all; the rows are the same ones
    const int q = parent_of(p); if (q < 0 || !rows[q]) return;
    bool other = false; for (int o = 0; o < int(kP); ++o) if (rows[o] && parent_of(o) == q) other |= row_shown(o) != row_shown(q);
    mixed[q] = other; refresh(q);
}
inline bool my_car(const void* h) { __try { const auto* q = static_cast<const uint64_t*>(h); return q && q[0] == car_lo && q[1] == car_hi; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
inline void hk_add(void* h, uint32_t item) {   // it sells only what the car really wears, so the part always goes on
    if (live && !mine && my_car(h)) {
        ++adds; { const uint32_t place = reinterpret_cast<uint32_t (*)(uint32_t)>(o_slot.load())(item); own::kit_put(item, place, clock_now(), one_ms()); if (own::page == own::kWheelKits) note('k', item, 0, int32_t(GetTickCount64() % 1000000)); }
        if (own::keep_off(item, reinterpret_cast<uint32_t (*)(uint32_t)>(o_slot.load())(item), [&](uint32_t s) { return uint32_t(reinterpret_cast<int32_t (*)(void*, uint32_t)>(o_worn.load())(h, s)); }, [&](uint32_t i) { reinterpret_cast<void (*)(void*, uint32_t)>(o_add.load())(h, i); })) { note('A', item, asked, -2); return; }
        const int p = page_of(asked), r = row_of(p, item);
        if (r >= 0) { if (!registered && put_row == r && put_page == p) sold(p, r); put_page = p;   /* registered: hk_check says what was bought */ put_row = r; put_check = true; }
        note('A', item, asked, p >= 0 ? p * 100 + r : -1);
        // Before the row you look at, the shop puts on again what was bought before; two parts for one place in one moment: the game keeps the first (seen 2026-12-26). Ours are only signs, so the old one stays away
        if (r < 0) if (const int o = sign_of(item); o >= 0) { note('N', item, asked, o); return; }   // the sign of another page: only the shop's list knows it
        if (r < 0 && !registered) for (unsigned g = 0; g < kParts; ++g) if (was_sign[g] && kStandIns[g].part == item && kStandIns[g].slot != asked && !really_on(g)) { note('n', item, asked, -1); return; }   // a sign from before
        if (p >= 0 && r < 0) for (unsigned g = 0; g < kParts; ++g) if (owner[g] && kStandIns[g].part == item) return;
        item = air_to_show(item);
    }
    reinterpret_cast<void (*)(void*, uint32_t)>(o_add.load())(h, item);
}
inline std::atomic<void*> o_remove{nullptr};
inline void hk_remove(void* h, uint32_t item) {   // the shop takes a part off that was only looked at: it knows the sold one, the car wears the shown one
    if (live && !mine && air_n && my_car(h)) if (const uint32_t x = air_to_show(item); x != item && uint32_t(reinterpret_cast<int32_t (*)(void*, uint32_t)>(o_worn.load())(h, kAirSlot)) == x) item = x;
    reinterpret_cast<void (*)(void*, uint32_t)>(o_remove.load())(h, item);
}
inline int32_t hk_worn(void* h, uint32_t slot) {
    const auto real = reinterpret_cast<int32_t (*)(void*, uint32_t)>(o_worn.load());
    if (!live || mine) return real(h, slot);
    if (slot == kAirSlot && air_n && my_car(h)) return int32_t(air_to_sell(uint32_t(real(h, slot))));
    if (watch && own::page == own::kWheelKits && in_shop()) note('w', slot, 0, real(h, slot));
    if (const uint32_t t = own::told(slot); t && my_car(h)) return int32_t(t);
    if (slot == own::kRefused && own::ecs && own::kit_words && in_shop() && my_car(h)) { const int32_t is = real(h, slot); return own::is_none(uint32_t(is)) ? int32_t(own::puts[0].item.load()) : is; }   // see kit_rest: the shop also asks place by place
    const int p = page_of(slot); if (p < 0 && slot != kLights && slot != kTint && slot != kFrontWindow && slot != kRearWindow) return real(h, slot);
    if (asked != slot && my_car(h)) {          // another page: what still sits on the car from the page before was bought
        if (const int q = put_page, r = put_row; !registered && r >= 0 && slot_of(q) != slot && uint32_t(real(h, stand_in(q, r).slot)) == stand_in(q, r).part) sold(q, r);
        asked = slot; }
    if (p < 0) return real(h, slot);
    if (my_car(h)) viewed = p;
    const int r = now_row(p);
    const int32_t is = r >= 0 && r < int(rows[p]) ? int32_t(stand_in(p, r).part) : -1; note('W', slot, 0, is); return is;
}
// "Applied" or "Not owned": the shop copies the list of all parts on the car when it drives in and after each purchase, and looks for a row's part in its copy. Most pages of ours share
// one real place (the window sticker), so the part of a page went out of that list as soon as another page sold something (reported in play). So in there the list always holds
// the parts of all our pages, one each, on the car or not.
// A registered car keeps its parts as items. When you buy, the shop compares the list from when the page opened with the one of now and takes what is gone out of the car's items (seen in its own questions, 28 Dec).
// It also takes out what sits in the same place as the new part, and looks for the item to take by the kind of part (one place for all light tints, one for all front window stickers, ...). The same item
// twice in that order = refused, nothing bought. So there all signs stay in all copies; only at the purchase (right after the question about the row) one that really was on the car goes when the car has
// lost it; and the sign of the open page gives its place as ours only when nothing real is gone from the place of the new part already (hk_slot).
inline constexpr uint32_t kPlaces[] = {kLights, kFrontWindow, kRearWindow};
inline std::atomic<uint32_t> rest[3]{}; inline std::atomic<bool> lost[3]{};   // the real part in each place while nothing is looked at; is it gone in the copy made just now?
inline std::atomic<int64_t> row_asked{0}; inline std::atomic<uint32_t> row_item{0};   // when the shop last asked about a row the car does not have, and which
inline bool asked_since(int n) { return clock_now() - row_asked < n * one_ms(); }
inline bool just_asked() { return asked_since(1); }   // in the same tick of its script; a frame is 3 ms at the least
// A list = +8 count, +C room, +10 size of one, +20 kind, +28 the numbers; made longer the way the game does it (4AB04A0).
// The moment of a purchase (28 Dec, real keys): the shop asks about the row you look at, whose part is on the car already, and copies the list in the same tick. While you only look it copies first and asks after that.
inline std::atomic<int64_t> buy_asked{0};
inline void bought_now() { const int64_t t = buy_asked.exchange(0); const int p = put_page, r = put_row; if (!t || clock_now() - t >= one_ms() || registered || p < 0 || r < 0 || r >= int(rows[p]) || open != p || (r == row_shown(p) && !mixed[p])) return; note('B', stand_in(p, r).part, 0, p * 100 + r); sold(p, r); }
// The same moment for a rim of the game: it is on the car, the shop asks about it and copies the list in the same tick. Not from looking alone: each change of the page uses up a stand-in.
inline void rim_now() { const int64_t t = rim_asked.exchange(0); if (t && !registered && clock_now() - t < one_ms()) { note('M', 0, 0, rim_page); rims_are_games(); } }
inline void own_rows_in(uint8_t** out) {
    bought_now(); rim_now();
    uint8_t* l = *out; if (!l) return; auto* kind = *reinterpret_cast<uint8_t**>(l + 0x20);
    if (*reinterpret_cast<uint32_t*>(l + 0x10) != 4 || (l[0x14] & 1) || !kind || !(kind[0x6C] & 1) || *reinterpret_cast<uint16_t*>(kind + 0x70) != 4) return;
    auto* v = reinterpret_cast<uint32_t*>(l + 0x28); const uint32_t was = *reinterpret_cast<uint32_t*>(l + 8); if (was > 400) return;
    uint32_t want[kP]{}, n = 0, more = 0; bool found[kP]{}; const int p = open; const bool reg = registered, before = reg && p >= 0 && just_asked();
    for (int o = 0; o < int(kP); ++o) if (rows[o]) { want[o] = base_part(o);
        if (const int r = put_row; !reg && put_page == o && r >= 0 && r < int(rows[o])) { const uint32_t w = stand_in(o, r).part; for (uint32_t i = 0; i < was; ++i) if (v[i] == w) { want[o] = w; break; } } }   // looked at right now
    if (put_row < 0) for (unsigned g = 0; g < kParts; ++g) { bool there = false; for (uint32_t i = 0; i < was && !there; ++i) there = v[i] == kStandIns[g].part; in_list[g] = there; }   // nothing is looked at: this is what the car has
    if (reg) for (int k = 0; k < 3; ++k) { const uint32_t had = rest[k]; bool there = false; uint32_t first = 0;
        for (uint32_t i = 0; i < was; ++i) { there |= v[i] == had; if (put_row < 0 && !first && reinterpret_cast<uint32_t (*)(uint32_t)>(o_slot.load())(v[i]) == kPlaces[k]) first = v[i]; }
        if (put_row < 0) rest[k] = first, lost[k] = false; else lost[k] = had && !there; }
    for (uint32_t i = 0; i < was; ++i) { int o = 0; while (o < int(kP) && want[o] != v[i]) ++o;
        if (o < int(kP)) { if (found[o]) continue; found[o] = true; }
        else { bool sign = !reg && row_of(p, v[i]) >= 0; if (!reg || v[i] != row_item) for (unsigned g = 0; g < kParts && !sign; ++g) sign = owner[g] && kStandIns[g].part == v[i]; if (sign) continue; }   // left from a row that is not the car's any more
        v[n++] = v[i]; }
    if (before) for (int o = 0; o < int(kP); ++o) if (want[o] && !found[o]) for (unsigned g = 0; g < kParts; ++g) if (kStandIns[g].part == want[o] && in_list[g]) { want[o] = 0; break; }
    uint32_t rest_of[18]; uint32_t kit_n = 0;
    if (own::ecs && own::kit_words) { const auto place = [](uint32_t i) { return reinterpret_cast<uint32_t (*)(uint32_t)>(o_slot.load())(i); }; uint32_t some[16]; kit_n = own::kit_rest(v, n, some, place); for (uint32_t i = 0; i < kit_n; ++i) rest_of[i] = some[i];
        const uint32_t kit = own::kit_now(v, n, place, clock_now(), one_ms()); if (kit) rest_of[kit_n++] = kit; }
    more = kit_n;
    *reinterpret_cast<uint32_t*>(l + 8) = n; for (int o = 0; o < int(kP); ++o) more += want[o] && !found[o];
    if (more && n + more > *reinterpret_cast<uint32_t*>(l + 0xC)) {
        auto* longer = reinterpret_cast<uint8_t* (*)(uint32_t, uint32_t, void*)>(base() + 0x00AEB590)(n, n + more + 8, kind); if (!longer) return;
        reinterpret_cast<void (*)(void*, void*)>(base() + 0x010752F0)(longer, l); reinterpret_cast<void (*)(void*, void*)>(base() + 0x014A2360)(out, longer); l = longer; }
    v = reinterpret_cast<uint32_t*>(l + 0x28); for (int o = 0; o < int(kP); ++o) if (want[o] && !found[o]) { v[n++] = want[o]; if (!reg) for (unsigned g = 0; g < kParts; ++g) if (kStandIns[g].part == want[o]) was_sign[g] = true; }
    for (uint32_t i = 0; i < kit_n; ++i) v[n++] = rest_of[i];
    if (own::page == own::kWheelKits) note('g', kit_n ? rest_of[kit_n - 1] : 0, 0, int32_t(GetTickCount64() % 1000000));
    ++copies; for (uint32_t i = 0; i < n; ++i) for (unsigned g = 0; g < kParts; ++g) if (kStandIns[g].part == v[i]) in_copy[g] = copies.load();
    *reinterpret_cast<uint32_t*>(l + 8) = n; note(before ? 'B' : 'G', script_now(), was, int32_t(n));
}
inline void hk_list(void* h, uint8_t** out) {
    reinterpret_cast<void (*)(void*, uint8_t**)>(o_list.load())(h, out);
    if (!live || mine || !out || !my_car(h)) return;
    if (air_n) { __try { if (uint8_t* l = *out; l && *reinterpret_cast<uint32_t*>(l + 0x10) == 4) { auto* v = reinterpret_cast<uint32_t*>(l + 0x28); const uint32_t n = *reinterpret_cast<uint32_t*>(l + 8); for (uint32_t i = 0; n <= 400 && i < n; ++i) v[i] = air_to_sell(v[i]); } } __except (EXCEPTION_EXECUTE_HANDLER) {} }
    if (!try_signs) return;
    if (!in_shop()) note('g', script_now(), 0, int32_t(GetTickCount64() & 0xFFFFF));
    else { __try { own_rows_in(out); } __except (EXCEPTION_EXECUTE_HANDLER) { note('G', 0, 0, 0); } }
}
// What the shop buys for a registered car is an order: entry by entry (native INVENTORY 0x3478D513180FEE2F), then the same entries as a list for the check below. With our signs in the car's list it can
// take the same old part out twice, or put a part it already had into the place of the new one: refused, nothing bought (its own order, recorded 28 Dec). An old part leaves once and a place gets one part,
// so an entry that repeats one before it is left out, of the order and of the list. An entry without repeats is never touched.
inline constexpr uint32_t kOut = 0x2580F5BB, kIn = 0x05A6C39D, kBought = 0xC96FEC6B;   // word 2 of an entry: takes an item out / puts one in; word 12: paid for now. Words 8, 9: whose or which item, word 10: the place
inline bool repeats(const uint32_t* a, const uint32_t* b) { return a[2] == b[2] && a[8] == b[8] && a[9] == b[9] && (a[2] == kOut || (a[2] == kIn && a[10] == b[10])); }
inline std::atomic<void*> o_order{nullptr};
inline int hk_order(int which, void** entry) {
    const auto real = reinterpret_cast<int (*)(int, void**)>(o_order.load()); if (!live || mine || !registered || script_now() != shop_script) return real(which, entry);
    static uint32_t had[64][13]; static int index[64], n = 0; static uint64_t last = 0;
    __try {
        const uint64_t t = GetTickCount64(); if (t - last > 40) n = 0; last = t; const auto* a = entry ? static_cast<const uint32_t*>(*entry) : nullptr; if (!a) return real(which, entry);
        for (int k = 0; k < n; ++k) if (repeats(a, had[k])) { note('R', a[5], a[2], index[k]); return index[k]; }
        const int r = real(which, entry); if (r == 0) n = 0; if (n < 64) { memcpy(had[n], a, sizeof had[0]); index[n++] = r; } return r;   // 0: the first one of a new order
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}
inline void tidy(uint8_t* l) {
    const uint32_t n = *reinterpret_cast<uint32_t*>(l + 8); if (*reinterpret_cast<uint32_t*>(l + 0x10) != 8 || n < 2 || n > 64) return;
    auto** e = reinterpret_cast<uint32_t**>(l + 0x28); uint32_t kept = 0; uint32_t* keep[64];
    for (uint32_t i = 0; i < n; ++i) { bool drop = false; for (uint32_t k = 0; k < kept && !drop; ++k) drop = e[i] && keep[k] && repeats(e[i], keep[k]); if (!drop) keep[kept++] = e[i]; }
    if (kept == n) return; for (uint32_t i = 0; i < n; ++i) e[i] = i < kept ? keep[i] : nullptr; *reinterpret_cast<uint32_t*>(l + 8) = kept; note('T', n, kept, 0);
}
// The game's check of a purchase for a registered car (native INVENTORY 0xDB7F6CAE1493F80E: number of the inventory, list -> 0 = good). Afterwards the game puts the part on by itself and hk_add does not hear of it.
inline std::atomic<void*> o_check{nullptr};
inline bool rim_in(const uint8_t* l) {   // does this order put a rim on that is paid for now?
    const uint32_t n = *reinterpret_cast<const uint32_t*>(l + 8); if (*reinterpret_cast<const uint32_t*>(l + 0x10) != 8 || n > 64) return false; auto* const* e = reinterpret_cast<const uint32_t* const*>(l + 0x28);
    for (uint32_t i = 0; i < n; ++i) if (e[i] && e[i][2] == kIn && e[i][12] == kBought && rim_place(e[i][10])) return true; return false;
}
inline void hk_check(void* c) {
    const bool ours = live && !mine && registered && script_now() == shop_script;
    bool rim = false; if (ours) { __try { if (auto* l = reinterpret_cast<uint8_t*>((*static_cast<uint64_t**>(c))[1])) { tidy(l); rim = rim_page >= 0 && rim_in(l); } } __except (EXCEPTION_EXECUTE_HANDLER) {} }
    reinterpret_cast<void (*)(void*)>(o_check.load())(c); if (!ours) return;
    __try {
        const auto* r = static_cast<uint64_t**>(c)[1]; const int32_t answer = r ? int32_t(*r) : -1; const int p = open, row = row_of(p, row_item); note('Y', row_item, uint32_t(p), answer);
        if (!answer && rim) { rim_later = true; note('M', 1, 0, rim_page); }   // not now: the shop still compares its lists, and a sign that is gone would take a real part with it
        if (answer || row < 0 || !asked_since(60)) return;
        const auto& b = stand_in(p, row); for (unsigned g = 0; g < kParts; ++g) if (kStandIns[g].slot == b.slot) in_list[g] = kStandIns[g].part == b.part;
        sold(p, row); put_row = -1; put_check = false;
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
}
inline uint32_t on_now(uint32_t slot) { __try { uint64_t me[2]{car_lo, car_hi}; return uint32_t(reinterpret_cast<int32_t (*)(void*, uint32_t)>(o_worn.load())(me, slot)); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } }   // what my car really wears there
inline uint32_t hk_slot(uint32_t item) {
    if (const int p = open; live && p >= 0 && row_of(p, item) >= 0) { note('S', item, 0, p); if (item != base_part(p)) { row_asked = clock_now(); row_item = item; }
        if (!registered && row_asks >= rows[p] && put_page == p && put_row >= 0 && put_row < int(rows[p]) && stand_in(p, put_row).part == item && on_now(stand_in(p, put_row).slot) == item) buy_asked = clock_now();   // see bought_now
        if (++row_asks == rows[p] && viewed < 0) viewed = p;
        if (registered && item == base_part(p) && just_asked()) if (const int x = row_of(p, row_item), z = row_of(p, item); x >= 0) { const uint32_t to = stand_in(p, x).slot; bool gone = stand_in(p, z).slot != to; for (int k = 0; k < 3; ++k) gone |= kPlaces[k] == to && lost[k]; if (gone) { note('Q', item, 0, x); return stand_in(p, z).slot; } }   // see kPlaces
        return slot_of(p); }   // it asks about every row once when the page opens; a page that opens on the row the car has asks nothing else (hk_worn), and the view stayed off
    if (const int o = sign_of(item); o >= 0) return slot_of(o);
    const uint32_t s = reinterpret_cast<uint32_t (*)(uint32_t)>(o_slot.load())(item);
    if (live && !mine && (s == own::kWheelKits || s == own::kStockSlot)) { own::kit_asked(item, s, clock_now(), one_ms()); if (own::page == own::kWheelKits) note(s == own::kWheelKits ? 'K' : 'J', item, 0, int32_t(GetTickCount64() % 1000000)); }
    if (live && !mine && !registered && rim_page >= 0 && viewed != rim_page) for (int k = 0; k < 3; ++k) if (kRimPlaces[k] == s && item != rim_over[k] && item != rim_try && in_shop() && on_now(s) == item) rim_asked = clock_now();   // see rim_now
    return s;
}
// All parts of one slot that fit this car, in the game's order (32 at most). Only after hook() has checked the game version.
inline unsigned parts_for(uint64_t lo, uint64_t hi, uint32_t slot, uint32_t (&found)[32]) {
    static constexpr uint8_t p[] = {0x56,0x48,0x83,0xEC,0x20,0xE8,0x76,0x22,0x70,0xFF,0x48,0x85,0xC0,0x74,0x1E,0x48}; if (!bytes_at(0x00D35050, p, sizeof p) || !o_items) return 0;
    __try {
        uint64_t pair[2]{lo, hi}; auto* ent = reinterpret_cast<uint8_t* (*)(void*)>(base() + 0x00D35050)(pair); if (!ent) return 0;
        static uint8_t* got[512]; static uint32_t kinds[48]; for (uint32_t k = 0; k < 48; ++k) kinds[k] = k;
        Out o{512, 0, got}; struct { uint32_t cap, n; void* p; uint64_t z[4]; } any{48, 48, kinds, {}};
        reinterpret_cast<void (*)(uint32_t, uint32_t, void*, Out*)>(o_items.load())(*reinterpret_cast<uint32_t*>(ent + 0x9C), slot, &any, &o);
        unsigned n = 0; for (; n < o.count && n < 32; ++n) found[n] = *reinterpret_cast<uint32_t*>(got[n] + 0x20); return n;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}
// Does the game's list of this place for this car hold this part? (parts_for gives the first 32 only, window stickers have more)
inline bool sells(uint64_t lo, uint64_t hi, uint32_t slot, uint32_t item) {
    static constexpr uint8_t p[] = {0x56,0x48,0x83,0xEC,0x20,0xE8,0x76,0x22,0x70,0xFF,0x48,0x85,0xC0,0x74,0x1E,0x48}; if (!bytes_at(0x00D35050, p, sizeof p) || !o_items) return false;
    __try {
        uint64_t pair[2]{lo, hi}; auto* ent = reinterpret_cast<uint8_t* (*)(void*)>(base() + 0x00D35050)(pair); if (!ent) return false;
        static uint8_t* got[512]; static uint32_t kinds[48]; for (uint32_t k = 0; k < 48; ++k) kinds[k] = k;
        Out o{512, 0, got}; struct { uint32_t cap, n; void* p; uint64_t z[4]; } any{48, 48, kinds, {}};
        reinterpret_cast<void (*)(uint32_t, uint32_t, void*, Out*)>(o_items.load())(*reinterpret_cast<uint32_t*>(ent + 0x9C), slot, &any, &o);
        for (unsigned n = 0; n < o.count && n < 512; ++n) if (*reinterpret_cast<uint32_t*>(got[n] + 0x20) == item) return true; return false;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
inline std::string not_in;                     // places without which the pages still work, for the log
inline std::string hook() {                  // "" = all four are in; another game version changes nothing at all
    const auto game = reinterpret_cast<uintptr_t>(base()); const auto not_ours = [game](uint32_t at, const uint8_t* b, size_t n) { return who::changed(game, at, b, n); };
    static vise::core::NearHook a, b, c, d; std::string e; static bool done = false; if (done) return "";
    static constexpr uint8_t pa[] = {0x41,0x56,0x56,0x57,0x53,0x48,0x83,0xEC,0x28}, pb[] = {0x56,0x48,0x83,0xEC,0x30,0x48,0x8B,0x01}, pc[] = {0x56,0x57,0x48,0x83,0xEC,0x38,0x48,0x8B,0x01}, pd[] = {0x48,0x83,0xEC,0x28,0x48,0x8D,0x54,0x24,0x24,0xC7,0x02};
    if (!bytes_at(0x03817A10, pa, sizeof pa) || !bytes_at(0x04ABE000, pb, sizeof pb) || !bytes_at(0x04AB35E0, pc, sizeof pc) || !bytes_at(0x04AAADF0, pd, sizeof pd)) return "another game version or another mod is there" + not_ours(0x03817A10, pa, sizeof pa) + not_ours(0x04ABE000, pb, sizeof pb) + not_ours(0x04AB35E0, pc, sizeof pc) + not_ours(0x04AAADF0, pd, sizeof pd);
    vise::core::NearHook::Batch batch;   // the other threads stop once for all of them
    if (!a.install(base() + 0x03817A10, reinterpret_cast<void*>(&hk_items), nullptr, pa, 5, &e, &o_items, &batch)) return "list: " + e;
    if (!b.install(base() + 0x04ABE000, reinterpret_cast<void*>(&hk_add), nullptr, pb, 5, &e, &o_add, &batch)) return "add: " + e;
    if (!c.install(base() + 0x04AB35E0, reinterpret_cast<void*>(&hk_worn), nullptr, pc, 6, &e, &o_worn, &batch)) return "worn: " + e;
    if (!d.install(base() + 0x04AAADF0, reinterpret_cast<void*>(&hk_slot), nullptr, pd, 9, &e, &o_slot, &batch)) return "slot: " + e;
    static vise::core::NearHook f; static constexpr uint8_t pf[] = {0x41,0x57,0x41,0x56,0x56,0x57,0x55,0x53,0x48,0x83,0xEC,0x38}, g1[] = {0x56,0x48,0x83,0xEC,0x20,0x85,0xD2,0x89,0xCE}, g2[] = {0x53,0x48,0x83,0xEC,0x30,0x48,0x85,0xD2}, g3[] = {0x48,0x89,0x11,0x48,0x8B,0x05};
    if (bytes_at(0x04AB04A0, pf, sizeof pf) && bytes_at(0x00AEB590, g1, sizeof g1) && bytes_at(0x010752F0, g2, sizeof g2) && bytes_at(0x014A2360, g3, sizeof g3)) f.install(base() + 0x04AB04A0, reinterpret_cast<void*>(&hk_list), nullptr, pf, 5, &e, &o_list, &batch);
    static vise::core::NearHook k; static constexpr uint8_t pk[] = {0x56,0x57,0x48,0x83,0xEC,0x28,0x83,0x79,0x10,0x00}; if (bytes_at(0x03E8B970, pk, sizeof pk)) k.install(base() + 0x03E8B970, reinterpret_cast<void*>(&hk_check), nullptr, pk, 6, &e, &o_check, &batch);
    static vise::core::NearHook w; static constexpr uint8_t pw[] = {0x56,0x57,0x53,0x48,0x81,0xEC,0xB0,0x00,0x00,0x00}; if (bytes_at(0x03EAC0E0, pw, sizeof pw)) w.install(base() + 0x03EAC0E0, reinterpret_cast<void*>(&hk_order), nullptr, pw, 10, &e, &o_order, &batch);
    static vise::core::NearHook r; if (bytes_at(0x04AA5360, pb, sizeof pb)) r.install(base() + 0x04AA5360, reinterpret_cast<void*>(&hk_remove), nullptr, pb, 5, &e, &o_remove, &batch);
    if (!batch.commit(&e)) { if (!d.installed()) return "shop places: " + e; not_in += " " + e + ";"; }   // they go in in order: with the fourth in, all four are
    if (!o_list) not_in += " the word \"Applied\" can be wrong" + not_ours(0x04AB04A0, pf, sizeof pf) + not_ours(0x00AEB590, g1, sizeof g1) + not_ours(0x010752F0, g2, sizeof g2) + not_ours(0x014A2360, g3, sizeof g3) + ";";   // without it the pages still work, only the word can be wrong
    if (!o_remove) not_in += " intakes of a registered car stay as the game offers them" + not_ours(0x04AA5360, pb, sizeof pb) + ";";
    if (!o_check) not_in += " purchases on a registered car are not checked" + not_ours(0x03E8B970, pk, sizeof pk) + ";";
    if (!o_order) not_in += " orders for a registered car are not followed" + not_ours(0x03EAC0E0, pw, sizeof pw) + ";";
    static constexpr uint8_t s0[] = {0x56,0x48,0x83,0xEC,0x30,0x48,0x8D,0x74,0x24,0x2C,0x48,0x89,0xF1,0xE8,0xAE,0xE7,0xE6,0x02,0x8B,0x0E,0xE8,0x57,0xE8,0xE6,0x02}, s1[] = {0x8B,0x80,0xB8,0x02,0x00,0x00}, s2[] = {0x48,0x85,0xC0,0x74,0x06,0x8B,0x80,0xB8,0x02,0x00,0x00};   // s2: Tequila's guard against "no script" in front of the same read (its guards.rs, PED_FIELD_AT)
    scripts_ok = bytes_at(0x020F36C0, s0, sizeof s0) && (bytes_at(0x020F36D9, s1, sizeof s1) || bytes_at(0x020F36D9, s2, sizeof s2)); if (!scripts_ok) not_in += " the shop's script is not read" + not_ours(0x020F36C0, s0, sizeof s0) + ";";
    done = true; return "";
}
#endif
}  // namespace rcb::shop
