// setup.inc (part of modded_bodies.cpp): the pages "Ride Height", "Wheel Tilt", "Track Width", "Headlight Brightness", "Engine Power", "Engine Sound", strength ... in the game's car mod shops, and what keeps them on the cars.
// Table, values and file: setup.hpp. The wheels: stance.hpp. Saved for the registered car (GUID of its item), for other cars for their kind; lamps and sound always for the kind, the game keeps those per model.
namespace su = rcb::setup; namespace stn = rcb::stance;
constexpr bool setup_page(int p) { return p >= kPgSetup1 && p <= kPgSetupLast; }
int setup_look[su::kN]; bool setup_looks = false, setup_hold = false /* test build: a look without a shop */;      // rows looked at or bought in the shop, not saved yet
bool setup_stance = false, setup_anew = false; int stance_ok = 0;   // does any car stand otherwise than the game has it; a fresh car is due (sound); 0 not tried, 1 works, -1 not on this game version
unsigned setup_version = 1;                            // goes up with every change
void setup_clear() { std::fill(setup_look, setup_look + su::kN, su::kUnset); setup_looks = false; }
bool our_body(uint64_t m) { return m && family_of(m) >= 0 && !is_stock(m); }
uint64_t setup_line(uint64_t m) { return su::book.made.count(m) ? m : base_of(m); }   // the launcher writes a line for each version of the Trackhawk, or only for the first
std::string setup_name(NativeHandle v) { const auto t = tie_of(v); return t.good() ? su::car_name(t.g) : std::string(); }
int setup_get(const std::string& car, uint64_t m, int i) {   // saved values stand under base_of(m), the launcher's under the model itself
    const uint64_t key = base_of(m); if (su::kItems[i].per_car && !car.empty()) if (const auto a = su::book.saved.find(car); a != su::book.saved.end() && a->second.v[i] != su::kUnset) return a->second.v[i];
    if (const auto a = su::book.saved.find(su::model_name(key)); a != su::book.saved.end() && a->second.v[i] != su::kUnset) return a->second.v[i]; return su::book.start(setup_line(m), i);
}
void setup_changed() {
    ++setup_version; const auto stands = [](const su::Vals& x) { for (int i = su::kHeightF; i <= su::kTrackR; ++i) if (x.v[i] != su::kUnset && x.v[i] != 0) return true; return false; };
    setup_stance = false; for (const auto& [k, x] : su::book.saved) setup_stance |= stands(x); for (const auto& [k, x] : su::book.made) setup_stance |= stands(x);
}
void glow_apply(uint64_t m, int percent) {   // show_choice() gives it to the lamps
    bool other = false; for (const auto& g : rcb::g_looks) if (base_of(g.model) == base_of(m)) { const float want = float(percent) / 100.f; const auto f = front_glow.find(g.model); if ((f == front_glow.end() ? 1.f : f->second) != want) { front_glow[g.model] = want; other = true; } }
    if (const auto s = shown_looks.find(base_of(m)); other && s != shown_looks.end()) { const auto c = s->second; shown_looks.erase(s); show_choice(c); }
}
void sound_apply(uint64_t m, int voice) {   // the lookup in engine_sound.hpp answers with this car from now on; a car that is already there keeps its sound until it is made again
    namespace es = rcb::engine_sound; static std::map<uint64_t, uint64_t> usual; const uint64_t want = voice >= 0 && voice < su::kVoiceN ? su::kVoices[voice].car : 0;
    for (size_t i = 0; i < es::g_count; ++i) if (auto& p = es::g_pairs[i]; base_of(p.model) == base_of(m)) { usual.try_emplace(p.model, p.car); *static_cast<volatile uint64_t*>(&p.car) = want ? want : usual[p.model]; }
}
void load_setups() {   // after the list and the other choices; what older lines of the list say counts as the launcher's value
    setup_clear(); auto& made = su::book.made;
    for (const auto& [m, g] : front_glow) if (auto& x = made[m].v[su::kGlow]; x == su::kUnset) x = int(std::lround(g * 100.f));
    for (const auto& [m, t] : toughness) { auto& v = made[m].v; const auto give = [&](int i, int x) { if (v[i] == su::kUnset) v[i] = std::clamp(x, su::kItems[i].low, su::kItems[i].high); }; give(su::kDoors, t.stay & 63); give(su::kTyres, t.tyres != 0); give(su::kWheels, t.wheels != 0); give(su::kLamps, t.lamps != 0); give(su::kBody, int(std::lround(t.body * 100.f))); give(su::kEngine, int(std::lround(t.engine * 100.f))); }
    std::ifstream f(dir / "modded_bodies_setup.txt"); su::book.read(f); setup_changed();
    for (const auto& g : rcb::g_looks) front_glow[g.model] = float(setup_get("", g.model, su::kGlow)) / 100.f;   // show_all() makes it visible
    if (!su::book.saved.empty() || !made.empty()) say(std::format("setups: {} from the launcher, {} chosen in the shops", made.size(), su::book.saved.size()));
}
void save_setups() { setup_changed(); write_whole("modded_bodies_setup", su::book.text()); }
// The car I sit in, asked for again when it is another one, after every change and once a second (it can have been registered)
struct SetupCar { uint64_t key = 0, model = 0; std::string name; unsigned version = 0; double wait = 0; int v[su::kN]{}; } setup_mine;
const SetupCar* setup_of_mine(NativeHandle v, double dt) {
    auto& s = setup_mine; if (!v.valid()) return nullptr; const auto key = car_key(v); s.wait -= dt; if (key == s.key && s.version == setup_version && s.wait > 0) return s.model ? &s : nullptr;
    s.key = key; s.version = setup_version; s.wait = 1; const auto m = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v); s.model = our_body(m) ? m : 0; if (!s.model) return nullptr;
    s.name = setup_name(v); for (int i = 0; i < su::kN; ++i) s.v[i] = setup_get(s.name, m, i); return &s;
}
Tough tough_now(NativeHandle v, double dt) {   // for keep_tough() (live.inc)
    const auto* s = setup_of_mine(v, dt); if (!s) return {0, 0, 0, 0, 1.f, 1.f}; return {s->v[su::kDoors], s->v[su::kTyres], s->v[su::kWheels], s->v[su::kLamps], float(s->v[su::kBody]) / 100.f, float(s->v[su::kEngine]) / 100.f};
}
// ---- the wheels ----
struct Stood { stn::State s; uint64_t model = 0; std::string name; unsigned version = 0; double seen = 0, named = -99; }; std::vector<Stood> stood;
stn::Want stance_want(const std::string& car, uint64_t m, bool looked) {
    const auto of = [&](int i) { return float(looked && setup_look[i] != su::kUnset ? setup_look[i] : setup_get(car, m, i)); };
    stn::Want w; for (int k = 0; k < 2; ++k) { w.height[k] = of(su::kHeightF + k) / 1000.f; w.tilt[k] = of(su::kTiltF + k) / 10.f; w.track[k] = of(su::kTrackF + k) / 1000.f; } return w;
}
bool stance_ready() {
    if (!stance_ok) { const auto game = sc::game_image_base(); if (!game) return false; const auto at = stn::unknown_place(game); stance_ok = at ? -1 : 1; say(at ? std::format("ride height, tilt and track: not possible here, other code at {:x}", at) : "ride height, tilt and track: ready"); } return stance_ok > 0;
}
void stance_tick(double dt) {
    static double wait = 0, clock = 0; static int faults = 0; clock += dt; if (stance_ok < 0 || (!setup_stance && !setup_looks && stood.empty())) return; if ((wait -= dt) > 0) return; wait = setup_looks ? .25 : 1.; if (!stance_ready()) return;
    static rcb::PoolCar pool[2048]; const auto game = sc::game_image_base(); const int n = rcb::pool_cars(game, pool, int(std::size(pool))); if (n < 0) return; const auto f = stn::calls(game); const auto v = setup_looks ? car() : NativeHandle{}; const auto mine = v.valid() ? rcb::entity_of(v) : 0;
    for (int i = 0; i < n; ++i) { const auto m = pool[i].model; if (!our_body(m)) continue; uint32_t ecs = 0; if (!rd(pool[i].at + 0x9C, ecs) || !ecs) continue;
        auto s = std::find_if(stood.begin(), stood.end(), [&](const Stood& x) { return x.s.car == pool[i].at && x.s.ecs == ecs; });
        if (s == stood.end()) { if (stood.size() >= 64) continue; stood.push_back({}); s = stood.end() - 1; s->s.car = pool[i].at; s->s.ecs = ecs; s->model = m; }
        s->seen = clock; if (s->version != setup_version || clock - s->named > 5) { const auto c = sc::handle_of_entity(pool[i].at); if (!c.valid() || !exists(c)) continue; s->name = setup_name(c); s->named = clock; s->version = setup_version; }
        const auto want = stance_want(s->name, m, mine && pool[i].at == mine); if (want.none() && !s->s.touched) continue;
        const auto before = s->s.has; const int r = stn::apply(f, pool[i].at, ecs, s->s, want);
        if (r == stn::kFault && ++faults >= 3) { stance_ok = -1; say("ride height, tilt and track are switched off after an error"); return; }
        if (r == stn::kChanged) { if (before.height[0] != want.height[0] || before.height[1] != want.height[1]) if (const auto c = sc::handle_of_entity(pool[i].at); c.valid() && exists(c)) inv.call<void>(0x0F1DF8CF8EFCEE52ULL, c);   // ACTIVATE_PHYSICS: a car that stands sleeps, and would sink only when it is touched
            static int told = 0; if (++told <= 80) say(std::format("stance {:016x}: height {:.0f} {:.0f} mm, tilt {:.1f} {:.1f}, track {:.0f} {:.0f} mm", m, want.height[0] * 1000, want.height[1] * 1000, want.tilt[0], want.tilt[1], want.track[0] * 1000, want.track[1] * 1000)); } }
    std::erase_if(stood, [&](const Stood& x) { return clock - x.seen > 20; }); if (!setup_stance && !setup_looks && std::none_of(stood.begin(), stood.end(), [](const Stood& x) { return x.s.touched; })) stood.clear();
}
// ---- power, top speed, grip: for the car I drive. Called only when something is to change, and every ten seconds for what is not stock (a repair or a script can take it off) ----
void drive_tick(double dt) {
    static uint64_t key = 0; static int did[3]{}; static double again_in = 0; const auto v = seated(); const auto* s = setup_of_mine(v, 0); if (!s) return; if (s->key != key) { key = s->key; std::fill(did, did + 3, 0); again_in = 0; }
    const int want[3] = {s->v[su::kPower], s->v[su::kSpeed], s->v[su::kGrip]}; const bool due = (again_in -= dt) <= 0; if (due) again_in = 10;
    for (int k = 0; k < 3; ++k) { if (want[k] == did[k] && !(due && want[k])) continue; const bool fresh = want[k] != did[k]; did[k] = want[k];
        if (k == 0) inv.call<void>(0xAD41E5E73182066BULL, v, float(want[k]) / 100.f);   // SET_VEHICLE_CHEAT_POWER_INCREASE: added to the engine's torque, 0 = stock
        else if (k == 1) inv.call<void>(0x8B353295CA526C73ULL, v, float(want[k]));      // MODIFY_VEHICLE_TOP_SPEED: percent
        else inv.call<void>(0x119635536CC86D8EULL, v, want[k] != 0);                    // SET_VEHICLE_REDUCE_GRIP
        if (fresh) say(std::format("{} of this car: {}", su::kItems[su::kPower + k].word, want[k])); }
}
// ---- the pages ----
void setup_rows(uint64_t m, int (&now)[kPgCount]) {   // what the car in the shop can get; called by shop_rows()
    if (!our_body(m) || shop::text_way < 0) return; const auto v = car(); const auto name = v.valid() ? setup_name(v) : std::string(); const bool stance = stance_ready();   // with borrowed texts there are not enough words
    for (int i = 0; i < su::kN; ++i) { if (i <= su::kTrackR && !stance) continue; if (i == su::kGlow && !has_role(m, 'f')) continue; if (i == su::kSound && rcb::engine_sound::state != "on") continue;
        auto& l = shop_page[kPgSetup1 + i]; for (auto& r : su::rows_of(i, su::book.start(setup_line(m), i))) l.push_back({std::move(r.text), r.value});
        const int have = setup_get(name, m, i); int best = 0; for (int r = 1; r < int(l.size()); ++r) if (std::abs(l[r].value - have) < std::abs(l[best].value - have)) best = r; now[kPgSetup1 + i] = best; }
}
void setup_seen(int p, int value) { if (!setup_page(p)) return; setup_look[p - kPgSetup1] = value; setup_looks = true; }
void setup_show() { if (shop_model && our_body(shop_model)) glow_apply(shop_model, setup_look[su::kGlow] != su::kUnset ? setup_look[su::kGlow] : setup_get("", shop_model, su::kGlow)); }   // the wheels follow in stance_tick()
std::vector<std::pair<int, int>> setup_buys;
bool setup_bought(int p, int value) { if (!setup_page(p)) return false; setup_buys.push_back({p - kPgSetup1, value}); return true; }
void setup_leave(NativeHandle v, uint64_t m, uint64_t next) {   // out of the shop; next: the body bought in the same visit, 0 = none
    if (!setup_buys.empty()) { const auto name = setup_name(v); bool sound = false;
        const auto keep = [&](uint64_t to, int i, int x) { const uint64_t key = base_of(to); if (key != to && !su::book.made.count(key) && su::book.made.count(to)) su::book.made[key] = su::book.made[to]; su::book.put(name, key, i, x); };
        for (const auto& [i, x] : setup_buys) { keep(m, i, x); if (next && base_of(next) != base_of(m) && (name.empty() || !su::kItems[i].per_car)) keep(next, i, x); sound |= i == su::kSound; }
        setup_buys.clear(); save_setups(); for (const auto to : {m, next}) if (to) { glow_apply(to, setup_get("", to, su::kGlow)); if (sound) sound_apply(to, setup_get("", to, su::kSound)); } if (sound && !next) setup_anew = true; }
    setup_clear(); setup_show();
}
void setup_tick(double dt) {
    static bool sounds = false; if (!sounds && rcb::engine_sound::g_count) { sounds = true; for (const auto& [k, x] : su::book.saved) if (x.v[su::kSound] != su::kUnset && k.starts_with("model ")) sound_apply(std::strtoull(k.c_str() + 6, nullptr, 16), x.v[su::kSound]); }
    if (setup_looks && !setup_hold && !shop::indoors && !shop_visit) { setup_clear(); setup_show(); }   // left without a page of ours
    stance_tick(dt); static double wait = 0; if ((wait -= dt) > 0) return; wait = .5; drive_tick(.5);
    if (setup_anew && !swapping && !again && picked_row < 0 && jobs.empty() && !doomed.valid() && !shop::indoors && !shop_visit) {   // the sound comes with a fresh car, as colors did before they were live
        const auto v = car(); if (!exists(picked_car)) setup_anew = false; else if (v.valid() && same(v, picked_car) && inv.call<float>(h::GET_ENTITY_SPEED, v) < .5f && sc::vehicle_spawner_ready()) { setup_anew = false; again = true; say("a fresh car for the new sound"); } }
}
#ifdef RCB_TEST
std::string wheel_words(NativeHandle v) {   // what the wheels have now, read from the game
    const auto e = rcb::entity_of(v); uint32_t ecs = 0; if (!e || !rd(e + 0x9C, ecs) || !stance_ready()) return "wheels: not readable"; stn::Seen w[4]; stn::look(stn::calls(sc::game_image_base()), ecs, w); std::string t = "wheels now:"; constexpr const char* n[4] = {"left front", "right front", "left rear", "right rear"};
    for (int i = 0; i < 4; ++i) t += w[i].ok ? std::format(" {}: height {:.1f} mm, place {:.1f} mm, tilt in {:.1f};", n[i], w[i].height, w[i].place, w[i].tilt) : std::format(" {}: -;", n[i]);
    for (const auto& s : stood) if (s.s.car == e) t += std::format(" stock height {:.1f} {:.1f}, place {:.1f} {:.1f}, taken again {} times", s.s.w[0].h0 * 1000, s.s.w[2].h0 * 1000, s.s.w[0].x0 * 1000, s.s.w[2].x0 * 1000, s.s.resets); return t;
}
bool setup_command(const std::string& c, std::istringstream& in) {
    // "setup": all values of my car with the numbers of their pages; "setup <word> <value>": as if bought; "setup look <word> <value>": as if looked at ("setup look" ends it); "stance": what the wheels really have
    if (c == "stance") { const auto v = car(); say(v.valid() ? wheel_words(v) : "no car"); return true; } if (c != "setup") return false; const auto v = car(); const auto m = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; if (!our_body(m)) { say("not one of our cars"); return true; }
    std::string w; in >> w; const bool look = w == "look"; if (look) { w.clear(); in >> w; } int x = 0;
    if (w.empty() && look) { setup_hold = false; setup_clear(); glow_apply(m, setup_get("", m, su::kGlow)); say("looked at: nothing"); return true; }
    if (w.empty()) { const auto name = setup_name(v); std::string t = name.empty() ? "setup, not registered:" : "setup, " + name + ":"; for (int i = 0; i < su::kN; ++i) t += std::format(" {} {} (page {}, from the launcher {});", su::kItems[i].word, setup_get(name, m, i), kPgSetup1 + i, su::book.start(setup_line(m), i)); say(t); return true; }
    const int i = su::id_of(w); if (i < 0 || !(in >> x)) { say("setup [look] <word> <value>; words: heightf heightr tiltf tiltr trackf trackr glow power speed grip sound body engine doors wheels tyres lamps"); return true; }
    if (look) { setup_look[i] = x; setup_looks = setup_hold = true; setup_show(); say("looked at"); return true; }
    picked_car = v; setup_buys.push_back({i, x}); setup_leave(v, m, 0); say(std::format("{} is {} now", w, setup_get(setup_name(v), m, i))); return true;
}
#endif
