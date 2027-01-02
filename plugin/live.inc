// live.inc (part of modded_bodies.cpp): colors of pieces, seats and glass on a car as it stands. Every car of ours in the world gets what is saved for its model; the car
// in the shop also shows the row you look at. The game's own list per model (fill_zones) is still filled too, so new cars come out right from the start.
// In modded_bodies.txt:  inside|<model>|<part>:<color of the model>,...   seats 182, dashboard 181, trim 188; the line is there (maybe without parts) for every car whose glass takes a tint
namespace tints = rcb::tints;
int live_state = 0;                              // 0 not tried, 1 works, -1 not on this game version: then colors need a fresh car, as before
constexpr int kInPart[4] = {182, 181, 188, 183}, kInLook[4] = {kSeats, kDash, kTrim, kSeats}, kFrontSlot = 1, kRearSlot = 2, kTailSlot = 5;
struct Inside { uint64_t model; uint32_t color[4]; }; std::vector<Inside> insides;   // color: 0xRRGGBB | 1 << 24, 0 = the car has no such part
const Inside* inside_of(uint64_t m) { for (const auto& i : insides) if (i.model == m) return &i; return nullptr; }
bool inside_row(const std::vector<std::string>& c) {
    if (c.size() < 2 || c[0] != "inside") return false; Inside n{std::strtoull(c[1].c_str(), nullptr, 16), {}}; if (!n.model) return false;
    if (c.size() > 2) { std::istringstream in(c[2]); for (std::string x; std::getline(in, x, ',');) if (const auto k = x.find(':'); k != std::string::npos) for (int i = 0; i < 4; ++i) if (std::atoi(x.c_str()) == kInPart[i]) n.color[i] = 1u << 24 | static_cast<uint32_t>(std::strtoul(x.c_str() + k + 1, nullptr, 16)); }
    std::erase_if(insides, [&](const Inside& i) { return i.model == n.model; }); insides.push_back(n); return true;
}
constexpr int kPanes = 5;
constexpr uint32_t kClear = 0x00030303;          // the game's own value for untinted glass; it leaves the numbers it does not know (4, 5, 7) at 0, which the shader takes as fully dark
struct Wanted { uint32_t kind[kZones], in[4], glass[kPanes], surface[kZones], like[4]; };   // glass: front, rear, tail lamps, head lamps, other; 0 = as the game has it, also its own tint page; surface, like: a paint whose finish a zone or an inside part gets under its color (finishes.inc), 0 = none
constexpr int kGlassSlot[kPanes] = {kFrontSlot, kRearSlot, kTailSlot, 4, 7};
struct LiveCar { uint32_t ecs; uint64_t model; Wanted has; double seen; }; std::vector<LiveCar> live_cars;
std::map<uint64_t, Wanted> built_as;             // the paint each piece of a model has from the maker of the car
Wanted preview{}; bool preview_on = false; NativeHandle preview_car{};       // for the car in the shop; stays until what was bought is saved
int8_t preview_fin[kZones]{}, preview_in[3]{};                               // finishes looked at or bought in the shop; below 0 = the saved one
uint32_t kind_now(const ZoneSet& z, int k, const Wanted& built) { return z.kind[k] ? z.kind[k] : (1ull << k) == kHawkEdge && z.kind[kHawkAt] ? z.kind[kHawkAt] : grille_start(z.model, k) ? grille_start(z.model, k) : built.kind[k]; }
bool part_color(uintptr_t game, uintptr_t e, int part, uint32_t rgb, uint32_t like) {   // a plain paint in exactly this color, or the finish of another paint (like) under it
    static std::map<uint32_t, int> near_paint; const auto i = near_paint.find(rgb); int n = i != near_paint.end() ? i->second : near_paint[rgb] = tints::nearest(game, rgb); if (like) if (const int k = tints::find_paint(game, like); k >= 0) n = k; if (n < 0) return false;
    const auto f = [&](int k) -> uint32_t { const auto v = rgb >> k & 255; return tints::color_kind(game) == 2 ? tints::linear(v) : v; };
    const tints::Wish w{static_cast<uint8_t>(part), 1, 1, static_cast<uint16_t>(n), 0xFF000000u | f(0) << 16 | f(8) << 8 | f(16)}; return tints::wish(e, part, &w);
}
void live_colors(double dt) {
    static double wait_l = 0, now_t = 0; now_t += dt; if (live_state < 0 || (wait_l -= dt) > 0) return; if (!live_state && !hook_turn()) return; wait_l = .2;
    const uintptr_t game = sc::game_image_base();
    if (!live_state) { std::string e, late; { vise::core::NearHook::Batch batch; e = tints::hook(game, &batch); if (e.empty()) e = tints::hook_rows(game, &batch); if (!batch.commit(&late) && e.empty()) e = late; } live_state = e.empty() ? 1 : -1; say(e.empty() ? "live colors: ready" : "live colors: not possible: " + e); say_hooks("live colors"); if (live_state < 0) return; }
    static rcb::PoolCar pool[2048]; const int pooled = rcb::pool_cars(game, pool, int(std::size(pool))); if (pooled < 0) return;
#ifdef RCB_TEST
    if (slow_walk) old_walk();
#endif
    const auto mine = preview_on && preview_car.valid() ? tints::entity(game, preview_car) : 0;
    for (int i = 0; i < pooled; ++i) {
        if (!zones_of(pool[i].model) && !inside_of(pool[i].model)) continue;   // not one of ours: nothing more is read
        const auto a = pool[i].at; uint8_t type = 0; uint32_t ecs = 0; uintptr_t arch = 0, x = 0, d = 0, table = 0; uint64_t m = 0;
        if (!rd(a + 0x30, type) || type != 2 || !rd(a + 0x20, arch) || !rd(arch + 0x60, m)) continue; const auto* z = zones_of(m); if (z && !z->zones) z = nullptr; const auto* in = inside_of(m); if ((!z && !in) || !rd(a + 0x9C, ecs)) continue;
        auto b = built_as.find(m); if (z && b == built_as.end()) { uint32_t t[256][3]; Wanted w{}; if (!rd(arch + 0x140, x) || !rd(x + 0x10, d) || !rd(d + 0x188, table) || !rd(table, t) || t[0][1] != 0xbbe2b9fdu) continue; for (int k = 0; k < kZones; ++k) w.kind[k] = t[zone_part(m, k)][0]; b = built_as.emplace(m, w).first; }
        Wanted want{}, has{}; if (z) for (int k = 0; k < kZones; ++k) if (z->zones >> k & 1) { has.kind[k] = b->second.kind[k]; want.kind[k] = preview_on && a == mine && preview.kind[k] ? preview.kind[k] == 1 ? b->second.kind[k] : preview.kind[k] : kind_now(*z, k, b->second); }
        if (z && std::find(std::begin(want.kind), std::end(want.kind), kLikeKind) != std::end(want.kind)) { const auto c = sc::handle_of_entity(a); const uint32_t body = c.valid() && exists(c) ? body_kind(c) : 0; for (int k = 0; k < kZones; ++k) if (want.kind[k] == kLikeKind) want.kind[k] = body ? body : b->second.kind[k]; }   // "Same as Body": this car's paint of now
        if (z && preview_on && a == mine && preview.kind[kHawkAt] && !preview.kind[18] && !z->kind[18] && (z->zones & kHawkEdge)) want.kind[18] = preview.kind[kHawkAt] == 1 ? b->second.kind[18] : preview.kind[kHawkAt];   // 18: the hawk's outline
        if (z) for (int k = 0; k < kZones; ++k) if (z->zones >> k & 1) { const int f = preview_on && a == mine && preview_fin[k] >= 0 ? preview_fin[k] : fin_of(m, k); if (f > 0) { const auto c = coat(want.kind[k], f); want.kind[k] = c.kind; want.surface[k] = c.surface; } }
        if (in) { const auto s = shown_looks.find(base_of(m)); const auto c = s != shown_looks.end() ? s->second : choice_of(m);
            for (int k = 0; k < 4; ++k) if (in->color[k]) { const auto rgb = row_in(kSeatColors, c.look[kInLook[k]]).rgb; want.in[k] = rgb == kAsBuilt ? in->color[k] : 1u << 24 | rgb;
                const int at = kInLook[k] - kSeats, f = preview_on && a == mine && preview_in[at] >= 0 ? preview_in[at] : in_fin_of(m, at); if (f > 0) want.like[k] = surface_paint(f, int(want.in[k] >> 16 & 255), int(want.in[k] >> 8 & 255), int(want.in[k] & 255)); }
            const auto dark = [](int n) { return float(kDarks[n >= 0 && n < int(std::size(kDarks)) ? n : 0]) / 100.f; }; const auto lamp_cover = [](int n) { return 1.f - std::sqrt(1.f - float((std::min)((std::max)(n, 0), 9)) / 10.f); }; const float all[4] = {dark(c.look[kGlassF]), dark(c.look[kGlassR]), lamp_cover(c.look[kTail]), float((std::min)((std::max)(c.look[kFrontTint], 0), 9)) / 10.f};   // tail lamps: cover and lamp take half each; front lamps: the glass takes all of it (g_head_fall)
            for (int k = 0; k < kPanes; ++k) want.glass[k] = k < 4 && all[k] > 0 ? tints::glass_tint(all[k], 1, 1, 1, 1, k == 3 ? rcb::g_head_milk : .004f) : k < 2 ? 0 : kClear; }
        LiveCar* c = nullptr; for (auto& l : live_cars) if (l.ecs == ecs && l.model == m) c = &l;
        if (!c) { live_cars.push_back({ecs, m, has, now_t}); c = &live_cars.back(); if (!std::memcmp(&want, &has, sizeof want)) continue; c->has = {}; }   // how it was made is not known: set everything once
        c->seen = now_t; if (!std::memcmp(&want, &c->has, sizeof want)) continue;
        bool ok = true; for (int k = 0; k < kZones; ++k) if (want.kind[k] && (want.kind[k] != c->has.kind[k] || want.surface[k] != c->has.surface[k])) { int n = tints::find_paint(game, want.kind[k]); tints::Wish w{zone_part(m, k), 1, 0, static_cast<uint16_t>(n), 0};
            if (want.surface[k] && n >= 0) { tints::Paint p{}; const int s = tints::find_paint(game, want.surface[k]); if (s >= 0 && tints::paint(game, uint32_t(n), p)) w = {w.part, 1, 1, static_cast<uint16_t>(s), 0xFF000000u | (p.table & 0xFFFFFFu)}; }   // the color of the one, the finish of the other
            ok &= n >= 0 && tints::wish(a, w.part, &w); }
        for (int k = 0; k < 4; ++k) if (want.in[k] && (want.in[k] != c->has.in[k] || want.like[k] != c->has.like[k])) ok &= part_color(game, a, kInPart[k], want.in[k] & 0xFFFFFF, want.like[k]);
        for (int k = 0; k < kPanes; ++k) { if (want.glass[k] != c->has.glass[k]) { uint32_t v[16]{}; v[kGlassSlot[k]] = want.glass[k]; ok &= tints::change(a, 1u << kGlassSlot[k], want.glass[k] ? v : nullptr); } }
        if (tints::rebuild(game, a)) c->has = want; if (!ok) { static bool told = false; if (!told) say("a color could not be set"); told = true; }
    }
    std::erase_if(live_cars, [&](const LiveCar& l) { return now_t - l.seen > 20; });
}
// tough|<model>|<doors that stay on>|<tyres>|<wheels>|<lamps>[|<body>|<engine>]   (launcher, page "Destruction"): what cannot come off or burst on this car
// Doors, one bit each: front left, front right, rear left, rear right, hood, trunk. The game's numbers for them, the same as for opening a door (both natives look them up with VehicleDoor_FindById; seen in the game 1 Jan 2027)
constexpr int32_t kDoorNumbers[6] = {0, 2, 1, 3, 4, 5};
struct Tough { int stay, tyres, wheels, lamps; float body, engine; }; std::map<uint64_t, Tough> toughness;
bool tough_row(const std::vector<std::string>& c) {
    if (c.empty() || c[0] != "tough") return false; if (c.size() < 6) return true; const uint64_t m = std::strtoull(c[1].c_str(), nullptr, 16);
    const auto share = [&](size_t i) { return c.size() > i ? std::clamp(std::strtof(c[i].c_str(), nullptr), 0.f, 4.f) : 1.f; };
    if (m) toughness[m] = {std::atoi(c[2].c_str()), std::atoi(c[3].c_str()), std::atoi(c[4].c_str()), std::atoi(c[5].c_str()), share(6), share(7)}; return true;
}
// The game reads no damage number from a car's own record (exe, 30 Dec 2026): so what a hit took of the health (0..1) is given back in part, or taken on top. body, engine = the share of a loss that stays, 1 = as the game
void keep_health(NativeHandle v, const Tough& t) {
    static uint32_t car_was = 0; static float was[2]{}; static int settle[2]{}; const auto a = tints::entity(sc::game_image_base(), v); uint32_t id = 0; if (!a || !rd(a + 0x9C, id)) return;
    constexpr uint64_t kGet[2] = {0x81CC3E91BDEEC47AULL, 0xBC4DDF7E6F240053ULL}, kSet[2] = {0x0D73985FAA33551BULL, 0x74B9AB107423A466ULL};   // GET/SET_VEHICLE_BODY_HEALTH, ENGINE_HEALTH
    const float share[2] = {t.body, t.engine}; const bool same_car = id == car_was; car_was = id;
    for (int k = 0; k < 2; ++k) { const float now = inv.call<float>(kGet[k], v);
        if (!same_car) { was[k] = now; settle[k] = 0; continue; }
        if (settle[k] > 0) { if (!--settle[k]) was[k] = now; continue; }   // what is set shows a moment later: without this wait one hit counted several times (30 Dec 2026)
        if (share[k] != 1.f && now < was[k] - .0005f) { inv.call<void>(kSet[k], v, std::clamp(was[k] - (was[k] - now) * share[k], 0.f, 1.f)); settle[k] = 4; } else was[k] = now; }
}
Tough tough_now(NativeHandle v, double dt);   // setup.inc: the line of the launcher, or what was chosen in the shop
void keep_tough(double dt) {   // for the car I sit in, again and again: a repair or a fresh car forgets it
    static double wait_t = 0; static NativeHandle did_for{}; static Tough did{0, 0, 0, 0, 1.f, 1.f}; wait_t -= dt;
    const auto v = car(); if (!v.valid()) return; const Tough t = tough_now(v, dt); if (!same(did_for, v)) { did_for = v; did = {0, 0, 0, 0, 1.f, 1.f}; wait_t = 0; }
    const auto plain = [](const Tough& x) { return !x.stay && !x.tyres && !x.wheels && !x.lamps && x.body == 1.f && x.engine == 1.f; }; if (plain(t) && plain(did)) return;
    if (t.body != 1.f || t.engine != 1.f) keep_health(v, t); if (wait_t > 0) return; wait_t = 2.;
    static NativeHandle safe{}; const bool none = t.body <= 0 && t.engine <= 0; if (none || (safe.valid() && same(safe, v))) { inv.call<void>(0x46F179E0F2F92ADDULL, v, !none); inv.call<void>(0x17EEABE3B407ECE5ULL, v, !none); safe = none ? v : NativeHandle{}; }   // "No damage": SET_ENTITY_CAN_BE_DAMAGED, SET_VEHICLE_CAN_BE_VISIBLY_DAMAGED
    for (int d = 0; d < 6; ++d) if ((t.stay | did.stay) >> d & 1) inv.call<void>(0xBDD07FB3F7E04629ULL, v, kDoorNumbers[d], !(t.stay >> d & 1));   // SET_DOOR_ALLOWED_TO_BE_BROKEN_OFF
    if (t.tyres || did.tyres) inv.call<void>(0xCAEF901A142F5B16ULL, v, !t.tyres);   // SET_VEHICLE_TYRES_CAN_BURST
    if (t.wheels || did.wheels) inv.call<void>(0xFD8A04887C6EC83BULL, v, !t.wheels);   // SET_VEHICLE_WHEELS_CAN_BREAK
    if (t.lamps || did.lamps) inv.call<void>(0xFD75FA0D36FC7AA1ULL, v, t.lamps != 0);   // SET_VEHICLE_HAS_UNBREAKABLE_LIGHTS
    did = t;   // what was on and is off now is taken back once (the shop can change it)
}
// All our bodies are built on the Phoenix, whose door windows start rolled down: close both once per car, when you are in it. After that they are yours.
void close_windows(double dt) {
    static double wait_w = 0; static std::vector<std::pair<uint32_t, int>> done; if ((wait_w -= dt) > 0) return; wait_w = .5;
    const auto v = car(); if (!v.valid()) return; const auto m = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v); if (std::none_of(bodies.begin(), bodies.end(), [&](const auto& b) { return b.model == m; })) return;
    const auto a = tints::entity(sc::game_image_base(), v); uint32_t ecs = 0; if (!a || !rd(a + 0x9C, ecs)) return;
    auto d = std::find_if(done.begin(), done.end(), [&](const auto& x) { return x.first == ecs; }); if (d == done.end()) { if (done.size() > 64) done.erase(done.begin()); done.push_back({ecs, 0}); d = done.end() - 1; }
    if (d->second >= 4) return; ++d->second;     // four times in the first two seconds: a car that has just appeared does not always listen
    for (int32_t i = 0; i < 2; ++i) inv.call<void>(0xDA11EA31D6B94BA3ULL, v, i);   // ROLL_UP_WINDOW
}
