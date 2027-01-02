#include <set>
#include <thread>
#include <array>
#include <atomic>
#include <utility>
#include <filesystem>
#include <fstream>
#include <cmath>
// Test code run inside the test copy by "probe probe.dll <what>". Reads the game's paint lists; changes nothing by itself.
#include "natives.hpp"
#include "scarlett_runtime.hpp"
#include "remove_car.hpp"
#include "identity.hpp"
namespace vise_menu::scarlett { void plate_rebuild(bool on) noexcept; }
#include "lights_glass.hpp"
#include "variants.hpp"
#include "near_hook.hpp"
#include "pieces.hpp"
#include "standins.h"
#include <windows.h>
#include <map>
#include <algorithm>
#include <vector>
#include <cstring>
#include <sstream>
#include <string>
namespace vise_menu::scarlett { vise::NativeHandle handle_of_entity(uintptr_t entity) noexcept; }
using namespace vise_menu;
using vise::NativeHandle;
namespace h = natives::hash;
template <class T> bool rd(uintptr_t a, T& v) { SIZE_T n = 0; return a > 0x10000 && ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(a), &v, sizeof v, &n) && n == sizeof v; }
static std::string hx(uint64_t v) { std::ostringstream o; o << std::hex << v; return o.str(); }
// ---- trace: which questions about items the shop asks the game (test copy only) ----
struct Ask { uint32_t fn; uint32_t a[6]; uint32_t r; }; struct AskLog { std::atomic<uint32_t> n; std::atomic<bool> on; Ask e[1 << 16]; };
static AskLog* asks = nullptr;
using Six = uint64_t (*)(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);
struct Fn { uint32_t at; int move; const char* name; };
static constexpr Fn kFns[] = {{0x03E9B220, 5, "is_source_list_item"}, {0x01906B90, 6, "shop_cost"}, {0x01868FC0, 5, "price_modifiers"}, {0x03E9B890, 5, "source_rules"}, {0x03E9B900, 5, "source_list"}, {0x03E9B440, 5, "is_blocked"}, {0x03E9B950, 6, "shop_overrides"}, {0x04AACC20, 5, "shop_types_part"}, {0x020A0750, 5, "item_info"}, {0x01A87A70, 6, "ui_data"}};
static std::atomic<void*> tramp[std::size(kFns)];
template <int I> static uint64_t spy(uint64_t a, uint64_t b, uint64_t c, uint64_t d, uint64_t e, uint64_t f) {
    const auto r = reinterpret_cast<Six>(tramp[I].load())(a, b, c, d, e, f);
    if (asks && asks->on) asks->e[asks->n++ & 0xffff] = {uint32_t(I), {uint32_t(a), uint32_t(b), uint32_t(c), uint32_t(d), uint32_t(e), uint32_t(f)}, uint32_t(r)};
    return r;
}
template <int... I> static std::string spy_all(std::integer_sequence<int, I...>) {
    static vise::core::NearHook hk[std::size(kFns)]; std::string all; auto* g = rcb::shop::base();
    ([&] { std::string e; uint8_t b[16]; memcpy(b, g + kFns[I].at, 16); if (!hk[I].install(g + kFns[I].at, reinterpret_cast<void*>(&spy<I>), nullptr, b, kFns[I].move, &e, &tramp[I])) all += std::string(" ") + kFns[I].name + ": " + e; }(), ...);
    return all.empty() ? " all in" : all;
}
static std::string trace(const std::string& how) {
    char v[32]{}; GetEnvironmentVariableA("RCB_ASKS", v, sizeof v); auto* p = reinterpret_cast<AskLog*>(std::strtoull(v, nullptr, 16));
    if (how == "on") {
        if (!p) { HMODULE me = nullptr; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<const char*>(&trace), &me);
            asks = p = new AskLog{}; SetEnvironmentVariableA("RCB_ASKS", hx(reinterpret_cast<uint64_t>(p)).c_str()); const auto t = spy_all(std::make_integer_sequence<int, int(std::size(kFns))>{}); p->on = true; return "trace on," + t; }
        p->n = 0; p->on = true; return "trace on again"; }
    if (!p) return "no trace"; p->on = false; std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/asks.txt"); const uint32_t n = std::min<uint32_t>(p->n, 0x10000);
    for (uint32_t i = 0; i < n; ++i) { const auto& e = p->e[i]; f << kFns[e.fn].name; for (auto x : e.a) f << ' ' << hx(x); f << " -> " << hx(e.r) << '\n'; } return "asks " + std::to_string(p->n);
}
extern "C" __declspec(dllexport) void probe(natives::Invoker& inv, NativeHandle car, NativeHandle me, const char* arg, void (*say)(const char*)) {
    std::istringstream in(arg); std::string what; in >> what;
    auto out = [&](const std::string& s) { say(s.c_str()); };
    if (what == "trace") { std::string how; in >> how; return out(trace(how)); }   // trace on | trace show (into tools/logs/asks.txt)
    if (what == "delete") {   // every car of one model near the last car
        std::string m; in >> m; const uint64_t model = std::stoull(m, nullptr, 16);
        const auto pos = vise::Vec3{-27.9f, -928.f, 185.f};
        std::string how; in >> how;
        const auto v = inv.call<NativeHandle>(0xC9BAE7E4AD0BA2FCULL, pos, 12.f, model, int32_t{70});
        if (!v.valid() || !inv.call<bool>(h::DOES_ENTITY_EXIST, v)) return out("none here");
        out("found " + hx(v.lo) + " " + hx(v.hi));
        inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, v, true, true);
        if (how == "entity") natives::delete_entity_safe(inv, v);
        if (how == "later") inv.call<void>(h::DELETE_ENTITY_DEFERRED, v);
        if (how == "park") { inv.call<void>(h::FREEZE_ENTITY_POSITION, v, true); inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, v, vise::Vec3{pos.x, pos.y, pos.z - 260.f}, false, false, false, 0.f); }
        if (how == "loose") { natives::AlignedHandle a(v); inv.call<void>(0xBE729DC69D64058BULL, &a); }
        out(std::string(how) + ": still there " + (inv.call<bool>(h::DOES_ENTITY_EXIST, v) ? "yes" : "no"));
        return;
    }
    if (what == "shop") {   // shop tree | shop tile [slot]: the mod shop's page list (tree: reading only)
        std::string how; uint32_t slot = rcb::shop::kSlot; in >> how >> std::hex >> slot; namespace sh = rcb::shop;
        const auto text = [&](uint32_t k) { char t[128]{}; inv.call<int32_t>(sh::kTextGet, k, static_cast<char*>(t), int32_t{127}); return std::string(t); };
        if (how == "tile") { const int r = sh::add_tile(slot); const int t = inv.call<int32_t>(sh::kTextSet, uint64_t{sh::kTile}, static_cast<const char*>("Variants")); return out("tile " + std::to_string(r) + " text " + std::to_string(t) + " reads " + text(sh::kTile)); }
        if (how == "test") { uint32_t key = 0; std::string l; in >> key >> l; const int r = sh::add_tile(slot, l == "race" ? sh::kRacePrep : sh::kBodyKit, false, key); return out("test tile " + std::to_string(r) + " " + hx(key) + " with " + hx(slot) + " reads " + text(key)); }   // shop test <leaf slot> <tile key> [race]
        if (how == "words") {
#include "probe_words.inc"
 std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/words.txt"); for (size_t i = 0; i < std::size(kW); ++i) f << i << " " << hx(kW[i]) << " " << text(kW[i]) << "\n"; return out("words.txt"); }
        if (how == "labels") {   // shop labels: every page and tile of all shops with its words, into tools/logs/labels.txt (reading only)
            std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/labels.txt"); const uintptr_t g = reinterpret_cast<uintptr_t>(sh::base()); sh::Db d{}; uintptr_t dp = 0; if (!rd(g + 0x0ABB8E50u, dp) || !rd(dp, d)) return out("no shop data yet"); int total = 0;
            struct Walk { std::ofstream& f; int& total; decltype(text)& say; void go(sh::Node** kids, unsigned n, uint32_t root, int depth) { for (unsigned i = 0; i < n && depth < 9; ++i) { uintptr_t p = 0; sh::Node k{}; if (!rd(uintptr_t(kids + i), p) || !rd(p, k)) continue; ++total; f << hx(root) << ' ' << depth << ' ' << hx(k.key) << ' ' << hx(k.type) << ' ' << say(k.key) << '\n'; go(k.kids, k.n, root, depth + 1); } } } w{f, total, text};
            for (unsigned i = 0; i < d.nRoots; ++i) { sh::Root q{}; if (rd(uintptr_t(d.roots + i), q)) w.go(q.kids, q.n, q.hash, 1); } return out("labels " + std::to_string(total)); }
        if (how == "types") {   // shop types: every record of the second table with shop types (key, first words), into tools/logs/types.txt (reading only)
            std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/types.txt"); const uintptr_t g = reinterpret_cast<uintptr_t>(sh::base()); uintptr_t t = 0, list = 0, d0 = 0; uint32_t k = 0; int total = 0;
            if (!rd(g + 0x0A922F20u, t) || !rd(g + 0x0AB83EC0u, d0) || !rd(t + 0x14, k) || !rd(t + 0x18, list)) return out("no table"); 
            for (uint32_t i = 0; i < k && i < 200000; ++i) { uint32_t r = 0, key = 0; uintptr_t m = 0; if (!rd(list + i * 4ull, r) || !r || !rd(d0 + r + 0x20, key)) continue; rd(d0 + r + 0x10, m); f << hx(key); uint32_t w[24]{}; if (rd(m, w)) for (auto x : w) f << ' ' << hx(x); f << '\n'; ++total; }
            return out("types " + std::to_string(total) + " of " + std::to_string(k)); }
        if (how == "sold") {   // shop sold: every shop with its list of item and section, into tools/logs/sold.txt (reading only)
            std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/sold.txt"); const uintptr_t g = reinterpret_cast<uintptr_t>(sh::base()); sh::Db d{}; uintptr_t dp = 0; if (!rd(g + 0x0ABB8E50u, dp) || !rd(dp, d)) return out("no shop data yet"); int total = 0;
            for (unsigned i = 0; i < d.nShops; ++i) { sh::Shop q{}; if (!rd(uintptr_t(d.shops + i), q)) continue; f << "shop " << hx(q.hash) << ' ' << hx(q.p) << ' ' << q.n << '\n'; for (unsigned j = 0; j < q.n; ++j) { sh::Pair x{}; if (rd(uintptr_t(q.pairs + j), x)) { ++total; f << hx(q.hash) << ' ' << hx(x.item) << ' ' << hx(x.section) << '\n'; } } }
            return out("shops " + std::to_string(d.nShops) + ", lines " + std::to_string(total)); }
        if (how == "uidata") {   // shop uidata: the game's display record of every product, into tools/logs/uidata.txt (reading only)
            std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/uidata.txt"); const uintptr_t g = reinterpret_cast<uintptr_t>(sh::base()); uintptr_t t = 0, r = 0; uint16_t k = 0;
            if (!rd(g + 0x0ABB75A0u, t) || !t || !rd(t + 0x110, r) || !rd(t + 0x118, k)) return out("no display data");
            for (unsigned i = 0; i < k; ++i) { uint32_t key = 0; uintptr_t e = 0; uint16_t m = 0; rd(r + i * 0x30ull, key); rd(r + i * 0x30ull + 0x10, e); rd(r + i * 0x30ull + 0x18, m); f << hx(key); for (unsigned j = 0; j < m && j < 4; ++j) { f << " |"; uint32_t v = 0; uintptr_t q = 0; rd(e + j * 24ull, v); f << ' ' << hx(v); v = 0; if (rd(e + j * 24ull + 8, q)) rd(q, v); f << ' ' << hx(v); } f << '\n'; } return out("display records " + std::to_string(k)); }
        if (how == "words") { std::ifstream l(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/words-in.txt"); std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/words-out.txt"); std::string t; int k = 0; while (l >> t) { const auto w = text(static_cast<uint32_t>(std::stoul(t, nullptr, 16))); if (!w.empty()) { ++k; f << t << ' ' << w << '\n'; } } return out("words " + std::to_string(k)); }   // hashes in, words out
        if (how == "name") { uint32_t key = slot; std::string t; std::getline(in >> std::ws, t); const bool ok = inv.call<bool>(0x5649534554584C31ULL, key, t.c_str()); return out("name " + hx(key) + " set " + std::to_string(ok) + " reads " + text(key)); }   // shop name <label> <words>
        const uintptr_t g = reinterpret_cast<uintptr_t>(sh::base()); std::ostringstream o; o << "code";
        for (auto at : {0x4B40u, 0x04D9DAB0u, 0x03817A10u, 0x04ABE000u, 0x04AB35E0u, 0x04AAADF0u}) { o << ' ' << at << ':'; for (int i = 0; i < 12; ++i) { uint8_t b = 0; rd(g + at + i, b); o << std::hex << (b < 16 ? "0" : "") << int(b); } } out(o.str());
        sh::Db d{}; uintptr_t dp = 0; if (!rd(g + 0x0ABB8E50u, dp) || !rd(dp, d)) return out("no shop data yet");
        out("roots " + std::to_string(d.nRoots) + " shops " + std::to_string(d.nShops));
        for (unsigned i = 0; i < d.nRoots; ++i) { sh::Root r{}; if (!rd(uintptr_t(d.roots + i), r) || (r.hash != sh::kRoots[0] && r.hash != sh::kRoots[1])) continue;
            out("root " + hx(r.hash) + " pages " + std::to_string(r.n));
            for (unsigned a1 = 0; a1 < r.n; ++a1) { uintptr_t np = 0; sh::Node n{}; if (!rd(uintptr_t(r.kids + a1), np) || !rd(np, n)) continue; out("  " + hx(n.key) + " " + text(n.key));
                for (unsigned a2 = 0; a2 < n.n; ++a2) { uintptr_t kp = 0; sh::Node k{}; if (!rd(uintptr_t(n.kids + a2), kp) || !rd(kp, k)) continue; out("    " + hx(k.key) + " type " + hx(k.type) + " flags " + hx(k.flags) + " " + text(k.key));
                    for (unsigned a3 = 0; a3 < k.n && a3 < 12; ++a3) { uintptr_t lp = 0; sh::Node l{}; if (rd(uintptr_t(k.kids + a3), lp) && rd(lp, l)) out("      " + hx(l.key) + " type " + hx(l.type) + " flags " + hx(l.flags) + " kids " + std::to_string(l.n) + " entries " + std::to_string(l.nEnts) + " " + text(l.key)); } } } }
        return;
    }
    if (what == "dirt" || what == "wet") {   // dirt [0-15] of this car; wet [0-1]: wetness of the world. Always reads all values back
        float v = -1; const bool set = bool(in >> v);
        if (set && what == "dirt" && v >= 0 && v <= 15) inv.call<void>(0x116EA2F58A73CB9FULL, car, v);   // SET_VEHICLE_DIRT_LEVEL
        if (set && what == "wet" && v >= -1 && v <= 1) inv.call<void>(0xA0A82DD5D52BBF6EULL, v);           // _SET_WEATHER_WETNESS_OVERRIDE
        const auto g = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr)); float r = 0, w = 0, u = 0; rd(g + 0x0AB46404u, r); rd(g + 0x0AB46410u, w); rd(g + 0x0AB46414u, u);
        std::ostringstream o; o << "dirt " << inv.call<float>(0x08DEC77710F86AAAULL, car) << " rain " << inv.call<float>(0x3ECFDDB46CE4A0B3ULL) << " raw rain " << r << " wet " << w << " puddle " << u; return out(o.str());
    }
    if (what == "innocent") { inv.call<void>(0x11DC91E6D75B42D3ULL, int32_t{0}); inv.call<void>(0x6D738559B1B46693ULL, inv.call<NativeHandle>(h::PLAYER_PED_ID)); return out("no longer wanted"); }   // SET_MAX_WANTED_LEVEL 0, CLEAR_PLAYER_WANTED_LEVEL: the mod shop lets nobody in who is wanted (tests only)
    if (what == "noon" || what == "night") {   // clear midday for pictures
        uint32_t w = 0; in >> std::hex >> w; int32_t hour = what == "night" ? 23 : 13; if (int32_t t = 0; in >> std::dec >> t) hour = t;
        inv.call<void>(h::SET_CLOCK_TIME, hour, int32_t{0}, int32_t{0}, false);
        if (w) inv.call<void>(h::SET_CURR_WEATHER_STATE, w, w, 0.f, true);
        uint32_t a = 0, b = 0; float f = 0; inv.call<void>(h::GET_CURR_WEATHER_STATE, &a, &b, &f); return out("weather " + hx(a) + " " + hx(b));
    }
    if (what == "side") {   // turn the car so that the camera looks at its side: side <offset in radians>
        float a = 0; in >> a; const auto r = inv.call<float>(0xFB7667553B540AC9ULL); const auto now = inv.call<float>(h::GET_ENTITY_HEADING, car);
        inv.call<void>(h::SET_ENTITY_HEADING, car, now + r + a); return out("camera was at " + std::to_string(r));
    }
    if (what == "endscript") {   // endscript <program>: ends every thread of this program (test copy only)
        uint32_t want = 0; in >> std::hex >> want; std::vector<int32_t> ids; inv.call<void>(0x232797B2C6C7D147ULL); const auto b = scarlett::game_image_base();
        for (int i = 0; i < 200; ++i) { const auto id = inv.call<int32_t>(0x817C8283C31C04E9ULL); if (!id) break; const auto* t = reinterpret_cast<const uint8_t* (*)(uint32_t)>(b + 0x04F61F30)(uint32_t(id)); uint32_t name = 0; if (t && rd(uintptr_t(t) + 0x2B8, name) && name == want) ids.push_back(id); }
        for (const auto id : ids) inv.call<void>(0xBF15E5AD7812AD51ULL, id); return out("ended " + std::to_string(ids.size())); }
    if (what == "xid") {   // xid: my car and the nearest other empty car swap their IDs; a second xid swaps them back (test copy only)
        static NativeHandle a{}, c{}; if (a.valid()) { const int e = rcb::identity::exchange(a, c); a = {}; return out("xid back: " + std::to_string(e)); }
        static rcb::PoolCar pc[2048]; const int n = rcb::pool_cars(scarlett::game_image_base(), pc, 2048); NativeHandle best{}; float bd = 200; const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true);
        for (int i = 0; i < n; ++i) { const auto o = scarlett::handle_of_entity(pc[i].at); if (!o.valid() || (o.lo == car.lo && o.hi == car.hi)) continue; const auto q = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, o, true); const float d = std::hypot(q.x - p.x, q.y - p.y); if (d < bd) { bd = d; best = o; } }
        if (!best.valid()) return out("xid: no other car"); const int e = rcb::identity::exchange(car, best); if (!e) { a = car; c = best; } return out("xid: " + std::to_string(e) + ", the other at " + std::to_string(bd) + " m"); }
    if (what == "state") { return out("state: control " + std::to_string(inv.call<bool>(0xBF3072E0CFFAE89EULL, int32_t{0})) + " interior " + std::to_string(inv.call<int32_t>(0xA89B909E4BE89767ULL, car))); }   // reading only
    if (what == "scripts") {   // scripts: the threads that run now, number:program (reading only)
        inv.call<void>(0x232797B2C6C7D147ULL); std::string s = "scripts:"; const auto b = scarlett::game_image_base();
        for (int i = 0; i < 200; ++i) { const auto id = inv.call<int32_t>(0x817C8283C31C04E9ULL); if (!id) break; const auto* t = reinterpret_cast<const uint8_t* (*)(uint32_t)>(b + 0x04F61F30)(uint32_t(id)); uint32_t name = 0; if (t) rd(uintptr_t(t) + 0x2B8, name); s += ' ' + std::to_string(id) + ':' + hx(name); }
        return out(s); }
    if (what == "act") {   // act <action> <ms>: the driver brakes (1), reverses (3)... : TASK_VEHICLE_TEMP_ACTION
        int32_t a = 1, ms = 3000; in >> a >> ms; if (!car.valid()) return out("no car");
        inv.call<void>(0x4CC61ED63BD62311ULL, me, car, a, ms); return out("action " + std::to_string(a));
    }
    if (what == "lampgroups") {   // the names (hashes) of the light groups, in the order of their bits (reading only)
        const auto g = scarlett::game_image_base(); const auto n = rcb::at<uint32_t>(g + 0x763B514); const auto list = rcb::at<uintptr_t>(g + 0x763B528); std::string s = "groups"; char b[24];
        for (uint32_t i = 0; list && i < n && i < 64; ++i) { std::snprintf(b, sizeof b, " %u:%08x", i, rcb::at<uint32_t>(list + 4ull * i)); s += b; } return out(s); }
    if (what == "headswitch") {   // headswitch [position 0-3] [kind 0-2] [ms]: _SET_HEADLIGHT_STATE_OF_VEHICLE (inputs read from the exe: 145e8b870); alone: _GET_HEADLIGHT_STATE
        int a = -1, b = 0, c = 0; if (!car.valid()) return out("no car"); if (in >> a) { in >> b >> c; if (a < 0 || a > 3 || b < 0 || b > 2) return out("0-3 0-2"); inv.call<void>(0x4F5D183C846CFE99ULL, car, int32_t{a}, int32_t{b}, int32_t{c}); }
        return out("headswitch " + std::to_string(inv.call<uint32_t>(0x869C1F4818C690F1ULL, car))); }
    if (what == "doors") {   // doors <model>: what the game notes for every door of these cars: number, part, flags, how far open (reading only)
        uint64_t m = 0; in >> std::hex >> m; const auto b = scarlett::game_image_base(); static rcb::PoolCar pc[2048]; const int n = rcb::pool_cars(b, pc, 2048);
        for (int i = 0; i < n; ++i) { if (pc[i].model != m) continue; const auto id = rcb::at<uint32_t>(pc[i].at + 0x9C); const auto comp = reinterpret_cast<uintptr_t (*)(uint32_t)>(b + 0x4F1BF10)(id); if (!comp) { out("no doors"); continue; }
            const int k = rcb::at<int>(comp + 0x24); const auto a = rcb::at<uintptr_t>(comp + 0x30); char t[240];
            for (int q = 0; q < k && q < 12; ++q) { const auto o = a + 0xC0ull * q; const auto l = rcb::at<uintptr_t>(o + 8);
                std::snprintf(t, sizeof t, "door %d kind %d flags %x | part %d state %x open %.2f type %llx |", rcb::at<int>(o + 0x60), rcb::at<int>(o + 0x18), rcb::at<uint32_t>(o + 0x58), l ? rcb::at<int>(l + 0x30) : -1, l ? rcb::at<uint32_t>(l + 0x18) : 0u, l ? rcb::at<float>(l + 8) : 0.f, l ? static_cast<unsigned long long>(rcb::at<uintptr_t>(l) - b) : 0ull);
                std::string s = t; if (l) for (int w = 2; w < 24; ++w) { std::snprintf(t, sizeof t, " %x", rcb::at<uint32_t>(l + 4ull * w)); s += t; } out(s); } }
        return; }
    if (what == "wheels4") {   // wheels4 <model>: what the stance code reads for every wheel (reading only)
        uint64_t m = 0; in >> std::hex >> m; const auto b = scarlett::game_image_base(); static rcb::PoolCar pc[2048]; const int n = rcb::pool_cars(b, pc, 2048); char t[420];
        for (int i = 0; i < n; ++i) { if (pc[i].model != m) continue; const auto id = rcb::at<uint32_t>(pc[i].at + 0x9C); const auto part = reinterpret_cast<uintptr_t (*)(uint32_t)>(b + 0x515D910)(id); if (!part) { out("no wheels"); continue; }
            std::snprintf(t, sizeof t, "part flags %x count %u table %llx car %llx ids %02x %02x %02x %02x", rcb::at<uint32_t>(part + 0x10), rcb::at<uint32_t>(part + 0x94), static_cast<unsigned long long>(rcb::at<uintptr_t>(part + 0x98)), static_cast<unsigned long long>(pc[i].at), rcb::at<uint8_t>(part + 0xC8), rcb::at<uint8_t>(part + 0xC9), rcb::at<uint8_t>(part + 0xCA), rcb::at<uint8_t>(part + 0xCB)); out(t);
            for (uint32_t q = 30; q < 34; ++q) { const auto w = reinterpret_cast<uintptr_t (*)(uintptr_t, uint32_t)>(b + 0x552ACC0)(part, q); if (!w) { out("wheel " + std::to_string(q) + " none"); continue; } const auto r = rcb::at<uintptr_t>(w + 0x1180);
                std::snprintf(t, sizeof t, "wheel %u at %llx car %llx run %llx | C08 %llx C10 %u C14 %u 1010 %u | 1199 %x h %.4f more %.4f base %.4f", q, static_cast<unsigned long long>(w), static_cast<unsigned long long>(rcb::at<uintptr_t>(w + 0x1160)), static_cast<unsigned long long>(r), static_cast<unsigned long long>(rcb::at<uintptr_t>(w + 0xC08)), rcb::at<uint32_t>(w + 0xC10), rcb::at<uint32_t>(w + 0xC14), rcb::at<uint32_t>(w + 0x1010), rcb::at<uint8_t>(w + 0x1199), r ? rcb::at<float>(r + 0x48) : 9.f, r ? rcb::at<float>(r + 0x4C) : 9.f, r && rcb::at<uintptr_t>(r + 8) ? rcb::at<float>(rcb::at<uintptr_t>(r + 8) + 0x9C) : 9.f); std::string s = t;
                for (int k = 0; k < 7; ++k) { std::snprintf(t, sizeof t, " | %d: %.3f %.3f %.3f", k, rcb::at<float>(w + 0xC60 + k * 0x90ull), rcb::at<float>(w + 0xC64 + k * 0x90ull), rcb::at<float>(w + 0xC68 + k * 0x90ull)); s += t; } out(s); } }
        return; }
    if (what == "lampbits") {   // lampbits: the light part of the car I sit in: groups on, switch, every word of it, and the groups of its lamps (reading only)
        rcb::LampPools p{}; if (!car.valid() || !rcb::lamp_pools(p, scarlett::game_image_base())) return out("no car or no list"); const auto e = rcb::entity_of(car); if (!e) return out("car not found");
        const auto ecs = rcb::at<uint32_t>(e + 0x9C); const auto slot = rcb::at<uint16_t>(p.index + 2ull * (51ull * (ecs & 0x1FFFF) + 0x1C)); if (slot == 0xFFFF) return out("no light part");
        const auto o = p.owners + slot * 0xF0ull; char b[64]; std::string s; for (int i = 0; i < 0xF0; i += 8) { std::snprintf(b, sizeof b, " %02x:%llx", i, static_cast<unsigned long long>(rcb::at<uint64_t>(o + i))); s += b; } out("lampbits" + s);
        const auto list = rcb::at<uintptr_t>(o + 0x80); const auto n = rcb::at<uint32_t>(o + 0x7C); std::map<uint32_t, int> g; for (uint32_t k = 0; list && k < n && k < 256; ++k) { const auto l = rcb::at<uintptr_t>(list + 8ull * k); if (l >= p.lights) ++g[rcb::at<uint32_t>(l + 0xA0) >> 22 & 7]; }
        s = "lamps " + std::to_string(n) + ", kinds"; for (auto& [k, c] : g) s += " " + std::to_string(k) + "x" + std::to_string(c); return out(s); }
    if (what == "blink") { int l = 0, r = 0; in >> l >> r; if (!car.valid()) return out("no car"); inv.call<void>(0x1561A233A564614AULL, car, l != 0, r != 0); return out("turn signals " + std::to_string(l) + std::to_string(r)); }   // blink <left> <right>: SET_VEHICLE_INDICATOR_LIGHTS
    if (what == "window") {   // window [up|down <number>]: rolls one; alone: which are whole and closed (vehicle-physics-controls-1.0.2.1.md)
        std::string m; int n = 0; if (in >> m >> n && n >= 0 && n <= 11) inv.call<void>(m == "up" ? 0xDA11EA31D6B94BA3ULL : 0x295C2A6C00FD3840ULL, car, int32_t{n});
        std::string s = "windows"; for (int32_t i = 0; i < 12; ++i) s += " " + std::to_string(i) + (inv.call<bool>(0xC1FA4ED3F186EF59ULL, car, i) ? ":whole" : ":-"); return out(s); }
    if (what == "modflag") {   // modflag <slot>...: _GET_VEHICLE_MOD_FLAG, what the shop asks for every kind of part (reading only; form seen with trace.dll, 27 Dec); alone: all slots of tools/logs/own-879e06ecbd2569e2.txt that say yes
        std::string t; uint32_t q = 0; bool any = false; while (in >> std::hex >> q) { any = true; t += hx(q) + "=" + (inv.call<bool>(0x49332DB0E89E355EULL, car, q) ? "1 " : "0 "); }
        if (!any) { std::ifstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/own-879e06ecbd2569e2.txt"); std::string l; uint32_t last = 0; while (std::getline(f, l)) { q = uint32_t(std::strtoul(l.c_str(), nullptr, 16)); if (q && q != last && inv.call<bool>(0x49332DB0E89E355EULL, car, q)) t += hx(q) + " "; last = q; } }
        return out("flags " + t); }
    if (what == "decor") {   // decor <hash> [rm | <int>]: a note that scripts pin on a car: read, taken off, set (natives DECOR_*)
        std::string m, w; in >> m >> w; const auto k = static_cast<int32_t>(static_cast<uint32_t>(std::stoul(m, nullptr, 16))); bool did = false;
        if (w == "rm") did = inv.call<bool>(0x85F775E2D4580A78ULL, car, k); else if (w == "true") did = inv.call<bool>(0x64E3C88D01D91B9FULL, car, k, true); else if (!w.empty()) did = inv.call<bool>(0xAD59F6F01770B280ULL, car, k, static_cast<int32_t>(static_cast<uint32_t>(std::stoul(w, nullptr, 16))));
        const bool on = inv.call<bool>(0xCB9B2320262E3240ULL, car, k); char b[96]; std::snprintf(b, sizeof b, "decor %s did %d on %d int %08x", m.c_str(), did, on, on ? uint32_t(inv.call<int32_t>(0x889D0264BB249D8DULL, car, k)) : 0u); return out(b); }
    if (what == "standin") {   // one borrowed shop part: "standin <hex>" puts it on, "standin" says what the four places wear (a moment later: the game does it in its own time)
        std::string m; if (in >> m) { inv.call<void>(h::SET_VEHICLE_MOD_ADD, car, static_cast<uint32_t>(std::stoul(m, nullptr, 16)), false); return; }
        std::string s = "wears"; for (const uint32_t k : {::kLights, ::kTint, ::kFrontWindow, ::kRearWindow}) { char b[16]; std::snprintf(b, 16, " %08x", uint32_t(inv.call<int32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, k))); s += b; } out(s); return; }
    if (what == "doors") {   // doors [number ratio]: how far each door is open; with two numbers the door is held there
        int d = -1; float r = 1; if (in >> d) { in >> r; inv.call<void>(0x457EB1302A80EF14ULL, car, int32_t{d}, int32_t{1}, r); }
        std::string s = "doors"; for (int32_t i = 0; i < 7; ++i) s += " " + std::to_string(i) + ":" + std::to_string(inv.call<float>(0x098A5D55219FEBD4ULL, car, i)).substr(0, 4); return out(s); }
    if (what == "sit") { int32_t n = -1; in >> n; if (!car.valid()) return out("no car"); if (!inv.call<bool>(0x355B131B1FAD3E4EULL, car, n)) return out("seat " + std::to_string(n) + " is taken or not there"); inv.call<void>(0xEE3A097B6582F6EBULL, me, car, n); return out("into seat " + std::to_string(n)); }   // sit <-1 driver, 0 passenger, 1 rear left, 2 rear right>
    if (what == "walkin") { int32_t n = -1; in >> n; if (!car.valid()) return out("no car"); inv.call<void>(0xB92F63573DF1AF55ULL, me, car, int32_t{20000}, n, 1.f, int32_t{1}); return out("walks to seat " + std::to_string(n)); }   // walkin [<seat>]: TASK_ENTER_VEHICLE, through the door
    if (what == "own") {   // own list | own cost <item> | own add <item> | own tie <word 3> <word 4>: the registered cars of the player (test copy only). Formats: PandaMart v8, shop.rs (MIT, Copyright (c) 2026 Leering)
        struct It { uint32_t w[64]; }; std::string how; in >> how; const auto id = inv.call<int32_t>(0x5C09919CEC2DCB5DULL, me);
        const auto get = [&](const uint32_t* g, It& o) { alignas(16) uint32_t k[16]{}; std::memcpy(k, g, 16); o = {}; return inv.call<bool>(0x3B546F7668FF1710ULL, id, static_cast<uint32_t*>(k), static_cast<uint32_t*>(o.w), false) && o.w[0] == 0x80000000u; };
        const auto child = [&](const uint32_t* g, int n, It& o) { alignas(16) uint32_t k[16]{}; std::memcpy(k, g, 16); o = {}; return inv.call<bool>(0xD4C7C4BB3265B7A0ULL, id, static_cast<uint32_t*>(k), int32_t(n), static_cast<uint32_t*>(o.w)) && o.w[0] == 0x80000000u; };
        const auto find = [&](const uint32_t* g, uint32_t item, It& o) { for (int i = 0; i < 1024 && child(g, i, o); ++i) if (o.w[4] == item) return true; return false; };
        if (how == "cost") { uint32_t item = 0; in >> std::hex >> item; const auto n = inv.call<uint32_t>(0x6D2FBEBBFE02252CULL, int32_t(item), uint32_t{0}); std::ostringstream o; o << "item " << hx(item) << " costs " << n << ':';
            for (int i = 0; i < int(n) && i < 8; ++i) { alignas(16) uint64_t b[64]{}; if (inv.call<bool>(0x985DA88A988D57C3ULL, item, int32_t(i), static_cast<uint64_t*>(b), int32_t{0}, int32_t{0})) o << ' ' << hx(uint32_t(b[0])); } return out(o.str()); }
        if (how == "tie") { alignas(16) uint32_t g[16]{0x80000000u, 0}; in >> std::hex >> g[2] >> g[3]; It o; if (!get(g, o)) return out("no such item"); inv.call<void>(0x9B10D2F10DC7C11EULL, id, car, static_cast<uint32_t*>(g)); return out("tied to " + hx(g[2]) + ":" + hx(g[3])); }
        if (how == "deliver") {   // own deliver <model> <word 3> <word 4>: the closest empty car of this model gets the tie, as the game does when it brings a car
            uint64_t m = 0; alignas(16) uint32_t g[16]{0x80000000u, 0}; in >> std::hex >> m >> g[2] >> g[3]; It o; if (!get(g, o)) return out("no such item"); static rcb::PoolCar pc[2048]; const int n = rcb::pool_cars(scarlett::game_image_base(), pc, 2048); NativeHandle best{}; float bd = 60; const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true);
            for (int i = 0; i < n; ++i) if (pc[i].model == m) { const auto c = scarlett::handle_of_entity(pc[i].at); if (!c.valid()) continue; const auto q = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, c, true); const float d = std::hypot(q.x - p.x, q.y - p.y); if (d < bd) { bd = d; best = c; } }
            if (!best.valid()) return out("no such car near"); inv.call<void>(0x9B10D2F10DC7C11EULL, id, best, static_cast<uint32_t*>(g)); return out("tied the car at " + std::to_string(bd) + " m"); }
        if (how == "data") {   // own data <word 3> <word 4>: the stored data of a registered car, and the serial number of every car in the world that is tied to it, and of mine
            alignas(16) uint32_t g[16]{0x80000000u, 0}; in >> std::hex >> g[2] >> g[3]; const auto at = inv.call<uint64_t>(0x4FC0409EFDA5E4E0ULL, id, static_cast<uint32_t*>(g)); std::ostringstream s; s << "data"; if (at > 0x10000 && at >> 47 == 0) for (int i = 0; i < 14; ++i) s << ' ' << std::hex << rcb::at<uint64_t>(at + 8ull * i); else s << " none";
            const auto one = [&](NativeHandle c, const char* name) { alignas(16) int32_t n[4]{}; alignas(16) uint32_t t[16]{}; inv.call<void>(0x55B7A478431ADA8FULL, c, static_cast<int32_t*>(n), static_cast<uint32_t*>(t)); const bool same = t[2] == g[2] && t[3] == g[3]; if (!same && name[0] != 'm') return; const int32_t k = 0x45EEBD7D; const auto q = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, c, true);
                s << " | " << name << (same ? " tied" : "") << " model " << inv.call<uint64_t>(h::GET_ENTITY_MODEL, c) << " serial " << (inv.call<bool>(0xCB9B2320262E3240ULL, c, k) ? hx(uint32_t(inv.call<int32_t>(0x889D0264BB249D8DULL, c, k))) : std::string("none")) << " stolen " << inv.call<bool>(0x14E9193CDDCCA2CFULL, c) << " at " << std::dec << int(q.x) << ' ' << int(q.y) << ' ' << int(q.z) << std::hex; };
            one(car, "mine"); static rcb::PoolCar pc[2048]; const int n = rcb::pool_cars(scarlett::game_image_base(), pc, 2048); for (int i = 0; i < n; ++i) { const auto c = scarlett::handle_of_entity(pc[i].at); if (c.valid() && !(c.lo == car.lo && c.hi == car.hi)) one(c, "other"); } return out(s.str()); }
        if (how == "getin") {   // own getin <word 3> <word 4>: Jason sits in the car of the world that is tied to this item (no keys)
            uint32_t a = 0, b = 0; in >> std::hex >> a >> b; static rcb::PoolCar pc[2048]; const int n = rcb::pool_cars(scarlett::game_image_base(), pc, 2048);
            for (int i = 0; i < n; ++i) { const auto c = scarlett::handle_of_entity(pc[i].at); if (!c.valid()) continue; alignas(16) int32_t m[4]{}; alignas(16) uint32_t t[16]{}; inv.call<void>(0x55B7A478431ADA8FULL, c, static_cast<int32_t*>(m), static_cast<uint32_t*>(t)); if (t[2] != a || t[3] != b) continue;
                inv.call<void>(0xEE3A097B6582F6EBULL, me, c, int32_t{-1}); return out("into " + hx(inv.call<uint64_t>(h::GET_ENTITY_MODEL, c))); }
            return out("no such car in the world"); }
        if (how == "serial") { uint32_t v = 0; in >> std::hex >> v; inv.call<void>(0xAD59F6F01770B280ULL, car, int32_t{0x45EEBD7D}, int32_t(v)); return out("serial " + hx(uint32_t(inv.call<int32_t>(0x889D0264BB249D8DULL, car, int32_t{0x45EEBD7D})))); }   // the note a registered car carries
        if (how == "alone") {   // own alone <word 3> <word 4>: every other car tied to this item goes away
            uint32_t a = 0, b = 0; in >> std::hex >> a >> b; static rcb::PoolCar pc[2048]; const int n = rcb::pool_cars(scarlett::game_image_base(), pc, 2048); std::string s = "gone:"; for (int i = 0; i < n; ++i) { const auto c = scarlett::handle_of_entity(pc[i].at); if (!c.valid() || (c.lo == car.lo && c.hi == car.hi)) continue; alignas(16) int32_t m[4]{}; alignas(16) uint32_t t[16]{}; inv.call<void>(0x55B7A478431ADA8FULL, c, static_cast<int32_t*>(m), static_cast<uint32_t*>(t)); if (t[2] == a && t[3] == b) s += rcb::remove_car(c) ? " one" : " not one"; } return out(s); }
        if (how == "become") {   // own become <word 3> <word 4>: my car takes over the ID of the other car that is tied to this item
            uint32_t a = 0, b = 0; in >> std::hex >> a >> b; static rcb::PoolCar pc[2048]; const int n = rcb::pool_cars(scarlett::game_image_base(), pc, 2048); for (int i = 0; i < n; ++i) { const auto c = scarlett::handle_of_entity(pc[i].at); if (!c.valid() || (c.lo == car.lo && c.hi == car.hi)) continue; alignas(16) int32_t m[4]{}; alignas(16) uint32_t t[16]{}; inv.call<void>(0x55B7A478431ADA8FULL, c, static_cast<int32_t*>(m), static_cast<uint32_t*>(t)); if (t[2] != a || t[3] != b) continue;
                const int e = rcb::identity::exchange(car, c); const auto now = scarlett::handle_of_entity(pc[i].at); std::ostringstream s; s << "become: " << e << std::hex << " mine was " << car.lo << ' ' << car.hi << ", the other " << c.lo << ' ' << c.hi << "; the other is now " << now.lo << ' ' << now.hi << "; models by ID " << inv.call<uint64_t>(h::GET_ENTITY_MODEL, car) << ' ' << inv.call<uint64_t>(h::GET_ENTITY_MODEL, c); return out(s.str()); } return out("no other car with this item"); }
        if (how == "worn") {   // own worn: what the car wears in every slot of tools/logs/all-items.txt, into tools/logs/worn-<model>.txt (reading only)
            const auto dir = std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs"; std::ifstream f(dir / "all-items.txt"); std::string x, y; std::vector<uint32_t> slots; while (f >> x >> y) { const auto q = uint32_t(std::strtoul(y.c_str(), nullptr, 16)); if (q && std::find(slots.begin(), slots.end(), q) == slots.end()) slots.push_back(q); }
            const auto m = inv.call<uint64_t>(h::GET_ENTITY_MODEL, car); std::ofstream o(dir / ("worn-" + hx(m) + ".txt")); int n = 0; for (const auto q : slots) if (const auto i = uint32_t(inv.call<int32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, q)); i && i != ~0u) { o << hx(q) << ' ' << hx(i) << "\n"; ++n; }
            return out("worn: " + std::to_string(n) + " of " + std::to_string(slots.size()) + " slots, " + hx(m)); }
        if (how == "fixed") {   // own fixed: does the car wear a part with a fixed plate text (component 0xee1c7e33)? Asks as the game's own re-draw does (image+1293f30); reading only
            const auto b = scarlett::game_image_base(); const auto e = rcb::entity_of(car); uint32_t id = 0; if (!e || !rd(e + 0x9c, id) || !id) return out("no car"); alignas(16) uint8_t o[0x60]{}; uintptr_t mods = 0, item = 0, comp = 0; uint32_t name = 0, count = 0; bool yes = false;
            [&] { __try { mods = reinterpret_cast<uintptr_t (*)(uint32_t)>(b + 0x04E68150)(id); if (mods) { reinterpret_cast<void (*)(void*)>(b + 0x05509850)(o); yes = reinterpret_cast<bool (*)(uintptr_t, void*)>(b + 0x04E68240)(mods, o); } } __except (1) { mods = 0; } }();
            if (!mods) return out("no parts list"); rd(mods + 0x304, count); std::string t; if (yes) { std::memcpy(&item, o + 0x18, 8); std::memcpy(&comp, o + 0x20, 8); rd(item + 0x20, name); uint8_t x[24]{}; rd(comp + 0x10, x); if (x[15] & 0x80) t.assign(reinterpret_cast<char*>(x), strnlen(reinterpret_cast<char*>(x), 15)); else { uintptr_t q = 0; std::memcpy(&q, x, 8); char c[16]{}; if (rd(q, c)) t = c; } }
            return out("fixed plate: " + std::string(yes ? "part " + hx(name) + " text '" + t + "'" : "none") + ", parts " + std::to_string(count)); }
        if (how == "plate") {   // own plate [text]: reads the plate of my car, or writes it
            std::string t; std::getline(in, t); while (!t.empty() && t[0] == ' ') t.erase(0, 1); std::string was, got, now; const bool r = scarlett::read_vehicle_plate_text(car, was); bool w = false; const bool soft = !t.empty() && t[0] == '-'; if (soft) t.erase(0, 1); scarlett::plate_rebuild(!soft); if (!t.empty()) w = scarlett::set_vehicle_plate_text(car, t, &got); const bool r2 = scarlett::read_vehicle_plate_text(car, now);
            std::ostringstream o; o << "plate: read " << r << " '" << was << "' write " << w << " '" << got << "' read " << r2 << " '" << now << "'"; return out(o.str()); }
        if (how == "below") {   // own below <word 3> <word 4>: what hangs under this item, two levels
            uint32_t g[4]{0x80000000u, 0}; in >> std::hex >> g[2] >> g[3]; It o, c, e; if (!get(g, o)) return out("no such item"); std::ostringstream s; s << hx(o.w[4]) << " slot " << hx(o.w[9]) << " count " << o.w[12] << " |"; int n = 0;
            for (int i = 0; i < 256 && child(g, i, c); ++i, ++n) { s << ' ' << hx(c.w[9]) << ':' << hx(c.w[4]); uint32_t k[4]; std::memcpy(k, c.w, 16); for (int j = 0; j < 64 && child(k, j, e); ++j) s << '/' << hx(e.w[9]) << ':' << hx(e.w[4]); } s << " = " << n; return out(s.str()); }
        if (how == "remove") { uint32_t g[4]{0x80000000u, 0}; in >> std::hex >> g[2] >> g[3]; It o; if (!get(g, o)) return out("no such item"); auto* kind = static_cast<uint64_t*>(calloc(4, 8)); kind[2] = 0x5c1d1191fbc36cf7ull; auto* s = static_cast<uint64_t*>(calloc(8, 8));
            s[0] = reinterpret_cast<uint64_t>(kind); s[1] = 0x2580f5bb; s[2] = uint64_t(o.w[4]) << 32; std::memcpy(s + 3, g, 16); s[5] = 1; const auto r = inv.call<int32_t>(0x57630A15EAAA0AC4ULL, id, static_cast<uint64_t*>(s)); return out("asked to take away " + hx(o.w[4]) + ": request " + hx(uint32_t(r))); }
        if (how == "model") { uint32_t item = 0; in >> std::hex >> item; return out("item " + hx(item) + " is model " + hx(inv.call<uint64_t>(0x745232A5EAF4CDBFULL, int32_t(item)))); }
        // the player's storage: from the car's own item upward, or from the top of the inventory
        It top{}, a{}, b{}; uint32_t none[4]{}; { alignas(16) uint32_t k[16]{}; std::memcpy(k, none, 16); if (!inv.call<bool>(0x0ULL + 0xD4C7C4BB3265B7A0ULL, id, static_cast<uint32_t*>(k), int32_t{0}, static_cast<uint32_t*>(top.w))) {} }
        uint32_t from[4]{0x80000000u, 0, 0x48ea3a2au, 0x1306631bu}; { std::string x, y; if (in >> x >> y && how == "list") { from[2] = uint32_t(std::stoul(x, nullptr, 16)); from[3] = uint32_t(std::stoul(y, nullptr, 16)); } }
        if (!get(from, a)) return out("the known car is not in the inventory " + hx(uint32_t(id)));
        uint32_t store[4]; std::memcpy(store, a.w + 5, 16); std::ostringstream o; o << "inventory " << hx(uint32_t(id)) << " storage " << hx(store[2]) << ':' << hx(store[3]); if (get(store, b)) o << " item " << hx(b.w[4]) << " slot " << hx(b.w[9]); o << " |"; bool used0 = false, used1 = false;
        for (int i = 0; i < 64 && child(store, i, b); ++i) { o << ' ' << hx(b.w[4]) << '=' << hx(b.w[2]) << ':' << hx(b.w[3]) << '@' << hx(b.w[9]); used0 |= b.w[9] == 0x2255fa35u; used1 |= b.w[9] == 0x1142580eu; }
        if (how == "list") return out(o.str());
        if (how == "add") { uint32_t item = 0; in.clear(); std::istringstream again(arg); std::string s1, s2; again >> s1 >> s2 >> std::hex >> item; const uint32_t slot = used0 && !used1 ? 0x1142580eu : 0x2255fa35u;
            const auto cells = [](size_t n) { return static_cast<uint64_t*>(calloc(n, 8)); };   // never freed, as the game may read it later
            auto* kind = cells(4); kind[2] = 0xf6d4fcb9b1a6f05full; auto* pl = cells(10); pl[1] = 1 | (1ull << 32); pl[2] = 0x14; std::memcpy(reinterpret_cast<char*>(pl) + 0x28, store, 16); std::memcpy(reinterpret_cast<char*>(pl) + 0x38, &slot, 4);
            auto* de = cells(10); de[1] = 1 | (1ull << 32); de[2] = 0x10; de[6] = reinterpret_cast<uint64_t>(pl);
            auto* s = cells(16); s[0] = reinterpret_cast<uint64_t>(kind); s[1] = 0x05a6c39d; s[2] = uint64_t(item) << 32; s[3] = 1 | (uint64_t(0x82f1e033) << 32); s[5] = reinterpret_cast<uint64_t>(de);
            const auto r = inv.call<int32_t>(0xFE42D314AE5BFD32ULL, id, static_cast<uint64_t*>(s)); return out("asked for item " + hx(item) + " in slot " + hx(slot) + ": request " + hx(uint32_t(r)) + " | before: " + o.str()); }
        return out("own list | cost | add | tie"); }
    if (what == "leave") { inv.call<void>(0x5B6F41FD2C24319EULL, me, car, int32_t{0}, NativeHandle{}, uint64_t{0}, int32_t{0}); return out("getting out"); }
    if (what == "render") { int on = 1, ease = 0; in >> on >> ease; inv.call<void>(h::RENDER_SCRIPT_CAMS, on != 0, ease != 0, int32_t{ease}, true, false, int32_t{0}); return out("render " + std::to_string(on)); }
    if (what == "camoff") { int32_t c = 0; in >> c; if (c > 0 && inv.call<bool>(h::DOES_CAM_EXIST, c)) inv.call<void>(h::SET_CAM_ACTIVE, c, false); return out("off"); }
    if (what == "cams") { std::string t; for (int32_t c = 1; c < 9000; ++c) if (inv.call<bool>(h::DOES_CAM_EXIST, c)) t += std::to_string(c) + (inv.call<bool>(0xE7EF47199C103381ULL, c) ? "a" : "") + (inv.call<bool>(0x3AC92C60BBEA0759ULL, c) ? "r " : " "); return out("cams " + t); }
    if (what == "cam") {   // close look: cam <right> <ahead> <up> <look right> <look ahead> <look up> <fov>, measured from the car; "cam" alone gives the normal view back
        static int32_t cam = 0; float a[7]{}; int n = 0; while (n < 7 && in >> a[n]) ++n;
        // the number is kept in a file, so that a freshly copied probe.dll finds its camera again
        if (!cam) { std::ifstream f("probe.cam"); f >> cam; } if (cam > 0 && !inv.call<bool>(h::DOES_CAM_EXIST, cam)) cam = 0;   // a number from before a restart
        if (n < 7) { if (cam) inv.call<void>(h::SET_CAM_ACTIVE, cam, false); inv.call<void>(h::RENDER_SCRIPT_CAMS, false, false, int32_t{0}, true, false, int32_t{0}); return out("normal view"); }
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); const float r = inv.call<float>(h::GET_ENTITY_HEADING, car), c = std::cos(r), s = std::sin(r);
        const auto at = [&](const float* q) { return vise::Vec3{pos.x + c * q[0] - s * q[1], pos.y + s * q[0] + c * q[1], pos.z + q[2]}; };
        if (cam > 0) { inv.call<void>(h::SET_CAM_ACTIVE, cam, true); inv.call<void>(0x611B6219061182BEULL, cam, at(a), false); inv.call<void>(0x77262BD6D89991A6ULL, cam, a[6]); }   // one camera for all views: the game has only about 28 (2026-12-25)
        else cam = inv.call<int32_t>(h::CREATE_CAMERA_WITH_PARAMS, 0x019286a9u, at(a), vise::Vec3{0, 0, 0}, a[6], true, int32_t{2});
        std::ofstream("probe.cam") << cam;
        inv.call<void>(0xE3C5BF3D6B74C6CBULL, cam, at(a + 3)); inv.call<void>(h::RENDER_SCRIPT_CAMS, true, false, int32_t{0}, true, false, int32_t{0});
        return out("close view " + std::to_string(cam));
    }
    if (what == "terrace") {   // short move only: a long jump hung the game on 2026-12-24
        inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, me, vise::Vec3{-2.6f, -930.6f, 189.3f}, false, false, false, 0.f);
        inv.call<void>(h::SET_ENTITY_HEADING, me, 1.68f); return out("on the terrace");
    }
    if (what == "ledge") {   // the open ledge outside, about 20 m from the terrace
        float a = 1.86f; in >> a;
        inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, car, vise::Vec3{-27.9f, -928.f, 184.9f}, false, false, false, 0.f);
        inv.call<void>(h::SET_ENTITY_HEADING, car, a); inv.call<void>(h::FREEZE_ENTITY_POSITION, car, true); return out("on the ledge");
    }
    if (what == "floor") {   // the terrace floor: does the car stand on its wheels?
        inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, car, vise::Vec3{-2.6f, -930.6f, 189.4f}, false, false, false, 0.f);
        inv.call<void>(h::SET_ENTITY_HEADING, car, 1.68f); inv.call<void>(h::FREEZE_ENTITY_POSITION, car, false); return out("let go above the floor");
    }
    if (what == "autosave") {   // autosave 0|1: the game's own setting, in memory only (test copy: its "Couldn't autosave" page blocks long tests)
        int v = 0; in >> v; auto* g = reinterpret_cast<uint8_t*>(rcb::shop::base()); static constexpr uint8_t want[]{0x48, 0x83, 0xEC, 0x28, 0x48, 0x8B, 0x05};
        if (std::memcmp(g + 0x447F5E0, want, sizeof want)) return out("another game version");
        void* m = *reinterpret_cast<void**>(g + 0xAAD3CE0); if (!m) return out("no settings yet"); void* o = *reinterpret_cast<void**>(static_cast<uint8_t*>(m) + 8); if (!o) return out("no settings yet");
        auto* s = (*reinterpret_cast<uint8_t* (***)(void*)>(o))[0x48 / 8](o); if (!s) return out("no settings yet"); const int was = s[0x410]; if (was > 1) return out("not a switch: " + std::to_string(was)); s[0x410] = uint8_t(v != 0);
        return out("autosave was " + std::to_string(was) + ", is " + std::to_string(s[0x410]) + ", the game says " + std::to_string(inv.call<bool>(0x3CFB9100DA269303ULL)));
    }
    if (what == "where" || what == "go" || what == "free") { const bool sits = inv.call<bool>(0x124601077D955A79ULL, me);   // where: my place; go x y z: frozen move of me on foot, 200 m at most; free: let go
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true); std::ostringstream o; float x = 0, y = 0, z = 0;
        if (what == "free") inv.call<void>(h::FREEZE_ENTITY_POSITION, me, false);
        if (what == "go") { in >> x >> y >> z; if (sits) return out("on foot only"); if (std::hypot(pos.x - x, pos.y - y, pos.z - z) > 200) return out("too far");
            inv.call<void>(h::FREEZE_ENTITY_POSITION, me, true); inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, me, vise::Vec3{x, y, z}, false, false, false, 0.f); }
        o << (what == "go" ? "was at " : "at ") << pos.x << ' ' << pos.y << ' ' << pos.z << (sits ? " in a car" : " on foot"); return out(o.str());
    }
    if (what == "hd") {   // hd: is the car shown in its fine version; hd ask | hd force <0|1>
        std::string how; int on = 1; in >> how >> on;
        if (how == "ask") inv.call<void>(0x742DDCA87B47E108ULL, car);           // REQUEST_VEHICLE_HIGH_DETAIL_MODEL
        if (how == "force") inv.call<void>(0xEDCA3A43F7A24C2BULL, car, on != 0);   // SET_FORCE_HD_VEHICLE
        return out(std::string("fine version ") + (inv.call<bool>(0x219079AB3CB207ECULL, car) ? "yes" : "no"));   // IS_VEHICLE_HIGH_DETAIL
    }
    if (what == "clear") {   // clear [all]: takes our own cars out of the world, except (without "all") the one I sit in; reads the game's list itself: VISE's find_nearby_vehicles leaves out every used slot
        std::string how; in >> how; scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return out("no list");
        const uintptr_t mine = how == "all" ? 0 : rcb::entity_of(car); int did = 0, seen = 0; std::vector<uint64_t> own; { std::ifstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "build/main/rehearsal/bin/plugins/modded_bodies.txt"); std::string l; while (std::getline(f, l)) if (l.rfind("body|", 0) == 0) own.push_back(std::stoull(l.substr(5), nullptr, 16)); std::ifstream o(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/test-cars.txt"); while (std::getline(o, l)) if (l.size() >= 16) own.push_back(std::stoull(l, nullptr, 16)); for (uint64_t k : {0x9c58d5a9ae89890bULL, 0x6cec66b9017fc0beULL, 0x735e7bdb3063e234ULL, 0xf684b0784767e21eULL}) own.push_back(k); }
        for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; uint8_t ty = 0; uintptr_t arch = 0; uint64_t m = 0;
            if ((q.states[i] & 0x1ffffu) != 0x1ffffu || !rd(a + 0x30, ty) || ty != 2 || !rd(a + 0x20, arch) || !rd(arch + 0x60, m)) continue;
            for (uint64_t k : own) if (m == k) { ++seen; if (how == "look") { uint32_t id = 0, st = 0; rd(a + 0x9c, id); st = q.states[i]; out(hx(a) + " mine " + hx(rcb::entity_of(car)) + " id " + hx(id) + " state " + hx(st) + " known " + (rcb::known_game(scarlett::game_image_base()) ? "yes" : "no")); continue; } if (a != mine) did += rcb::remove_entity(a); } }
        if (how == "look") { for (uintptr_t off : {uintptr_t{0x350170}, uintptr_t{0x9EA7E0}}) { uint8_t b[32]{}; std::string s = hx(off) + (rd(scarlett::game_image_base() + off, b) ? ":" : " unreadable:"); for (auto v : b) { char h2[4]; std::snprintf(h2, 4, " %02x", v); s += h2; } out(s); } }
        return out("cleared " + std::to_string(did) + " of " + std::to_string(seen));
    }
    if (what == "mats") {   // mats [role letter]: the materials of my car as they are in memory now: every detail level, glow and glow color of the lamps
        std::string how; in >> how; const auto game = scarlett::game_image_base(); const auto e = rcb::entity_of(car); if (!e) return out("no car");
        std::ifstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "build/main/rehearsal/bin/plugins/modded_bodies.txt"); std::string l; rcb::g_looks.clear(); while (std::getline(f, l)) rcb::look_line(l);
        const auto* m = rcb::look_of(inv.call<uint64_t>(h::GET_ENTITY_MODEL, car)); if (!m) return out("no look line");
        rcb::Group g[8]; const int n = rcb::look_functions(game) ? rcb::groups_of(game, e, g, 8) : -1; out("groups " + std::to_string(n) + ", expected " + std::to_string(m->count));
        for (int k = 0; k < n; ++k) { std::string s = "group " + std::to_string(k) + " count " + std::to_string(g[k].count) + (rcb::fits(*m, g[k]) ? " fits" : " does NOT fit"); if (g[k].count >= m->count) { const auto base = g[k].count - m->count;
            for (const auto& p : m->parts) { const auto x = rcb::at<uintptr_t>(g[k].mats + 8ull * (base + p.index)); const auto sh = rcb::shader_of(x); const char r = p.role[0];
                const bool ok = r == 'w' || r == 'l' || r == 's' ? sh == rcb::kShGlass : r == 'f' || r == 'r' || r == 'p' ? sh == rcb::kShLamp || sh == rcb::kShFar : sh == rcb::kShPlain || sh == rcb::kShInside || sh == rcb::kShFar;
                char b[160]; if (!ok) { std::snprintf(b, sizeof b, " | %u:%.3s shader %08x", p.index, p.role, sh); s += b; }
                if (r == (how.empty() ? 'f' : how[0])) { const auto a = rcb::constant(x, rcb::kGlow), c = rcb::constant(x, rcb::kGlowColor); std::snprintf(b, sizeof b, " | %u:%.3s %08x glow %.2f color %.2f %.2f %.2f", p.index, p.role, sh, a.cpu ? rcb::at<float>(a.cpu) : -1.f, c.cpu ? rcb::at<float>(c.cpu) : -1.f, c.cpu ? rcb::at<float>(c.cpu + 4) : -1.f, c.cpu ? rcb::at<float>(c.cpu + 8) : -1.f); s += b; } } }
            out(s); }
        return;
    }
    if (what == "matdump") {   // matdump <name>: every material of the car I sit in, any car: shader, own words, numbers and what hangs on its texture places, into tools/logs/mat-<name>.txt (reading only)
        std::string name = "x"; in >> name; const auto game = scarlett::game_image_base(); const auto e = rcb::entity_of(car); if (!e || !rcb::look_functions(game)) return out("no car"); rcb::Group g[8]; const int n = rcb::groups_of(game, e, g, 8);
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / ("tools/logs/mat-" + name + ".txt")); int k = 0; char b[64]; const auto h8 = [&](uint64_t v) { std::snprintf(b, sizeof b, "%llx", static_cast<unsigned long long>(v)); return std::string(b); };
        for (int q = 0; q < n; ++q) for (uint32_t i = 0; i < g[q].count && i < 600; ++i) { uintptr_t x = 0, r0 = 0, r = 0; if (!rd(g[q].mats + 8ull * i, x) || !x || !rd(x, r0) || !rd(r0, r)) continue; ++k;
            f << "M " << q << ' ' << i << " shader " << h8(rcb::shader_of(x)) << " own"; for (int w = 0; w < 24; ++w) { uint64_t v = 0; rd(x + 8ull * w, v); f << ' ' << h8(v); } f << '\n';
            for (int w = 0; w < 8; ++w) { uint64_t v = 0; rd(x + 8ull * w, v); if (v < 0x10000 || v >> 47 || (v & 7)) continue; f << "  own" << w; for (int z = 0; z < 48; ++z) { uint64_t u = 0; if (!rd(v + 8ull * z, u)) break; f << ' ' << h8(u); } f << '\n'; }
            uint8_t c = 0; uintptr_t list = 0; rd(r + 4, c); rd(r + 0x50, list);
            for (uint32_t j = 0; j < c; ++j) { uint32_t hash = 0, off = 0, x2 = 0; uint8_t ty = 0; rd(list + 16ull * j, hash); rd(list + 16ull * j + 0xC, ty); rd(list + 16ull * j + 4, off); rd(list + 16ull * j + 8, x2); f << "  " << h8(hash) << " t" << int(ty) << " at " << h8(off) << ' ' << h8(x2);
                if (ty == 3) { const auto v = rcb::constant(x, hash); for (uint32_t z = 0; v.cpu && z < (std::min)(v.count, 4u); ++z) { float w = 0; rd(v.cpu + 4 * z, w); std::snprintf(b, sizeof b, " %.5g", w); f << b; } } f << '\n'; } }
        return out("matdump " + std::to_string(n) + " groups " + std::to_string(k) + " materials"); }
    if (what == "consts" || what == "setconst") {   // consts <number of a material in the look line>...: every number of these materials (reading only)
        const auto game = scarlett::game_image_base(); const auto e = rcb::entity_of(car); if (!e || !rcb::look_functions(game)) return out("no car");
        std::ifstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "build/main/rehearsal/bin/plugins/modded_bodies.txt"); std::string l; rcb::g_looks.clear(); while (std::getline(f, l)) rcb::look_line(l);
        const auto* m = rcb::look_of(inv.call<uint64_t>(h::GET_ENTITY_MODEL, car)); if (!m) return out("no look line");
        rcb::Group g[8]; const int n = rcb::groups_of(game, e, g, 8); int idx = 0;
        if (what == "setconst") { std::string hs; float w = 0; in >> hs >> w; const auto hash = static_cast<uint32_t>(std::strtoul(hs.c_str(), nullptr, 16)); int did = 0;   // setconst <hash> <value> <material>...
            while (in >> idx) for (int k = 0; k < n; ++k) if (g[k].count >= m->count) did += rcb::write_constant(rcb::at<uintptr_t>(g[k].mats + 8ull * (g[k].count - m->count + idx)), hash, &w, 1);
            return out("written " + std::to_string(did)); }
        while (in >> idx) for (int k = 0; k < n; ++k) if (g[k].count >= m->count) {
            const auto x = rcb::at<uintptr_t>(g[k].mats + 8ull * (g[k].count - m->count + idx)); const auto r = rcb::at<uintptr_t>(rcb::at<uintptr_t>(x)); const auto c = rcb::at<uint8_t>(r + 4); const auto list = rcb::at<uintptr_t>(r + 0x50);
            out("material " + std::to_string(idx) + " group " + std::to_string(k));
            for (uint32_t i = 0; i < c; ++i) { const auto hash = rcb::at<uint32_t>(list + 16ull * i); const auto type = rcb::at<uint8_t>(list + 16ull * i + 0xC); std::string s = " | " + hx(hash) + " type " + std::to_string(type);
                if (type == 3) { const auto q = rcb::constant(x, hash); for (uint32_t j = 0; q.cpu && j < (std::min)(q.count, 4u); ++j) { char b[32]; std::snprintf(b, sizeof b, " %.4g", rcb::at<float>(q.cpu + 4 * j)); s += b; } }
                out(s); } }
        return;
    }
    if (what == "owner") {   // owner [take]: which script am I in, and do the parked cars belong to it; take = first ask for them as mission cars
        std::string how; in >> how; const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true); std::ostringstream o; o << "script " << inv.call<int32_t>(0x9410969FAAADA3CBULL) << ":";
        auto mine = [&](const vise::NativeHandle& v) { return inv.call<bool>(0x341ECCCD9DD4E67FULL, v); };
        for (const auto& v : scarlett::find_nearby_vehicles(inv, vise::Vec3{pos.x, pos.y, -80.f}, 60, {}, 700)) {
            const auto q = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, v, true); if (q.z > -60) continue; o << ' ' << hx(inv.call<uint64_t>(h::GET_ENTITY_MODEL, v)).substr(0, 4) << '=' << mine(v);
            if (how == "take") { inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, v, true, true); o << '>' << mine(v); }
        }
        if (car.valid()) o << " | my car " << mine(car);
        return out(o.str());
    }
    if (what == "gone") {   // gone <vehicle|entity|later|loose> <count>: removes parked cars deep under me in one of four ways
        std::string how; int left = 1; in >> how >> left; const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true); int under = 0, did = 0;
        for (const auto& v : scarlett::find_nearby_vehicles(inv, vise::Vec3{pos.x, pos.y, -80.f}, 60, {}, 700)) {
            const auto q = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, v, true); if (q.z > -60) continue; ++under; if (left-- <= 0) continue; ++did;
            inv.call<void>(h::FREEZE_ENTITY_POSITION, v, false); inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, v, true, true);
            if (how == "vehicle") natives::delete_vehicle_safe(inv, v);
            if (how == "entity") natives::delete_entity_safe(inv, v);
            if (how == "later") inv.call<void>(h::DELETE_ENTITY_DEFERRED, v);
            if (how == "real") out(rcb::remove_car(v) ? "queued" : "refused");
            if (how == "loose") { natives::AlignedHandle a(v); inv.call<void>(0xBE729DC69D64058BULL, &a); }
        }
        return out("under the street " + std::to_string(under) + ", tried " + std::to_string(did));
    }
    if (what == "cars") {   // cars <metres>: every car around me with model, place and distance
        float r = 300; in >> r; const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true); std::map<uint64_t, int> n; int all = 0;
        for (const auto& v : scarlett::find_nearby_vehicles(inv, pos, r, {}, 700)) { const auto m = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v); const auto q = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, v, true); ++all; ++n[m];
            for (uint64_t k : {0x98360fd086a13a10ULL, 0x5abbe84934860677ULL, 0x2f0b3e855596a56aULL, 0x07da6b09bf265279ULL, 0x55fa02064d977378ULL, 0xa7d6a4c18166639cULL, 0x150343E09DB33934ULL, 0x270e9c69cb152b97ULL, 0x9c58d5a9ae89890bULL,
                               0x879E06ECBD2569E2ULL, 0x006FB8715D528CAEULL, 0x321B763D05866BADULL, 0x910B1F8191B0BE04ULL}) if (m == k) { std::ostringstream o; o << hx(m) << " at " << q.x << ' ' << q.y << ' ' << q.z << " exists " << inv.call<bool>(h::DOES_ENTITY_EXIST, v); out(o.str()); } }
        return out("cars " + std::to_string(all) + " models " + std::to_string(n.size()));
    }
    if (what == "pool") {   // pool <model>: reads the game's vehicle list, asks nothing
        std::string m; in >> m; const uint64_t model = std::stoull(m, nullptr, 16); std::ostringstream o; const uintptr_t img = scarlett::game_image_base(); uintptr_t pp = 0; uint8_t raw[0x38]{}; if (!rd(img + 0x0ABBE8C8u, pp) || !rd(pp, raw)) return out("no list");
        const auto st = *reinterpret_cast<uintptr_t*>(raw), sl = *reinterpret_cast<uintptr_t*>(raw + 0x28); o << "raw"; for (int i = 0; i < 0x38; i += 8) o << ' ' << hx(*reinterpret_cast<uint64_t*>(raw + i)); out(o.str());
        int used = 0, t2 = 0, arch = 0, hit = 0; std::map<int, int> types;
        for (uint32_t i = 0; i < 700; ++i) { uint32_t s = 0; if (!rd(sl + i * 4ull, s) || (s & 0x1FFFF) != 0x1FFFF) continue; ++used;
            const auto e = st + i * 0x100ull; uint8_t ty = 0; uintptr_t ar = 0; uint64_t mo = 0; rd(e + 0x30, ty); ++types[ty]; t2 += ty == 2; if (rd(e + 0x20, ar) && ar && rd(ar + 0x60, mo)) ++arch;
            if (mo == model) { ++hit; std::ostringstream q; q << "slot " << i << " state " << hx(s) << " type " << int(ty) << " at " << hx(e); for (int k = 0; k < 0x100; k += 8) { uint64_t v = 0; rd(e + k, v); q << (k % 64 ? " " : "\n  ") << hx(v); } out(q.str()); } }
        std::ostringstream w; w << "models"; int shown = 0;   // and: which pointer of which slot leads to the model number
        for (uint32_t i = 0; i < 700; ++i) { uint32_t s = 0; if (!rd(sl + i * 4ull, s)) continue; const auto e = st + i * 0x100ull; uint8_t ty = 0; uintptr_t ar = 0; uint64_t mo = 0; rd(e + 0x30, ty); rd(e + 0x20, ar); rd(ar + 0x60, mo);
            if (ty == 2 && shown++ < 12) w << ' ' << i << ':' << hx(mo) << '/' << hx(s);
            for (int k = 0; k < 0x100; k += 8) { uint64_t v = 0; if (!rd(e + k, v)) continue; if (v == model) { std::ostringstream q; q << "slot " << i << " +" << hx(k) << " direct, type " << int(ty) << " state " << hx(s); out(q.str()); }
                uint8_t b[0x200]; if (rd(v, b)) for (int j = 0; j < 0x200; j += 8) if (*reinterpret_cast<uint64_t*>(b + j) == model) { std::ostringstream q; q << "slot " << i << " +" << hx(k) << " -> +" << hx(j) << ", type " << int(ty) << " state " << hx(s); out(q.str()); } } }
        out(w.str());
        std::ostringstream z; z << "used " << used << " type2 " << t2 << " with model " << arch << " hits " << hit << " types"; for (auto [k, v] : types) z << ' ' << k << ':' << v; return out(z.str());
    }
    if (what == "flares") {   // flares <file>: copies the records of all lamps of the last car into tools/logs/<file>.bin (reading only)
        std::string file; in >> file; const auto g = scarlett::game_image_base(); uintptr_t pool = 0, idx = 0, comp = 0, own = 0, stride = 0; uint32_t width = 0; uint8_t raw[0x38]{};
        if (!g || !rd(g + 0x9fd66a8u, pool) || !rd(pool, raw) || !rd(g + 0xabbdfe4u, width) || width != 51 || !rd(g + 0xabbdff0u, idx) || !rd(g + 0xabbe000u, comp) || !rd(comp + 0x1c0, own) || !rd(comp + 0x1c8, stride) || stride != 0xf0) return out("other game version");
        uintptr_t vp = 0; uint8_t vr[0x38]{}; if (!rd(g + 0x0ABBE8C8u, vp) || !rd(vp, vr)) return out("no vehicle list");
        const auto st = *reinterpret_cast<uintptr_t*>(vr), sl = *reinterpret_cast<uintptr_t*>(vr + 0x28); const uint64_t want = inv.call<uint64_t>(h::GET_ENTITY_MODEL, car); int cars = 0, lamps = 0;
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs" / (file + ".bin"), std::ios::binary);
        for (uint32_t i = 0; i < 700; ++i) { uint32_t s = 0; if (!rd(sl + i * 4ull, s) || (s & 0x1FFFF) != 0x1FFFF) continue;
            const auto e = st + i * 0x100ull; uintptr_t ar = 0; uint64_t mo = 0; uint32_t ecs = 0; if (!rd(e + 0x20, ar) || !rd(ar + 0x60, mo) || mo != want || !rd(e + 0x9c, ecs)) continue; ++cars;
            uint16_t slot = 0xffff; if (!rd(idx + 2ull * (width * i + 0x1c), slot) || slot == 0xffff) continue; const auto o = own + slot * stride; uint32_t cap = 0, n = 0; uintptr_t list = 0, tag = 0;
            if (!rd(o + 8, tag) || (tag & ~uintptr_t(15)) != e || !rd(o + 0x78, cap) || !rd(o + 0x7c, n) || n > cap || cap > 256 || !rd(o + 0x80, list)) continue;
            for (uint32_t k = 0; k < n; ++k) { uintptr_t l = 0; uint8_t b[0x130]; if (!rd(list + k * 8ull, l) || !rd(l, b)) continue; f.write(reinterpret_cast<char*>(b), sizeof b); if (file == "deep") for (int q : {0x40, 0x48, 0x50}) { uint8_t z[0x400]{}; const auto at = *reinterpret_cast<uintptr_t*>(b + q); if (at > 0x10000) for (int w = 0; w < 0x400; w += 16) { uint8_t s16[16]{}; if (rd(at + w, s16)) std::memcpy(z + w, s16, 16); } f.write(reinterpret_cast<char*>(z), sizeof z); } uintptr_t ty = 0; uint8_t t[0x2a0]{}; for (int q = 0; q < 0x130; q += 8) { ty = *reinterpret_cast<uintptr_t*>(b + q); (void)t; } ++lamps; }
            break; }
        return out(std::to_string(cars) + " cars, " + std::to_string(lamps) + " lamps"); }
    if (what == "skel") {   // skel dump <file>: how the game stores the places of this car's parts (reading only); skel hold <bone> <ax ay az> <degrees> <dx dy dz> <seconds>: keeps one part turned / moved (test copy only)
        std::string how; in >> how; uintptr_t e = 0; static const unsigned char fb[] = {0x56, 0x48, 0x83, 0xec, 0x20, 0xe8, 0x56, 0x71, 0x0e, 0x00}; const auto g = scarlett::game_image_base(); (void)fb;
        const auto model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, car); const auto P = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return out("no list");
        float near_ = 1e9f; for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; uint8_t ty = 0; uintptr_t arch = 0; uint64_t m = 0; if (!rd(a + 0x30, ty) || ty != 2 || !rd(a + 0x20, arch) || !rd(arch + 0x60, m) || m != model) continue;
            float best = 1e9f; for (size_t j = 0; j + 8 <= q.stride; j += 8) { uintptr_t p = 0; if (!rd(a + j, p)) continue; struct { float v[256]; } w; if (!rd(p, w)) continue; for (int z = 0; z < 254; ++z) best = (std::min)(best, std::hypot(w.v[z] - P.x, w.v[z + 1] - P.y, w.v[z + 2] - P.z) + 0.f); } if (best < near_) near_ = best, e = a; }
        if (!e || near_ > .5f) return out("car not found"); uintptr_t vt = 0, fn = 0; if (!rd(e, vt) || !rd(vt + 0xa8, fn) || fn < g) return out("no table");
        const auto sk = reinterpret_cast<uintptr_t (*)(uintptr_t)>(fn)(e); uintptr_t base = 0; int32_t n = 0, w = 0, own = 0; if (!sk || !rd(sk, base) || !rd(sk + 0x1d4, n) || !rd(sk + 0x1d8, w) || !rd(sk + 0x1d0, own) || n < 1 || n > 2000 || w < 1 || w > 2000) return out("no skeleton");
        if (how == "dump") { std::string file; in >> file; std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs" / (file + ".skel"), std::ios::binary); uint8_t head[0x200]{}; rd(sk, head); f.write(reinterpret_cast<char*>(head), sizeof head);
            std::vector<uint8_t> all(size_t(w) * 0x60 + 0x30 + size_t(n) * 4 + 64); SIZE_T got = 0; ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(base), all.data(), all.size(), &got); f.write(reinterpret_cast<char*>(all.data()), got);
            return out("skel fn " + hx(fn - g) + " parts " + std::to_string(n) + " own " + std::to_string(own) + " places " + std::to_string(w) + " read " + std::to_string(got)); }
        if (how == "hold") { int bone = 0; float ax = 0, ay = 0, az = 0, deg = 0, dx = 0, dy = 0, dz = 0, sec = 5; in >> bone >> ax >> ay >> az >> deg >> dx >> dy >> dz >> sec; int16_t slot = -1; if (bone < 0 || bone >= n || !rd(base + w * 0x60ull + 0x30 + bone * 2ull, slot)) return out("no such part"); if (slot < 0) return out("this part has no place of its own");
            HMODULE self = nullptr; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<const char*>(&trace), &self);
            struct T { float q[4], p[4]; }; T a{}, b{}; const auto A = base + 0x30ull * (slot + 1), B = base + 0x30ull * (w + 1 + slot); rd(A, a); rd(B, b); const float r = deg * 3.14159265f / 360, s = std::sin(r), c = std::cos(r);
            auto turn = [=](T t) { const float x = ax * s, y = ay * s, z = az * s; const float* o = t.q; T u = t; u.q[0] = c * o[0] + x * o[3] + y * o[2] - z * o[1]; u.q[1] = c * o[1] - x * o[2] + y * o[3] + z * o[0]; u.q[2] = c * o[2] + x * o[1] - y * o[0] + z * o[3]; u.q[3] = c * o[3] - x * o[0] - y * o[1] - z * o[2]; u.p[0] += dx; u.p[1] += dy; u.p[2] += dz; return u; };
            const T a2 = turn(a), b2 = turn(b); const auto until = GetTickCount64() + uint64_t(sec * 1000);
            std::thread([=] { long k = 0, lost = 0, blocks = 0; uintptr_t last = 0; while (GetTickCount64() < until) { uintptr_t now = 0; int32_t w2 = 0; if (!rd(sk, now) || !now || !rd(sk + 0x1d8, w2) || w2 != w) break; const auto A1 = now + (A - base), B1 = now + (B - base); T t{}; rd(B1, t); if (now != last) ++blocks, last = now; if (std::memcmp(&t, &b2, sizeof t) != 0) { ++lost; WriteProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(A1), &a2, sizeof a2, nullptr); WriteProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(B1), &b2, sizeof b2, nullptr); } ++k; SwitchToThread(); }
                std::ofstream(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/skelhold.txt") << k << " looks, " << lost << " times the game had written it again, " << blocks << " new blocks\n"; }).detach();
            std::ostringstream o; o << "part " << bone << " place " << slot << " at " << b.p[0] << ' ' << b.p[1] << ' ' << b.p[2] << " turn " << b.q[0] << ' ' << b.q[1] << ' ' << b.q[2] << ' ' << b.q[3] << " | first " << a.p[0] << ' ' << a.p[1] << ' ' << a.p[2]; return out(o.str()); }
        if (how == "soft") {   // skel soft <bone> <ax ay az> <degrees> <dx dy dz> <seconds>: writes only the part's own place (relative to its parent) and counts how often the game puts it back; does the game work out the rest by itself?
            int bone = 0; float ax = 0, ay = 0, az = 0, deg = 0, dx = 0, dy = 0, dz = 0, sec = 5; in >> bone >> ax >> ay >> az >> deg >> dx >> dy >> dz >> sec; if (bone < 0 || bone >= n) return out("no such part");
            HMODULE self = nullptr; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<const char*>(&trace), &self);
            struct T { float q[4], p[4]; }; T a{}, b{}; const auto A = 0x30ull * (bone + 1), B = 0x30ull * (w + 1 + bone); rd(base + A, a); rd(base + B, b); const float r = deg * 3.14159265f / 360, s = std::sin(r), c = std::cos(r); const T a0 = a;
            const float x = ax * s, y = ay * s, z = az * s; const float o0 = a.q[0], o1 = a.q[1], o2 = a.q[2], o3 = a.q[3]; a.q[0] = c * o0 + x * o3 + y * o2 - z * o1; a.q[1] = c * o1 - x * o2 + y * o3 + z * o0; a.q[2] = c * o2 + x * o1 - y * o0 + z * o3; a.q[3] = c * o3 - x * o0 - y * o1 - z * o2; a.p[0] += dx; a.p[1] += dy; a.p[2] += dz;
            const auto until = GetTickCount64() + uint64_t(sec * 1000);
            std::thread([=] { long k = 0, lost = 0, blocks = 0; uintptr_t last = 0; T e1{}, e2{}; while (GetTickCount64() < until) { uintptr_t now = 0; int32_t w2 = 0; if (!rd(sk, now) || !now || !rd(sk + 0x1d8, w2) || w2 != w) break; T t{}; rd(now + A, t); if (now != last) ++blocks, last = now;
                    if (std::memcmp(&t, &a, sizeof t) != 0) { ++lost; WriteProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(now + A), &a, sizeof a, nullptr); } ++k; rd(now + A, e1); rd(now + B, e2); Sleep(1); }
                uintptr_t now = 0; if (rd(sk, now) && now) WriteProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(now + A), &a0, sizeof a0, nullptr);
                std::ofstream(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/skelhold.txt") << k << " looks, " << lost << " times put back, " << blocks << " blocks; at the end place in car " << e2.p[0] << ' ' << e2.p[1] << ' ' << e2.p[2] << " turn " << e2.q[0] << ' ' << e2.q[1] << ' ' << e2.q[2] << ' ' << e2.q[3] << "\n"; }).detach();
            std::ostringstream o; o << "part " << bone << " own place " << a0.p[0] << ' ' << a0.p[1] << ' ' << a0.p[2] << " in car " << b.p[0] << ' ' << b.p[1] << ' ' << b.p[2]; return out(o.str()); }
        return out("skel dump <file> | skel hold ..."); }
    if (what == "body") {   // where the player's body is, in the car's own axes (reading only): for the seat check
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); std::ostringstream o; const float r = inv.call<float>(h::GET_ENTITY_HEADING, car), c = std::cos(r), s = std::sin(r); o.precision(3);
        auto joaat = [](const char* t) { uint32_t h = 0; for (; *t; ++t) { h += static_cast<uint8_t>(*t >= 'A' && *t <= 'Z' ? *t + 32 : *t); h += h << 10; h ^= h >> 6; } h += h << 3; h ^= h >> 11; return h + (h << 15); };
        for (const char* n : {"skel_root", "skel_pelvis", "skel_spine_root", "skel_spine0", "skel_spine1", "skel_spine2", "skel_spine3", "skel_neck_1", "skel_head", "skel_l_clavicle", "skel_r_clavicle", "skel_l_upperarm", "skel_r_upperarm", "skel_l_forearm", "skel_r_forearm", "skel_l_hand", "skel_r_hand", "skel_l_thigh", "skel_r_thigh", "skel_l_calf", "skel_r_calf", "skel_l_foot", "skel_r_foot"}) {
            const auto i = inv.call<int32_t>(0x3893EDB145357016ULL, me, static_cast<int32_t>(joaat(n))); o << n + 5 << " #" << i; if (i < 0) { o << " | "; continue; }
            const auto q = inv.call<vise::Vec3>(0xCB97E35A7D305AF1ULL, me, i); const float x = q.x - pos.x, y = q.y - pos.y; o << ' ' << c * x + s * y << ' ' << -s * x + c * y << ' ' << q.z - pos.z << " | "; }
        return out(o.str()); }
    if (what == "bones") {   // places of the lamp bones of the car I sit in, in the car's own axes (reading only)
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); std::ostringstream o; const float r = inv.call<float>(h::GET_ENTITY_HEADING, car), c = std::cos(r), s = std::sin(r); o.precision(3);
        for (auto [n, k] : {std::pair{"head_l", 0x8F403980u}, {"head_r", 0xE7ACEA50u}, {"hi_l", 0x16EE16B2u}, {"tail_l", 0xB356FC4Du}, {"tail_r", 0x367D8298u}, {"brake_l", 0xDF57ADC1u}}) {
            const auto i = inv.call<int32_t>(0x3893EDB145357016ULL, car, static_cast<int32_t>(k)); o << n << " #" << i; if (i < 0) { o << " | "; continue; }
            const auto q = inv.call<vise::Vec3>(0xCB97E35A7D305AF1ULL, car, i); const float x = q.x - pos.x, y = q.y - pos.y; o << ' ' << c * x + s * y << ' ' << -s * x + c * y << ' ' << q.z - pos.z << " | "; }
        return out(o.str()); }
    if (what == "height") {
        alignas(16) natives::AlignedVec3 up{}; float g = 0; const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true);
        const bool ok = inv.call<bool>(h::GET_GROUND_Z_AND_NORMAL, vise::Vec3{pos.x, pos.y, pos.z + 1.f}, &g, &up);
        std::ostringstream o; o << "at " << pos.x << ' ' << pos.y << ' ' << pos.z << " ground " << (ok ? g : -999.f); return out(o.str());
    }
    if (what == "land") {
        alignas(16) natives::AlignedVec3 up{}; float g = 0; const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true);
        if (!inv.call<bool>(h::GET_GROUND_Z_AND_NORMAL, vise::Vec3{pos.x, pos.y, pos.z + 1.f}, &g, &up)) return out("no ground yet");
        inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, car, vise::Vec3{pos.x, pos.y, g + .7f}, false, false, false, 0.f); return out("ground " + std::to_string(g));
    }
    if (what == "hop") {   // hop dx dy dz: a short frozen move, never more than 150 m
        float x = 0, y = 0, z = 0; in >> x >> y >> z; if (std::abs(x) > 150 || std::abs(y) > 150 || std::abs(z) > 150) return out("too far");
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); inv.call<void>(h::FREEZE_ENTITY_POSITION, car, true);
        inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, car, vise::Vec3{pos.x + x, pos.y + y, pos.z + z}, false, false, false, 0.f);
        std::ostringstream o; o << "now " << pos.x + x << ' ' << pos.y + y << ' ' << pos.z + z; return out(o.str());
    }
    if (what == "road" || what == "roads") {   // roads: only list; road: take the car to the closest one within 150 m
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); std::ostringstream o; vise::Vec3 best{}; float bh = 0, bd = 1e9f; int n = 0;
        for (float dx : {0.f, 60.f, -60.f, 120.f, -120.f}) for (float dy : {0.f, 60.f, -60.f, 120.f, -120.f}) {
            alignas(16) natives::AlignedVec3 at{}; float head = 0;
            const bool ok = inv.call<bool>(h::PATH_GET_CLOSEST_VEH_NODE_HEADING, vise::Vec3{pos.x + dx, pos.y + dy, pos.z}, &at, &head, int32_t{1});
            const float d = std::hypot(at.x - pos.x, at.y - pos.y);
            if (n++ < 6) o << (ok ? "yes " : "no ") << at.x << ' ' << at.y << ' ' << at.z << " | ";
            if (ok && d < bd) { bd = d; best = at.to_vec3(); bh = head; }
        }
        o << "closest " << bd << " m: " << best.x << ' ' << best.y << ' ' << best.z << " heading " << bh;
        if (what == "road" && bd < 150.f) { inv.call<void>(h::FREEZE_ENTITY_POSITION, car, true); inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, car, vise::Vec3{best.x, best.y, best.z + 1.f}, false, false, false, 0.f); inv.call<void>(h::SET_ENTITY_HEADING, car, bh); o << " moved"; }
        return out(o.str());
    }
    if (what == "strip") { uint32_t item = 0; int k = 0; while (in >> std::hex >> item) { inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, car, item); ++k; } return out("took off " + std::to_string(k)); }
    if (what == "offers") {   // offers <slot> ...: the parts of each slot that the game lists for this car as it is now (the list the mod shop asks for)
        const auto b = vise_menu::scarlett::game_image_base(); struct Out { uint32_t cap, count; uint8_t** items; }; static uint8_t* got[512]; static uint32_t kinds[48]; for (uint32_t k = 0; k < 48; ++k) kinds[k] = k;
        uint64_t pair[2]{car.lo, car.hi}; auto* ent = reinterpret_cast<uint8_t* (*)(void*)>(b + 0x00D35050)(pair); if (!ent) return out("no car"); std::ostringstream o; uint32_t slot = 0;
        while (in >> std::hex >> slot) { Out l{512, 0, got}; struct { uint32_t cap, n; void* p; uint64_t z[4]; } any{48, 48, kinds, {}};
            reinterpret_cast<void (*)(uint32_t, uint32_t, void*, Out*)>(b + 0x03817A10)(*reinterpret_cast<uint32_t*>(ent + 0x9C), slot, &any, &l);
            o << hx(slot) << " wears " << hx(inv.call<uint32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, slot)) << " offers"; for (uint32_t i = 0; i < l.count && i < 40; ++i) o << ' ' << hx(*reinterpret_cast<uint32_t*>(got[i] + 0x20)); o << " | "; }
        return out(o.str());
    }
    if (what == "takeoff") { uint32_t item = 0; while (in >> std::hex >> item) inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, car, item); return out("taken off"); }
    if (what == "guests") {   // guests <seat> <seat> ...: people from the street sit down there (test copy only); without numbers: who sits where
        std::vector<int> seats; for (int n; in >> n;) seats.push_back(n); if (!car.valid()) return out("no car"); std::ostringstream o; size_t k = 0;
        if (!seats.empty()) { vise_menu::scarlett::PedPoolSnapshot all; if (!vise_menu::scarlett::snapshot_ped_pool(all)) return out("people not readable");
            const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); int found = 0;
            for (size_t i = 0; i < all.states.size() && k < seats.size(); ++i) { if ((all.states[i] & all.mask) != all.mask) continue; const auto who = vise_menu::scarlett::handle_of_entity(all.storage + i * all.stride);
                if (!who.valid() || !inv.call<bool>(h::DOES_ENTITY_EXIST, who) || (who.lo == me.lo && who.hi == me.hi) || inv.call<bool>(0x124601077D955A79ULL, who)) continue;
                const auto q = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, who, true); if (std::hypot(q.x - pos.x, q.y - pos.y) > 120.f) continue; ++found;
                inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, who, true, true); inv.call<void>(0xEE3A097B6582F6EBULL, who, car, int32_t{seats[k++]}); }
            o << found << " people near, " << k << " asked to sit | "; }
        for (int32_t i = -1; i <= 14; ++i) { const auto who = inv.call<vise::NativeHandle>(h::GET_PED_IN_VEHICLE_SEAT, car, i); if (who.valid() && inv.call<bool>(h::DOES_ENTITY_EXIST, who)) o << "seat " << i << (who.lo == me.lo ? " me" : " taken") << " | "; }
        return out(o.str());
    }
    if (what == "fit") {   // fit <slot> <item> ...: put items on, then read each slot back
        uint32_t slot = 0, item = 0; std::ostringstream o;
        while (in >> std::hex >> slot >> item) { const auto was = inv.call<uint32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, slot);
            inv.call<void>(h::SET_VEHICLE_MOD_ADD, car, item, false); const auto now = inv.call<uint32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, slot);
            o << hx(slot) << ' ' << hx(was) << " -> " << hx(now) << (now == item ? " ok" : " REFUSED") << " | "; }
        return out(o.str());
    }
    if (what == "map") {   // ground heights around the car, 6 m apart, 13 x 13; row = y from north to south
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); std::ostringstream o; o.precision(3);
        for (int j = 6; j >= -6; --j) { for (int i = -6; i <= 6; ++i) { alignas(16) natives::AlignedVec3 up{}; float g = 0;
            const bool ok = inv.call<bool>(h::GET_GROUND_Z_AND_NORMAL, vise::Vec3{pos.x + i * 6.f, pos.y + j * 6.f, pos.z + 6.f}, &g, &up);
            if (ok) o << g << (up.z > .995f ? "" : "/") << ' '; else o << "-- "; } o << '\n'; }
        return out(o.str());
    }
    if (what == "push") { float v = 0; in >> v; if (std::abs(v) > 45) return out("too fast"); inv.call<void>(h::FREEZE_ENTITY_POSITION, car, false); inv.call<void>(h::SET_VEHICLE_FORWARD_SPEED, car, v, true); return out("pushed"); }
    if (what == "health") {   // damage and movement (reading only)
        const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); std::ostringstream o; o.precision(6);
        o << "body " << inv.call<float>(h::GET_VEHICLE_BODY_HEALTH, car) << " engine " << inv.call<float>(h::GET_VEHICLE_ENGINE_HEALTH, car) << " speed " << inv.call<float>(h::GET_ENTITY_SPEED, car)
          << " at " << p.x << ' ' << p.y << ' ' << p.z << " heading " << inv.call<float>(h::GET_ENTITY_HEADING, car); return out(o.str()); }
    if (what == "rays") {   // rays <front|back|left|right> <place across>: the highest point where a ray level with the ground meets the car, and the places on the way down (car's own axes, m); reading only
        std::string side = "front"; float c = 0; in >> side >> c; std::ostringstream o; o << "rays " << side << ' ' << c << ':'; float top = -9; const bool lon = side == "front" || side == "back"; const float fr = side == "front" || side == "right" ? 4.f : -4.f;
        const auto at = [&](float w, float z) { return inv.call<vise::Vec3>(0x4F1ED7B7E7660CD7ULL, car, lon ? vise::Vec3{c, w, z} : vise::Vec3{w, c, z}); };
        for (float z = 1.7f; z > -.1f; z -= .04f) { const auto from = at(fr, z), to = at(0, z); const auto t = inv.call<int32_t>(h::START_EXPENSIVE_SYNC_LOS_PROBE, from, to, int32_t{-1}, NativeHandle{}, int32_t{4}); if (!t) continue;
            int32_t hit = 0; alignas(16) natives::AlignedVec3 w{}, up{}; NativeHandle e{}; if (inv.call<int32_t>(h::GET_SHAPE_TEST_RESULT, t, &hit, &w, &up, &e, false) != 2 || !hit) continue; const auto h2 = w.to_vec3();
            const float d = std::sqrt((h2.x - from.x) * (h2.x - from.x) + (h2.y - from.y) * (h2.y - from.y)); if (top < 0) { top = z; o << " top " << z; } char b[40]; std::snprintf(b, sizeof b, " %.2f:%.2f", z, std::abs(fr) - d); o << b; }
        return out(o.str()); }
    if (what == "bullet") {   // bullet <x y z> <x y z>: one shot from here to there (car's own axes, m), then which windows are whole
        vise::Vec3 a{}, b{}; if (!(in >> a.x >> a.y >> a.z >> b.x >> b.y >> b.z)) return out("bullet <from> <to>"); const auto w = [&](vise::Vec3 v) { return inv.call<vise::Vec3>(0x4F1ED7B7E7660CD7ULL, car, v); };
        inv.call<void>(0x389F90D37989AB34ULL, w(a), w(b), int32_t{30}, true, uint32_t{0x62fda717u}, NativeHandle{}, true, 1000.f, true); return out("shot"); }
    if (what == "glass") {   // glass [n]: smash window n (0 left front, 1 right front, 6 windscreen, 7 rear), then say which windows are whole and which lids are broken off
        int n = -1; if (in >> n && n >= 0 && n < 12) inv.call<void>(0x6E20D1C36CF323AEULL, car, int32_t{n});
        std::ostringstream o; o << "whole windows:"; for (int k = 0; k < 8; ++k) if (inv.call<bool>(0xC1FA4ED3F186EF59ULL, car, int32_t{k})) o << ' ' << k;
        o << " | damaged lids:"; for (int k = 0; k < 6; ++k) if (inv.call<bool>(0x1CCF9BB8A9653CFAULL, car, int32_t{k})) o << ' ' << k; return out(o.str()); }
    if (what == "fast") return out("top speed " + std::to_string(inv.call<float>(0x6EAD60F401AD0CBBULL, car)) + " speed " + std::to_string(inv.call<float>(h::GET_ENTITY_SPEED, car)));   // fast: GET_VEHICLE_ESTIMATED_MAX_SPEED (from the driving data) and the speed now
    if (what == "mend") { inv.call<void>(h::SET_VEHICLE_FIXED, car); return out("repaired"); }
    if (what == "roll") { float v = 0; in >> v; if (std::abs(v) > 8) return out("too fast"); inv.call<void>(h::SET_VEHICLE_FORWARD_SPEED, car, v, true); return out("rolling"); }
    if (what == "drop") { inv.call<void>(h::FREEZE_ENTITY_POSITION, car, false); inv.call<bool>(h::SET_VEHICLE_ON_GROUND_PROPERLY, car, true, int32_t{0}, true); return out("on the ground"); }
    if (what == "steer") { float v = 0; in >> v; if (std::abs(v) > 1) return out("-1 to 1"); inv.call<void>(0x1611B03C7B2551EEULL, car, v); return out("steering"); }   // SET_VEHICLE_STEER_BIAS
    if (what == "turn") { float a = 0; in >> a; inv.call<void>(h::SET_ENTITY_HEADING, car, a); return; }
    const auto base = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
    uintptr_t game = scarlett::game_image_base(), cat = 0, db = 0;
    out("base " + hx(game) + " exe " + hx(base));
    if (what == "mem") {   // mem <file>: copies the data of the nearest car of this model, three steps deep (reading only)
        std::string name; in >> name; scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return out("no list");
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); const auto model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, car);
        struct Block { uint64_t path; uintptr_t at; int depth; }; std::vector<Block> todo; std::string found;
        for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; uint8_t ty = 0; uintptr_t arch = 0; uint64_t m = 0;
            if (!rd(a + 0x30, ty) || ty != 2 || !rd(a + 0x20, arch) || !rd(arch + 0x60, m) || m != model) continue;
            float best = 1e9f; for (size_t j = 0x30; j + 12 <= q.stride; j += 4) { float v[3]{}; if (rd(a + j, v)) best = (std::min)(best, std::hypot(v[0] - pos.x, v[1] - pos.y, v[2] - pos.z)); }
            for (size_t j = 0; j + 8 <= q.stride; j += 8) { uintptr_t p = 0; if (!rd(a + j, p)) continue; struct { float v[256]; } w; if (!rd(p, w)) continue;
                for (int z = 0; z < 254; ++z) best = (std::min)(best, std::hypot(w.v[z] - pos.x, w.v[z + 1] - pos.y, w.v[z + 2] - pos.z) + 0.f); }
            found += " car at distance " + std::to_string(best); if (best < .3f) { todo.clear(); todo.push_back({0, a, 0}); } }
        out(found); if (todo.empty()) return out("car not found");
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs" / name, std::ios::binary); std::map<uintptr_t, int> seen; seen[todo[0].at] = 1;
        for (size_t k = 0; k < todo.size() && k < 9000; ++k) { const auto t = todo[k]; uint64_t size = t.depth ? 0x1000 : q.stride; std::vector<uint8_t> d(size); SIZE_T n = 0;
            if (!ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(t.at), d.data(), size, &n) || n != size) { size = 0x400; if (!ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(t.at), d.data(), size, &n) || n != size) continue; }
            f.write((char*)&t.path, 8); f.write((char*)&t.at, 8); f.write((char*)&size, 8); f.write((char*)d.data(), size); if (t.depth == 3) continue;
            for (size_t j = 0; j < (std::min<uint64_t>)(size, 0x800); j += 8) { uintptr_t p; memcpy(&p, &d[j], 8); if (p < 0x100000 || (p & 7) || p > 0x7ff000000000 || (p >= game && p < game + 0x20000000) || seen[p]++) continue; todo.push_back({(t.path << 16) | (j + 1), p, t.depth + 1}); } }
        return out("blocks " + std::to_string(todo.size()));
    }
