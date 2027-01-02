// setup.hpp: what a car is set up with beyond its looks: ride height, wheel tilt, track width, lamp brightness, strength, power, sound. Only the table, the values and the file; no game in here (tests/setup_test.cpp).
// Each item is one page of the car mod shops. A value is a plain number with a fixed meaning (mm, tenths of a degree, percent, a switch), never the number of a row: rows may change later, saved cars stay right.
// Which value counts: the registered car's own one, else the one chosen for its kind of car, else the line of the launcher, else how the game has it.
//   launcher, modded_bodies.txt:   stance|<model>|<front height mm>|<rear height mm>|<front tilt .1 degree, + = top inwards>|<rear tilt>|<front track mm each side>|<rear track>
//                                  setup|<model>|<word>=<value>,...      any item by its word; plugins before 2027 skip both lines
//   saved, modded_bodies_setup.txt: car <4 words of the item's GUID> <word>=<value> ...     model <model> <word>=<value> ...
#pragma once
#include <algorithm>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iterator>
#include <map>
#include <sstream>
#include <string>
#include <vector>
namespace rcb::setup {
enum Id : int { kHeightF, kHeightR, kTiltF, kTiltR, kTrackF, kTrackR, kGlow, kPower, kSpeed, kGrip, kSound, kBody, kEngine, kDoors, kWheels, kTyres, kLamps, kN };   // new ones only at the end: the pages of the shop follow this order
inline constexpr int kUnset = INT_MIN;
struct Row { const char* text; int value; };
struct Item { const char* word; const char* name; const char* hint; int camera; int stock, low, high; bool per_car; const Row* rows; int n; };   // camera: the group of parts that lends its rows (variants.hpp): 1 front, 2 back; per_car: false = the game keeps it for the kind of car
inline constexpr Row kHeights[] = {{"Slammed, 10 cm Lower", -100}, {"Very Low, 7.5 cm Lower", -75}, {"Low, 5 cm Lower", -50}, {"Slightly Low, 2.5 cm Lower", -25}, {"Stock Height", 0}, {"Slightly High, 2.5 cm Higher", 25}, {"High, 5 cm Higher", 50}, {"Very High, 7.5 cm Higher", 75}, {"Lifted, 10 cm Higher", 100}};
inline constexpr Row kTilts[] = {{"Upright", 0}, {"2 Degrees In", 20}, {"4 Degrees In", 40}, {"6 Degrees In", 60}, {"8 Degrees In", 80}, {"10 Degrees In", 100}, {"12 Degrees In", 120}, {"15 Degrees In", 150}, {"3 Degrees Out", -30}, {"6 Degrees Out", -60}};
inline constexpr Row kTracks[] = {{"2 cm Narrower", -20}, {"1 cm Narrower", -10}, {"Stock Width", 0}, {"1 cm Wider", 10}, {"2 cm Wider", 20}, {"3 cm Wider", 30}, {"4 cm Wider", 40}, {"5 cm Wider", 50}, {"7 cm Wider", 70}};
inline constexpr Row kGlows[] = {{"50% Brightness", 50}, {"75% Brightness", 75}, {"Stock Brightness", 100}, {"125% Brightness", 125}, {"150% Brightness", 150}, {"200% Brightness", 200}};
inline constexpr Row kPowers[] = {{"Stock Power", 0}, {"10% More Power", 10}, {"25% More Power", 25}, {"50% More Power", 50}, {"75% More Power", 75}, {"100% More Power", 100}};
inline constexpr Row kSpeeds[] = {{"20% Slower", -20}, {"Stock Top Speed", 0}, {"10% Faster", 10}, {"20% Faster", 20}, {"30% Faster", 30}, {"50% Faster", 50}};
inline constexpr Row kGrips[] = {{"Stock Grip", 0}, {"Less Grip for Drifting", 1}};
inline constexpr Row kDamages[] = {{"Stock Strength", 100}, {"No Damage", 0}, {"Double Damage", 200}};
inline constexpr Row kStays[] = {{"Can Come Off", 0}, {"Doors Stay On", 15}, {"Hood and Trunk Stay On", 48}, {"Everything Stays On", 63}};   // bits as in the line "tough|" (live.inc)
inline constexpr Row kWheelsOn[] = {{"Can Come Off", 0}, {"Always Stay On", 1}};
inline constexpr Row kTyresOn[] = {{"Stock Tires", 0}, {"Bulletproof Tires", 1}};
inline constexpr Row kLampsOn[] = {{"Stock Lamps", 0}, {"Unbreakable Lamps", 1}};
// The car of the game whose sound settings are taken. The value is the place in this list: new ones only at the end
struct Voice { const char* text; uint64_t car; };
inline constexpr Voice kVoices[] = {{"V8, Jugular", 0x910b1f8191b0be04}, {"V8, Gauntlet Hellfire", 0x1e4c5b339626c217}, {"V8, Buffalo", 0x006fb8715d528cae}, {"V8, Gresley XT", 0x879e06ecbd2569e2}, {"V8, Toros", 0xa01897a6cc17886a}, {"V8, Coquette D10", 0x96f79e5e3405b7e9}, {"V8, Itali RSX", 0xfc18ef4cce88602d},
    {"V8, Emerus", 0x9132b1fa6b156c7c}, {"V8, '77 Phoenix", 0x7d409a35dad5745b}, {"V6, 8F Drafter", 0x23c17ee8ed35894a}, {"V6, FR36", 0xd8ad81c94214c243}, {"Inline Six, Cypher", 0x321b763d05866bad}, {"Inline Six, '90 Elegy", 0xd3a19cece719c563}, {"Four Cylinders, Sultan", 0x17e47fd641c94862}, {"Four Cylinders, Penumbra FF", 0xab82b7e169e2278e},
    {"Flat Six, Comet S2", 0xf061c09618df81f2}, {"Flat Six, Growler", 0x45f41128d3e3cce2}, {"V10, Banshee", 0x4892be1f9e76de37}, {"V10, Tempesta", 0xc5dfeb180225a12a}, {"V12, Zorrusso", 0xe2db600c92ac9f01}, {"V12, Paragon", 0xd97cb42a0c5cc67d}, {"W16, Thrax", 0x98616824b640027a}, {"Electric, Raiden", 0xf2126b1fe8e6e83c}, {"Electric, Neon", 0xe37cf089bdafe9f0}};
inline constexpr int kVoiceN = int(std::size(kVoices));
#define RCB_ROWS(t) t, int(std::size(t))
// camera: which of the game's groups of parts lends the rows. The stance takes from group 1, the rest from 2: measured with signs.cpp, all in one group shows wrong "Applied" signs on a full car
inline constexpr Item kItems[kN] = {
    {"heightf", "Front Ride Height", "How high the front of this car stands on its springs.", 1, 0, -120, 120, true, RCB_ROWS(kHeights)}, {"heightr", "Rear Ride Height", "How high the back of this car stands on its springs.", 1, 0, -120, 120, true, RCB_ROWS(kHeights)},
    {"tiltf", "Front Wheel Tilt", "In: the top of the wheel leans towards the car.", 1, 0, -80, 150, true, RCB_ROWS(kTilts)}, {"tiltr", "Rear Wheel Tilt", "In: the top of the wheel leans towards the car.", 1, 0, -80, 150, true, RCB_ROWS(kTilts)},
    {"trackf", "Front Track Width", "How far out the wheels stand, on each side.", 1, 0, -40, 100, true, RCB_ROWS(kTracks)}, {"trackr", "Rear Track Width", "How far out the wheels stand, on each side.", 1, 0, -40, 100, true, RCB_ROWS(kTracks)},
    {"glow", "Headlight Brightness", "Counts for every car of this kind.", 2, 100, 25, 300, false, RCB_ROWS(kGlows)},
    {"power", "Engine Power", "On top of the engine parts this car has.", 2, 0, 0, 200, true, RCB_ROWS(kPowers)}, {"speed", "Top Speed", "A higher top speed also gives a little more power.", 2, 0, -50, 100, true, RCB_ROWS(kSpeeds)}, {"grip", "Tire Grip", "For this car only.", 2, 0, 0, 1, true, RCB_ROWS(kGrips)},
    {"sound", "Engine Sound", "You hear it after you drive out of the shop. Counts for every car of this kind.", 2, -1, -1, 999, false, nullptr, 0},
    {"body", "Body Damage", "How much a crash or a bullet hurts the body.", 2, 100, 0, 200, true, RCB_ROWS(kDamages)}, {"engine", "Engine Damage", "How much a crash or a bullet hurts the engine.", 2, 100, 0, 200, true, RCB_ROWS(kDamages)},
    {"doors", "Doors, Hood and Trunk", "What a crash can tear off this car.", 2, 0, 0, 63, true, RCB_ROWS(kStays)}, {"wheels", "Wheel Strength", "Can a crash tear off a wheel?", 2, 0, 0, 1, true, RCB_ROWS(kWheelsOn)}, {"tyres", "Tire Strength", "Bulletproof tires never burst.", 2, 0, 0, 1, true, RCB_ROWS(kTyresOn)}, {"lamps", "Lamp Strength", "Unbreakable lamps survive every crash.", 2, 0, 0, 1, true, RCB_ROWS(kLampsOn)}};
#undef RCB_ROWS
inline int id_of(const std::string& word) { for (int i = 0; i < kN; ++i) if (word == kItems[i].word) return i; return -1; }
struct Vals { int v[kN]; std::string rest; Vals() { std::fill(v, v + kN, kUnset); } bool empty() const { return rest.empty() && std::all_of(v, v + kN, [](int x) { return x == kUnset; }); } };   // rest: words of a newer version, kept as they are
inline bool take(Vals& to, const std::string& word) {   // "<word>=<value>"; a value outside the limits is brought inside
    const auto at = word.find('='); if (at == std::string::npos || at + 1 >= word.size()) return false; char* end = nullptr; const long x = std::strtol(word.c_str() + at + 1, &end, 10); const int i = id_of(word.substr(0, at));
    if (i < 0) { if (to.rest.size() < 400) to.rest += ' ' + word; return false; } if (*end) return false; to.v[i] = int(std::clamp(x, long(kItems[i].low), long(kItems[i].high))); return true;
}
inline std::string words(const Vals& x) { std::string t; for (int i = 0; i < kN; ++i) if (x.v[i] != kUnset) t += std::string(" ") + kItems[i].word + "=" + std::to_string(x.v[i]); return t + x.rest; }
inline std::string car_name(const uint32_t (&g)[4]) { char t[64]; std::snprintf(t, sizeof t, "car %08x %08x %08x %08x", g[0], g[1], g[2], g[3]); return t; }
inline std::string model_name(uint64_t m) { char t[32]; std::snprintf(t, sizeof t, "model %016llx", static_cast<unsigned long long>(m)); return t; }
struct Book {
    std::map<std::string, Vals> saved; std::map<uint64_t, Vals> made;   // saved: bought in the shop, by car_name or model_name; made: lines of the launcher
    void read(std::istream& f) {
        for (std::string l; std::getline(f, l);) { std::istringstream in(l); std::string what, w; if (!(in >> what)) continue; std::string key;
            if (what == "car") { uint32_t g[4]{}; bool ok = true; for (auto& x : g) ok &= bool(in >> std::hex >> x); if (!ok) continue; key = car_name(g); } else if (what == "model") { uint64_t m = 0; if (!(in >> std::hex >> m) || !m) continue; key = model_name(m); } else continue;
            auto& to = saved[key]; while (in >> w) take(to, w); if (to.empty()) saved.erase(key); } }
    std::string text() const { std::string t; for (const auto& [k, v] : saved) if (!v.empty()) t += k + words(v) + "\n"; return t; }
    bool row(const std::vector<std::string>& c) {   // a line of the launcher's list; true: it was one of ours
        if (c.empty() || (c[0] != "stance" && c[0] != "setup")) return false; if (c.size() < 3) return true; const uint64_t m = std::strtoull(c[1].c_str(), nullptr, 16); if (!m) return true; auto& to = made[m];
        if (c[0] == "stance") { for (size_t i = 0; i < 6 && i + 2 < c.size(); ++i) take(to, std::string(kItems[i].word) + "=" + (c[i + 2].empty() ? "0" : c[i + 2])); return true; }
        std::istringstream in(c[2]); for (std::string w; std::getline(in, w, ',');) take(to, w); return true;
    }
    int start(uint64_t m, int i) const { const auto a = made.find(m); return a != made.end() && a->second.v[i] != kUnset ? a->second.v[i] : kItems[i].stock; }   // how the launcher made it
    int get(const std::string& car, uint64_t m, int i) const {   // car: "" = not registered
        if (kItems[i].per_car && !car.empty()) if (const auto a = saved.find(car); a != saved.end() && a->second.v[i] != kUnset) return a->second.v[i];
        if (const auto a = saved.find(model_name(m)); a != saved.end() && a->second.v[i] != kUnset) return a->second.v[i]; return start(m, i);
    }
    void put(const std::string& car, uint64_t m, int i, int value) {   // what equals the value below it is not kept, so a later change in the launcher still counts
        const bool own = kItems[i].per_car && !car.empty(); const std::string key = own ? car : model_name(m); auto& to = saved[key]; to.v[i] = kUnset; const int below = own ? get("", m, i) : start(m, i);
        if (value != below) to.v[i] = std::clamp(value, kItems[i].low, kItems[i].high); if (to.empty()) saved.erase(key);
    }
};
inline Book book;
struct Shown { std::string text; int value; };
inline std::vector<Shown> rows_of(int i, int made) {   // the rows of a page; a value of the launcher that has no row gets the first one
    std::vector<Shown> l; if (i == kSound) { l.push_back({"As It Came", -1}); for (int k = 0; k < kVoiceN; ++k) l.push_back({kVoices[k].text, k}); return l; }
    const auto& t = kItems[i]; bool there = false; for (int k = 0; k < t.n; ++k) there |= t.rows[k].value == made; if (!there) l.push_back({"As It Came", made}); for (int k = 0; k < t.n; ++k) l.push_back({t.rows[k].text, t.rows[k].value}); return l;
}
}
