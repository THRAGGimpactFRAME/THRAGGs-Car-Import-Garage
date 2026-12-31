// The game's own controls for our rear doors, sunroofs and roofs. Part of modded_bodies.cpp. It reads ACTIONS, not keys: whatever the player binds to them works, keyboard or gamepad.
// On foot at a rear door: "enter vehicle" held down opens or closes that door; a short press gets in, as everywhere else at the car.
// At the wheel: "vehicle roof" held down opens or closes the sunroof or the roof. A short press of the same button stays the turn signal of the game:
// the game lets go of the action by itself after a quarter of a second (measured .25 and .26 s for presses of .9 and 1.5 s), so that is what "held" means here.
constexpr uint32_t kEnter = 0xCEFD9220u, kRoof = 0x3E7CF9A4u;   // INPUT_ENTER, INPUT_VEH_ROOF
bool pressed(uint32_t input) { return inv.call<bool>(0x6A8DA5B50C5DE432ULL, int32_t{0}, uint32_t{input}); }   // IS_CONTROL_PRESSED
#ifdef RCB_TEST
// test: "inputs <seconds>" writes every input of the game that goes down (names: tools/logs/controls.txt); "noenter <seconds>": what the enter and roof actions say
void inputs_tick(double dt) {
    if (noenter_left > 0) { noenter_left -= dt; static std::string was; std::string t = std::format("roof {} enter pressed {} just {} normal {:.2f} unbound {:.2f} value {}", pressed(kRoof), pressed(kEnter), inv.call<bool>(0xE224B6D0A7FBE8EFULL, int32_t{0}, uint32_t{kEnter}), inv.call<float>(0xACD84A9C13C36472ULL, int32_t{0}, uint32_t{kEnter}), inv.call<float>(0x13ADF63AA47B2F63ULL, int32_t{0}, uint32_t{kEnter}), inv.call<uint32_t>(0x9792D3D826A18617ULL, int32_t{0}, uint32_t{kEnter})); if (t != was) say(was = t); }
    if (inputs_left <= 0) return; inputs_left -= dt; static std::vector<std::pair<uint32_t, bool>> all;
    if (all.empty()) { std::ifstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/controls.txt"); std::string l; while (std::getline(f, l)) { std::istringstream in(l); int n = 0; uint32_t h2 = 0; if (in >> n >> std::hex >> h2 && h2) all.push_back({h2, false}); } say("inputs known: " + std::to_string(all.size())); }
    std::string t; for (auto& [h2, was] : all) { const bool now = pressed(h2); if (now && !was) t += std::format(" {:08x}", h2); was = now; } if (!t.empty()) say("inputs down:" + t);
}
#endif
struct PartAt { uint32_t index = 0, ecs = 0; uint64_t model = 0; bool ok = false; };
PartAt part_car(NativeHandle v) {   // this car in the game's list, if it is one of ours
    PartAt r; static const auto game = scarlett::game_image_base(); if (!v.valid()) return r; r.model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v); if (!our_model(r.model)) return r;
    rcb::LampPools p{}; const auto e = tints::entity(game, v); if (!e || !rcb::lamp_pools(p, game) || e < p.cars || (e - p.cars) % 0x100) return r;
    r.index = uint32_t((e - p.cars) / 0x100); r.ecs = rcb::at<uint32_t>(e + 0x9c); r.ok = true; return r;
}
size_t part_of(uint64_t model, int role) { for (size_t i = 0; i < rcb::lids::all.size(); ++i) if (const auto& l = rcb::lids::all[i]; l.model == model && (l.role == role || (!role && l.role == 3))) return i; return ~size_t{0}; }
void part_controls(double dt) {
    using rcb::lids::all; const auto me = player(); const auto v = car();
    static double roof_held = 0; static bool roof_done = false;
    static double held = 0, stop = 0; static bool was = false; static size_t at_lid = 0; static uint32_t at_car = 0;   // the press of "enter vehicle"
    static double since = 9;   // out of the seat for so long
    static double push = 0, open_for[2]{}; static float last_x = 0, last_y = 0; static uint32_t push_car = 0;
    const bool enter = pressed(kEnter), seated = v.valid() && inv.call<bool>(0x86DCF03D57F755E2ULL, me, v);   // IS_PED_SITTING_IN_VEHICLE. car() already answers while someone is still getting in
    if (stop > 0) { stop -= dt; if (inv.call<bool>(0xA8DDB87144F9D4D4ULL, me) || inv.call<bool>(0x06D92CB2E2B94BE8ULL, me)) { inv.call<void>(0xE9500D321E10C3EDULL, me, true, false); stop = 0; } }   // IS_PED_GETTING_INTO_A_VEHICLE, IS_PED_ENTERING_ANY_TRANSPORT, CLEAR_PED_TASKS
    if (seated) {
        held = 0; was = enter; push_car = 0; since = 0;   // a press from before getting in must not count when getting out (29 Dec 2026: the rear door opened by itself)
        static double look_in = 0; if ((look_in -= dt) <= 0) { look_in = .25; if (inv.call<float>(h::GET_ENTITY_SPEED, v) > 3.f) if (const auto c = part_car(v); c.ok) for (int role = 1; role <= 2; ++role)
            if (const auto i = part_of(c.model, role); i != ~size_t{0} && rcb::lids::is_open(c.ecs, i)) { rcb::lids::set_to(c.index, c.ecs, i, false); say("rear door closes (driving)"); } }
#ifdef RCB_TEST
        if (!pressed(kRoof) && roof_held > 0) { const auto c = part_car(v); say(std::format("roof action held {:.2f} s, car of ours {}, part {}", roof_held, c.ok, c.ok ? int(part_of(c.model, 0)) : -1)); }
#endif
        if (!pressed(kRoof)) { roof_held = 0; roof_done = false; return; }
        if ((roof_held += dt) < .22 || roof_done) return; roof_done = true;
        const auto c = part_car(v); const auto i = c.ok ? part_of(c.model, 0) : ~size_t{0}; if (i != ~size_t{0}) say(std::string(all[i].role ? "roof " : "sunroof ") + (rcb::lids::flip(c.index, c.ecs, i) ? "opens" : "closes") + " (game control)");
        return;
    }
    since += dt; static double look = 0; static NativeHandle near_car{}; if ((look -= dt) <= 0) { look = .5; near_car = own_car_near(6.f); }
    const auto c = near_car.valid() && inv.call<bool>(h::DOES_ENTITY_EXIST, near_car) ? part_car(near_car) : PartAt{}; if (!c.ok) { held = 0; was = enter; push_car = 0; return; }
    const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true), o = inv.call<vise::Vec3>(0xD3651963B68394E5ULL, near_car, p);   // GET_OFFSET_FROM_ENTITY_GIVEN_WORLD_COORDS
    float best = 1.05f; size_t lid = ~size_t{0}; bool pushed = false; const bool level = std::abs(o.z) < 1.6f; const float vx = dt > 0 ? float((o.x - last_x) / dt) : 0, vy = dt > 0 ? float((o.y - last_y) / dt) : 0;
    for (int role = 1; role <= 2; ++role) if (const auto i = part_of(c.model, role); i != ~size_t{0}) {
        const auto& l = all[i]; float x = 0, y = -1; const bool turns = rcb::lids::leaf(l, 0, x, y); if (const float d = std::hypot(o.x - l.hinge[0] * 1.45f, o.y - (l.hinge[1] + .75f * y)); d < best) best = d, lid = i;
        const float now = rcb::lids::amount(c.ecs, i); open_for[role - 1] = now > .98f && rcb::lids::is_open(c.ecs, i) ? open_for[role - 1] + dt : 0; if (!turns || !level || push_car != c.ecs || open_for[role - 1] < .6) continue;
        rcb::lids::leaf(l, now, x, y); const float px = o.x - l.hinge[0], py = o.y - l.hinge[1], along = px * x + py * y, side = px * -y + py * x, sign = l.angle * l.axis[2] < 0 ? 1.f : -1.f;   // walking against an open door shuts it, like the game's own doors
        if (along < .1f || along > 1.25f || std::abs(side) > .5f || side * sign > .1f || (vx * -y + vy * x) * sign < .5f || std::hypot(vx, vy) > 9.f) continue;
        pushed = true; if ((push += dt) > .08) { push = 0; rcb::lids::set_to(c.index, c.ecs, i, false); say("rear door closes (pushed)"); }
    }
    if (!pushed) push = 0; last_x = o.x; last_y = o.y; push_car = c.ecs;
    // Held down next to a rear door: opens or closes it. A short press gets in, as everywhere at the car (until 29 Dec 2026 it was the other way round, and doors opened when someone only wanted to get in)
    for (const float s : {-.95f, .95f}) if (std::hypot(o.x - s * 1.3f, o.y - .15f) < best) lid = ~size_t{0};   // closer to a front door
    if (enter && !was) held = lid != ~size_t{0} && level && since > .6 ? .0001 : 0, at_lid = lid, at_car = c.ecs;   // the press counts where it began
    if (enter && held > 0 && at_car == c.ecs && (held += dt) > .4) { held = 0; stop = 1.2; say(rcb::lids::flip(c.index, c.ecs, at_lid) ? "rear door opens (game control)" : "rear door closes (game control)"); }
    if (!enter) held = 0;
    was = enter;
}