#include "../tools/scratch-pieces/probe_pieces.inc"
    if (what == "find") {   // find <hex32> [hex32 right after it]: every place in the game's writable memory with this number, and 16 numbers around it (reading only)
        uint32_t want = 0, next = 0; in >> std::hex >> want; const bool two = bool(in >> std::hex >> next); int hits = 0; MEMORY_BASIC_INFORMATION m{}; std::vector<uint8_t> d;
        for (uintptr_t a = 0x10000; a < 0x7ff000000000ull && VirtualQuery(reinterpret_cast<void*>(a), &m, sizeof m); a = reinterpret_cast<uintptr_t>(m.BaseAddress) + m.RegionSize) {
            if (m.State != MEM_COMMIT || (m.Protect & (PAGE_GUARD | PAGE_NOACCESS | PAGE_WRITECOMBINE)) || !(m.Protect & (PAGE_READWRITE | PAGE_READONLY | PAGE_WRITECOPY))) continue;
            for (size_t off = 0; off < m.RegionSize; off += 0x400000) { const size_t size = (std::min)(size_t(0x400000), m.RegionSize - off); d.resize(size); SIZE_T n = 0; const auto from = reinterpret_cast<uintptr_t>(m.BaseAddress) + off;
                if (!ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(from), d.data(), size, &n)) continue; const auto* w = reinterpret_cast<const uint32_t*>(d.data()); const size_t c = n / 4;
                for (size_t i = 0; i < c; ++i) if (w[i] == want && (!two || (i + 1 < c && w[i + 1] == next)) && ++hits <= 24) { std::ostringstream o; o << std::hex << from + 4 * i << ':'; for (size_t k = i >= 8 ? i - 8 : 0; k < i + 12 && k < c; ++k) o << (k == i ? " [" : " ") << w[k] << (k == i ? "]" : ""); out(o.str()); } } }
        return out("found " + std::to_string(hits)); }
    if (what == "arch") {   // addresses of the car data and of its model data (reading only)
        scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return out("no list"); const auto model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, car);
        for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; uint8_t ty = 0; uintptr_t arch = 0; uint64_t m = 0;
            if (rd(a + 0x30, ty) && ty == 2 && rd(a + 0x20, arch) && rd(arch + 0x60, m) && m == model) { std::ostringstream o; o << std::hex << "car " << a << " arch " << arch << " stride " << q.stride; out(o.str()); } }
        return;
    }
    if (what == "wheel") {   // radius and width of the wheels of the last car, read from the game (nothing is changed)
        std::string tag; in >> tag; scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return out("no list");
        const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true); const auto model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, car);
        for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; uint8_t ty = 0; uintptr_t arch = 0; uint64_t m = 0;
            if (!rd(a + 0x30, ty) || ty != 2 || !rd(a + 0x20, arch) || !rd(arch + 0x60, m) || m != model) continue;
            float best = 1e9f; for (size_t j = 0; j + 8 <= q.stride; j += 8) { uintptr_t p = 0; if (!rd(a + j, p)) continue; struct { float v[256]; } w; if (!rd(p, w)) continue;
                for (int z = 0; z < 254; ++z) best = (std::min)(best, std::hypot(w.v[z] - pos.x, w.v[z + 1] - pos.y, w.v[z + 2] - pos.z) + 0.f); }
            if (best > .3f) continue; uintptr_t c = 0, l = 0, w = 0; if (!rd(a + 0xd8, c) || !rd(c + 0x18, l) || !rd(l + 0x30, w)) return out("no wheels");
            std::ostringstream o; o.precision(4); o << "wheel " << tag; for (int k = 0; k < 4; ++k) { uintptr_t x = w + k * 0x510ull; float r = 0, v = 0; if (!x || !rd(x + 0x44, r) || !rd(x + 0x48, v) || !(r > .1f && r < 2.f)) continue; o << " | " << k << ": " << r << " x " << v; }
            return out(o.str()); }
        return out("car not found");
    }
    if (what == "joints") {   // joints <tag> <bone>...: sideways distance (mm) of these joints from the middle of the car, square to the car (reading only)
        std::string tag, b; in >> tag; const auto c = inv.call<int32_t>(0x3893EDB145357016ULL, car, static_cast<int32_t>(natives::joaat32("chassis")));
        const auto P = inv.call<vise::Vec3>(0xCB97E35A7D305AF1ULL, car, c); const auto F = inv.call<vise::Vec3>(h::GET_ENTITY_FORWARD_VECTOR, car); (void)F;
        std::ostringstream o; o.precision(4); o << "joints " << tag; auto at = [&](const std::string& n) { return inv.call<vise::Vec3>(0xCB97E35A7D305AF1ULL, car, inv.call<int32_t>(0x3893EDB145357016ULL, car, static_cast<int32_t>(natives::joaat32(n.c_str())))); };
        while (in >> b) { const auto i = b.find('*'); if (i == std::string::npos) { const auto w = at(b); o << " | " << b << ' ' << 1000 * std::hypot(w.x - P.x, w.y - P.y, w.z - P.z); continue; }
            auto L = b, R = b; L[i] = 'l'; R[i] = 'r'; const auto x = at(L), y = at(R); o << " | " << b << ' ' << 500 * std::hypot(x.x - y.x, x.y - y.y, x.z - y.z); }
        return out(o.str());
    }
    if (what == "axles" || what == "wdump") {   // axles <tag>: how far each wheel sits from the middle of the car, ahead and up (mm); wdump <file>: raw numbers of the four wheels (reading only)
        std::string tag; in >> tag; const auto P = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, car, true);
        if (what == "axles") {
            const auto F = inv.call<vise::Vec3>(h::GET_ENTITY_FORWARD_VECTOR, car); const float n = std::hypot(F.x, F.y); std::ostringstream o; o.precision(4); o << "axles " << tag; float hw = 0;
            for (auto b : {"wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr"}) { const auto i = inv.call<int32_t>(0x3893EDB145357016ULL, car, static_cast<int32_t>(natives::joaat32(b))); if (i < 0) continue; const auto w = inv.call<vise::Vec3>(0xCB97E35A7D305AF1ULL, car, i);
                const float x = w.x - P.x, y = w.y - P.y; o << " | " << b + 6 << ' ' << 1000 * (x * F.y - y * F.x) / n << ' ' << 1000 * (x * F.x + y * F.y) / n << ' ' << 1000 * (w.z - P.z); (void)hw; }
            return out(o.str()); }
        const auto model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, car); scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return out("no list");
        for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; uint8_t ty = 0; uintptr_t arch = 0; uint64_t m = 0;
            if (!rd(a + 0x30, ty) || ty != 2 || !rd(a + 0x20, arch) || !rd(arch + 0x60, m) || m != model) continue;
            float best = 1e9f; for (size_t j = 0; j + 8 <= q.stride; j += 8) { uintptr_t p = 0; if (!rd(a + j, p)) continue; struct { float v[256]; } w; if (!rd(p, w)) continue;
                for (int z = 0; z < 254; ++z) best = (std::min)(best, std::hypot(w.v[z] - P.x, w.v[z + 1] - P.y, w.v[z + 2] - P.z) + 0.f); }
            if (best > .3f) continue; uintptr_t c = 0, l = 0, w = 0; if (!rd(a + 0xd8, c) || !rd(c + 0x18, l) || !rd(l + 0x30, w)) return out("no wheels");
            struct { char b[0x510 * 4]; } r; if (!rd(w, r)) return out("not readable"); std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs" / (tag + ".wheel"), std::ios::binary); f.write(r.b, sizeof r.b); return out("wheels written"); }
        return out("car not found");
    }
    if (what == "partsmem") {   // partsmem <file>: raw memory of every part object of the car, and of what each points to (reading only)
        std::string tag; in >> tag; const auto e = [&]() -> uintptr_t { scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return 0; for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; const auto h2 = scarlett::handle_of_entity(a); if (h2.valid() && h2.lo == car.lo && h2.hi == car.hi) return a; } return 0; }();
        uint32_t id = 0, n = 0; if (!e || !rd(e + 0x9C, id) || !id) return out("no car");
        const auto of = [](uintptr_t f, uint32_t i) -> uintptr_t { __try { return reinterpret_cast<uintptr_t (*)(uint32_t)>(f)(i); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } };
        const auto list = of(game + 0x04E68150, id); uintptr_t all = 0; if (!list || !rd(list + 0x304, n) || !rd(list + 0x308, all) || n > 1000) return out("no parts");
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs" / (tag + ".parts"), std::ios::binary); struct B { char b[0x400]; }; int k = 0;
        const auto put = [&](uint32_t part, uint32_t from, uintptr_t at) { B m; if (!rd(at, m)) return; f.write(reinterpret_cast<const char*>(&part), 4); f.write(reinterpret_cast<const char*>(&from), 4); f.write(reinterpret_cast<const char*>(&at), 8); f.write(m.b, sizeof m.b); ++k; };
        put(0, 0xffffffffu, list); put(0, 0xfffffffeu, list + 0x400);
        for (uint32_t i = 0; i < n; ++i) { uintptr_t part = 0; uint32_t name = 0; if (!rd(all + 8ull * i, part) || !part || !rd(part + 0x20, name)) continue; put(name, 0xffffffffu, part); B m; if (!rd(part, m)) continue;
            for (uint32_t o = 0; o < 0x200; o += 8) { uintptr_t x = 0; std::memcpy(&x, m.b + o, 8); if (x > 0x10000 && x < 0x7ff000000000ull && !(x & 7)) put(name, o, x); } }
        return out("parts " + std::to_string(n) + " blocks " + std::to_string(k)); }
    if (what == "wheelobj") {   // wheelobj <file>: the drawn wheels of the car, 0x13E0 bytes each (reading only)
        std::string tag; in >> tag; const auto e = [&]() -> uintptr_t { scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return 0; for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; const auto h2 = scarlett::handle_of_entity(a); if (h2.valid() && h2.lo == car.lo && h2.hi == car.hi) return a; } return 0; }();
        uint32_t id = 0; int32_t n = 0; if (!e || !rd(e + 0x9C, id) || !id) return out("no car");
        const auto of = [](uintptr_t f, uint32_t i) -> uintptr_t { __try { return reinterpret_cast<uintptr_t (*)(uint32_t)>(f)(i); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } };
        const auto W = of(game + 0x0515D910, id); uintptr_t all = 0; if (!W || !rd(W + 0x94, n) || !rd(W + 0x98, all) || n < 1 || n > 12) return out("no wheel objects " + std::to_string(n));
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs" / (tag + ".wobj"), std::ios::binary); struct B { char b[0x13E0]; }; std::ostringstream o; o.precision(4); o << "wheel objects " << n;
        for (int i = 0; i < n; ++i) { uintptr_t x = 0; if (!rd(all + 8ull * i, x) || !x) continue; auto m = std::make_unique<B>(); if (!rd(x, *m)) continue; f.write(reinterpret_cast<const char*>(&x), 8); f.write(m->b, sizeof m->b); float p, q; std::memcpy(&p, m->b + 0x1290, 4); std::memcpy(&q, m->b + 0x1294, 4); o << " | " << std::hex << x << std::dec << ' ' << p << ' ' << q; }
        return out(o.str()); }
    if (what == "deep") {   // deep <file> <wheel> <offset> [levels]: what a pointer in a drawn wheel leads to, level by level (reading only)
        std::string tag; int wh = 0, levels = 2; uint32_t off = 0; in >> tag >> wh >> std::hex >> off >> std::dec; in >> levels;
        const auto e = [&]() -> uintptr_t { scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return 0; for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; const auto h2 = scarlett::handle_of_entity(a); if (h2.valid() && h2.lo == car.lo && h2.hi == car.hi) return a; } return 0; }();
        uint32_t id = 0; if (!e || !rd(e + 0x9C, id) || !id) return out("no car");
        const auto of = [](uintptr_t f, uint32_t i) -> uintptr_t { __try { return reinterpret_cast<uintptr_t (*)(uint32_t)>(f)(i); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; } };
        const auto W = of(game + 0x0515D910, id); uintptr_t all = 0, x = 0, first = 0; if (!W || !rd(W + 0x98, all) || !rd(all + 8ull * wh, x) || !x || !rd(x + off, first) || !first) return out("nothing there");
        struct N { uintptr_t at, from; uint32_t off; int level; }; std::vector<N> todo{{first, x, off, 0}}; std::map<uintptr_t, bool> had{{first, true}}; std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs" / (tag + ".deep"), std::ios::binary); int blocks = 0;
        for (size_t t = 0; t < todo.size() && blocks < 6000; ++t) { const auto c = todo[t]; struct B { char b[0x100]; }; std::string all_of; for (int k = 0; k < (c.level < 2 ? 16 : 4); ++k) { B m; if (!rd(c.at + k * 0x100ull, m)) break; all_of.append(m.b, sizeof m.b); } if (all_of.empty()) continue; ++blocks;
            const auto len = uint32_t(all_of.size()); f.write(reinterpret_cast<const char*>(&c.at), 8); f.write(reinterpret_cast<const char*>(&c.from), 8); f.write(reinterpret_cast<const char*>(&c.off), 4); f.write(reinterpret_cast<const char*>(&len), 4); f.write(all_of.data(), len);
            if (c.level < levels) for (uint32_t o = 0; o + 8 <= (std::min)(len, 0x400u); o += 8) { uintptr_t y = 0; std::memcpy(&y, all_of.data() + o, 8); if (y > 0x10000 && y < 0x7f0000000000ull && !(y & 7) && !had.count(y)) { had[y] = true; todo.push_back({y, c.at, o, c.level + 1}); } } }
        return out("deep blocks " + std::to_string(blocks)); }
    if (what == "tirefix") {   // tirefix [value]: the half height the game uses for a wheel without a rim part (its own: 1.0). Only this process; the bytes are compared first
        float v = 0; const bool set = bool(in >> v); const auto at = game + 0xAFF622; uint8_t now[13]{}; std::memcpy(now, reinterpret_cast<void*>(at), 13);
        if (now[0] != 0xC5 || now[1] != 0xFA || now[2] != 0x10 || now[3] != 0x05 || now[8] != 0xE9) return out("other code there: nothing done");
        int32_t d = 0; std::memcpy(&d, now + 4, 4); auto* num = reinterpret_cast<float*>(at + 8 + d); const bool own = d != 0x054C78AE;
        if (set) { if (!(v > .05f && v < 3.f)) return out("no"); float* mine = own ? num : nullptr;
            if (!own) { for (uintptr_t x = (game & ~0xFFFFull) - 0x10000; x > game - 0x60000000ull; x -= 0x10000) if (auto* q = VirtualAlloc(reinterpret_cast<void*>(x), 4096, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE)) { mine = static_cast<float*>(q); break; } if (!mine) return out("no memory near"); }
            *mine = v; if (!own) { const int32_t nd = int32_t(reinterpret_cast<intptr_t>(mine) - intptr_t(at + 8)); DWORD old = 0; if (!VirtualProtect(reinterpret_cast<void*>(at + 4), 4, PAGE_EXECUTE_READWRITE, &old)) return out("protected"); *reinterpret_cast<volatile int32_t*>(at + 4) = nd; VirtualProtect(reinterpret_cast<void*>(at + 4), 4, old, &old); FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(at), 8); } num = mine; }
        return out("half height without a rim part: " + std::to_string(*num)); }
    if (what == "meshes") {   // meshes: item, half width and half height of the wheel parts of the car (reading only)
        const auto e = [&]() -> uintptr_t { scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return 0; for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; const auto h2 = scarlett::handle_of_entity(a); if (h2.valid() && h2.lo == car.lo && h2.hi == car.hi) return a; } return 0; }();
        uintptr_t H = 0, all = 0; uint32_t n = 0; if (!e || !rd(e + 0x28, H) || !rd(H + 0x854, n) || !rd(H + 0x858, all) || n > 2000) return out("not readable");
        std::ostringstream o; o.precision(4); o << "meshes " << n; for (uint32_t i = 0; i < n; ++i) { uintptr_t P = 0; uint32_t c = 0; if (!rd(all + 8ull * i, P) || !P || !rd(P + 0x14, c) || c > 64) continue;
            for (uint32_t j = 0; j < c; ++j) { uintptr_t Q = 0, vt = 0, T = 0; uint32_t item = 0; float w = 0, h2 = 0; if (!rd(P + 0x18 + 8ull * j, Q) || !Q || !rd(Q, vt) || !rd(Q + 0x48, item) || !rd(Q + 0x180, w) || !rd(Q + 0x184, h2)) continue; const bool rim = vt == game + 0x6515190, tire = vt == game + 0x6514D80; if (!rim && !tire) continue;
                o << " | " << (rim ? "rim " : "tire ") << hx(item) << ' ' << w << ' ' << h2; if (tire && rd(Q + 0x1A0, T) && T) for (int k = 0; k < 4; ++k) { float z[4]{}; for (int q = 0; q < 4; ++q) rd(T + 0x50ull * k + 0x30 + 4ull * q, z[q]); o << " [" << z[0] << ' ' << z[1] << ' ' << z[2] << ' ' << z[3] << ']'; } } }
        return out(o.str()); }
    if (what == "burst") { int k = 0; in >> k; if (k < 0 || k > 7) return out("no"); inv.call<void>(0x7EBEF0D1E7E88C8DULL, car, int32_t{k}, true, 1000.f); return out("tire " + std::to_string(k)); }   // SET_VEHICLE_TYRE_BURST
    if (what == "norim") {   // norim: every vehicle around: how many tires and rims it is drawn with (reading only)
        static scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return out("no list"); std::map<uint64_t, std::array<int, 3>> m; int cars = 0;
        for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; uint8_t ty = 0; uintptr_t arch = 0, H = 0, all = 0; uint64_t model = 0; uint32_t n = 0; if (!rd(a + 0x30, ty) || ty != 2 || !rd(a + 0x20, arch) || !rd(arch + 0x60, model) || !rd(a + 0x28, H) || !rd(H + 0x854, n) || !rd(H + 0x858, all) || n > 2000) continue; ++cars;
            int t = 0, r = 0; for (uint32_t k = 0; k < n; ++k) { uintptr_t P = 0; uint32_t c = 0; if (!rd(all + 8ull * k, P) || !P || !rd(P + 0x14, c) || c > 64) continue; for (uint32_t j = 0; j < c; ++j) { uintptr_t Q = 0, vt = 0; if (!rd(P + 0x18 + 8ull * j, Q) || !Q || !rd(Q, vt)) continue; r += vt == game + 0x6515190; t += vt == game + 0x6514D80; } }
            auto& x = m[model]; x[0]++; x[1] += t; x[2] += r; }
        int bad = 0; for (const auto& [k, x] : m) if (x[1] > x[2]) { ++bad; std::ostringstream o; o << std::hex << "without rim: model " << k << std::dec << " cars " << x[0] << " tires " << x[1] << " rims " << x[2]; out(o.str()); }
        int with = 0; for (const auto& [k, x] : m) with += x[2] > 0; return out("vehicles " + std::to_string(cars) + " models " + std::to_string(m.size()) + " with rims " + std::to_string(with) + " with a tire but no rim " + std::to_string(bad)); }
    if (what == "boxes") {   // boxes: every drawn part of the car: its item, slot and the numbers around the mesh box (reading only)
        const auto e = [&]() -> uintptr_t { scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return 0; for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; const auto h2 = scarlett::handle_of_entity(a); if (h2.valid() && h2.lo == car.lo && h2.hi == car.hi) return a; } return 0; }();
        uintptr_t H = 0, all = 0; uint32_t n = 0; if (!e || !rd(e + 0x28, H) || !rd(H + 0x854, n) || !rd(H + 0x858, all) || n > 2000) return out("not readable");
        for (uint32_t i = 0; i < n; ++i) { uintptr_t P = 0; uint32_t c = 0; if (!rd(all + 8ull * i, P) || !P || !rd(P + 0x14, c) || c > 64) continue;
            for (uint32_t j = 0; j < c; ++j) { uintptr_t Q = 0, vt = 0; uint32_t item = 0; if (!rd(P + 0x18 + 8ull * j, Q) || !Q || !rd(Q, vt) || !rd(Q + 0x48, item)) continue; std::ostringstream o; o.precision(4);
                o << "part " << hx(item) << " slot " << hx(inv.call<uint32_t>(h::GET_VEHICLE_MOD_ITEM_SLOT, item)) << " kind " << std::hex << (vt - game) << std::dec << " :"; for (int k = 0x140; k < 0x1C0; k += 4) { float z = 0; rd(Q + k, z); if (std::abs(z) > 1e-4f && std::abs(z) < 50.f) o << ' ' << std::hex << k << std::dec << '=' << z; } out(o.str()); } } return; }
    if (what == "tones") {   // which slots have items with a color, how many, and what the car wears there
        uintptr_t c2 = 0, d2 = 0, o2 = 0; uint32_t cnt = 0; if (!rd(game + 0x0AB83EB8u, c2) || !rd(game + 0x0AB83EC0u, d2) || !rd(c2 + 0x14, cnt) || !rd(c2 + 0x18, o2) || cnt > 65536) return out("list not readable");
        std::map<uint32_t, std::pair<int, int>> n; std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/tones.txt");
        for (uint32_t i = 0; i < cnt; ++i) { uint32_t r = 0, hash = 0; if (!rd(o2 + i * 4ull, r) || !r || !rd(d2 + r + 0x20, hash)) continue; const auto slot = inv.call<uint32_t>(h::GET_VEHICLE_MOD_ITEM_SLOT, hash); if (!slot) continue;
            int32_t c[3]{}; auto& q = n[slot]; ++q.first; if (inv.call<bool>(h::GET_PURCHASABLE_PAINT_RGB, hash, &c[0], &c[1], &c[2])) { ++q.second; f << hx(hash) << ' ' << hx(slot) << ' ' << c[0] << ' ' << c[1] << ' ' << c[2] << '\n'; } }
        for (const auto& [k, q] : n) if (q.second) out("tone slot " + hx(k) + " items " + std::to_string(q.first) + " with color " + std::to_string(q.second) + " worn " + hx(inv.call<uint32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, k)));
        return;
    }
    if (what == "dump") {   // dump <slot>...: raw numbers of every item in these slots (reading only)
        uintptr_t c2 = 0, d2 = 0, o2 = 0; uint32_t cnt = 0; std::map<uint32_t, int> want; std::string t; while (in >> t) want[std::stoul(t, nullptr, 16)] = 1;
        if (!rd(game + 0x0AB83EB8u, c2) || !rd(game + 0x0AB83EC0u, d2) || !rd(c2 + 0x14, cnt) || !rd(c2 + 0x18, o2) || cnt > 65536) return out("list not readable");
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/dump.txt"); int k = 0;
        for (uint32_t i = 0; i < cnt; ++i) { uint32_t r = 0, hash = 0; if (!rd(o2 + i * 4ull, r) || !r || !rd(d2 + r + 0x20, hash)) continue;
            const auto slot = inv.call<uint32_t>(h::GET_VEHICLE_MOD_ITEM_SLOT, hash); if (!want.count(slot)) continue; ++k;
            f << hx(hash) << ' ' << hx(slot) << " E"; for (int j = 0; j < 40; ++j) { uint32_t w = 0; f << ' ' << (rd(d2 + r + j * 4ull, w) ? hx(w) : "?"); }
            uintptr_t m = 0; rd(d2 + r + 0x10, m); f << " M"; for (int j = 0; j < 48; ++j) { uint32_t w = 0; f << ' ' << (rd(m + j * 4ull, w) ? hx(w) : "?"); } f << '\n'; }
        return out("dumped " + std::to_string(k));
    }
    const uint32_t rva = what == "colours" || what == "paintdata" ? 0x0A922F70u : 0x0AB83EB8u;
    uint32_t n = 0; uintptr_t off = 0;
    if (!rd(game + rva, cat) || !rd(game + 0x0AB83EC0u, db) || !rd(cat + 0x14, n) || !rd(cat + 0x18, off)) return out("list not readable");
    out("entries " + std::to_string(n) + " list " + hx(cat));
    if (n > 65536) return;
    int shown = 0, valid = 0; std::map<uint32_t, int> slots;
    if (what == "takeoff") {   // takeoff <slot hex> [item]: takes the part of this slot off (item: ask by item instead)
        std::string t, how; in >> t >> how; const auto slot = static_cast<uint32_t>(std::stoul(t, nullptr, 16)); const auto was = inv.call<uint32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, slot);
        inv.call<void>(0xBAF45734DD937C4EULL, car, how == "item" ? was : slot);
        return out("slot " + hx(slot) + " was " + hx(was) + " now " + hx(inv.call<uint32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, slot)));
    }
    if (what == "offers") {   // offers: every slot the shop offers for this car, with its items, into tools/logs/car-items.txt (reading only)
        namespace sh = rcb::shop; uint64_t pair[2]{car.lo, car.hi}; const auto ent = reinterpret_cast<uintptr_t (*)(void*)>(sh::base() + 0x00D35050)(pair); uint32_t veh = 0; if (!ent || !rd(ent + 0x9C, veh)) return out("no car"); out("car number " + hx(veh)); std::map<uint32_t, int> seen; std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/car-items.txt");
        for (uint32_t i = 0; i < n; ++i) { uint32_t r = 0, hash = 0; if (!rd(off + i * 4ull, r) || !r || !rd(db + r + 0x20, hash)) continue; ++seen[inv.call<uint32_t>(h::GET_VEHICLE_MOD_ITEM_SLOT, hash)]; }
        for (const auto& [slot, k] : seen) { if (!slot || slot == sh::kSlot) continue; static uint8_t* got[8192]; struct { uint32_t cap, count; uint8_t** items; } o{8192, 0, got}; uint32_t kinds[48]; for (uint32_t k = 0; k < 48; ++k) kinds[k] = k; struct { uint32_t a, n; void* p; uint64_t z[4]; } none{48, 48, kinds, {}};
            reinterpret_cast<void (*)(uint32_t, uint32_t, void*, void*)>(sh::base() + 0x03817A10)(veh, slot, &none, &o);
            for (uint32_t i = 0; i < o.count && i < 8192; ++i) { uint32_t hash = 0; rd(reinterpret_cast<uintptr_t>(got[i]) + 0x20, hash); f << hx(slot) << ' ' << hx(hash) << '\n'; }
            if (o.count) out("slot " + hx(slot) + " offers " + std::to_string(o.count) + " of " + std::to_string(k)); }
        return;
    }
    if (what == "conds") {   // every part with its slot, shop mask and the two lists of its record, into tools/logs/conds.txt (reading only)
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/conds.txt"); int k = 0;
        for (uint32_t i = 0; i < n; ++i) { uint32_t r = 0, hash = 0, slot = 0, chk = 0; uintptr_t m = 0; uint64_t mask = 0; if (!rd(off + i * 4ull, r) || !r || !rd(db + r + 0x20, hash) || !rd(db + r + 0x10, m) || !rd(m + 8, chk) || chk != hash) continue;
            rd(m + 0xC, slot); rd(m + 0x40, mask); f << hx(hash) << ' ' << hx(slot) << ' ' << std::hex << (mask & 0xFFFFFFFFFFFFull) << std::dec;
            for (int l = 0; l < 2; ++l) { uint32_t c = 0; uintptr_t q = 0; rd(m + 0x20 + 16 * l, c); rd(m + 0x28 + 16 * l, q); f << " |"; for (uint32_t j = 0; j < c && j < 24; ++j) { uint32_t w = 0; if (rd(q + 4ull * j, w)) f << ' ' << hx(w); } }
            f << '\n'; ++k; }
        return out("conds " + std::to_string(k));
    }
    if (what == "part") {   // part <item hex>...: the raw words of these parts' data (reading only)
        std::string t; std::set<uint32_t> want; while (in >> t) want.insert(static_cast<uint32_t>(std::stoul(t, nullptr, 16)));
        for (uint32_t i = 0; i < n; ++i) { uint32_t r = 0, hash = 0; uintptr_t m = 0; if (!rd(off + i * 4ull, r) || !r || !rd(db + r + 0x20, hash) || !want.count(hash) || !rd(db + r + 0x10, m)) continue; std::string o = "part " + hx(hash) + ":"; for (int k = 0; k < 48; ++k) { uint32_t w = 0; rd(m + 4ull * k, w); o += " " + hx(w); } out(o); }
        return;
    }
    if (what == "mark") {   // mark <part> <product or 0> <slot or 0>: test: this part's product, slot, no condition, seen in every shop (in the game's memory only)
        uint32_t part = 0, product = 0, slot = 0; in >> std::hex >> part >> product >> slot;
        for (uint32_t i = 0; i < n; ++i) { uint32_t r = 0, hash = 0, chk = 0; uintptr_t m = 0; if (!rd(off + i * 4ull, r) || !r || !rd(db + r + 0x20, hash) || hash != part || !rd(db + r + 0x10, m) || !rd(m + 8, chk) || chk != part) continue;
            auto put = [](uintptr_t at, const auto& v) { __try { *reinterpret_cast<std::remove_cvref_t<decltype(v)>*>(at) = v; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } };
            bool ok = true; if (product) ok &= put(m + 0x10, product); if (slot) { ok &= put(m + 0x0C, slot); ok &= put(m + 0x18, uint32_t{0}); } ok &= put(m + 0x40, uint64_t{0x0FFFFFFFFFFFull}); return out("marked " + hx(part) + (ok ? " ok" : " refused")); }
        return out("part not found");
    }
    if (what == "marks") {   // like mark, for all lines "part product slot" of tools/logs/marks-in.txt in one go
        std::map<uint32_t, std::pair<uint32_t, uint32_t>> want; std::ifstream l(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/marks-in.txt"); uint32_t x = 0, y = 0, z = 0; l >> std::hex; while (l >> x >> y >> z) want[x] = {y, z}; int k = 0;
        auto put = [](uintptr_t at, const auto& v) { __try { *reinterpret_cast<std::remove_cvref_t<decltype(v)>*>(at) = v; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } };
        for (uint32_t i = 0; i < n; ++i) { uint32_t r = 0, hash = 0, chk = 0; uintptr_t m = 0; if (!rd(off + i * 4ull, r) || !r || !rd(db + r + 0x20, hash)) continue; const auto w = want.find(hash); if (w == want.end() || !rd(db + r + 0x10, m) || !rd(m + 8, chk) || chk != hash) continue;
            if (w->second.first) put(m + 0x10, w->second.first); if (w->second.second) { put(m + 0x0C, w->second.second); put(m + 0x18, uint32_t{0}); } put(m + 0x40, uint64_t{0x0FFFFFFFFFFFull}); ++k; }
        return out("marked " + std::to_string(k));
    }
    if (what == "masks") {   // the shop type mask of every part, into tools/logs/masks.txt (reading only)
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/masks.txt"); int k = 0;
        for (uint32_t i = 0; i < n; ++i) { uint32_t r = 0, hash = 0; uint8_t ok = 0; uintptr_t m = 0; uint64_t v = 0; if (!rd(off + i * 4ull, r) || !r || !rd(db + r + 0x20, hash) || !rd(db + r + 0x19, ok) || !rd(db + r + 0x10, m)) continue; rd(m + 0x40, v); f << hx(hash) << ' ' << int(ok) << ' ' << std::hex << (v & 0xFFFFFFFFFFFFull) << std::dec << '\n'; ++k; }
        return out("masks " + std::to_string(k));
    }
    if (what == "slots") {   // every item with its slot into a file, and what this car wears now
        std::ofstream f(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/all-items.txt");
        for (uint32_t i = 0; i < n; ++i) { uint32_t r = 0, hash = 0; if (!rd(off + i * 4ull, r) || !r || !rd(db + r + 0x20, hash)) continue;
            const auto slot = inv.call<uint32_t>(h::GET_VEHICLE_MOD_ITEM_SLOT, hash); ++slots[slot]; f << hx(hash) << ' ' << hx(slot) << '\n'; }
        for (const auto& [slot, k] : slots) if (slot) { const auto now = inv.call<uint32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, car, slot); if (now) out("wears slot " + hx(slot) + " item " + hx(now) + " of " + std::to_string(k)); }
        return out("slots " + std::to_string(slots.size()));
    }
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t r = 0, hash = 0; uint8_t ok = 0;
        if (!rd(off + i * 4ull, r) || !r) continue;
        const auto e = db + r;
        if (!rd(e + 0x19, ok) || !rd(e + 0x20, hash)) continue;
        valid += ok == 1;
        if (what == "paintdata") {   // the first 24 numbers of every paint in the list, into tools/logs/paintdata.txt (reading only)
            static std::ofstream pf; if (!pf.is_open() || shown == 0) { pf.close(); pf.open(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/paintdata.txt"); shown = 1; }
            uintptr_t m = 0; rd(e + 0x10, m); pf << hx(hash); for (int k = 0; k < 24; ++k) { uint32_t w = 0; rd(m + 4ull * k, w); pf << ' ' << hx(w); } pf << '\n'; if (i + 1 >= n) pf.close(); continue; }
        if (what == "colours") { uintptr_t m = 0; uint32_t c = 0; int32_t p = 0; rd(e + 0x10, m); rd(m + 0x14, c); rd(m + 0x0C, p); out("colour " + hx(hash) + " " + hx(c) + " palette " + std::to_string(p)); continue; }
        const auto slot = inv.call<uint32_t>(h::GET_VEHICLE_MOD_ITEM_SLOT, hash);
        ++slots[slot];
        if (slot == 0xFDB508CBu || slot == 0x96853611u || slot == 0x5A3D8325u || slot == 0x32A87BF6u) {
            int32_t c[3]{}; const bool got = inv.call<bool>(h::GET_PURCHASABLE_PAINT_RGB, hash, &c[0], &c[1], &c[2]);
            if (++shown <= 2500) out("item " + hx(hash) + " slot " + hx(slot) + (got ? " rgb " : " none ") + std::to_string(c[0]) + "," + std::to_string(c[1]) + "," + std::to_string(c[2]));
        }
    }
    out("valid " + std::to_string(valid) + " paint items " + std::to_string(shown) + " slots " + std::to_string(slots.size()));
    if (car.valid()) out("car model " + hx(inv.call<uint64_t>(h::GET_ENTITY_MODEL, car)));
}
