// rims.inc (part of modded_bodies.cpp): the model's own rims. They are part of our body (on the four wheel joints); the tire stays the game's, its rim part is taken off (tirefix.hpp keeps the tire open).
// Like logos and liveries the own rims are switched for every car of the model at once (pieces.hpp); a rim of the game is a real part on one car. In modded_bodies.txt:
//   rim|<model>|<part number>|<material>,<material>...|<rim size>[:<rear rim size>][|<way>]
//   part number: what "Rim Color" colors, 0 = the usual one (kZonePart); that page is there when bit 29 of the zones in the body line is set
//   material:    place counted from the end of the model's list, the last one is 0, as in a "piece" line; front and rear together
//   rim size:    item of slot 39d5e253: how far the tire is open (tools/scratch-rims/rimsizes.txt); 0 = as the car has it
//   rear size:   the same for slot 8cbb1281, which opens only the two rear tires (seen 28 Dec, also without a rim part). It comes off with the game's rims. Only here, not in the "body" line: that one counts for the game's rims too
//   way:         how the own rims are hidden, see pieces::Method: 3 (usual) another small part in their place, 1 or 2 mask of the material
// What is saved for a model (kRimPick): 0 its own rims, 1 the game's. A car that comes with another rim of the game than the usual one (chosen earlier, or on another body) shows that one, without anything being saved.
// If the tire can't be kept open, or a rim part does not come off, the car has the game's rim as without this file, and the own ones are hidden.
// A part that is put on or taken off counts a moment later, not in the same tick (28 Dec 2026): after each change the car is left alone for half a second before it is looked at again.
namespace shop = rcb::shop;
constexpr uint32_t kRimSizes[] = {0x39d5e253, 0xc603838c /*front*/, 0x8cbb1281 /*rear*/};
bool no_part(uint32_t i) { return !i || i == ~0u; }
bool rims_can() { return rcb::tirefix::state == rcb::tirefix::kIn; }
uint32_t usual_rim(uint64_t m) { const auto r = own_rims(m); return r ? r : kDonorRims; }   // the game's rim this body would have
bool usual_here(uint64_t m, uint32_t item) { return rim_line(m) && (item == kDonorRims || item == own_rims(m)); }
bool rims_own(uint64_t m) { return rims_can() && rim_line(m) && !choice_of(m).look[kRimPick]; }
uint32_t rim_worn(NativeHandle v, uint32_t slot) { const bool was = shop::mine; shop::mine = true; const auto w = worn(v, slot); shop::mine = was; return w; }
uint32_t chosen_rim(NativeHandle v, uint64_t m) {   // a rim of the game that somebody chose for this car, 0 = none
    for (const auto s : shop::kRimPlaces) if (const auto w = rim_worn(v, s); !no_part(w) && !usual_here(m, w)) return w; return 0;
}
bool rim_parts(NativeHandle v, const RimLine& l, bool own, bool ours = false) {   // makes the game's parts fit: own = sizes first, then the rim off; else a car without a rim gets its usual one, and our rear size goes (ours: we put it on, so it is not a choice of the player). True = something was asked for
    std::string t; const bool was = shop::mine; shop::mine = true;
    const auto off = [&](uint32_t w) { inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, w); t += std::format(" -{:08x}", w); }; const auto on = [&](uint32_t w) { inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, w, false); t += std::format(" +{:08x}", w); };
    const auto size_off = [&](int k, uint32_t only) { if (const auto w = worn(v, kRimSizes[k]); !no_part(w) && (!only || w == only)) { off(w); if (const int i = shop::own::wheel(kRimSizes[k]); i >= 0) shop::own::base[i] = 0; } };   // base: or a wheel kit brings it back
    if (own) { if (l.size) { if (worn(v, kRimSizes[0]) != l.size) on(l.size); size_off(1, 0); }
        if (l.rear) { if (worn(v, kRimSizes[2]) != l.rear) on(l.rear); } else if (l.size) size_off(2, 0);
        for (const auto s : shop::kRimPlaces) if (const auto w = worn(v, s); !no_part(w)) off(w); }
    else { const bool none = no_part(worn(v, kRims)); if (l.rear && (ours || none)) size_off(2, l.rear); if (none) on(usual_rim(l.model)); }
    shop::mine = was; if (!t.empty()) { static int told = 0; if (++told <= 60) say(std::string(own ? "the model's own rims:" : "the game's rims:") + t); } return !t.empty();
}
// Everything that makes a car or mends it can bring a rim part back (a new car, a repair, the game's own garage). So this looks again and again; where eight tries change nothing it gives up on that car.
struct RimCar { NativeHandle car{}; uint64_t model = 0; int tries = 8; bool own = false; double calm = 0, rest = 0; bool rear = false; }; std::vector<RimCar> rim_cars;   // own: "Original Rims" was just bought, so also over a rim of the game that was chosen before; rear: our rear rim size is on it
RimCar& rim_car(NativeHandle v, uint64_t m) {
    for (auto& r : rim_cars) if (same(r.car, v)) { if (r.model != m) r = {v, m}; return r; }
    if (rim_cars.size() > 60) rim_cars.erase(rim_cars.begin()); rim_cars.push_back({v, m, 8, false, 0, .5}); return rim_cars.back();   // a car that is new here: its parts may still be on their way
}
void rim_again(NativeHandle v, uint64_t m, bool own) { auto& r = rim_car(v, m); const bool rear = r.rear; r = {v, m, 8, own}; r.rear = rear; }   // something else was chosen
int rims_keep(NativeHandle v, uint64_t m, double dt) {   // outside of a shop. 1 = this car shows the model's own rims, 0 = the game's, -1 = not known yet
    const auto* l = rim_line(m); auto& r = rim_car(v, m); if (r.rest > 0 && (r.rest -= dt) > 0) return -1;
    const bool own = rims_own(m) && r.tries > 0 && (r.own || !chosen_rim(v, m));
    if (own) r.rear = l->rear != 0;
    if (rim_parts(v, *l, own, r.rear)) { r.calm = 0; r.rest = .5; if (r.tries > 0 && --r.tries == 0) { r.own = false; say("a rim part of the game does not come off: this car keeps it"); return 0; } return own; }
    r.own = false; if (!own) r.rear = false; if (r.tries > 0 && r.tries < 8 && (r.calm += dt) >= 2) { r.calm = 0; ++r.tries; } return own;
}
Choice rims_shown(Choice c, NativeHandle v, uint64_t m) {   // what the car wears decides
    if (rim_line(m) && v.valid()) if (const auto& r = rim_car(v, m); r.tries <= 0 || (!r.own && chosen_rim(v, m))) c.look[kRimPick] = 1; return c;
}
void rims_tick(NativeHandle v, uint64_t m, double dt) { if (!rim_line(m) || !v.valid()) return; const int own = rims_keep(v, m, dt); if (own < 0) return; auto c = choice_of(m); c.look[kRimPick] = own ? 0 : 1; show_choice(c); }   // the car I sit in
void rims_near(double dt) {   // the other cars of ours: once a second
    static double wait_r = 0; if (rim_lines.empty() || swapping || again || (wait_r -= dt) > 0) return; wait_r = 1; static rcb::PoolCar pool[2048]; const int n = rcb::pool_cars(sc::game_image_base(), pool, int(std::size(pool))); const auto mine = car();
    for (int i = 0; i < n; ++i) if (rim_line(pool[i].model)) if (const auto c = sc::handle_of_entity(pool[i].at); c.valid() && !same(c, mine) && !same(c, doomed) && exists(c)) rims_keep(c, pool[i].model, 1);
}
void rims_made(NativeHandle v, uint64_t m, uint32_t given) {   // a car that has just been made; given: the rim it was just given, which can't be read back yet
    if (const auto* l = rim_line(m); l && rims_own(m) && (no_part(given) || usual_here(m, given))) { if (!no_part(given)) inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, given); rim_parts(v, *l, true); }
}
void rims_start() {   // first tick
    if (rim_lines.empty()) return; const int s = rcb::tirefix::put_in(sc::game_image_base(), true);
    say(s == rcb::tirefix::kIn ? std::format("tires without a rim part stay open: in, {} ms after the start of the plugin", rcb::tirefix::at_ms.load()) : std::string("tires without a rim part would close, so all cars have rims of the game: ") + rcb::tirefix::words(s) + rcb::tirefix::who_there(sc::game_image_base()));
}
// ---- in the shop ----
// "Original Rims" is looked at on a car with a rim of the game: that one comes off for the look, or both are drawn into each other, and goes back on with the next row or page. Bought: it stays off, but is remembered for "Game Rims" in the same visit.
struct RimLook { NativeHandle car{}; uint32_t rim[std::size(shop::kRimPlaces)]{}, size[std::size(kRimSizes)]{}; bool off = false, shown = false; } rim_look;   // off: they are off now; shown: they are back on only because "Game Rims" is being looked at
bool new_rim(NativeHandle v);
void rims_off(NativeHandle v, const RimLine& l) {
    bool any = false; for (const auto s : shop::kRimPlaces) any |= !no_part(rim_worn(v, s)); if (!any) return;
    if (!rim_look.off || !same(rim_look.car, v) || new_rim(v)) { rim_look.car = v; rim_look.off = true; for (size_t k = 0; k < std::size(shop::kRimPlaces); ++k) rim_look.rim[k] = rim_worn(v, shop::kRimPlaces[k]); for (size_t k = 0; k < std::size(kRimSizes); ++k) rim_look.size[k] = rim_worn(v, kRimSizes[k]); }
    rim_look.shown = false; rim_parts(v, l, true);
}
bool rims_back(NativeHandle v) {   // true = there was something to put back
    if (!rim_look.off || !same(rim_look.car, v)) return false; for (const auto s : shop::kRimPlaces) if (!no_part(rim_worn(v, s))) return false;   // a newer rim is on already
    rim_look.off = false; rim_look.shown = true; const bool was = shop::mine; shop::mine = true;
    for (size_t k = 0; k < std::size(kRimSizes); ++k) if (const auto w = worn(v, kRimSizes[k]), old = rim_look.size[k]; w != old) { if (!no_part(old)) inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, old, false); else if (!no_part(w)) inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, w); }
    for (const auto r : rim_look.rim) if (!no_part(r)) inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, r, false);
    shop::mine = was; say("the game's rims are back after the look"); return true;
}
bool new_rim(NativeHandle v) {   // a rim of the game that was not there when the visit began or when the model's own were bought
    for (size_t k = 0; k < std::size(shop::kRimPlaces); ++k) if (const auto w = rim_worn(v, shop::kRimPlaces[k]); !no_part(w) && w != shop::rim_over[k] && w != shop::rim_try && !(rim_look.shown && w == rim_look.rim[k])) return true; return false;
}
int rim_done = -1;   // the row of the page "Rims" that is done on the car
bool rims_begin(NativeHandle v, uint64_t m, int page) {   // the rows are being made: true = the game's rim is what the car shows
    if (exists(rim_look.car)) rims_back(rim_look.car); rim_look = {}; shop::rim_page = -1; shop::rim_try = 0; shop::rim_pick = rim_done = -1; shop::rim_sold = shop::rim_later = false; shop::rim_asked = 0; for (auto& o : shop::rim_over) o = 0;
    if (page < 0 || !rim_line(m) || !v.valid()) return false; const bool games = rims_shown(choice_of(m), v, m).look[kRimPick] != 0;
    if (!games) for (size_t k = 0; k < std::size(shop::kRimPlaces); ++k) shop::rim_over[k] = rim_worn(v, shop::kRimPlaces[k]);
    shop::rim_page = page; return games;
}
int rims_look(NativeHandle v) {   // what to show now: 0 the model's own, 1 the game's, -1 this car has no such rims
    const int p = shop::rim_page; if (p < 0) return -1; if (shop::put_row >= 0 && shop::put_page == p && shop::viewed == p) return shop::put_row;   // after a purchase the row stays put on, also while another page is open
    const int r = shop::row_shown(p); return r == 0 && shop::viewed != p && new_rim(v) ? 1 : r;
}
// Bought on the page "Rims": the game's part changes at once, one time (the shop puts what was bought before on again with every look; that is not fought). Not on a registered car: what is gone from
// it in there is taken out of its items with the next purchase. That one changes after driving out.
void rims_buy(NativeHandle v, uint64_t m) {
    int k = shop::rim_pick; if (k < 0 && shop::rim_sold && shop::rim_page >= 0 && shop::row_shown(shop::rim_page) == 1) k = 1;   /* a rim from "Rim Style" */ if (k == rim_done || shop::rim_page < 0) return; rim_done = k; if (const auto* l = k >= 0 && !shop::registered ? rim_line(m) : nullptr) { auto& r = rim_car(v, m); if (k == 0) r.rear = l->rear != 0; rim_parts(v, *l, k == 0, r.rear); }
}
// Our own rims are hidden while the page shows "Game Rims", so the car needs a rim of the game for as long, or one sees bare brake discs (seen with real keys, 29 Dec 2026). It goes on when the car has none for two looks in a row
// (a part counts a moment later) and comes off again with the next row or page. Also on a registered car, which gets its rim for good only outside.
void rims_try(NativeHandle v, uint64_t m, int shown) {
    static int bare = 0; const auto* l = shop::rim_page >= 0 && v.valid() ? rim_line(m) : nullptr; if (!l || shown < 0) { bare = 0; return; }
    if (shown == 0) { bare = 0; if (shop::rim_try) { if (!rim_parts(v, *l, true)) shop::rim_try = 0; } else rims_off(v, *l); return; }
    if (rims_back(v)) { bare = 0; return; }
    for (const auto s : shop::kRimPlaces) if (!no_part(rim_worn(v, s))) { bare = 0; return; }
    if (++bare < 2) return; bare = -2; shop::rim_try = usual_rim(m); rim_parts(v, *l, false, l->rear && rim_worn(v, kRimSizes[2]) == l->rear);
}
int rims_bought(NativeHandle v, uint64_t m) {   // outside again: what to save, -1 = nothing was chosen in this visit
    const int p = shop::rim_page; if (p < 0) return -1; if (shop::row_shown(p) != 0) rims_back(v); rim_look = {}; if (shop::rim_later.exchange(false)) shop::rims_are_games();
    int r = shop::row_shown(p); bool chosen = shop::rim_sold; if (r == 0 && new_rim(v)) r = 1, chosen = true;   // second line of defence: also a rim that came with a wheel kit
    if (!chosen) return -1; rim_again(v, m, r == 0); shop::rim_sold = false; return r;
}
#ifdef RCB_TEST
void rims_say(NativeHandle v, uint64_t m) {
    const auto* l = rim_line(m); if (!l) return say("rims: no line for this car"); const auto& r = rim_car(v, m); std::string t = std::format("rims: tire fix {}, part {}, size {:08x}:{:08x}, way {}, tries {}", rcb::tirefix::words(rcb::tirefix::state), zone_part(m, kRimAt), l->size, l->rear, l->way, r.tries);
    const auto s = shown_looks.find(base_of(m)); t += std::format("; saved {}, shown {}, page {} row {}, bought {}, over {:08x}; worn", choice_of(m).look[kRimPick], s != shown_looks.end() ? s->second.look[kRimPick] : -1, shop::rim_page.load(), shop::rim_page >= 0 ? shop::row_shown(shop::rim_page) : -1, shop::rim_sold.load(), shop::rim_over[0].load());
    for (const auto p : shop::kRimPlaces) t += std::format(" {:08x}", rim_worn(v, p)); t += " size"; for (const auto p : kRimSizes) t += std::format(" {:08x}", rim_worn(v, p)); t += "; materials (hidden in so many files):";
    for (const auto n : l->numbers) { bool hid = false; for (uint32_t i = 0; i < rcb::pieces::g_off_count; ++i) hid |= rcb::pieces::g_off[i].model == m && rcb::pieces::g_off[i].piece == n; t += hid ? std::format(" {}={}", n, rcb::pieces::show_piece(m, n, false, l->way)) : std::format(" {}=on", n); } say(t);
}
#endif
