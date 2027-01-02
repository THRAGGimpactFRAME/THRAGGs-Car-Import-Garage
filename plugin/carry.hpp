#pragma once
// What goes along from a car to the car that takes its place: another body, another logo or the hawk of the Trackhawk, colors that need a fresh car, a registered car the game
// made again. A new car starts with the parts of the factory, so everything that was bought has to be put on again. No game calls in here: the same code is checked outside the
// game (plugin/tests/carry_test.cpp).
// Until 1 Jan 2027 only the paints, the wheels (kSlots) and the upgrades (kUpgrades, modded_bodies.cpp) went along: stickers, neon, bulbs, exhaust flame, trim, plate design and the
// rest of the performance and wheel pages were gone after such a change, and the list of registered cars never knew them (reported in play).
#include <cstdint>
#include <utility>
#include <vector>

namespace rcb::carry {
using Worn = std::vector<std::pair<uint32_t, uint32_t>>;   // place (slot), part

// Places the car mod shop sells on our cars that kSlots and kUpgrades do not have. Each fits every car, so a part of the old car can go onto the new one.
inline constexpr uint32_t kExtra[] = {
    0xae6293fd /*stickers_windscreen_front*/, 0x6ae72f96, 0x574ac2cd /*stickers_windscreen_rear*/, 0xe9e16d84 /*stickers_bumper_rear*/, 0x45080836, 0x805d8f10, 0x46268fee,
    0x52b492a1 /*lightmod_neonlight_front*/, 0xd0a6f538 /*neon*/, 0x15ceb2aa /*neon*/, 0xdba01671 /*lightmod_headlights: bulbs*/,
    0xe6190438 /*plate design*/, 0xd2d6addc /*manufacturer_trim_presets*/, 0x2a1b3fe0 /*exhaust_vfx*/,
    0x6dde2344, 0xa4ad2aca, 0x4c41a65e, 0x7280f71f /*performance*/,
    0x90c4ff07, 0x113e14bb, 0x69916bd7, 0xe3bfb1ac, 0x9377c44b, 0x1713bfaf, 0xae729cc4 /*wheel page: tyres, their writing and smoke*/};

// Every place the shop's own list of a CAR names (tree 497f3bbe, tools/scratch-modshop, 27 Dec 2026). modded_bodies.cpp checks when it is built that each one is handled:
// carried along, kept off our cars on purpose (ownbody.hpp), or one of the few with rules of their own.
inline constexpr uint32_t kSold[] = {
    0x9bbfb64c, 0x8a4a3454, 0x45080836, 0x805d8f10, 0x46268fee, 0x6ae72f96, 0x574ac2cd, 0xe9e16d84, 0x52b492a1, 0xd0a6f538, 0x15ceb2aa, 0xa239ac32, 0xe6190438,
    0x659da09b, 0xad04b881, 0x0796d948, 0x8cb81681, 0x1b5879f1, 0xc56221ac, 0xe7a4b1f5, 0x0c11ae5a, 0xb32aea33, 0x473ddc0c, 0x7057084c, 0x731d1927, 0x2d2f5cab,
    0x8d48fd33, 0x18ec47fb, 0x4c083a4d, 0xe646752c, 0x8d608ff1, 0x170c3d78, 0x0d18aab9, 0x8fa5bfc6, 0xbf7dcc43, 0x1c9dd6fe, 0x626a2997, 0x315ddfc7, 0x86795afc,
    0xbc96a7e5, 0x138dff3f, 0x1966440b, 0xbe7ef588, 0xa44b452a, 0xff4fb4a6, 0x707a6c65, 0xd2d6addc, 0x1ead7c99, 0x1e614435, 0xff8794da, 0x29cb01de, 0x253270ab,
    0x481a4c23, 0x4149e54f, 0xa0e3ab7f, 0x5a4394ab, 0x47f5fa25, 0x80116e55, 0xa4148d12, 0x2a1b3fe0, 0x661831ad, 0xd3933991, 0xee6777a4, 0xf55a8915, 0x050257b2,
    0x6a3db192, 0x2012e970, 0x11e06ead, 0x1324c9da, 0xba5dedee, 0x6dde2344, 0xda2aa669, 0x03bc4fb4, 0xcf237743, 0xa4ad2aca, 0x4c41a65e, 0x814a6407, 0x7280f71f,
    0x90c4ff07, 0x1e262ed5, 0x5fbd8e4d, 0x69916bd7, 0xe3bfb1ac, 0x9377c44b, 0x1713bfaf, 0x74d5e091, 0x752c1a7b, 0x3997fad5, 0xf977af0d, 0x75705483, 0xa49e0f7d,
    0x3957be3f, 0x07e6c5f6, 0x7e462aec, 0x2e3acce1, 0x25a87527, 0xfee28844};

// Parts no shop of the game sells. The plugin's shop rows borrow them (variants.hpp); one that is on a car is a leftover of a visit and is never noted, carried or kept.
// (Found on a registered Trackhawk: its lamp tint was noted as 094b7189.)
inline constexpr uint32_t kNeverSold[] = {0x094b7189, 0x00c2ad42, 0x00f1dd2e, 0x0af12546, 0x0b4bf9d8, 0x0b53f483, 0x0f976910, 0x0871ffa1, 0x091a58b2, 0x070d841b};
inline constexpr uint32_t kSignPlaces[] = {0x1ead7c99 /*lamp tint*/, 0x8fa5bfc6 /*window tint*/, 0xae6293fd, 0x574ac2cd /*window stickers*/};   // where they can be

constexpr bool none(uint32_t item) { return item == 0 || item == ~0u; }
constexpr bool extra(uint32_t slot) { for (const auto x : kExtra) if (x == slot) return true; return false; }
constexpr bool never_sold(uint32_t item) { for (const auto x : kNeverSold) if (x == item) return true; return false; }
inline uint32_t at(const Worn& w, uint32_t slot) { for (const auto& [s, i] : w) if (s == slot) return i; return 0; }
inline void clean(Worn& w) { std::erase_if(w, [](const auto& p) { return none(p.second) || never_sold(p.second); }); }

// The parts of the other places for the new car. noted: what the list of registered cars holds for it (kept.inc), nullptr for a car that is not registered.
// Place by place the note wins; where it says nothing the part of the car that goes stays on (lines written before 1 Jan 2027 know none of these places).
inline Worn extras(const Worn& on_old, const Worn* noted) {
    Worn r;
    for (const auto slot : kExtra) { uint32_t i = noted ? at(*noted, slot) : 0; if (none(i) || never_sold(i)) i = at(on_old, slot); if (!none(i) && !never_sold(i)) r.push_back({slot, i}); }
    return r;
}

// A registered car the game has made again (start of the game, garage, delivery) wears what the game's own save knows, which is not all that was bought. What the list notes for these places
// and the car does not wear goes on again, BEFORE the list is written anew: the other way round the list took over the factory parts and the purchases were lost (1 Jan 2027).
template <class Slots, class Wears> Worn missing(const Worn& noted, const Slots& places, Wears&& wears) {
    Worn r;
    for (const auto slot : places) { bool sign = false; for (const auto s : kSignPlaces) sign |= s == slot && !extra(s); const auto i = at(noted, slot); if (!sign && !none(i) && !never_sold(i) && wears(slot) != i) r.push_back({slot, i}); }
    return r;
}
// When to do so: for some seconds from the first sight of a car; never for one that was just in a shop, whose purchases the list does not know yet.
struct Settle {
    struct One { uint64_t car; double until; }; std::vector<One> seen; std::vector<std::pair<uint64_t, double>> shop;   // car: the thing in the world, shop: the registered car (its ID) and when it was last in a shop
    void in_shop(uint64_t id, double now) { for (auto& [i, t] : shop) if (i == id) { t = now; return; } shop.push_back({id, now}); }
    void known(uint64_t car) { for (auto& o : seen) if (o.car == car) { o.until = -1; return; } if (seen.size() > 200) seen.erase(seen.begin()); seen.push_back({car, -1}); }
    bool open(uint64_t car, uint64_t id, double now) {   // true: put back what is missing and do not write the list yet
        for (const auto& o : seen) if (o.car == car) return now < o.until;
        for (const auto& [i, t] : shop) if (i == id && now - t < 30.) { known(car); return false; }
        if (seen.size() > 200) seen.erase(seen.begin()); seen.push_back({car, now + 6.}); return true; }
};
}
