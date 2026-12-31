#pragma once
// "Laser Eye": the lamp that is dark gets a beam of light that runs forward and down to the road. It shines while the high beam of the car is on.
// The beam is a real piece of the body: a very short glowing tube, hidden under the hood, that hangs 100 % on a joint the Phoenix does not need (tools/scratch-laser/laserbeam.py).
// The tube is eight thin ones inside each other, drawn in the layer of the glass: soft edges, weaker toward the ground, and what is behind it shows. Its strength is what makes it look solid or clear (page "Laser Transparency").
// While the laser is on, that joint is put into the lamp, turned to the road and made long; lids.hpp writes it after the game's own turn and before the picture is drawn,
// so the beam belongs to one car, sits on it without lag and is hidden by hood, walls and road like everything else. Off: nothing is written, the game puts the joint back by itself.
// The glow of the lamp and the spot on the road are two small lights of the game (only for the car you drive or drove last).
// A body that has no tube yet still gets the dark lamp and the two lights.
//   laser|<model>|<materials>|<material of the left tube>|<of the right tube>|<joint left>|<joint right>|<length of the tube, m>|<its width, m>
#include "natives.hpp"
#include "lights_glass.hpp"
#include "lids.hpp"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
namespace rcb::laser {
namespace nat = vise_menu::natives;
constexpr int kLeft = 1, kRight = 2;                                       // rows of the page: 0 off, 1 left, 2 right, 3 both
constexpr uint32_t kFullGroup = 0xE3A0BAC9u, kLowGroup = 0xC6A2C4F2u;      // light groups of the game: high beam, low beam
constexpr int kLampJoint[2] = {29, 34};                                    // headlight_l, headlight_r of the Phoenix's skeleton; every body has them in its own lamps
constexpr uint64_t kDrawLight = 0xF206D80B2D261FB3ULL, kOffset = 0x4F1ED7B7E7660CD7ULL;   // DRAW_LIGHT_WITH_RANGE (v3, i32 r, g, b, f32 range, f32 intensity); GET_OFFSET_FROM_ENTITY_IN_WORLD_COORDS (h, v3 -> v3)
struct Tube { uint64_t model; uint16_t count, mat[2]; int bone[2]; float length, width; };
struct Pick { uint64_t model; int side; Rgb color; bool dark[2]; int clear; };        // what the player chose; dark: Single Headlight, the state without high beam
struct Tune {                                                              // "laser tune <name> <number>"
    float reach = 6.f, ground = .42f, inward = .5f;                        // it meets the road so far ahead of the lamp; the road lies so far under the middle of the car; 1: straight ahead, 0: to the car's middle line
    float width = .12f, start = 0.f, longest = 11.f;
    float shop = 1.f, shop_day = .3f, glow = 1.f, day = 1.f;               // times kClear; shop: in the mod shop. By day only "day" counts, also in there (27 Dec: with 0 there was no beam in the shop until the evening)
    float layer = 1.f;                                                     // 1: drawn with the glass, 0: solid as the body
    float point = 8.f, point_range = .7f, spot = 25.f, spot_range = 1.6f;  // the two lights
    float lead = 1.f;                                                      // the lights are drawn a frame later than they are asked for: so many frames ahead
};
// How strong it shines, for 0 %, 10 % ... 90 % transparent. At night the first number counts, by day the second one, which also grows with the sun (g_strong): seen in the game on 27 Dec.
struct Clear { float glow, day; };
constexpr Clear kClear[] = {{2500, 20000}, {1100, 9000}, {520, 4500}, {270, 2400}, {155, 1350}, {90, 800}, {54, 480}, {32, 290}, {18, 170}, {9, 100}}; constexpr int kClearN = 10, kClearUsual = 5;
inline std::vector<Tube> tubes; inline std::vector<Pick> picks; inline Tune tune;
inline bool g_show = false;            // a page of the shop shows it, also without high beam
inline int g_force = -1;               // test: 0 off, 1 on, whatever the high beam does
inline int g_try_bone = -1; inline float g_try = 1;   // test: makes any joint of the car I drive so many times longer
inline vise::NativeHandle g_car{}; inline uint32_t g_car_ecs = 0;          // the car I drive or drove last: only for this one there is a handle, and so lights
inline int errors = 0, shown = 0; inline uint64_t last_state = 0; inline int full_bit = -1, low_bit = -1;
struct Aim { float from[3], dir[3], length; bool ok; };
inline Aim g_aim[2]; inline Rgb g_aim_color; inline float g_hit[2] = {-1, -1}, g_over[2] = {1, 1};   // of my car; hit: way to the road or a wall, below 0: none

inline bool line(const std::string& s) {   // one line of modded_bodies.txt
    if (s.compare(0, 6, "laser|")) return false;
    Tube t{}; unsigned long long m = 0; unsigned n = 0, a = 0, b = 0; if (std::sscanf(s.c_str() + 6, "%llx|%u|%u|%u|%d|%d|%f|%f", &m, &n, &a, &b, &t.bone[0], &t.bone[1], &t.length, &t.width) != 8) return true;
    if (!m || !n || n > 512 || a >= n || b >= n || t.bone[0] < 1 || t.bone[0] > 255 || t.bone[1] < 1 || t.bone[1] > 255 || !(t.length > .005f && t.length < .5f) || !(t.width > .005f && t.width < .3f)) return true;
    t.model = m; t.count = uint16_t(n); t.mat[0] = uint16_t(a); t.mat[1] = uint16_t(b);
    const auto i = std::find_if(tubes.begin(), tubes.end(), [&](const Tube& x) { return x.model == t.model; }); if (i != tubes.end()) *i = t; else if (tubes.size() < 512) tubes.push_back(t); return true;
}
inline void set(uint64_t model, int side, const Rgb& color, bool left_dark, bool right_dark, int clear) {   // from the menu, after set_look; tick does the rest
    const Pick p{model, side & 3, color.set() ? color : Rgb{.89f, .95f, 1.f}, {left_dark, right_dark}, clear >= 0 && clear < kClearN ? clear : kClearUsual};
    for (auto& x : picks) if (x.model == model) { x = p; return; }
    picks.push_back(p);
}
inline Pick* pick_of(uint64_t model) { for (auto& p : picks) if (p.model == model) return &p; return nullptr; }
inline const Tube* tube_of(uint64_t model) { for (const auto& t : tubes) if (t.model == model) return &t; return nullptr; }

inline uint64_t model_of(const LampPools& p, const LampCar& c) { const auto m = at<uintptr_t>(p.cars + c.index * 0x100ull + 0x20); return m ? at<uint64_t>(m + 0x60) : 0; }
inline bool lights_of(const LampPools& p, const LampCar& c, uint64_t& state) {   // one bit per light group; same place as signals_of()
    const auto slot = at<uint16_t>(p.index + 2ull * (51ull * c.index + 0x1C)); if (slot == 0xFFFF) return false;
    const auto e = p.cars + c.index * 0x100ull, o = p.owners + slot * 0xF0ull; if (at<uintptr_t>(o) != p.base + 0x06544BB0u || (at<uintptr_t>(o + 8) & ~uintptr_t(15)) != e) return false;
    state = at<uint64_t>(o + 0x20); return true;
}
inline bool is_on(const LampPools& p, const LampCar& c) {
    uint64_t s = 0; const bool known = lights_of(p, c, s), mine = c.ecs == g_me || (!g_me && c.ecs == g_car_ecs); if (mine && known) last_state = s;
    if (mine && g_force >= 0) return g_force == 1; if (mine && g_show) return true;
    return known && full_bit >= 0 && (s >> full_bit & 1);
}
inline Aim aim_of(uintptr_t car, int side) {   // in the car's own directions: right, ahead, up
    Aim a{}; uintptr_t j = 0, s = 0; if (!lids::joint(car, kLampJoint[side], j, s)) return a;
    const auto lamp = lids::get(j); const float x = lamp.place[0], y = lamp.place[1], z = lamp.place[2]; if (!(std::abs(x) < 1.5f && y > .5f && y < 4.f && std::abs(z) < 1.5f)) return a;   // not a lamp's place
    float d[3] = {x * tune.inward - x, tune.reach, -tune.ground - z}; const float n = std::sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); if (!(n > .5f)) return a;
    for (int k = 0; k < 3; ++k) { a.dir[k] = d[k] / n; a.from[k] = lamp.place[k] + a.dir[k] * tune.start; }
    a.length = (std::min)(n * 1.6f, tune.longest); a.ok = true; return a;   // longer than the way to the road: the road cuts it, also where it falls away
}
inline lids::Joint placed(const Aim& a, const Tube& t, float length) {   // the tube lies along "ahead" in the body: turned from there to the beam's direction
    lids::Joint j{}; const float w = 1 + a.dir[1], n = std::sqrt(a.dir[2] * a.dir[2] + a.dir[0] * a.dir[0] + w * w);
    j.turn[0] = a.dir[2] / n; j.turn[2] = -a.dir[0] / n; j.turn[3] = w / n; for (int k = 0; k < 3; ++k) j.place[k] = a.from[k];
    j.size[0] = j.size[2] = tune.width / t.width; j.size[1] = length / t.length; return j;
}
inline int more(const LampPools& p, int n) {   // from lids::step(), in every frame: the joints to keep in place
    shown = 0; const auto add = [&](const LampCar& c, int bone, const lids::Joint& to) {
        const auto car = p.cars + c.index * 0x100ull; uintptr_t a = 0, s = 0; if (n >= 48 || !lids::joint(car, bone, a, s)) return;
        lids::set(a, to); lids::g_want[n++] = {car, c.ecs, bone, to, s, p.car_slots + 4ull * c.index}; };
    for (int i = 0; i < g_lamp_count; ++i) {
        const auto c = g_lamp_cars[i]; if (!lamp_car(p, c.index, c.ecs)) continue; const auto car = p.cars + c.index * 0x100ull;
        if (g_try_bone >= 0 && c.ecs == g_me) { uintptr_t a = 0, s = 0; if (lids::joint(car, g_try_bone, a, s)) { static lids::Joint rest{}, last{}; const auto now = lids::get(a); if (!lids::same(now, last)) rest = now; last = rest; last.size[1] *= g_try; add(c, g_try_bone, last); } }
        const auto model = model_of(p, c); const auto* k = pick_of(model); const auto* t = tube_of(model); if (!k || !t || !k->side || !is_on(p, c)) continue;
        for (int side = 0; side < 2; ++side) if (k->side >> side & 1) {
            const auto a = aim_of(car, side); if (!a.ok) continue; const float hit = c.ecs == g_car_ecs ? g_hit[side] : -1;
            add(c, t->bone[side], placed(a, *t, hit > 0 ? (std::min)(a.length, hit + g_over[side]) : a.length)); ++shown; }   // the wall or road ahead: not much further, or it comes out behind
    }
    return n;
}
inline std::atomic<bool> indoors{false};   // in the mod shop: the camera there sees in the dark and stands close to the beam, at full strength it was white all over (27 Dec)
inline int paint(uintptr_t game, const LampPools& p) {   // color and strength of the tubes: they belong to the model, like all materials
    const bool in = indoors; int done = 0; const float zero = .001f, sun = 4.f * g_strong * g_strong;
    for (int i = 0; i < g_lamp_count; ++i) {
        const auto& c = g_lamp_cars[i]; if (!lamp_car(p, c.index, c.ecs)) continue; const auto model = model_of(p, c); const auto* k = pick_of(model); const auto* t = tube_of(model); if (!k || !t) continue;
        const float rgb[3] = {to_linear(k->color.r), to_linear(k->color.g), to_linear(k->color.b)}, bright = (std::max)(1.f, (.2126f * rgb[0] + .7152f * rgb[1] + .0722f * rgb[2]) / .2126f);   // kClear is made for red; the eye sees white 4 times as bright, and it stood there as a solid bar
        const float day = kClear[k->clear].day * tune.day * sun * (in ? tune.shop_day : 1.f) * std::pow(bright, -1.1f), glow = kClear[k->clear].glow * tune.glow * (in ? tune.shop : 1.f) * std::pow(bright, -1.35f); Group g[8]; const int n = groups_of(game, p.cars + c.index * 0x100ull, g, 8);
        for (int q = 0; q < n; ++q) if (g[q].count >= t->count) for (int side = 0; side < 2; ++side) {
            const auto m = at<uintptr_t>(g[q].mats + 8ull * (g[q].count - t->count + t->mat[side])); if (!m || (shader_of(m) != kShLamp && shader_of(m) != kShFar)) continue;
            if (shader_of(m) == kShLamp && !at<uint8_t>(m + 0x38) && at<uint16_t>(m + 0x3A) == 0x1A8 && at<uint8_t>(m + 0x39) != uint8_t(tune.layer)) { put(m + 0x39, uint8_t(tune.layer)); put(m + 0x3C, uint8_t(1 << int(tune.layer))); ++done; }   // the layer the game draws it in, and its bit: 0 solid, 1 with the glass (its own lamps are 0, its windows 1)
            const bool on = k->side >> side & 1; done += write_constant(m, kGlowColor, rgb, 3); done += write_constant(m, kGlow, on ? &glow : &zero, 1); done += write_constant(m, kDay, on ? &day : &zero, 1); }
    }
    return done;
}
inline void lamps_dark(const LampPools& p) {   // the lamp with a laser goes dark with it and comes back with the low beam, as Single Headlight has it
    for (auto& k : picks) {
        auto* m = look_of(k.model); if (!m) continue; bool on = false;
        if (k.side) if (const auto first = leader(p, k.model)) for (int i = 0; i < g_lamp_count; ++i) if (g_lamp_cars[i].ecs == first) on = is_on(p, g_lamp_cars[i]);
        const bool l = k.dark[0] || (on && k.side & kLeft), r = k.dark[1] || (on && k.side & kRight); if (m->look.left_off == l && m->look.right_off == r) continue;
        m->look.left_off = l; m->look.right_off = r; m->active = true; g_look_wait = 0;   // look_tick() writes it in this frame
    }
}
inline void my_car(const LampPools& p) {   // where the beams of my car start and go: for the two lights
    g_aim[0].ok = g_aim[1].ok = false;
    for (int i = 0; i < g_lamp_count; ++i) if (const auto c = g_lamp_cars[i]; c.ecs == g_car_ecs && lamp_car(p, c.index, c.ecs)) {
        const auto* k = pick_of(model_of(p, c)); if (!k || !k->side || !is_on(p, c)) return; g_aim_color = k->color;
        for (int side = 0; side < 2; ++side) if (k->side >> side & 1) g_aim[side] = aim_of(p.cars + c.index * 0x100ull, side); }
}
inline void lights(nat::Invoker& inv, double dt) {
    if (!g_aim[0].ok && !g_aim[1].ok) { g_hit[0] = g_hit[1] = -1; return; }
    if (!g_car.valid() || !inv.call<bool>(nat::hash::DOES_ENTITY_EXIST, g_car)) { g_car = {}; g_car_ecs = 0; return; }
    const auto v = inv.call<vise::Vec3>(nat::hash::GET_ENTITY_VELOCITY, g_car, int32_t{-1}); const float f = tune.lead * float((std::min)(dt, .1));
    const auto byte = [](float x) { return static_cast<int32_t>((std::min)((std::max)(x, 0.f), 1.f) * 255.f + .5f); }; const int32_t r = byte(g_aim_color.r), g = byte(g_aim_color.g), b = byte(g_aim_color.b);
    for (int side = 0; side < 2; ++side) {
        g_hit[side] = -1; const auto& a = g_aim[side]; if (!a.ok) continue;
        const auto world = [&](float way) { return inv.call<vise::Vec3>(kOffset, g_car, vise::Vec3{a.from[0] + a.dir[0] * way, a.from[1] + a.dir[1] * way, a.from[2] + a.dir[2] * way}); };
        const auto from = world(.05f), to = world(a.length + 3.f); const auto light = [&](vise::Vec3 q, float range, float power) { if (indoors) power *= .06f; if (power > 0) inv.call<void>(kDrawLight, vise::Vec3{q.x + v.x * f, q.y + v.y * f, q.z + v.z * f}, r, g, b, range, power); };
        light(world(.08f), tune.point_range, tune.point);
        const auto probe = inv.call<int32_t>(nat::hash::START_EXPENSIVE_SYNC_LOS_PROBE, from, to, int32_t{-1}, g_car, int32_t{4}); if (!probe) continue;
        int32_t hit = 0; alignas(16) nat::AlignedVec3 where{}, up{}; vise::NativeHandle what{};
        if (inv.call<int32_t>(nat::hash::GET_SHAPE_TEST_RESULT, probe, &hit, &where, &up, &what, false) != 2 || !hit) continue;
        const auto h = where.to_vec3(); const float x = h.x - from.x, y = h.y - from.y, z = h.z - from.z, n = std::sqrt(x * x + y * y + z * z); if (!(n < 40.f)) continue;
        g_hit[side] = n + .05f; const auto s = up.to_vec3(); g_over[side] = s.z > .6f ? 1.f : .1f;   // flat into the road: far; into a wall: only a little, or it comes out behind
        light({h.x + s.x * .12f, h.y + s.y * .12f, h.z + s.z * .12f}, tune.spot_range, tune.spot);   // a hand above the road, or the light would lie in it
    }
}
inline void work(nat::Invoker& inv, uintptr_t game, const LampPools& p, double dt) {
    static double wait = 0; static int was = 0; if (full_bit < 0) { full_bit = light_group(game, kFullGroup); low_bit = light_group(game, kLowGroup); }
    lamps_dark(p); if ((wait -= dt) <= 0 || (shown && !was)) { wait = .2; paint(game, p); } was = shown;   // like the lamps: five times a second, for detail levels that were just loaded
    my_car(p); lights(inv, dt);
}
// Every tick, after rcb::lamps() and before rcb::look_tick() and rcb::lids::tick(). mine: the car I sit in (empty: none), g_me already set. Below 0: something is not as expected.
inline int tick(nat::Invoker& inv, uintptr_t game, vise::NativeHandle mine, double dt) {
    if (mine.valid() && g_me) { g_car = mine; g_car_ecs = g_me; }
    bool any = g_try_bone >= 0; for (size_t i = 0, n = picks.size(); i < n; ++i) any |= picks[i].side != 0;
    lids::g_more = any && errors < 4 ? &more : nullptr; if (errors >= 4) return -2; if (picks.empty()) return 0;
    __try { LampPools p{}; if (!look_functions(game) || !lamp_pools(p, game)) return -1; work(inv, game, p, dt); } __except (EXCEPTION_EXECUTE_HANDLER) { ++errors; return -2; }
    return 0;
}
inline std::string state() {
    char t[400]; std::snprintf(t, sizeof t, "laser: high beam bit %d is %s, low beam bit %d is %s, all bits %llx; %zu cars with a tube, %d beams now, hits %.2f %.2f, errors %d, force %d", full_bit, full_bit >= 0 && last_state >> full_bit & 1 ? "ON" : "off",
        low_bit, low_bit >= 0 && last_state >> low_bit & 1 ? "ON" : "off", static_cast<unsigned long long>(last_state), tubes.size(), shown, g_hit[0], g_hit[1], errors, g_force); return t;
}
inline bool tune_to(const std::string& n, float x) {
    const struct { const char* name; float* at; } all[] = {{"reach", &tune.reach}, {"ground", &tune.ground}, {"inward", &tune.inward}, {"width", &tune.width}, {"start", &tune.start}, {"longest", &tune.longest}, {"layer", &tune.layer}, {"shopday", &tune.shop_day}, {"shop", &tune.shop}, {"glow", &tune.glow}, {"day", &tune.day}, {"point", &tune.point}, {"pointrange", &tune.point_range}, {"spot", &tune.spot}, {"spotrange", &tune.spot_range}, {"lead", &tune.lead}};
    for (const auto& a : all) if (n == a.name && std::isfinite(x)) { *a.at = x; return true; } return false;
}
}
