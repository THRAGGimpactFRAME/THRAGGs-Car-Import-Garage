// kept.inc (part of modded_bodies.cpp): registered cars of the player that wear one of our bodies.
// A registered car = an item in the player's inventory (this is what the save keeps) + a tie on the car in the world (inventory number and GUID of the item).
// The item stays the game's own car, so the save stays good without this mod. What it wears of ours stands in our own file, modded_bodies_owned.txt:
//   own <GUID, 4 words> <body> <game car> <slot:item>...
// <body> is what the car should be. It can also be a game car: the game remembers the body the car had when it was REGISTERED, so a registered M4 that went back to the Jugular would come as an M4.
// Swap: the new car takes the tie of the old one. When the game makes the item's car again (delivery, garage, start) with another body, it gets the right one.
// How the tie is read and written was checked against PandaMart v8 (MIT, Copyright (c) 2026 Leering), shoplot.rs and shoplotcopy.rs.
struct Tie { int32_t id = 0; uint32_t g[4]{}; bool good() const { return (static_cast<uint32_t>(id) & 0xF0000000u) == 0xC0000000u && (g[0] | g[1] | g[2] | g[3]) && std::memcmp(g, rcb::owned::kGuid, 16); } bool is(const Tie& o) const { return !std::memcmp(g, o.g, 16); } };
constexpr uint64_t kTieRead = 0x55B7A478431ADA8FULL, kTieWrite = 0x9B10D2F10DC7C11EULL, kItemOfCar = 0xDE8970004F3DF5DEULL, kItemGet = 0x3B546F7668FF1710ULL;   // (car, int*, guid*), (int, car, guid*), (car) -> int, (int, guid*, out*, bool) -> bool
Tie tie_of(NativeHandle v) { alignas(16) int32_t id[4]{}; alignas(16) uint32_t g[16]{}; inv.call<void>(kTieRead, v, static_cast<int32_t*>(id), static_cast<uint32_t*>(g)); Tie t; t.id = id[0]; std::memcpy(t.g, g, 16); return t; }
void tie_to(NativeHandle v, int32_t id, const uint32_t* guid) { alignas(16) uint32_t g[16]{}; if (guid) std::memcpy(g, guid, 16); inv.call<void>(kTieWrite, id, v, static_cast<uint32_t*>(g)); }   // no guid: the tie is taken off
uint32_t item_id(const Tie& t) { alignas(16) uint32_t g[16]{}, out[64]{}; std::memcpy(g, t.g, 16); return inv.call<bool>(kItemGet, t.id, static_cast<uint32_t*>(g), static_cast<uint32_t*>(out), false) && out[0] == 0x80000000u ? 1u : 0u; }   // is the item in the inventory?
using Parts = std::vector<uint32_t>;   // every part a car wears, bought or from the factory
struct Kept { Tie tie; uint64_t body = 0, base = 0; std::vector<std::pair<uint32_t, uint32_t>> worn; Parts first; std::string plate; };   // first: what the game's own car wore before it got one of our bodies, see put_first
std::vector<Kept> kept; bool kept_loaded = false;
struct Origin { NativeHandle car; uint64_t base; bool tied, let; Parts first; }; std::vector<Origin> origins;   // cars this mod made since the start: which game car they were
std::vector<NativeHandle> asked;   // cars whose register question the player has answered in the shop: it is not put again for them
Tie moving{}; uint64_t moving_base = 0; const Kept* moving_look = nullptr; Kept moving_copy; Parts moving_first;      // of the swap that runs now
std::string guid_text(const Tie& t) { return std::format("{:08x}:{:08x}", t.g[2], t.g[3]); }
Kept* kept_of(const Tie& t) { if (t.good()) for (auto& k : kept) if (k.tie.is(t)) return &k; return nullptr; }
void save_kept() {
    const auto file = dir / "modded_bodies_owned.txt", fresh = dir / "modded_bodies_owned.new";
    { std::ofstream f(fresh); f << std::hex;
      for (const auto& k : kept) { f << "own"; for (auto w : k.tie.g) f << ' ' << w; f << ' ' << k.body << ' ' << k.base; for (const auto& [s, i] : k.worn) f << ' ' << s << ':' << i; f << '\n';
          if (!k.first.empty()) { f << "org"; for (auto w : k.tie.g) f << ' ' << w; for (auto i : k.first) f << ' ' << i; f << '\n'; }
          if (!k.plate.empty()) { f << "plt"; for (auto w : k.tie.g) f << ' ' << w; f << ' ' << k.plate << '\n'; } } if (!f.good()) return; }
    std::error_code ec; std::filesystem::rename(fresh, file, ec); if (ec) say("the list of your own cars could not be written: " + ec.message());
}
void load_kept() {
    if (kept_loaded) return; kept_loaded = true; std::ifstream f(dir / "modded_bodies_owned.txt"); std::string line;
    while (std::getline(f, line)) { std::istringstream in(line); in >> std::hex; std::string what; in >> what;
        if (what == "own") { Kept k; k.tie.id = static_cast<int32_t>(0xC0000000u); for (auto& w : k.tie.g) in >> w; if (!(in >> k.body >> k.base)) continue; std::string p; while (in >> p) if (const auto c = p.find(':'); c != std::string::npos) k.worn.push_back({static_cast<uint32_t>(std::stoul(p.substr(0, c), nullptr, 16)), static_cast<uint32_t>(std::stoul(p.substr(c + 1), nullptr, 16))}); kept.push_back(std::move(k)); }
        if (what == "org") { Tie t; t.id = static_cast<int32_t>(0xC0000000u); for (auto& w : t.g) in >> w; if (auto* k = kept_of(t)) { uint32_t i = 0; while (in >> i) k->first.push_back(i); } }
        if (what == "plt") { Tie t; t.id = static_cast<int32_t>(0xC0000000u); for (auto& w : t.g) in >> w; std::string x; in.get(); std::getline(in, x); if (!x.empty() && x.back() == '\r') x.pop_back(); if (auto* k = kept_of(t); k && x.size() < 16) k->plate = x; } }
    if (!kept.empty()) say(std::format("your own cars with one of our bodies: {}", kept.size()));
}
uint64_t base_of_car(NativeHandle v, uint64_t m) {   // which game car this one is in the save
    if (const auto* k = kept_of(tie_of(v))) return k->base; if (is_stock(m)) return m; for (const auto& o : origins) if (same(o.car, v)) return o.base;
    const int g = family_of(m); for (const auto& b : bodies) if (b.stock && b.group == g) return b.model; return 0;
}
// Registering: the game puts the catalog number of the car into the player's list, and it reads that from the car's record in its item list (record: +0x08 item number, +0x14 catalog number, +0x18 model).
// Our bodies were made from the '77 Phoenix and still said its number: a registered M4 became a Phoenix. So each of our records says the number of the game car the body belongs to.
constexpr uint32_t kUsualItem[] = {0x90680c90 /*Gauntlet Hellfire*/, 0xe61a7eeb /*'19 Buffalo*/};   // two records for one car: this is the one from the street
struct Catalog { uint64_t model; uint32_t item; uintptr_t at; }; std::vector<Catalog> catalog;
bool find_catalog() {
    if (!catalog.empty()) return true; const auto game = sc::game_image_base(); uint64_t any = 0; for (const auto& b : bodies) if (b.stock) { any = b.model; break; } if (!any || !car_record(game, any)) return false;   // also checks the version of the game
    const auto all = rcb::at<uintptr_t>(game + 0xA922F20), base = rcb::at<uintptr_t>(game + 0xAB83EC0); if (!all) return false; const auto n = rcb::at<uint32_t>(all + 0x14); const auto rows = rcb::at<uintptr_t>(all + 0x18); if (!rows || n > 20000) return false;
    for (uint32_t i = 0; i < n; ++i) { const auto r = rcb::at<uint32_t>(rows + 4ull * i); if (!r || rcb::at<uint8_t>(base + r + 0x19) != 1) continue; const auto item = rcb::at<uint32_t>(base + r + 0x20); const auto rec = rcb::at<uintptr_t>(base + r + 0x10); if (!item || !rec || rcb::at<uint32_t>(rec + 8) != item) continue;
        const auto model = rcb::at<uint64_t>(rec + 0x18); if (family_of(model) >= 0) catalog.push_back({model, item, rec + 0x14}); }
    return !catalog.empty();
}
uint32_t catalog_of(uint64_t game_car) { uint32_t first = 0; for (const auto& c : catalog) if (c.model == game_car) { const auto n = rcb::at<uint32_t>(c.at); if (std::find(std::begin(kUsualItem), std::end(kUsualItem), c.item) != std::end(kUsualItem)) return n; if (!first) first = n; } return first; }
void say_catalog(uint64_t mine, uint64_t base) {   // mine: the body I sit in, base: its game car; all other bodies keep theirs, or get the first game car of their group
    if (!find_catalog()) return; static bool first = true; int n = 0;
    for (const auto& c : catalog) { if (is_stock(c.model) || (c.model != mine && !first)) continue; uint64_t b = c.model == mine ? base : 0; if (!b) { const int g = family_of(c.model); for (const auto& x : bodies) if (x.stock && x.group == g) { b = x.model; break; } }
        const auto want = b ? catalog_of(b) : 0u; if (want && rcb::at<uint32_t>(c.at) != want) { rcb::put(c.at, want); ++n; } }
    if (n) say(std::format("{} bodies say the catalog number of their game car", n)); first = false;
}
std::vector<std::pair<uint32_t, uint32_t>> worn_now(NativeHandle v) { std::vector<std::pair<uint32_t, uint32_t>> t; const auto add = [&](uint32_t s) { if (const auto i = worn(v, s); i && i != ~0u) t.push_back({s, i}); }; for (auto s : kSlots) add(s); for (auto s : kUpgrades) add(s); for (auto s : carry::kExtra) add(s); carry::clean(t); return t; }
void kept_put(NativeHandle v, uint64_t m, const Tie& t, uint64_t base, const Kept* look = nullptr) {   // this item now wears body m; look: it got back what stands in the list
    auto* k = kept_of(t); if (!k && m == base) return;   // the game's own car, never changed: the game does it all
    auto w = look && look->body == m ? look->worn : worn_now(v); carry::clean(w);   /* a car just made still says its factory parts: that went into the list, and the restart after that brought the car without its paint and upgrades (28 Dec 2026) */ if (k && k->body == m && k->worn == w) return; const bool fresh = !k || k->body != m;
    if (!k) { kept.push_back({}); k = &kept.back(); k->tie = t; k->base = base; } k->body = m; k->worn = std::move(w); save_kept(); if (fresh) say("your own car " + guid_text(t) + (is_stock(m) ? ": the game's body is remembered" : ": this body is remembered"));
}
// "Original Jugular" is a newly made Jugular with whatever the game puts on it: a kit, a bumper or stripes the player had bought were gone after a look at one of our bodies (28 Dec 2026).
// So all parts of the game's car are noted before its first body of ours and put back when it returns to its own. The list is the one the game itself walks (image+4E68240): parts component +304 count, +308 the parts, part +20 its name.
Parts parts_on(NativeHandle v) {
    Parts t; const auto b = sc::game_image_base(); const auto e = rcb::entity_of(v); uint32_t id = 0, n = 0; if (!e || !rd(e + 0x9C, id) || !id) return t;
    const auto of = [](uintptr_t f, uint32_t i) -> uintptr_t { __try { return reinterpret_cast<uintptr_t (*)(uint32_t)>(f)(i); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } };
    const auto list = of(b + 0x04E68150, id); uintptr_t all = 0; if (!list || !rd(list + 0x304, n) || !rd(list + 0x308, all) || n > 1000) return t;
    for (uint32_t i = 0; i < n; ++i) { uintptr_t part = 0; uint32_t name = 0; if (rd(all + 8ull * i, part) && part && rd(part + 0x20, name) && name) t.push_back(name); } return t;
}
uint32_t place_of(uint32_t item) { const auto f = reinterpret_cast<uint32_t (*)(uint32_t)>(rcb::shop::o_slot.load()); return f ? f(item) : 0; }
struct First { NativeHandle car; Parts want; int tries = 0; double wait = 0; } first_check;
int put_first(NativeHandle v, const Parts& want, bool all) {   // all: at once after the car was made; else only what is still missing and nothing else puts on
    if (want.empty()) return 0; const Parts now = parts_on(v); if (now.empty()) return 0; int on = 0, off = 0; const auto has = [](const Parts& p, uint32_t i) { return std::find(p.begin(), p.end(), i) != p.end(); };
    const auto others = [&](uint32_t s) { return s == kTracker || s == 0xa622a940 || s == 0xa239ac32 || std::find(std::begin(kSlots), std::end(kSlots), s) != std::end(kSlots) || std::find(std::begin(kUpgrades), std::end(kUpgrades), s) != std::end(kUpgrades) || carry::extra(s); };   // these have their own rules
    Parts places; for (auto i : want) places.push_back(place_of(i));
    for (auto i : now) if (const auto s = place_of(i); s && !has(want, i) && !has(places, s) && !others(s)) { inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, i); ++off; }
    for (size_t k = 0; k < want.size(); ++k) if (places[k] && !has(now, want[k]) && places[k] != kTracker && (all || !others(places[k]))) { inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, want[k], false); ++on; }
    say(std::format("original parts: {} of {} on, {} off", on, want.size(), off)); return on + off;
}
void first_tick(double dt) { if (!first_check.tries || (first_check.wait -= dt) > 0) return; first_check.wait = .7; --first_check.tries; if (!exists(first_check.car) || !put_first(first_check.car, first_check.want, false)) first_check.tries = 0; }
void kept_before(NativeHandle v, uint64_t now, uint64_t m, const Kept* look) {   // start(): what the old car is
    moving_first.clear(); if (v.valid()) { if (const auto* k = kept_of(tie_of(v))) moving_first = k->first; else for (const auto& o : origins) if (same(o.car, v)) moving_first = o.first;
        if (!look && is_stock(now) && !is_stock(m) && now == base_of_car(v, now)) if (auto p = parts_on(v); !p.empty()) moving_first = std::move(p); }
    moving = v.valid() ? tie_of(v) : Tie{}; moving_base = v.valid() ? base_of_car(v, now) : 0; moving_look = nullptr; if (!look) return; moving_copy = *look; moving_look = &moving_copy;
    if (look->body != m) return; const auto of = [&](uint32_t s) { for (const auto& [slot, item] : look->worn) if (slot == s) return item; return 0u; };
    for (size_t i = 0; i < std::size(kSlots); ++i) paint[i] = of(kSlots[i]);
    upgrades.clear(); for (auto s : kUpgrades) if (const auto i = of(s); i && !carry::never_sold(i)) upgrades.push_back({s, i, 0, 1});
    extras = carry::extras(extras, &look->worn);
}
// A registered car keeps three more things (27 Dec 2026): its serial number (note 0x45EEBD7D, the item has the same one: without it the shops call the car unregistered), its ID (identity.hpp: without it the game makes "its" car again next to ours) and its plate.
constexpr int32_t kSerial = 0x45EEBD7D; constexpr uint64_t kNoteOn = 0xCB9B2320262E3240ULL, kNoteGet = 0x889D0264BB249D8DULL, kNoteSet = 0xAD59F6F01770B280ULL;   // DECOR_EXIST_ON, DECOR_GET_INT, DECOR_SET_INT
struct Plate { NativeHandle car; std::string text; int tries = 0; double wait = 0; bool bought = false; } plate;   // the plate of a new car is ready a moment later, see carry_plate
void plate_tick(double dt) {
    if (!plate.tries || (plate.wait -= dt) > 0) return; plate.wait = .5; if (!exists(plate.car)) { plate.tries = 0; return; }
    std::string now; if (sc::read_vehicle_plate_text(plate.car, now) && now == plate.text) { plate.tries = 0; return; }
    sc::set_vehicle_plate_text(plate.car, plate.text, nullptr); --plate.tries;
}
// The plate is a part like any other: slot 0xa622a940 holds one of 722 parts with a fixed text, and as long as a car wears one the game draws that text, whatever else is written (image+1293f30, found 28 Dec 2026).
// A new car comes with a part of its own, so the plate changed with the body. Now the old car's part goes along; where it had none the new one's goes off and the text is written.
constexpr uint32_t kPlateText = 0xa622a940, kPlateLook = 0xa239ac32;   // look: the picture behind the text (flamingo, bass, ...), 189 of them
void carry_plate(NativeHandle old, NativeHandle made) {
    const auto some = [](uint32_t i) { return i && i != ~0u; }; const uint32_t was = worn(old, kPlateText), now = worn(made, kPlateText);
    if (some(was) && was != now) inv.call<void>(h::SET_VEHICLE_MOD_ADD, made, was, false); else if (!some(was) && some(now)) inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, made, now);
    if (const uint32_t look = worn(old, kPlateLook); some(look) && look != worn(made, kPlateLook)) inv.call<void>(h::SET_VEHICLE_MOD_ADD, made, look, false);
    std::string text; if (sc::read_vehicle_plate_text(old, text)) plate = {made, text, 4, .3, some(was)}; say(std::format("plate {:08x}>{:08x} '{}'", now, was, text));
}
// After a restart the game knew no text any more for a registered car that had changed its body and made one up ("BOB RU", 28 Dec 2026). So the text is noted with the car and written again once each time the game makes the car. A bought text is a part and needs none of this.
bool own_text(NativeHandle v) { const auto i = worn(v, kPlateText); return !i || i == ~0u; }
void note_plate(Kept& k) {   // after a change of the body; bought: the old car wore a text of the shop (the new one still has its own part at this moment)
    if (plate.bought) { if (!k.plate.empty()) { k.plate.clear(); save_kept(); } return; }
    if (k.plate.empty() && !plate.text.empty()) { k.plate = plate.text; save_kept(); } else if (!k.plate.empty()) plate.text = k.plate;
}
std::vector<std::pair<NativeHandle, uintptr_t>> plated;   // cars that were looked at already: ID and the car itself, a car that is called back can have the same ID
void right_plate(NativeHandle c, const Kept& k) {
    if (k.plate.empty() || plate.tries || rcb::owned::inside || std::any_of(plated.begin(), plated.end(), [&](const auto& p) { return same(p.first, c) && p.second == rcb::entity_of(c); })) return;
    std::string now; if (!sc::read_vehicle_plate_text(c, now) || now.empty()) return; if (plated.size() > 100) plated.erase(plated.begin()); plated.push_back({c, rcb::entity_of(c)});
    if (now == k.plate || !own_text(c)) return; plate = {c, k.plate, 4, .1}; say(std::format("the plate of your own car is put right: '{}' > '{}'", now, k.plate));
}
double kept_clock = 0; carry::Settle settle;
uint64_t car_key(NativeHandle v) { uint32_t id = 0; const auto e = rcb::entity_of(v); if (e) rd(e + 0x9C, id); return static_cast<uint64_t>(e) << 16 ^ id; }   // the thing in the world: a car that is called back is another one
uint64_t tie_key(const Tie& t) { return uint64_t(t.g[2]) << 32 | t.g[3]; }
bool put_noted(NativeHandle v, const Kept& k) {   // true: this car was made a moment ago, its list is not written yet (carry.hpp)
    if (!settle.open(car_key(v), tie_key(k.tie), kept_clock)) return false; const auto wears = [&](uint32_t s) { return worn(v, s); }; std::string t;
    const auto put = [&](const auto& places) { for (const auto& [slot, item] : carry::missing(k.worn, places, wears)) { inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, item, false); t += std::format(" {:08x}:{:x}", slot, item); } };
    put(kUpgrades); put(carry::kExtra); if (!t.empty()) say("your own car " + guid_text(k.tie) + ": put back what was bought:" + t); return true;
}
void kept_after(NativeHandle& made, NativeHandle& old, uint64_t m) {   // step(): the new car stands. Afterwards made and old can have each other's ID
    if (origins.size() > 200) origins.erase(origins.begin()); if (!old.valid()) return; carry_plate(old, made); bool tied = false; if (std::any_of(asked.begin(), asked.end(), [&](const auto& a) { return same(a, old); })) asked.push_back(made);
    if (moving.good()) { tie_to(old, moving.id, nullptr); tie_to(made, moving.id, moving.g); const auto t = tie_of(made); tied = t.is(moving) && t.good();
        if (tied) {
            if (inv.call<bool>(kNoteOn, old, kSerial)) { const auto n = inv.call<int32_t>(kNoteGet, old, kSerial), other = inv.call<bool>(kNoteOn, made, kSerial) ? inv.call<int32_t>(kNoteGet, made, kSerial) : 0; inv.call<bool>(kNoteSet, made, kSerial, n); inv.call<bool>(kNoteSet, old, kSerial, other); }
            rcb::owned::marks(inv, made);
            if (const int e = rcb::identity::exchange(old, made)) say("the new car could not take over the ID of the old one, code " + std::to_string(e)); else { std::swap(old, made); plate.car = made; if (first_check.tries) first_check.car = made; if (fitted.valid()) fitted = made; }
            kept_put(made, m, moving, moving_base, moving_look); if (auto* k = kept_of(moving)) { if (k->first != moving_first) { k->first = moving_first; save_kept(); } if (plate.tries) note_plate(*k); plated.push_back({made, rcb::entity_of(made)}); settle.known(car_key(made)); }
        } else { tie_to(old, moving.id, moving.g); say("your own car " + guid_text(moving) + ": the new car could not be tied to it"); } }
    std::erase_if(origins, [&](const auto& o) { return same(o.car, made); }); origins.push_back({made, moving_base, tied, false, moving_first});
}
void kept_mine(NativeHandle v, uint64_t mine) {   // the car I sit in: is it registered, and what does it wear?
    if (!mine || family_of(mine) < 0) return; const auto t = tie_of(v); if (!t.good()) return; const auto* k = kept_of(t); if (k ? k->body != mine : is_stock(mine)) return;   // another body than in the list: the game made it, kept_back() changes it
    if (rcb::owned::inside || shop_visit) { settle.in_shop(tie_key(t), kept_clock); settle.known(car_key(v)); if (k) return; }   // in a shop the car also wears what is only looked at, and just after it the parts that stand in for our rows: that is written down later
    else if (k && put_noted(v, *k)) return;
    else for (const auto s : carry::kSignPlaces) if (const auto i = uint32_t(worn(v, s)); carry::never_sold(i)) { inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, i); say(std::format("a part of a shop row was left on the car: {:08x} is taken off", i)); }
    kept_put(v, mine, t, base_of_car(v, mine));
    if (auto* k = kept_of(t); k && k->first.empty()) for (const auto& o : origins) if (same(o.car, v) && !o.first.empty()) { k->first = o.first; save_kept(); say(std::format("its {} original parts are remembered too", o.first.size())); break; }   // changed first, registered afterwards (28 Dec 2026)
}
void kept_far() {   // left far behind: the game may put it away, as it does with its own
    const auto v = car(); const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, player(), true);
    for (auto& o : origins) if (o.tied && !o.let && !same(o.car, v)) { if (!exists(o.car)) { o.let = true; continue; } const auto c = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, o.car, true);
        if (std::hypot(c.x - p.x, c.y - p.y) > 250.f && !anyone_in(o.car)) { natives::AlignedHandle a(o.car); inv.call<void>(0xBE729DC69D64058BULL, &a); o.let = true; say("your own car was left behind: the game may put it away"); } }
}
struct Later { std::string id; double at; }; std::vector<Later> later;   // cars that got their body back a moment ago: not again at once
NativeHandle seated() { const auto v = car(); return v.valid() && inv.call<bool>(0x124601077D955A79ULL, player()) ? v : NativeHandle{}; }   // car() is still the last car after getting out; IS_PED_SITTING_IN_ANY_VEHICLE(ped) -> bool
struct OnlyOne { std::string id; NativeHandle car; double since, last; }; std::vector<OnlyOne> only_one;   // the car that was there first for each registered car
void kept_single(NativeHandle c, const Tie& t) {   // Scooter Bros makes a new car and leaves the old one where it stood (27 Dec 2026): only one may stay
    const auto id = guid_text(t); const auto it = std::find_if(only_one.begin(), only_one.end(), [&](const auto& s) { return s.id == id; });
    if (it == only_one.end()) { only_one.push_back({id, c, 0, -99}); return; } if (same(it->car, c)) return;
    if (!exists(it->car) || !tie_of(it->car).is(t)) { *it = {id, c, 0, -99}; return; }
    if (kept_clock - it->last > 6) it->since = kept_clock; it->last = kept_clock;
    if (kept_clock - it->since < 5 || rcb::owned::inside || anyone_in(it->car)) return;   // the game gets a moment to do it itself
    const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, player(), true), a = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, it->car, true), b = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, c, true);
    const float old_far = std::hypot(a.x - p.x, a.y - p.y); if (old_far < 60.f || old_far < std::hypot(b.x - p.x, b.y - p.y)) return;   // never the one close by
    const auto d = it->car; *it = {id, c, 0, -99}; tie_to(d, t.id, nullptr); inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, d, true, true);
    say("your own car " + id + " was called back: " + (rcb::remove_car(d) ? "the one left behind is gone" : "the one left behind stays"));
}
bool kept_back(NativeHandle c) {   // a game car close by: is it one of the list, made again by the game?
    if (!exists(c)) return false; const auto t = tie_of(c); auto* k = kept_of(t); if (!k || doomed.valid()) return false; const auto v = seated(); if (inv.call<uint64_t>(h::GET_ENTITY_MODEL, c) == k->body) { kept_single(c, t); right_plate(c, *k); if (!rcb::owned::inside && !shop_visit) put_noted(c, *k); if (!rcb::owned::inside) air_right(c, k->body, same(c, v)); return false; } const auto id = guid_text(t);
    if (v.valid() && !same(c, v) && tie_of(v).is(t)) return false;   // I sit in the right one
    std::erase_if(later, [](const auto& l) { return l.at < kept_clock; }); if (std::any_of(later.begin(), later.end(), [&](const auto& l) { return l.id == id; })) return false;
    { const auto a = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, c, true), p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, player(), true); if (std::hypot(a.x - p.x, a.y - p.y) > 120.f) return false; }   // far away: when I come near
    const bool sit = same(c, v); if (inv.call<float>(h::GET_ENTITY_SPEED, c) > .5f || (!sit && anyone_in(c))) { static std::string told; if (told != id) { told = id; say("your own car " + id + " comes with another body and is still driven: it changes when it stands"); } return false; }
    static rcb::PoolCar pool[2048]; const int n = rcb::pool_cars(sc::game_image_base(), pool, int(std::size(pool)));
    for (int j = 0; j < n; ++j) if (family_of(pool[j].model) >= 0) if (const auto d = sc::handle_of_entity(pool[j].at); d.valid() && exists(d) && !same(d, v) && !same(d, c) && tie_of(d).is(t)) { tie_to(d, t.id, nullptr); inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, d, true, true); say(rcb::remove_car(d) ? "the car it had before is gone" : "the car it had before stays"); }
    later.push_back({id, kept_clock + 30}); say("your own car " + id + " came with another body: it gets its own back"); start(k->body, true, false, c, k); return true;
}
void kept_tick(double dt) {   // one small piece in each tick; round about once a second
    static int at = 0; static double wait = 0; static std::vector<NativeHandle> near_by; kept_clock += dt; if (swapping) return; plate_tick(dt); first_tick(dt);
    const auto mine = [](NativeHandle v) { return v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0ull; };
    if (at == 0) { if ((wait -= dt) > 0) return; wait = .8; load_kept(); const auto v = car(); timed("-own mine", [&] { kept_mine(v, mine(v)); }); at = 1; return; }
    if (at == 1) { const auto v = car(); const auto m = mine(v); const bool ours = m && family_of(m) >= 0 && !is_stock(m); timed("-own number", [&] { say_catalog(ours ? m : 0, ours ? base_of_car(v, m) : 0); }); at = 2; return; }
    if (at == 2) { timed("-own far", [] { kept_far(); }); at = kept.empty() ? 0 : 3; return; }
    if (at == 3) { near_by.clear(); timed("-own list", [&] { static rcb::PoolCar pool[2048]; const int n = rcb::pool_cars(sc::game_image_base(), pool, int(std::size(pool))); for (int i = 0; i < n; ++i) if (family_of(pool[i].model) >= 0) if (const auto c = sc::handle_of_entity(pool[i].at); c.valid()) near_by.push_back(c); }); at = 4; return; }
    timed("-own ties", [&] { for (int i = 0; i < 2 && !near_by.empty(); ++i) { const auto c = near_by.back(); near_by.pop_back(); if (kept_back(c)) { near_by.clear(); break; } } });
    if (near_by.empty()) at = 0;
}
#ifdef RCB_TEST
void tell_ties() {   // "tie": the car I sit in and every car in the world with a tie
    const auto v = car(); static rcb::PoolCar pool[2048]; const int n = rcb::pool_cars(sc::game_image_base(), pool, int(std::size(pool))); int k = 0; const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, player(), true);
    for (int i = 0; i < n; ++i) { const auto c = sc::handle_of_entity(pool[i].at); if (!c.valid() || !exists(c)) continue; const auto t = tie_of(c); const bool me = same(c, v); if (!me && !t.id && !t.g[3]) continue; const auto q = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, c, true); ++k;
        say(std::format("tie{} model {:016x} item {:08x} inventory {:08x} guid {:08x} {:08x} {:08x} {:08x} in the list {} at {:.0f} m", me ? " (mine)" : "", pool[i].model, uint32_t(inv.call<int32_t>(kItemOfCar, c)), uint32_t(t.id), t.g[0], t.g[1], t.g[2], t.g[3], t.good() ? item_id(t) : 0u, std::hypot(q.x - p.x, q.y - p.y)));
        if (const auto* r = kept_of(t)) { const auto w = worn_now(c); const auto of = [](const auto& l, uint32_t s) { for (const auto& [a, i] : l) if (a == s) return i; return 0u; };   // the car against its line in the list
            say(std::format("tie wears {} parts, noted {}: {}; paint {:08x} {:08x}, finish {:08x} {:08x}, width {:08x} {:08x}, upgrade {:08x} {:08x}", w.size(), r->worn.size(), w == r->worn ? "same" : "DIFFERENT", of(w, sc::kSlotPaint1), of(r->worn, sc::kSlotPaint1), of(w, kFinish), of(r->worn, kFinish), of(w, kWidth), of(r->worn, kWidth), of(w, 0xcf237743u), of(r->worn, 0xcf237743u))); } }
    say(std::format("tie: {} of {} cars; remembered {}", k, n, kept.size()));
}
#endif
