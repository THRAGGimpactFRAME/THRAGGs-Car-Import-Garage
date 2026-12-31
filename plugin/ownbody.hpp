// ownbody.hpp: what the game's car mod shop may do to OUR cars. The body of our cars is one piece, so the game's own bodywork and interior parts do not belong on it,
// and a wheel kit may not change the size and width of the wheels and rims (cut to fit the arches of each car). All the rest of a kit goes on for real and stays on since 30 Dec 2026 (the user's wish:
// bought kits were put back when the car left the shop, looked unchanged and read "Not owned" at the next visit): height, camber, spacing, tyres, their writing, handling. The game's own cars are never touched: every
// function here first asks whether the car is the one of ours the player sits in.
// Included by variants.hpp (which has the hooks and has compared the game's version by then); no hooks and no fixed addresses of its own.
// How the shop works (seen in a shop visit): it asks the list of every slot, shows only what has rows, and puts a kit on part by part
// through "add part". Slot names are the game's own words (joaat): 2709d15c = wheel_spacing, 22102152 = wheel_camber, 6132676b = wheel_rim_offset, fb1f80ff = handling, 8a4a3454 = race_prep ("Wheel Kits").
#pragma once
#include <atomic>
#include <cstdint>
#include <cstring>
#include <format>
#include <algorithm>
#include <iterator>
#include <mutex>
#include <string>
namespace rcb::shop::own {
// 'P' a part of the body or the interior: not listed, not put on, taken off. 'C' a finish or color of such a part: not listed.
// Left in the shop on purpose: window tint 8fa5bfc6, lamp tint 1ead7c99, bulbs dba01671, exhaust flame 2a1b3fe0, trim finish d2d6addc, plates e6190438, neon, stickers, paint, engine parts, horn.
struct Slot { uint32_t slot; char kind; };
inline constexpr Slot kHidden[] = {
    {0x9bbfb64c, 'C'} /*body_kit: "Full Kits", a list of parts; the kit itself is never worn*/,   // NOT 39d5e253 (wheel_rim_size): the shop builds the groups of "Rim Style" from that list, without it the page is gone (27 Dec)
    {0x659da09b, 'P'} /*bonnet*/, {0xad04b881, 'C'}, {0x0796d948, 'P'} /*hood catches*/, {0x8cb81681, 'P'} /*spoiler*/, {0x1b5879f1, 'C'}, {0xc56221ac, 'P'},
    {0xe7a4b1f5, 'P'} /*bumper_f*/, {0x0c11ae5a, 'C'}, {0xb32aea33, 'P'} /*canards*/, {0x473ddc0c, 'P'} /*splitter*/, {0x7057084c, 'P'} /*bullbars*/, {0x731d1927, 'P'} /*skid plate*/, {0x2d2f5cab, 'P'} /*tow hooks*/,
    {0x8d48fd33, 'P'} /*bumper_r*/, {0x18ec47fb, 'C'}, {0x4c083a4d, 'P'}, {0xe646752c, 'P'} /*diffuser*/, {0x8d608ff1, 'P'} /*tow hook*/, {0x170c3d78, 'P'} /*mirrors*/, {0x0d18aab9, 'C'},
    {0xbf7dcc43, 'P'} /*windows*/, {0x1c9dd6fe, 'P'} /*truckbed*/, {0x626a2997, 'P'} /*spare wheel*/, {0x315ddfc7, 'C'}, {0x86795afc, 'P'} /*bed cage*/,
    {0xbc96a7e5, 'P'} /*roof*/, {0x138dff3f, 'C'}, {0x1966440b, 'P'}, {0xbe7ef588, 'P'}, {0xa44b452a, 'P'} /*roof scoop*/, {0xff4fb4a6, 'P'} /*roof rack*/, {0x707a6c65, 'P'} /*luggage*/,
    {0x1e614435, 'P'} /*lights_front: fog lights*/, {0xff8794da, 'P'}, {0x29cb01de, 'P'}, {0x253270ab, 'P'} /*lights_roof*/, {0x481a4c23, 'P'}, {0x4149e54f, 'P'} /*lights_truckbed*/,
    {0xa0e3ab7f, 'P'} /*skirts*/, {0x5a4394ab, 'P'}, {0x47f5fa25, 'P'} /*side steps*/, {0x80116e55, 'P'} /*exhaust*/, {0xa4148d12, 'C'}, {0x661831ad, 'P'} /*snorkel*/, {0xd3933991, 'P'},
    {0xda2aa669, 'P'} /*induction: "Bug Catcher", "Boxed Filter": a blower through the hood*/,
    {0xee6777a4, 'P'} /*aerials*/, {0xf55a8915, 'P'}, {0x050257b2, 'P'}, {0x6a3db192, 'P'} /*curbfeelers*/, {0x2012e970, 'P'} /*wheelie bar*/, {0x11e06ead, 'P'} /*drag chute*/,
    // the tab "Interior"; its colors also write into 32a87bf6, the slot that colors the Trackhawk's door hawk (why the hawk changed with the upholstery)
    {0x74d5e091, 'P'} /*steering*/, {0x752c1a7b, 'P'}, {0x3997fad5, 'P'} /*shifter*/, {0xf977af0d, 'P'} /*seats*/, {0x75705483, 'P'} /*roll cage*/, {0xa49e0f7d, 'P'} /*plaques*/,
    {0x3957be3f, 'C'}, {0x07e6c5f6, 'C'}, {0x7e462aec, 'C'}, {0x2e3acce1, 'C'}, {0x25a87527, 'C'}, {0xfee28844, 'C'} /*gauges*/};
inline constexpr uint32_t kAir[] = {0xba5dedee /*intakes*/};   // seen on the M2 on 28 Dec 2026: these stay under the hood, so they may stay. The induction (blower, see kHidden) stands through it
// The numbers of the wheels. 'S': only what the car has by itself. 'K': only a wheel kit may not change it (tyres and stickers have pages of their own, the rim size comes with "Rim Style").
inline constexpr Slot kWheel[] = {{0x70cc453c, 'S'} /*wheel_size*/, {0x011a656d, 'S'}, {0xf58f0e57, 'S'}, {0xaff34718, 'S'} /*wheel_width*/, {0x5b3d6626, 'S'}, {0x3e67c803, 'S'}, {0x2709d15c, 'S'} /*wheel_spacing*/, {0x45331854, 'S'}, {0x7c20a488, 'S'},
    {0x22102152, 'S'} /*wheel_camber*/, {0xf75a745a, 'S'}, {0x96c92330, 'S'}, {0x6132676b, 'S'} /*wheel_rim_offset*/, {0x53c722e4, 'S'}, {0x3db98196, 'S'},
    {0x39d5e253, 'K'} /*wheel_rim_size*/, {0xc603838c, 'K'}, {0x8cbb1281, 'K'}, {0x85be39be, 'K'} /*tyres*/, {0xcdad26d9, 'K'}, {0x17937b6a, 'K'} /*tyres_wall*/, {0xe8cb93ed, 'K'}, {0x892f1b11, 'K'} /*tyres_tread*/, {0xfb87b9b9, 'K'}, {0x1e262ed5, 'K'} /*writing on the tyre*/};
constexpr unsigned kW = unsigned(std::size(kWheel));
constexpr uint32_t kCut[] = {0x70cc453c, 0x011a656d, 0xf58f0e57, 0xaff34718, 0x5b3d6626, 0x3e67c803, 0x39d5e253, 0xc603838c, 0x8cbb1281};   // wheel size, wheel width, rim size: cut to the car, a kit never changes them
constexpr bool cut(uint32_t slot) { for (const auto x : kCut) if (x == slot) return true; return false; }
constexpr uint32_t kWheelKits = 0x8a4a3454, kHandling = 0xfb1f80ff, kHeight[] = {0xe6de018f /*suspension*/, 0x5dabd1fe, 0xd2ba6a19}, kFirst = 0x5d32dcec /*the shop puts a part of this slot on first, each time it shows another row*/;
constexpr uint32_t kTyrePages[] = {0x90c4ff07, 0x113e14bb, 0x1e262ed5}, kInterior = 0xA38D597Fu;
inline std::atomic<bool> hide_air{false}, keep_handling{false}, hide_tab{true}, pretend{true};   // switches for tests, see the command "own"

inline std::atomic<uint32_t> ecs{0};          // the car of ours the player sits in; 0 = not one of ours: nothing here does anything
inline std::atomic<uint32_t> page{0};         // the slot that was listed last
inline std::atomic<bool> known{false};        // the car has a line of its own with wheel numbers
inline std::atomic<uint32_t> base[kW]{};      // what the car has by itself, 0 = nothing
inline std::atomic<uint32_t> shadow[kW]{};    // what the shop put there and the car did not get: the shop is told it is on, or it could not sell the kit
inline std::atomic<uint32_t> bought[kW]{};    // the same for the kit that stays on when the shop goes back
inline std::atomic<uint32_t> refused[kW]{};   // the last part of a kit that was kept off this place; the shop puts it on once more when the car drives out
struct Height { std::atomic<uint32_t> slot{0}, item{0}; }; inline Height now_h, bought_h;   // the height part of the kit that is shown / that was bought: this one is really on, so it tells whether the kit still is
inline std::atomic<unsigned> kept_off{0};     // for the log
inline std::atomic<bool> new_row{false};      // the shop shows another row: keep() may repair as often as before

constexpr const Slot* hidden(uint32_t s) { for (const auto& x : kHidden) if (x.slot == s) return &x; return nullptr; }
constexpr int wheel(uint32_t s) { for (unsigned i = 0; i < kW; ++i) if (kWheel[i].slot == s) return int(i); return -1; }
constexpr bool is_none(uint32_t item) { return item == 0 || item == ~0u; }
template <size_t N> constexpr bool in(const uint32_t (&a)[N], uint32_t s) { for (const auto x : a) if (x == s) return true; return false; }
inline void forget() { for (unsigned i = 0; i < kW; ++i) shadow[i] = bought[i] = refused[i] = 0; now_h.item = bought_h.item = 0; page = 0; }

// "Applied" on the page Wheel Kits. A kit is a list of parts and is never on the car itself: the shop looks for all of its parts in its copy of the car's list. One of them, 5131ca5f of slot 142f3ecc, sits on the
// game's own cars from the start and is in every kit seen; the game refuses it on our bodies (30 Dec 2026, tried by hand), so a bought kit read "Not owned" for ever. That copy gets what the car lacks: the part the shop
// put into a place last (going back it puts the old ones on again, so this is always the kit that is on), where the place is empty or is one a kit may not change on our cars.
constexpr uint32_t kRefused = 0x142f3ecc; struct Put { std::atomic<uint32_t> slot{0}, item{0}; }; inline Put puts[32] = {{kRefused, 0x5131ca5f}}; inline std::atomic<bool> kit_words{true};
constexpr uint32_t kStockSlot = 0x369585aa;   // the row "Stock Calibration"
inline std::atomic<uint32_t> asked_kit{0}, kit_on{0}; inline std::atomic<int64_t> asked_at{0}, busy_at{0}; /* the last time the shop did anything with a kit */ inline std::atomic<bool> page_new{false};
// The word itself hangs on the kit: the shop looks for the kit's own number in that list, and no car wears it. So the kit that was bought is noted with what tells it apart (the parts in these places), in
// modded_bodies_kits.txt, and a car with the same parts gets the kit's number into the list. While another row is only looked at, the one that was on stays the one that is on.
constexpr uint32_t kMarks[] = {0x2709d15c, 0x45331854, 0x7c20a488, 0x22102152, 0xf75a745a, 0x96c92330, 0x17937b6a, 0x892f1b11, 0xfb1f80ff, 0x5dabd1fe, 0xd2ba6a19, 0xe6de018f};
struct Kit { uint32_t item = 0; uint32_t mark[std::size(kMarks)]{}; };
inline std::mutex kits_lock; inline Kit kits[64]; inline unsigned kits_n = 0; inline std::atomic<bool> kits_new{false};
inline bool learn(const Kit& k) {   // true = new
    if (!k.item) return false; unsigned n = 0; for (const auto m : k.mark) n += m != 0; if (n < 3) return false; const std::lock_guard lock(kits_lock);
    for (unsigned j = 0; j < kits_n; ++j) if (!std::memcmp(kits[j].mark, k.mark, sizeof k.mark)) { if (kits[j].item == k.item) return false; kits[j].item = k.item; return true; }
    if (kits_n == std::size(kits)) return false; kits[kits_n++] = k; return true;
}
inline std::atomic<uint32_t> maybe_on{0}; inline Kit maybe; inline bool others = false;
inline void kit_sure() { if (maybe_on.exchange(0) && learn(maybe)) kits_new = true; }
inline bool kit_pause(int64_t now, int64_t ms) { const bool is = now - busy_at > 200 * ms; busy_at = now; if (is) kit_sure(); return is; }   // true = the shop did nothing with kits for a while: something new begins
inline void kit_put(uint32_t item, uint32_t slot, int64_t now, int64_t ms) {
    if (!ecs || page != kWheelKits || slot == kFirst || is_none(slot)) return; if (slot == kWheelKits) return; if (slot != kRefused) { asked_kit = 0; kit_pause(now, ms); }
    for (auto& p : puts) if (const uint32_t s = p.slot; s == slot || !s) { p.item = item; p.slot = slot; return; }
}
// What the shop asks (30 Dec 2026): looking at a row: its parts go on, then questions about all OTHER kits (on the row "Stock Calibration" about all of them), then a copy of the list. Buying a kit, or coming to the row that
// is on: one question about that kit after a pause, a copy at once, then questions about the others. Buying the stock row: one question about the FIRST kit, a copy, then questions about all of them, that one too.
// So the kit of the lone question counts as on, unless it is asked about again after another one and before the next pause (stock row). The number that was put into a copy is asked about up to three times right away.
inline void kit_asked(uint32_t item, uint32_t slot, int64_t now, int64_t ms) {
    if (slot != kWheelKits) return;
    if (kit_pause(now, ms)) { asked_kit = item; asked_at = now; } else { asked_kit = 0; if (item != maybe_on) others = true; else if (item && others) { maybe_on = 0; kit_on = 0; } }
}
template <class SlotOf> uint32_t kit_now(const uint32_t* list, unsigned n, SlotOf&& slot_of, int64_t now, int64_t ms) {   // the kit's number for this copy of the list, 0 = none
    Kit k; for (unsigned i = 0; i < n; ++i) { const uint32_t s = slot_of(list[i]); for (unsigned m = 0; m < std::size(kMarks); ++m) if (kMarks[m] == s) k.mark[m] = list[i]; }
    kit_pause(now, ms); const uint32_t b = asked_kit.exchange(0);
    if (page == kWheelKits && !page_new.exchange(false)) { if (b && now - asked_at < 20 * ms) { kit_on = k.item = b; maybe = k; maybe_on = b; others = false; } return kit_on; }
    const std::lock_guard lock(kits_lock); uint32_t is = 0; for (unsigned j = 0; j < kits_n; ++j) if (!std::memcmp(kits[j].mark, k.mark, sizeof k.mark)) is = kits[j].item; kit_on = is; return is;
}
template <class SlotOf> unsigned kit_rest(const uint32_t* list, unsigned n, uint32_t (&out)[16], SlotOf&& slot_of) {   // what to add to this copy of the list
    if (!ecs || !kit_words) return 0; unsigned c = 0;
    for (const auto& p : puts) { const uint32_t s = p.slot, x = p.item; if (!s || !x || c == std::size(out)) break; bool there = false, full = false;
        for (unsigned i = 0; i < n && !there; ++i) there = list[i] == x; if (there) continue;
        if (cut(s)) { if (const int w = wheel(s); w >= 0 && shadow[w] == x) out[c++] = x; continue; }   // the shop was told this one is on
        for (unsigned i = 0; i < n && !full; ++i) full = slot_of(list[i]) == s; if (!full && s == kRefused) out[c++] = x; }
    return c;
}

// ---- called by the hooks in variants.hpp (the game's script thread) ----
inline bool no_rows(uint32_t car, uint32_t slot) {   // true = this slot has nothing for this car
    if (!ecs || car != ecs) return false; page = slot; asked_kit = 0; kit_sure(); page_new = slot == kWheelKits;
    return hidden(slot) || (hide_air && in(kAir, slot));
}
// put(item) = the part really goes on. The shop takes tyres, rim size and widths of the car off before it puts those of a kit on: where the kit's part stays away the car's own part goes back at once (27 Dec: rims without tyres)
template <class Real, class Put> bool keep_off(uint32_t item, uint32_t slot, Real&& real, Put&& put) {   // true = this part does not go on. real(slot) = what the car wears
    if (!ecs) return false;
    if (slot == kFirst) {   // another row: is the kit shown before still on? The game took its height part off again if it was only looked at
        if (const uint32_t i = now_h.item; i && real(now_h.slot) == i) { for (unsigned k = 0; k < kW; ++k) bought[k] = shadow[k].load(); bought_h.slot = now_h.slot.load(); bought_h.item = i; }
        else { const uint32_t b = bought_h.item; const bool on = b && real(bought_h.slot) == b; if (!on) bought_h.item = 0; now_h.slot = bought_h.slot.load(); now_h.item = on ? b : 0; for (unsigned k = 0; k < kW; ++k) shadow[k] = on ? bought[k].load() : 0; }
        new_row = true; if (page == kWheelKits && pretend) for (unsigned k = 0; k < kW; ++k) if (const uint32_t b = base[k]; b && cut(kWheel[k].slot) && is_none(real(kWheel[k].slot))) put(b);
        return false; }
    if (const auto* h = hidden(slot); h && h->kind == 'P') { ++kept_off; return true; }
    const bool kit = page == kWheelKits; if (kit && in(kHeight, slot)) { now_h.slot = slot; now_h.item = item; return false; }
    if (keep_handling && slot == kHandling) { ++kept_off; return true; }
    const int i = wheel(slot); if (i < 0) return false; if (!cut(slot)) { shadow[i] = 0; return false; }   // tyres, camber, spacing ...: on for real
    const bool strict = kWheel[i].kind == 'S' && known, same = item == base[i];
    if (!strict && in(kTyrePages, page)) refused[i] = 0;                 // chosen on a page of its own
    if (same || !(strict || kit || refused[i] == item)) { shadow[i] = 0; return false; }
    if (!pretend) return false;                                          // the kit goes on for real; keep() puts it right outside the shop
    shadow[i] = item; if (kit) refused[i] = item; ++kept_off; if (const uint32_t b = base[i]) put(b); return true;
}
inline uint32_t told(uint32_t slot) { if (!ecs) return 0; const int i = wheel(slot); return i < 0 ? 0 : shadow[i].load(); }   // what the shop hears about this slot; 0 = the truth

// ---- called by the plugin's tick ----
// another car, or the same one driving in again. number: the car's number in the game (0 = not one of ours); items: its own rims, sizes and widths from modded_bodies.txt, null = no such line; slot_of_item: the game's own answer
template <class SlotOf, class Worn> void set_car(uint32_t number, const uint32_t* items, size_t n, SlotOf&& slot_of_item, Worn&& worn) {
    ecs = 0; forget(); for (auto& b : base) b = 0; known = items != nullptr;
    for (size_t k = 0; items && k < n; ++k) if (items[k]) if (const int i = wheel(slot_of_item(items[k])); i >= 0) base[i] = items[k];
    if (number) for (unsigned i = 0; i < kW; ++i) if (kWheel[i].kind == 'K' || !known) if (const uint32_t w = worn(kWheel[i].slot); !is_none(w)) base[i] = w;   // its tyres, before the shop looks at anything
    ecs = number;
}
// Every quarter of a second in the shop, now and then outside: takes off what does not belong there and puts the car's own numbers back. For cars that got such parts before, and as the second line of defence.
template <class Worn, class Add, class Remove> std::string keep(bool inside, int& tries, Worn&& worn, Add&& add, Remove&& remove) {
    if (!ecs) return ""; std::string t; if (new_row.exchange(false)) tries = 24;
    if (!inside) { for (unsigned i = 0; i < kW; ++i) shadow[i] = bought[i] = 0; now_h.item = bought_h.item = 0; page = 0; }   // outside everybody hears the truth; "refused" stays, the shop puts its parts on again while the car drives out
    for (const auto& h : kHidden) if (h.kind == 'P') if (const uint32_t w = worn(h.slot); !is_none(w) && tries > 0) { --tries; remove(w); t += std::format(" {:08x}-{:08x}", h.slot, w); }
    for (unsigned i = 0; i < kW; ++i) { const uint32_t w = worn(kWheel[i].slot), b = base[i];
        if (kWheel[i].kind == 'S' && known && (is_none(w) || cut(kWheel[i].slot))) { if (w == b || (is_none(w) && !b) || tries <= 0 || (inside && !pretend)) continue; --tries; if (b) add(b); else remove(w); t += std::format(" {:08x}:{:08x}>{:08x}", kWheel[i].slot, w, b); }
        else if (page == kWheelKits ) { const uint32_t s = kWheel[i].slot; if (b && is_none(w) && tries > 0 && (cut(s) || s == 0x85be39be || s == 0xcdad26d9)) { --tries; add(b); t += std::format(" {:08x}+{:08x}", kWheel[i].slot, b); } }   // a kit without tyres: the shop took the car's own ones off all the same. Tread, wall and writing stay off as on the game's cars, or those of the kit before would come back
        else if (!is_none(w) && (kWheel[i].kind == 'K' || cut(kWheel[i].slot))) base[i] = w; }       // tyres, rim size: whatever the car has before a kit is looked at
    return t;
}
// The tab "Interior" away for our cars, back for all others. The shop of the motorcycles (676BDEEC) has the same page without this tab, so the shop knows such a page. The game's own list is never written to: the page only points to a shorter copy.
struct Cut { Node** was; uint16_t n, cap; Node* list[16]; }; inline Cut cuts[std::size(kRoots)];
inline int tab_raw(bool away) {
    Db* d = db(); if (!d) return 0; int done = 0;
    for (unsigned i = 0; i < std::size(kRoots); ++i) { Root* r = root(d, kRoots[i]); Node* p = r ? kid(r->kids, r->n, kPage) : nullptr; if (!p) continue; auto& c = cuts[i]; const bool ours = p->kids == c.list;
        if (away == ours) { done += ours; continue; }
        if (!away) { p->cap = c.cap; p->kids = c.was; p->n = c.n; continue; }
        if (!p->kids || p->n > std::size(c.list) || !kid(p->kids, p->n, kInterior)) continue;
        uint16_t n = 0; for (unsigned k = 0; k < p->n; ++k) if (p->kids[k] && p->kids[k]->key != kInterior) c.list[n++] = p->kids[k];
        c.was = p->kids; c.n = p->n; c.cap = p->cap; p->n = n; p->cap = n; p->kids = c.list; ++done; }
    return done;
}
inline int tab(bool away) {   // number of pages without the tab now; -2 = the shop's data are not readable
    __try { reinterpret_cast<void (*)(void*)>(shop::base() + 0x4B40)(shop::base() + 0x0AAD44E0); int r = -2; __try { r = tab_raw(away); } __finally { reinterpret_cast<void (*)(void*)>(shop::base() + 0x04D9DAB0)(shop::base() + 0x0AAD44E0); } return r; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -2; }
}
inline bool flag(const std::string& name, bool on) { auto* f = name == "air" ? &hide_air : name == "handling" ? &keep_handling : name == "tab" ? &hide_tab : name == "pretend" ? &pretend : name == "kit" ? &kit_words : nullptr; if (f) *f = on; return f != nullptr; }
}  // namespace rcb::shop::own
