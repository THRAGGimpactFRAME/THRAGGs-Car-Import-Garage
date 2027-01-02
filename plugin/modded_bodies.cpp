#include <map>
#include <array>
#include <format>
// Modded Bodies: a page in the Forge menu (F4 > Extensions) that swaps the Jugular you sit in
// for one of the add-on bodies, keeping its paint. For tests it also reads one command per line
// from modded_bodies.cmd next to this file and writes the answers to modded_bodies.log.
#include <algorithm>
#include <chrono>
#include "natives.hpp"
#include "plugin_menu_registry.hpp"
#include "scarlett_runtime.hpp"
#include "remove_car.hpp"
#include "identity.hpp"
#include "lamps.hpp"
#include "lids.hpp"
#include "rearglass.hpp"
#include "lights_glass.hpp"
#include "laser.hpp"
#include "pieces.hpp"
#include "crashfix.hpp"
#include "engine_sound.hpp"
#include "setup.hpp"
#include "stance.hpp"
#include "tint_slots.hpp"
#define RCB_PLUGIN
#include "variants.hpp"
#include "owned.hpp"
#include "carry.hpp"
#include <vise.hpp>
#include <windows.h>
#include <bcrypt.h>
#pragma comment(lib, "bcrypt.lib")
#include <atomic>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <sstream>
#include <vector>
#include "flake_colors.h"

namespace vise_menu::scarlett { vise::NativeHandle handle_of_entity(uintptr_t entity) noexcept; void keep_checks() noexcept; }
namespace {
using namespace vise_menu;
namespace h = natives::hash;
namespace sc = scarlett;
using vise::NativeHandle;
// The cars come from modded_bodies.txt next to this file (written by the car launcher). Bodies of one group can be swapped: the game's own cars and the real ones that belong to them.
struct Body { uint64_t model; std::string label, about; int group; bool stock = false; };
struct Page { std::string id, title, sit; };
std::vector<Page> pages; std::vector<Body> bodies;
constexpr uint64_t kKnownHosts[] = {0x910B1F8191B0BE04ULL, 0x321B763D05866BADULL, 0x879E06ECBD2569E2ULL, 0x006FB8715D528CAEULL, 0x1E4C5B339626C217ULL, 0xA01897A6CC17886AULL};   // Jugular, Cypher, Gresley XT, '19 Buffalo, Gauntlet Hellfire, Toros: their factory parts are in kFactory
constexpr bool known_host(uint64_t m) { for (auto h : kKnownHosts) if (h == m) return true; return false; }
// the Trackhawk is built four times: [hawk on the rear doors, no hawk] x [front logo: Jeep letters, winged hawk]. The game has room for 350 car models, 327 are its own:
// until 26 Dec 2026 23 bodies were the limit (now 100, more_models.hpp in larp-hle). So there is no version without a front logo: give it the body color instead
constexpr int kFronts = 2;
constexpr uint64_t kHawks[2][kFronts] = {{0x9C58D5A9AE89890BULL, 0x735e7bdb3063e234ULL}, {0x6cec66b9017fc0beULL, 0xf684b0784767e21eULL}};
constexpr uint64_t kTrackhawk = kHawks[0][0], kPlain = kHawks[1][0];
constexpr int hawk_of(uint64_t m) { for (int a = 0; a < 2; ++a) for (int b = 0; b < kFronts; ++b) if (kHawks[a][b] == m) return a * kFronts + b; return -1; }
int family_of(uint64_t m) { if (hawk_of(m) >= 0) m = kTrackhawk; for (const auto& b : bodies) if (b.model == m) return b.group; return -1; }
bool is_stock(uint64_t m) { for (const auto& b : bodies) if (b.model == m) return b.stock; return false; }
constexpr bool one_shape(uint64_t a, uint64_t b) { return a == b || (hawk_of(a) >= 0 && hawk_of(b) >= 0); }
bool has_bodies(int g) { for (const auto& b : bodies) if (b.group == g && !b.stock) return true; return false; }
// paints of the game's first paint slot; Forge's own colour page finds none in this game version
struct Paint { uint32_t item; const char* label; };
constexpr Paint kPaints[] = {
    {0xcd483452, "Black"},   // (13, 13, 13)
    {0x2f0de63e, "Dark gray"},   // (64, 66, 67)
    {0x9f9af2e, "Silver"},   // (175, 175, 175)
    {0xbf536a49, "White"},   // (255, 255, 255)
    {0x28fca27b, "Red"},   // (191, 6, 6)
    {0xc25df5f3, "Dark red"},   // (105, 0, 0)
    {0xe3c925cd, "Orange"},   // (224, 87, 7)
    {0x7d045893, "Yellow"},   // (255, 218, 4)
    {0x8c52d264, "Lime green"},   // (75, 196, 21)
    {0xc46c1698, "Dark green"},   // (9, 59, 30)
    {0x4ffaa0c6, "Light blue"},   // (91, 163, 240)
    {0xc96a60a8, "Blue"},   // (6, 55, 194)
    {0xe0ce7beb, "Dark blue"},   // (16, 33, 74)
    {0x360cc493, "Purple"},   // (80, 57, 139)
    {0xb68adf1b, "Pink"},   // (214, 131, 131)
    {0x634dfb92, "Brown"},   // (85, 48, 31)
};
// colors of the livery (the hawk on the Trackhawk): the same car, another paint slot
constexpr Paint kLivery[] = {
    {0x369561b6, "Pink"},   // (219, 44, 123)
    {0x7a425be9, "White"},   // (255, 255, 255)
    {0x408dd8b, "Black"},   // (0, 0, 0)
    {0x89ac4a64, "Silver"},   // (205, 205, 205)
    {0x3d9ee97, "Red"},   // (212, 0, 0)
    {0xd8f9c837, "Orange"},   // (224, 87, 7)
    {0xeffb9120, "Yellow"},   // (255, 218, 4)
    {0x88517967, "Gold"},   // (212, 176, 68)
    {0xc7778cb, "Green"},   // (13, 87, 19)
    {0xd478faa, "Blue"},   // (15, 53, 125)
    {0xde98cd33, "Purple"},   // (202, 61, 204)
};
// what a swap takes along: the paints, then the look of the wheels (names matched to the game's slot list)
constexpr uint32_t kFinish = 0xc22b0bd3, kArt = 0x32a87bf6, kRims = 0x5fbd8e4d, kSize = 0x70cc453c, kWidth = 0xaff34718;
// with a factory finish a car shows the color of its flakes (paint1_specular), not of its paint: both must travel, or the color changes
constexpr uint32_t kFlakes = 0xace68306;
constexpr uint32_t kSlots[] = {sc::kSlotPaint1, sc::kSlotPaint2, kArt, kFinish, 0x1fd596cb /*paint2_type*/,
    kRims, 0xcd3c05e8 /*rims_rear*/, 0xbb36e0ee /*rims_front*/, 0x85be39be /*tyres*/, 0xcdad26d9 /*tyres_rear*/, 0x1e262ed5 /*sidewall print*/,
    0xe2f7859b /*calipers*/, 0x98b9b49a, 0xc98dbea6, 0xddb76582 /*caliper sticker*/, 0x814a6407 /*discs*/, 0x3a25339a /*brakes*/,
    0xe6de018f /*suspension*/, 0x5dabd1fe, 0xd2ba6a19,
    kFlakes, 0x7f520968 /*paint2_specular*/, 0xdd9e4400 /*paint3_type*/, 0x5a3d8325 /*paint3_colour*/, 0x05271c29 /*paint3_specular*/,
    // only between bodies that share one shape (Trackhawk with and without the hawk): sizes, offset, camber; whole car, front, rear
    0x39d5e253 /*rim size*/, 0x6132676b /*rim offset*/, kSize, 0x11a656d, 0xf58f0e57, kWidth, 0x5b3d6626, 0x3e67c803, 0x22102152, 0xf75a745a, 0x96c92330};
constexpr size_t kLooks = 25;   // the first 25 slots are looks, the rest sizes
constexpr bool is_paint_slot(size_t i) { return (i < 5 && i != 2) || (i >= 20 && i < 25); }
// parts a car has from the factory: these do not travel to another body
constexpr uint32_t kFactory[] = {0x1793424d, 0x05381cfe, 0xb980334c, 0x84d34f89, 0xabafccff, 0x844d4d5a, 0x11682522, 0x642a68ca,
    0x51193b4d, 0xa9031106, 0xd99cf7f5, 0x56544852, 0xe60939ae, 0xd88509b0, 0x752077dc, 0x19589db0, 0xec7e0cf1 /*Jugular*/,
    0xfc1e3af9, 0x9b857a61 /*Cypher*/, 0xafb08a4f, 0x61d408e7 /*Gresley XT*/, 0x27f701a2, 0x978b6c9f /*'19 Buffalo*/, 0xa2d7dca9, 0x8f161808, 0xfb34bc59 /*Gauntlet Hellfire*/, 0xedd39e64, 0x9286facc, 0x1bf8da35 /*Toros*/};
// factory finishes look like red pearl on our bodies (blue turns purple), so there the plain one is used instead
constexpr uint32_t kPlainFinish = 0x5cd2593;
constexpr bool factory_finish(uint32_t f) { return f == 0 || f == 0x11682522 || f == 0x84e6741c || f == 0x602b7b9f || f == 0xfb76ceb1; }
// each body's own wheels, measured from the real model: radius and width of the tire in metres in the comments
constexpr uint32_t kDonorRims = 0x1793424d;
struct Fit { uint64_t model; uint32_t items[4]; };   // rims of its own first (each body has its own default), then sizes
std::vector<Fit> fits;

// "zones": pieces with a part number of their own (cut out by livery.py, numbered by forge.py): the 7 grille squares and the two logos.
// The game keeps one list per car model that says which paint each part number gets; a car reads it when it is made.
constexpr int kZones = 44;   // one bit each in a uint64_t. 32..43: the car's own named zones (zonecolors.inc, 1 Jan 2027). The last two: mesh in the front bumper, exhaust tips (29 Dec 2026, every car). Before them the model's own rims (their part number can stand in the "rim" line, see zone_part), before it the Trackhawk's hawk itself (part 126, forge.py "hawk"); before that: grille frames 1-7 (from the front: right to left), front logo, rear logo, plates behind the mesh 1-7, outline of front logo, rear logo, door hawk, light quarters of a BMW badge front, rear (numbers shared with the Trackhawk's plates 1, 2); cars from the launcher: livery main, outline, alternates 1-3, logo alternate 2 front, rear (numbers shared with the grille)
constexpr uint8_t kZonePart[kZones] = {110, 111, 116, 117, 119, 123, 124, 125, 106, 103, 104, 107, 108, 113, 114, 115, 132, 134, 100, 103, 104, 110, 111, 116, 117, 119, 123, 124, 126, 163, 168, 179,
    7, 9, 18, 20, 24, 29, 30, 31, 35, 36, 41, 43 /* 32..43: named zones */};
constexpr int kHawkAt = 28, kRimAt = 29, kMeshAt = 30, kPipeAt = 31;
constexpr uint64_t kHawk = 1u << kHawkAt, kRim = 1u << kRimAt, kMesh = 1u << kMeshAt, kPipe = 1u << kPipeAt, kGrille = 0x7f, kGrilleIn = 0x7f << 9, kFront = 1u << 7, kRear = 1u << 8, kFrontEdge = 1u << 16, kRearEdge = 1u << 17, kHawkEdge = 1u << 18, kWhite = 3u << 19, kAlt2 = 3u << 26, kLogos = kFront | kRear | kFrontEdge | kRearEdge | kWhite | kAlt2;
struct Paint2 { uint32_t kind; const char* label; };
constexpr uint32_t kDeadBlack = 0xf39c13cb;   // the game's 0,0,0: no light comes back from it, a rim looks like a hole (28 Dec, nine blacks compared). Was our "Black" until then; a saved one becomes the glossy 13,13,13
constexpr Paint2 kZonePaints[] = {
    {0x2a13d29a, "Black"}, {0x9f719151, "Dark gray"}, {0xa95fc669, "Silver"}, {0x19d9aba6, "Chrome"}, {0xa97ae068, "White"}, {0xa93503bd, "Red"}, {0x2eac1bca, "Dark red"},
    {0x74d3e942, "Orange"}, {0x23572607, "Yellow"}, {0xff6b5507, "Lime green"}, {0x8eb40a0a, "Dark green"}, {0x22e39407, "Light blue"}, {0xd4a7b41b, "Blue"},
    {0x7f02b5ff, "Dark blue"}, {0x4ec91249, "Purple"}, {0x48fd1864, "Pink"}, {0x99fd08d1, "Gold"}, {0xe4e77c8b, "Turquoise"}};
constexpr int kOriginal = -1, kLikeBody = -2, kNoColor = -3;   // rows of a color page that are no paint; kNoColor: the piece is hidden ("No Outline")
bool black_grille(uint64_t m, int k) { return hawk_of(m) >= 0 && (kGrille >> k & 1); }   // the Trackhawk's model has one white square between the headlights: black is the start color of all seven (reported in play). Other cars get theirs from the file
uint32_t grille_start(uint64_t m, int k) { return black_grille(m, k) ? kZonePaints[0].kind : hawk_of(m) >= 0 && (kGrilleIn >> k & 1) ? kDeadBlack : 0; }   // the plates behind the mesh: the glossy black mirrored the lamps of the shop, one square looked white. The dead black gives no light back, right for a hole
constexpr uint32_t kLikeKind = 2;   // saved instead of a paint: "Same as Body", worked out for each car (28 Dec 2026: the paint of that moment was saved, so the logo kept it after a respray)
struct ZoneSet { uint64_t model; uint64_t zones; uint32_t kind[kZones]; };   // kind 0 = as built (the hawk's outline: like the hawk)
std::vector<ZoneSet> zone_sets;
std::map<uint64_t, uint32_t> own_color;   // the paint a model came with
// what the next color is for: bits 0-6 squares, 7 front logo, 8 rear logo; frame / inside of the squares; outline / fill of the logos
std::atomic<unsigned> picked{0x1ff}; std::atomic<bool> grille_frame{true}, grille_in{false}, logo_edge{false}, logo_fill{true}, logo_white{false};
std::atomic<int> zone_wanted{-100}, front_wanted{-1};      // color number, plus 1000 from the logo page, plus 2000 from the hawk outline page
struct { double doom = 1.0, seat = .25, leave = .75; bool park = false, remake = true; } tune;   // waiting times of a swap; "tune <name> <value>" in the command file changes them for tests
bool again = false;                      // make the car once more, because its list was only just filled in

natives::Invoker inv;
const vise_host_api_v1* host{};
std::filesystem::path dir;
std::string build_of(const wchar_t* file) {   // the first 16 characters of the file's SHA-256, as sha256sum writes them
    std::ifstream f(file, std::ios::binary); const std::string all((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>()); unsigned char h[32]{};
    if (all.empty() || BCryptHash(BCRYPT_SHA256_ALG_HANDLE, nullptr, 0, reinterpret_cast<PUCHAR>(const_cast<char*>(all.data())), ULONG(all.size()), h, sizeof h) < 0) return "unknown";
    std::string t; for (int i = 0; i < 8; ++i) t += std::format("{:02x}", h[i]); return t;
}
std::atomic<int> wanted{-1}, colour{-1}, art{-1};
bool menu_done = false, swapping = false, submitted = false;
double wait = 0, spent = 0, poll = 0, doom = 0, look = 0; int doom_tries = 0;
NativeHandle old_car{}, last{}, doomed{}, fitted{};
NativeHandle seen{};   // the new car as first found in the game's list
uint64_t model = 0;
vise::Vec3 pos{};
float heading = 0;
uint32_t paint[std::size(kSlots)]{};
sc::VehiclePoolSnapshot before;

void say(const std::string& s) {
    vise::Host(host).log(VISE_LOG_INFO, ("modded-bodies: " + s).c_str());
    std::ofstream(dir / "modded_bodies.log", std::ios::app) << s << '\n';
}
// Putting hooks in stops all other threads of the game for a few milliseconds: the groups of hooks take turns, one group in a tick.
bool hooks_taken = false;
bool hook_turn() { if (hooks_taken) return false; return hooks_taken = true; }
void say_hooks(const char* what) { const auto s = vise::core::NearHook::take_stats(); if (s.stops) say(std::format("hooks ({}): {} in, {} threads stopped {} x, {:.1f} ms in all", what, s.hooks, s.threads, s.stops, s.stopped_ms)); }
bool same(NativeHandle a, NativeHandle b) { return a.lo == b.lo && a.hi == b.hi; }
bool exists(NativeHandle e) { return e.valid() && inv.call<bool>(h::DOES_ENTITY_EXIST, e); }
NativeHandle player() {
    auto p = inv.call<NativeHandle>(h::GET_PLAYER_PED, int32_t{0});
    return exists(p) ? p : NativeHandle{};
}
NativeHandle car() {
    const auto p = player();
    if (!p.valid()) return {};
    const auto v = inv.call<NativeHandle>(h::GET_VEHICLE_PED_IS_USING, p, false);
    return exists(v) ? v : NativeHandle{};
}
uint32_t own_rims(uint64_t m) { if (hawk_of(m) >= 0) m = kTrackhawk; for (const auto& f : fits) if (f.model == m) return f.items[0]; return 0; }
bool rims_own(uint64_t m); bool usual_here(uint64_t m, uint32_t item);   // rims.inc
uint32_t worn(NativeHandle v, uint32_t slot) { return static_cast<uint32_t>(inv.call<int32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, v, slot)); }
void fit(NativeHandle v, uint64_t m, uint32_t picked = 0) {   // picked: rims the player chose, kept instead of the default ones
      // once per car, and only while it still has the donor's wheels
    fitted = v; const bool own = rims_own(m);   // the model's own rims: none of the game's goes on
    if (hawk_of(m) >= 0) m = kTrackhawk;
    for (const auto& f : fits) if (f.model == m) {
        for (auto s : {kSize, 0x11a656du, 0xf58f0e57u, kWidth, 0x5b3d6626u, 0x3e67c803u}) if (const auto w = worn(v, s); w && w != ~0u) return;
        if (const auto r = worn(v, kRims); r != kDonorRims && !(own && (!r || r == ~0u))) return;
        for (auto i : f.items) if (i && !((picked || own) && i == f.items[0])) inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, i, false);
        say("own wheels fitted");
    }
}
// Who sits in the car. Hiding a car hides the people in it as well, and they stay hidden when they move to another car; a passenger would go with the old car when it is taken away (found 27 Dec 2026).
constexpr uint64_t kIsVisible = 0x805BFB3500369134ULL;   // IS_ENTITY_VISIBLE(entity) -> bool
struct Rider { NativeHandle who{}; bool seen = false; }; Rider riders[4]; double riders_left = 0, riders_wait = 0;   // the player, who sits next to them, and the two in the back of a four door body
std::vector<uint64_t> four_doors;   // doors|<model>|4: this body was built with real rear doors and rear seats (1 Jan 2027). No lids of ours for its doors, nobody has to get out of its back
bool rear_seats(uint64_t m) { return std::find(four_doors.begin(), four_doors.end(), m) != four_doors.end(); }
NativeHandle in_seat(NativeHandle v, int seat) { const auto p = inv.call<NativeHandle>(h::GET_PED_IN_VEHICLE_SEAT, v, int32_t{seat}); return exists(p) ? p : NativeHandle{}; }
bool someone_behind(NativeHandle v) { for (int i = 1; i <= 14; ++i) if (in_seat(v, i).valid()) return true; return false; }   // 0 is the front passenger; a body without a "doors" line has two seats
constexpr uint64_t kStopNow = 0x834CDF67555CB075ULL, kLeaveCar = 0x5B6F41FD2C24319EULL;   // CLEAR_PED_TASKS_IMMEDIATELY (ped, bool, bool), TASK_LEAVE_VEHICLE (ped, car, flags, ped, u64, int)
// Bodies with two seats: a new body waited until nobody sat in the back. With bodyguards of another mod in there (seats 1 and 2) it waited for ever and said nothing (reported in play).
// So whoever sits there is put out, each on his side of the car. The same person is not asked twice in one tick; the second way is only for a person the first one did not move.
NativeHandle player();
int out_of_back(NativeHandle v, bool second_way) {   // how many were asked
    int n = 0; const auto me = player(); const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, v, true); const float a = inv.call<float>(h::GET_ENTITY_HEADING, v);
    for (int i = 1; i <= 14; ++i) { const auto who = in_seat(v, i); if (!who.valid() || same(who, me)) continue; ++n;
        if (second_way) { inv.call<void>(kLeaveCar, who, v, int32_t{16}, NativeHandle{}, uint64_t{0}, int32_t{0}); continue; }
        inv.call<void>(kStopNow, who, true, true); const float side = (n & 1 ? -2.1f : 2.1f), back = -.6f - .8f * float((n - 1) / 2);
        inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, who, vise::Vec3{p.x + std::cos(a) * side - std::sin(a) * back, p.y + std::sin(a) * side + std::cos(a) * back, p.z + .6f}, false, false, false, 0.f); }
    return n;
}
bool anyone_in(NativeHandle v) { for (int i = -1; i <= 14; ++i) if (in_seat(v, i).valid()) return true; return false; }
NativeHandle car();
void note_riders(NativeHandle v) {   // called before the car is hidden; a second change can follow before the first one has shown them again
    const Rider was[4] = {riders[0], riders[1], riders[2], riders[3]}; const bool open = riders_left > 0; riders[0] = {player(), false};
    for (int i = 1; i < 4; ++i) { riders[i] = {in_seat(v, i - 1), false}; if (same(riders[i].who, riders[0].who)) riders[i] = {}; }
    for (int i = 0; i < 4; ++i) if (riders[i].who.valid()) riders[i].seen = inv.call<bool>(kIsVisible, riders[i].who) || (open && was[i].seen && same(was[i].who, riders[i].who));
}
void show_riders(double dt) {   // showing a person has no effect while they sit in a car; showing the car shows everybody in it
    if (riders_left <= 0 || swapping) return; riders_left -= dt; if ((riders_wait -= dt) > 0) return; riders_wait = .1; const auto v = car(); if (!v.valid()) return;
    for (const auto& r : riders) if (r.seen && exists(r.who) && !inv.call<bool>(kIsVisible, r.who)) { inv.call<void>(h::SET_ENTITY_VISIBLE, v, true); return; }
}
void hide_old(bool hide) {   // the old car stays until the new one is there, so a failure loses nothing
    if (!exists(old_car)) return;
    inv.call<void>(h::SET_ENTITY_VISIBLE, old_car, !hide);
    inv.call<void>(h::SET_ENTITY_COLLISION, old_car, !hide, !hide, false);
    inv.call<void>(h::FREEZE_ENTITY_POSITION, old_car, hide);
}
void stop(const std::string& why, bool failed) {
    if (failed) { hide_old(false); riders_left = 2; }
    inv.call<void>(h::SET_MODEL_AS_NO_LONGER_NEEDED, model);
    swapping = submitted = false; old_car = {};
    say(why);
}
bool rd(uintptr_t a, void* to, size_t n) { SIZE_T got = 0; return a > 0x10000 && ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(a), to, n, &got) && got == n; }
template <class T> bool rd(uintptr_t a, T& v) { return rd(a, &v, sizeof v); }
ZoneSet* zones_of(uint64_t m) { if (hawk_of(m) >= 0) m = kTrackhawk; for (auto& z : zone_sets) if (z.model == m) return &z; return nullptr; }
struct RimLine { uint64_t model; int part; std::vector<uint32_t> numbers; uint32_t size; int way; uint32_t rear = 0; }; std::vector<RimLine> rim_lines;   // the model's own rims, see rims.inc
const RimLine* rim_line(uint64_t m) { for (const auto& r : rim_lines) if (r.model == m) return &r; return nullptr; }
std::map<std::pair<uint64_t, int>, uint8_t> surface_parts;   // surface|<model>|<zone bit>|<part number>: on this car that area was built on another part number (another surface, chosen in the launcher)
uint8_t zone_part(uint64_t m, int k) { if (const auto s = surface_parts.find({m, k}); s != surface_parts.end()) return s->second; if (k == kRimAt) if (const auto* r = rim_line(m); r && r->part) return static_cast<uint8_t>(r->part); return kZonePart[k]; }
bool surface_row(const std::vector<std::string>& c) {
    if (c.empty() || c[0] != "surface") return false; if (c.size() < 4) return true; const uint64_t m = std::strtoull(c[1].c_str(), nullptr, 16); const int k = std::atoi(c[2].c_str()), part = std::atoi(c[3].c_str());
    if (m && k >= 0 && k < kZones && part > 0 && part < 256 && surface_parts.size() < 2000) surface_parts[{m, k}] = static_cast<uint8_t>(part); return true;
}
bool rim_row(const std::vector<std::string>& c) {   // rim|<model>|<part number>|<material>,...|<rim size>[:<rear rim size>][|<way>]
    if (c.empty() || c[0] != "rim") return false; if (c.size() < 4 || rim_lines.size() >= 200) return true; RimLine r{std::strtoull(c[1].c_str(), nullptr, 16), std::atoi(c[2].c_str()), {}, 0, 3}; if (r.part < 0 || r.part > 255) r.part = 0;
    std::istringstream in(c[3]); for (std::string x; std::getline(in, x, ',');) if (!x.empty()) r.numbers.push_back(static_cast<uint32_t>(std::strtoul(x.c_str(), nullptr, 10)));
    if (c.size() > 4) { char* on = nullptr; r.size = static_cast<uint32_t>(std::strtoul(c[4].c_str(), &on, 16)); if (on && *on == ':') r.rear = static_cast<uint32_t>(std::strtoul(on + 1, nullptr, 16)); } if (c.size() > 5) if (const int w = std::atoi(c[5].c_str()); w >= 1 && w <= 3) r.way = w;
    if (r.model && !r.numbers.empty() && !rim_line(r.model)) rim_lines.push_back(std::move(r)); return true;
}
struct Tone { uint32_t kind; int r, g, b; bool plain; };
const std::vector<Tone>& tones() {   // the game's list of paints; the place in the list is the number the car uses
    static std::vector<Tone> t; if (!t.empty()) return t;
    const uintptr_t game = sc::game_image_base(); uintptr_t cat = 0, db = 0, off = 0; uint32_t n = 0;
    if (!rd(game + 0x0A922F70u, cat) || !rd(game + 0x0AB83EC0u, db) || !rd(cat + 0x14, n) || !rd(cat + 0x18, off) || n > 8192) return t;
    std::vector<Tone> got;
    for (uint32_t i = 0; i < n; ++i) { uint32_t r = 0, hash = 0, c = 0; int32_t pal = 0; uintptr_t m = 0;
        if (!rd(off + i * 4ull, r) || !r || !rd(db + r + 0x20, hash) || !rd(db + r + 0x10, m) || !rd(m + 0x14, c) || !rd(m + 0x0C, pal)) return t;
        got.push_back({hash, int(c & 255), int(c >> 8 & 255), int(c >> 16 & 255), pal == -1}); }
    return t = std::move(got);
}
// 1 = the list now holds the chosen colors and did before, 2 = it had to be changed, 0 = not possible
uint32_t nearest_rgb(const int32_t (&c)[3]) {
    uint32_t kind = 0; long best = 1L << 30;
    for (const auto& t : tones()) if (t.plain) { const long e = long(t.r - c[0]) * (t.r - c[0]) + long(t.g - c[1]) * (t.g - c[1]) + long(t.b - c[2]) * (t.b - c[2]); if (e < best) { best = e; kind = t.kind; } }
    return kind;
}
uint32_t nearest(uint32_t item) {   // the plain paint closest to a shop color
    int32_t c[3]{}; return !item || item == ~0u || !inv.call<bool>(h::GET_PURCHASABLE_PAINT_RGB, item, &c[0], &c[1], &c[2]) ? 0 : nearest_rgb(c);
}
template <class V> uint32_t body_kind(const V& v) {   // the plain paint closest to what the body shows: a factory finish shows its flakes, not the paint slot
    if (factory_finish(worn(v, kFinish))) { const auto f = worn(v, kFlakes); for (const auto& x : kFlakeColors) if (x.item == f) return nearest_rgb({x.r, x.g, x.b}); }
    return nearest(worn(v, sc::kSlotPaint1));
}
uint32_t like_kind(uint64_t m) {   // "Same as Body" in the game's list for a whole model: my own car's paint if it is one, else the color the model came with; live.inc then gives each car its own
    const auto v = car(); if (v.valid() && inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) == m) if (const auto k = body_kind(v)) return k;
    const auto o = own_color.find(hawk_of(m) >= 0 ? kTrackhawk : m); return o != own_color.end() ? nearest(o->second) : 0;
}
#include "zonecolors.inc"
#include "finishes.inc"
int fill_zones(uint64_t m) {
    const auto* z = zones_of(m); if (!z) return 1; const bool like = std::find(std::begin(z->kind), std::end(z->kind), kLikeKind) != std::end(z->kind); const uint32_t body = like ? like_kind(m) : 0;
    sc::VehiclePoolSnapshot q; const auto& all = tones(); if (all.empty() || !sc::snapshot_vehicle_pool(q)) return 0;
    for (size_t i = 0; i < q.states.size(); ++i) {
        const auto a = q.storage + i * q.stride; uint8_t type = 0; uintptr_t arch = 0, x = 0, d = 0, table = 0, rows = 0; uint64_t model_now = 0;
        if ((q.states[i] & 0x1FFFFu) != 0x1FFFFu) continue;   // an empty place: what stands there is left over from a car that is gone
        if (!rd(a + 0x30, type) || type != 2 || !rd(a + 0x20, arch) || !rd(arch + 0x60, model_now) || model_now != m) continue;
        uint32_t t[256][3]; uint16_t row[256];
        if (!rd(arch + 0x140, x) || !rd(x + 0x10, d) || !rd(d + 0x188, table) || !rd(d + 0x198, rows) || !rd(table, t) || !rd(rows, row)) return 0;
        for (const auto& e : t) if (e[1] != 0xbbe2b9fdu) return 0;   // not the list we know: leave it alone
        int result = 1;
        for (int k = 0; k < kZones; ++k) if (z->zones >> k & 1) {
            uint32_t kind = z->kind[k] ? z->kind[k] : (1ull << k) == kHawkEdge && z->kind[kHawkAt] ? z->kind[kHawkAt] : grille_start(m, k) ? grille_start(m, k) : t[zone_part(m, k)][0]; if (kind == kLikeKind) kind = body ? body : t[zone_part(m, k)][0]; const uint32_t as_is = kind; kind = coat(kind, fin_of(m, k)).kind; if (!tone_of(kind)) kind = as_is; size_t n = 0; while (n < all.size() && all[n].kind != kind) ++n;
            if (n == all.size()) return 0;
            const auto want = static_cast<uint16_t>(n); if (row[zone_part(m, k)] == want) continue;
            SIZE_T done = 0; if (!WriteProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(rows + 2ull * zone_part(m, k)), &want, 2, &done)) return 0;
            result = 2;
        }
        return result;
    }
    return 0;
}
bool write_whole(const char* name, const std::string& text) {   // a new file that takes the place of the old one: a crash in between loses nothing
    const auto file = dir / (std::string(name) + ".txt"), fresh = dir / (std::string(name) + ".new");
    { std::ofstream f(fresh); f << text; f.flush(); if (!f.good()) { say(std::string(name) + " could not be written"); return false; } }
    std::error_code ec; std::filesystem::rename(fresh, file, ec); if (ec) say(std::string(name) + " could not be written: " + ec.message()); return !ec;
}
std::vector<std::string> other_zones;   // lines of cars that are not in the list right now (taken out, or being built again): they keep their colors
void save_zones() {
    std::ostringstream f; for (const auto& z : zone_sets) { f << std::hex << z.model; for (auto k : z.kind) f << ' ' << k; f << '\n'; } for (const auto& l : other_zones) f << l << '\n';
    write_whole("modded_bodies_colors", f.str());
}
#include "looks.inc"
// Which job takes how long, in the test build. "times <ms>": ticks above it are written down with their jobs; "slowwalk 1": the old way through the car list on top, to compare
#ifdef RCB_TEST
bool slow_walk = false; double times_over = 4; int times_lines = 0;
struct JobTime { const char* name; double now = 0, sum = 0, most = 0; long long n = 0; }; std::vector<JobTime> job_times;
double now_ms() { static const double f = [] { LARGE_INTEGER x; QueryPerformanceFrequency(&x); return 1e3 / double(x.QuadPart); }(); LARGE_INTEGER t; QueryPerformanceCounter(&t); return double(t.QuadPart) * f; }
void add_time(const char* name, double ms) { for (auto& j : job_times) if (!std::strcmp(j.name, name)) { j.now += ms; j.sum += ms; j.most = (std::max)(j.most, ms); ++j.n; return; } job_times.push_back({name, ms, ms, ms, 1}); }
template <class F> void timed(const char* name, F&& f) { const double a = now_ms(); f(); add_time(name, now_ms() - a); }
void old_walk() { sc::VehiclePoolSnapshot q; if (!sc::snapshot_vehicle_pool(q)) return; volatile uint64_t all = 0; for (size_t i = 0; i < q.states.size(); ++i) { const auto a = q.storage + i * q.stride; uint8_t type = 0; uintptr_t arch = 0; uint64_t m = 0; if (rd(a + 0x30, type) && type == 2 && rd(a + 0x20, arch) && rd(arch + 0x60, m)) all = all + m; } }
#else
template <class F> void timed(const char*, F&& f) { f(); }
#endif
#include "live.inc"
// One line per car, fields split by "|":
//   host|<model>|<group>|<name>                                      a car of the game
//   body|<model>|<group>|<rims,sizes>|<zones>|<name>|<one sentence>  a body for the cars of that group
int open_key = VK_F6;
bool lid_row(const std::vector<std::string>& c) {   // lid|<model>|<role>|<joint>|<hinge x,y,z>|<axis x,y,z>|<degrees>|<slide x,y,z>[|<joint of its window>]: a rear door or a sunroof; key|<key code>: the key for them
    if (c.size() == 2 && c[0] == "key") { open_key = std::clamp(std::atoi(c[1].c_str()), 0, 254); return true; }
    if (c.empty() || c[0] != "lid") return false; if (c.size() < 8) return true;
    rcb::lids::Lid l{}; l.model = std::strtoull(c[1].c_str(), nullptr, 16); l.role = c[2] == "sunroof" ? 0 : c[2] == "door_left_rear" ? 1 : c[2] == "door_right_rear" ? 2 : c[2] == "roof" ? 3 : -1; l.bone = std::atoi(c[3].c_str());
    if (l.role < 0 || !l.model || std::sscanf(c[4].c_str(), "%f,%f,%f", l.hinge, l.hinge + 1, l.hinge + 2) != 3 || std::sscanf(c[5].c_str(), "%f,%f,%f", l.axis, l.axis + 1, l.axis + 2) != 3 || std::sscanf(c[7].c_str(), "%f,%f,%f", l.slide, l.slide + 1, l.slide + 2) != 3) return true;
    if (c.size() > 8 && !c[8].empty()) l.pane = std::clamp(std::atoi(c[8].c_str()), -1, 255); l.angle = float(std::atof(c[6].c_str())); if (std::abs(l.angle) <= 180 && rcb::lids::all.size() < 512) rcb::lids::all.push_back(l); return true;
}
bool pane_row(const std::vector<std::string>& c) {   // pane|<model>|<left x,z>|<right x,z>[|<intake up>]: where the front windows sink into their doors, and how much higher a bought intake stands on this engine (matroles.py)
    if (c.empty() || c[0] != "pane") return false; if (c.size() < 4) return true; rcb::lids::Pane p{}; p.model = std::strtoull(c[1].c_str(), nullptr, 16);
    if (!p.model || std::sscanf(c[2].c_str(), "%f,%f", p.low[0], p.low[0] + 1) != 2 || std::sscanf(c[3].c_str(), "%f,%f", p.low[1], p.low[1] + 1) != 2) return true;
    if (const float up = c.size() > 4 ? float(std::atof(c[4].c_str())) : 0.f; up > 0 && up < .6f) { auto& l = rcb::lids::airs; const auto f = std::find_if(l.begin(), l.end(), [&](const auto& x) { return x.model == p.model; }); if (f != l.end()) f->up = up; else if (l.size() < 512) l.push_back({p.model, up}); }
    for (const auto& s : p.low) if (!(std::abs(s[0]) < .5f && s[1] < .1f && s[1] > -1.f)) return true;
    auto& all = rcb::lids::panes; const auto f = std::find_if(all.begin(), all.end(), [&](const auto& x) { return x.model == p.model; }); if (f != all.end()) *f = p; else if (all.size() < 512) all.push_back(p); return true;
}
bool engine_sounds = false;
std::vector<rcb::engine_sound::Pair> sound_pairs() {   // {our model, the first GTA 6 car of its Variants list}
    std::vector<rcb::engine_sound::Pair> r; const auto add = [&](uint64_t m, int g) { for (const auto& b : bodies) if (b.stock && b.group == g) { r.push_back({m, b.model}); return; } };
    for (const auto& b : bodies) if (!b.stock) add(b.model, b.group);
    for (const auto& a : kHawks) for (const auto& b : bodies) if (!b.stock && b.model == a[0]) for (int i = 1; i < kFronts; ++i) add(a[i], b.group);   // the winged logos stand with the model they belong to
    return r;
}
void load_bodies() {
    std::ifstream f(dir / "modded_bodies.txt"); std::string line; std::vector<std::string> groups;
    const auto hex = [](const std::string& t) { try { return t.empty() ? 0ull : std::stoull(t, nullptr, 16); } catch (...) { return 0ull; } };
    while (std::getline(f, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        std::vector<std::string> c; std::istringstream in(line); for (std::string x; std::getline(in, x, '|');) c.push_back(x);
        if (surface_row(c) || finish_row(c) || tough_row(c) || rcb::setup::book.row(c) || rcb::engine_sound::row(c) || glow_row(c) || rim_row(c) || rcb::laser::line(line) || rcb::look_line(line) || look_row(c) || inside_row(c) || lid_row(c) || pane_row(c) || zonecolor_row(c)) continue;
        if (c.size() >= 3 && c[0] == "doors") { if (hex(c[1]) && c[2] == "4" && four_doors.size() < 512) four_doors.push_back(hex(c[1])); continue; }
        if (c.size() >= 3 && c[0] == "color") { own_color[hex(c[1])] = static_cast<uint32_t>(hex(c[2])); continue; }   // color|<model>|<paint>: the color the model came with
        if (c.size() >= 2 && c[0] == "enginesound") { engine_sounds = c[1] == "on"; continue; }   // enginesound|on: our cars sound like the GTA 6 car they belong to
        const bool body = c.size() >= 7 && c[0] == "body", car = c.size() >= 4 && c[0] == "host";
        if ((!body && !car) || !hex(c[1]) || bodies.size() >= 512) continue;
        const auto at = std::find(groups.begin(), groups.end(), c[2]); const int g = static_cast<int>(at - groups.begin());
        if (at == groups.end()) { groups.push_back(c[2]); pages.push_back({"modded_bodies_" + c[2], "Modded Bodies:", "sit in one of these cars first:"}); }
        if (car) { pages[g].title += (pages[g].title.back() == ':' ? " " : ", ") + c[3]; pages[g].sit += (pages[g].sit.back() == ':' ? " " : ", ") + c[3];
            bodies.push_back({hex(c[1]), "Original " + c[3], "The game's own body.", g, true}); continue; }
        bodies.push_back({hex(c[1]), c[5], c[6], g, false});
        Fit w{hex(c[1]), {}}; std::istringstream items(c[3]); int n = 0; for (std::string x; n < 4 && std::getline(items, x, ',');) w.items[n++] = static_cast<uint32_t>(hex(x));
        if (w.items[0]) fits.push_back(w);
        if (const auto z = hex(c[4]) & ((1ull << kZones) - 1)) zone_sets.push_back({hex(c[1]), z, {}});
    }
    std::erase_if(rcb::lids::all, [](const auto& l) { return (l.role == 1 || l.role == 2) && rear_seats(l.model); });   // an old line must not turn a real door's joint
    say(std::to_string(bodies.size()) + " cars in the list");
}
void load_zones() {
    std::ifstream f(dir / "modded_bodies_colors.txt"); std::string line;
    while (std::getline(f, line)) { std::istringstream in(line); uint64_t m = 0; in >> std::hex >> m; if (!m) continue; auto* z = zones_of(m); if (!z) { if (!line.empty() && line.back() == '\r') line.pop_back(); other_zones.push_back(line); continue; }
        for (int i = 0; i < kZones; ++i) { uint32_t v = 0; if (!(in >> v)) break; if (v == kDeadBlack) v = kZonePaints[0].kind;
            // a paint no page offers was "Same as Body" of an older version; only the hawk could get others (menu)
            if (v && v != kLikeKind && !(z->model == kTrackhawk && (i == kHawkAt || 1ull << i == kHawkEdge)) && std::none_of(std::begin(kZonePaints), std::end(kZonePaints), [&](const auto& x) { return x.kind == v; })) v = kLikeKind;
            z->kind[i] = v; } }
}
// Bought upgrades (a fresh car has none): engine, intake, induction, transmission, boost, tint of the lights and the windows. Each family of engines has its own
// parts, so a step that does not fit the new body becomes the same step of its own set.
// The rest is what a wheel kit brings (height is in kSlots): without these a bought kit was gone the next time the game made the car (30 Dec 2026).
constexpr uint32_t kUpgrades[] = {0x1324c9da, 0xba5dedee, 0xda2aa669, 0x03bc4fb4, 0xcf237743, kLights, kTint,
    0x2709d15c /*spacing*/, 0x45331854, 0x7c20a488, 0x22102152 /*camber*/, 0xf75a745a, 0x96c92330, 0x17937b6a /*tyre wall*/, 0xe8cb93ed, 0x892f1b11 /*tread*/, 0xfb87b9b9, 0xfb1f80ff /*handling*/, 0x53c722e4 /*rim offset, front*/, 0x3db98196, 0x9ff02482, 0xfd903eb7 /*two small ones each kit has; the third of them our bodies refuse, see ownbody.hpp*/};
constexpr bool kit_part(uint32_t s) { return s != kLights && s != kTint && std::find(kUpgrades + 7, std::end(kUpgrades), s) != std::end(kUpgrades); }
struct Upgrade { uint32_t slot, item; unsigned step, steps; }; std::vector<Upgrade> upgrades;
namespace carry = rcb::carry;
// everything the car shop sells is either carried to a new car or kept off our cars on purpose (carry.hpp)
constexpr bool carried(uint32_t s) {
    for (const auto x : kSlots) if (x == s) return true; for (const auto x : kUpgrades) if (x == s) return true;
    return carry::extra(s) || rcb::shop::own::hidden(s) || s == 0x8a4a3454 /*race_prep: a kit is a list of parts and never on the car*/ || s == 0xa239ac32 /*plate picture: carry_plate*/;
}
constexpr bool all_carried() { for (const auto s : carry::kSold) if (!carried(s)) return false; return true; }
static_assert(all_carried(), "the shop sells a place that a change of the body would lose");
constexpr bool only_extra() { for (const auto s : carry::kExtra) { for (const auto x : kSlots) if (x == s) return false; for (const auto x : kUpgrades) if (x == s) return false; if (rcb::shop::own::hidden(s)) return false; } return true; }
static_assert(only_extra(), "a place of carry::kExtra has rules of its own already");
carry::Worn extras;   // start(): the parts in carry::kExtra for the new car
carry::Worn extras_on(NativeHandle v) { carry::Worn t; for (const auto s : carry::kExtra) if (const auto i = uint32_t(worn(v, s)); !carry::none(i) && !carry::never_sold(i)) t.push_back({s, i}); return t; }
void put_extras(NativeHandle v) {
    std::string t; for (const auto& [slot, item] : extras) { if (uint32_t(worn(v, slot)) == item) continue;
        if (!rcb::shop::sells(v.lo, v.hi, slot, item)) { t += std::format(" ({:08x} is not for this car)", item); continue; }
        inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, item, false); t += std::format(" {:08x}", item); }
    if (!t.empty()) say("parts kept:" + t);
}
bool shop_visit = false;   // a page of ours was open in the shop and what was bought is not yet worked through (shop_tick): the car may still wear the parts that stand in for our rows
// A stolen car carries a tracker, a car of your own does not. A fresh car always has one, and with it the shop would treat your car as stolen: so the new body gets what the old one had.
constexpr uint32_t kTracker = 0x8c570222; uint32_t tracker = 0; bool tracker_known = false, untracked = false;
void note_upgrades(NativeHandle v, bool ours) {   // ours: it wears one of our bodies (a game car's own tread and handling stay with it)
    upgrades.clear(); uint32_t all[32]{}; tracker = worn(v, kTracker); tracker_known = true;
    for (const auto s : kUpgrades) { const uint32_t w = worn(v, s); if (!w || w == ~0u) continue; if (kit_part(s)) { if (ours) upgrades.push_back({s, w, 0, 1}); continue; }
        const unsigned n = rcb::shop::parts_for(v.lo, v.hi, s, all); for (unsigned i = 0; i < n; ++i) if (all[i] == w) upgrades.push_back({s, w, i, n}); }
}
void put_upgrades(NativeHandle v, bool ours) {
    uint32_t all[32]{}; std::string t;
    for (const auto& u : upgrades) { if (const auto* no = rcb::shop::own::hidden(u.slot); ours && no && no->kind == 'P') continue; if (kit_part(u.slot)) { inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, u.item, false); t += std::format(" {:08x}", u.item); continue; } const unsigned n = rcb::shop::parts_for(v.lo, v.hi, u.slot, all); if (!n) continue;   // the blower stays with the game's bodies
        uint32_t item = all[u.steps > 1 ? (u.step * (n - 1) + (u.steps - 1) / 2) / (u.steps - 1) : n - 1];
        for (unsigned i = 0; i < n; ++i) if (all[i] == u.item) item = u.item;
        inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, item, false); t += std::format(" {:08x}>{:08x}", u.item, item); }
    if (const uint32_t now = worn(v, kTracker); tracker_known && now != tracker) {
        if (tracker && tracker != ~0u) inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, tracker, false); else if (now && now != ~0u) inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, now);
        t += std::format(" tracker {:08x}>{:08x}", now, tracker); }
    tracker_known = false;
    if (!t.empty()) say("upgrades kept:" + t);
}
int back_tries = 0;   // see out_of_back
struct Kept; void start(uint64_t m, bool replace, bool refresh = false, NativeHandle of = {}, const Kept* look = nullptr);
extern bool preview_on; extern NativeHandle picked_car;
uintptr_t car_record(uintptr_t game, uint64_t model);
void air_right(NativeHandle v, uint64_t m, bool sitting);   // below
#include "kept.inc"
#include "rims.inc"
void start(uint64_t m, bool replace, bool refresh, NativeHandle of, const Kept* look) {   // of: another car than the one I sit in; look: what it wore before
    if (swapping) return say("busy");
    if (!sc::vehicle_spawner_ready()) return say("spawner not ready");
    const auto p = player(); const auto v = of.valid() ? of : car();
    if (!p.valid()) return say("no player");
    if (!inv.call<bool>(h::IS_MODEL_VALID, m)) return say("this body is not installed");
    old_car = {}; std::fill(std::begin(paint), std::end(paint), 0u);
    if (replace) {
        if (!v.valid()) return say("sit in the car first");
        const auto now = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v);
        const int have = family_of(now), want = family_of(m);
        if (want < 0) return say("not one of our bodies");
        if (have != want) return say(pages[want].sit);
        if (now == m && !refresh) return say("this body is already on");
        if (inv.call<float>(h::GET_ENTITY_SPEED, v) > 1.f) return say("stop the car first");
        old_car = v; back_tries = 0;
        for (size_t i = 0; i < (one_shape(now, m) ? std::size(kSlots) : kLooks); ++i) { paint[i] = worn(v, kSlots[i]);
            if (!one_shape(now, m) && !is_paint_slot(i) && is_stock(now) && !known_host(now)) paint[i] = 0;   // a car whose factory parts are not known: only its paint comes along
            if (!one_shape(now, m) && !is_paint_slot(i) && !(i == 5 && !is_stock(now)) && std::find(std::begin(kFactory), std::end(kFactory), paint[i]) != std::end(kFactory)) paint[i] = 0; }
        if (!one_shape(now, m) && (is_stock(now) || paint[5] == own_rims(now) || usual_here(now, paint[5]))) paint[5] = paint[6] = paint[7] = 0;   // rims (kRims, rear, front) travel only when the player picked them on one of our bodies
        if (!is_stock(now) && is_stock(m) && paint[2] == 0xe38d81adu) paint[2] = 0;   // the '77 Phoenix's own stripes: every body of ours wears them unseen, on the game's car they show (27 Dec 2026)
        if (!one_shape(now, m) && (hawk_of(now) >= 0 || hawk_of(m) >= 0)) paint[2] = 0;   // this slot colors the hawk: on other cars it is something else
        if (!one_shape(now, m)) { const bool flakes = paint[20] && paint[20] != ~0u;   // paint[3] is kFinish, paint[20] kFlakes; without known flakes the plain finish shows the right color
            if (!paint[3] || paint[3] == ~0u || (factory_finish(paint[3]) && !flakes)) paint[3] = kPlainFinish; }
        if (const auto c = own_color.find(m); !one_shape(now, m) && c != own_color.end()) { paint[0] = c->second; paint[3] = kPlainFinish; for (const size_t i : {size_t{20}, size_t{21}}) paint[i] = 0; }   // a new body comes in the color of its model; after that it can be painted
    }
    if (replace) { const auto before = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v); note_upgrades(v, !is_stock(before) && one_shape(before, m)); extras = extras_on(v); } else upgrades.clear(), extras.clear();
    std::erase_if(upgrades, [](const Upgrade& u) { return carry::never_sold(u.item); });
    const auto was = replace ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; kept_before(replace ? v : NativeHandle{}, was, m, look);
    if (replace && !look && !is_stock(was) && m == moving_base && !moving_first.empty()) if (const auto c = own_color.find(was); c != own_color.end() && paint[0] == c->second && (paint[3] == kPlainFinish || factory_finish(paint[3])))
        for (size_t i = 0; i < std::size(kSlots); ++i) if (is_paint_slot(i)) paint[i] = 0;   // our body was never painted: the game's car gets its own color back with its parts
    const auto from = replace ? v : p;
    pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, from, true);
    heading = inv.call<float>(h::GET_ENTITY_HEADING, from);
    if (!replace) { pos.x -= std::sin(heading) * 6.f; pos.y += std::cos(heading) * 6.f; pos.z += .5f; }
    model = m; swapping = true; submitted = untracked = false; spent = wait = 0; seen = {};
    inv.call<void>(h::REQUEST_MODEL, m);
}
// The shop's script makes its list of pages and parts once for each car ID and keeps it as long as it runs: until the car is about 25 m away. A registered car keeps its ID when it changes its body (kept_after), so whoever drove
// straight back in saw the pages of the car before, and a page that does not fit the new body closed the game (larp.exe+3de6d94, 29 Dec 2026, a registered Gresley XT that became the Trackhawk). So the old script ends after a change of the
// body; the shop starts a new one within a second, as it does whenever a car comes near. Only outside and with the normal camera on: never in the middle of a visit or of its last scene (IS_PLAYER_CONTROL_ON is no help, it said no while the player drove).
double anew_wait = -1;   // below 0 = nothing to do
void shop_anew(double dt) {
    if (anew_wait < 0 || (anew_wait -= dt) > 0) return; anew_wait = .1;
#ifdef RCB_TEST
    { static std::string was; const auto c = car(); int threads = 0, shops = 0; inv.call<void>(0x232797B2C6C7D147ULL); for (int i = 0; i < 200; ++i) { const auto id = inv.call<int32_t>(0x817C8283C31C04E9ULL); if (!id) break; ++threads; shops += rcb::shop::script_name(uint32_t(id)) == rcb::shop::shop_script; }
      const auto s = std::format("anew: checks {} swapping {} interior {} camera {} threads {} shops {}", rcb::shop::scripts_ok.load(), swapping, c.valid() ? inv.call<int32_t>(0xA89B909E4BE89767ULL, c) : -9, inv.call<bool>(0xB7CB1BED799F158EULL), threads, shops); if (s != was) say(was = s); }
#endif
    if (!rcb::shop::scripts_ok) { anew_wait = -1; return; }
    if (swapping) return; const auto v = car(); if (v.valid() && inv.call<int32_t>(0xA89B909E4BE89767ULL, v) > 0) return;   // GET_INTERIOR_FROM_ENTITY
    if (!inv.call<bool>(0xB7CB1BED799F158EULL)) return;   // IS_GAMEPLAY_CAM_RENDERING
    std::vector<int32_t> old; inv.call<void>(0x232797B2C6C7D147ULL);   // SCRIPT_THREAD_ITERATOR_RESET, then _GET_NEXT_THREAD_ID
    for (int i = 0; i < 200; ++i) { const auto id = inv.call<int32_t>(0x817C8283C31C04E9ULL); if (!id) break; if (rcb::shop::script_name(uint32_t(id)) == rcb::shop::shop_script) old.push_back(id); }
    for (const auto id : old) inv.call<void>(0xBF15E5AD7812AD51ULL, id);   // TERMINATE_THREAD
    anew_wait = -1; if (!old.empty()) say("the shop looks at this car anew");
}
void step(double dt) {
    spent += dt; wait -= dt;
    if (spent > 20) return stop("the new body did not load; your car is back", true);
    if (wait > 0) return;
    wait = .1;
    if (!submitted) {
        if (!inv.call<bool>(h::HAS_MODEL_LOADED, model)) return;
        if (!rear_seats(model) && exists(old_car) && someone_behind(old_car) && back_tries < 12) { if (const int n = out_of_back(old_car, back_tries >= 4); !back_tries++) say(std::format("{} in the back got out: this body has two seats", n)); return; }   // looked at again in a tenth of a second
        if (!sc::snapshot_vehicle_pool(before)) return stop("vehicle list not readable", true);
        if (exists(old_car) && same(old_car, car())) note_riders(old_car);
        hide_old(true);
        uint32_t id = ~0u; int status = -1;
        if (sc::submit_vehicle_create(model, pos, heading, id, status)) submitted = true;
        else if (status != 1) stop("the game refused the car, status " + std::to_string(status), true);
        return;
    }
    NativeHandle made{};
    int n = sc::find_spawned_vehicle(inv, before, model, pos, made);
    // 0 = still being made: only wait. Never GET_CLOSEST_VEHICLE: it reads the seats of every car of that model
    // without a check and closes the game on a half-made one (game +0x4AAD563, 2026-12-25).
    if (n == 0) return;
    if (n == 1 && !same(made, seen)) { seen = made; wait = tune.seat; return; }   // found: a moment to finish, then the same car again
    if (n != 1) return stop("could not find the new car, code " + std::to_string(n), true);
    if (tracker_known && (!tracker || tracker == ~0u) && !untracked) { untracked = true; if (rcb::owned::untrack(inv, made)) { wait = .15; return; } }   // a new car comes with a tracker: with the player already in it the shop said for a moment that it does not take cars with trackers (28 Dec 2026)
    inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, made, true, true);
    sc::unlock_and_clear_hotwire(inv, made);
    fit(made, model, paint[5] != ~0u ? paint[5] : 0);
    if (is_stock(model) && old_car.valid() && model == moving_base && put_first(made, moving_first, true)) first_check = {made, moving_first, 3, .7};
    for (auto item : paint) if (item && item != ~0u) inv.call<void>(h::SET_VEHICLE_MOD_ADD, made, item, false);
    put_upgrades(made, !is_stock(model)); put_extras(made); rims_made(made, model, paint[5]);
    const bool sat = old_car.valid() && same(old_car, car());   // a car that was brought to the player is changed where it stands
    const auto was_car = old_car; kept_after(made, old_car, model);
    if (sat) {
        inv.call<void>(h::TASK_WARP_PED_INTO_VEHICLE, player(), made, int32_t{-1});
        for (int i = 1; i < (rear_seats(model) ? 4 : 2); ++i) if (exists(riders[i].who)) { inv.call<void>(h::TASK_WARP_PED_INTO_VEHICLE, riders[i].who, made, int32_t{i - 1}); say(i == 1 ? "the passenger comes along" : "someone in the back comes along"); }
        riders_left = 3; riders_wait = 0; }
    if (old_car.valid()) {
        inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, old_car, true, true);
        doomed = old_car; doom = tune.doom;   // after the player has moved over
    }
    if (picked_car.valid() && same(picked_car, was_car)) picked_car = made;   // the rest of what was bought goes to the new body
    last = made; const auto m = model;
    stop("done after " + std::to_string(spent) + " s", false); if (was_car.valid()) anew_wait = .3;
    const int filled = fill_zones(m); if (filled == 0) say("grille and logo colors not possible here");
    again = filled == 2 && sat && tune.remake && live_state != 1;   // first car of this model: its list was still as built
}
#ifdef RCB_TEST
int spin_left = 0;
#endif
void repaint(int i);
void relivery(int i);
void rezone(uint64_t which, int i);
void refront(int i);
std::string show(vise::Vec3 v) { std::ostringstream o; o.precision(4); o << v.x << ' ' << v.y << ' ' << v.z; return o.str(); }
extern rcb::LampTune lamp; extern long long lamp_ticks, lamp_sets; extern int lamp_last;
// ---- our pages in the game's car mod shops ("Pro Builds") ----
namespace shop = rcb::shop;
enum PageId { kPgVariant, kPgLivery, kPgLvMain, kPgLvEdge, kPgLvAlt1, kPgLvAlt2, kPgLvAlt3, kPgShape, kPgMain, kPgRear, kPgEdge, kPgAlt1, kPgAlt2, kPgGrille, kPgSquare1, kPgSquare7 = kPgSquare1 + 6, kPgHead, kPgOne, kPgTail, kPgGlassF, kPgGlassR, kPgSeats, kPgDash, kPgTrim, kPgLaser, kPgLaserColor, kPgLaserClear, kPgFrontTint, kPgRims, kPgRimColor, kPgMesh, kPgPipe,
    kPgRearEdge, kPgRearAlt1, kPgRearAlt2, kPgCurated, kPgLvMainMat, kPgLvEdgeMat, kPgLvAltMat, kPgFrontMat, kPgFrontEdgeMat, kPgRearMat, kPgRearEdgeMat, kPgGrilleMat, kPgRimMat, kPgMeshMat, kPgPipeMat, kPgSeatMat, kPgDashMat, kPgTrimMat,
    kPgZone1, kPgZone8 = kPgZone1 + kNamedPages - 1, kPgZoneMat1, kPgZoneMat8 = kPgZoneMat1 + kNamedPages - 1,
    kPgSetup1, kPgSetupLast = kPgSetup1 + rcb::setup::kN - 1, kPgCount };   // new pages only at the end: from kPgHead to kPgRims the numbers are what is saved (LookId); a new page of that kind needs a table of its own there (place_in). The order on screen is kOrder
struct PageInfo { const char* name; const char* hint; int camera; uint64_t zones; uint64_t mat = 0; };   // camera: 0 whole car, 1 front, 2 back; zones: the pieces a color page colors; mat: the pieces a "Material" page gives their finish
constexpr const char* kSoon = "Counts for every car of this kind.";
constexpr const char* kNow = "Counts for every car of this kind.";
constexpr const char* kSquare = "Seen from the front, square 1 is on the left.";
constexpr const char* kMat = "The color stays, only its surface changes.";
constexpr const char* kSurfaceHint = "A finish for the paint, or carbon and other materials in its place.";
constexpr PageInfo kPageInfo[kPgCount] = {{"Variants", "The car gets this body as soon as you drive out of the shop. Whoever sits in the back gets out.", 0, 0},
    {"Custom Livery", kSoon, 0, 0}, {"Custom Livery Main Color", kSoon, 2, 1u << 21 | kHawk}, {"Custom Livery Outline Color", kSoon, 2, 1u << 22 | kHawkEdge}, {"Custom Livery Alternate Color 1", kSoon, 2, 1u << 23}, {"Custom Livery Alternate Color 2", kSoon, 2, 1u << 24}, {"Custom Livery Alternate Color 3", kSoon, 2, 1u << 25},
    {"Custom Brand Logo", kSoon, 1, 0}, {"Front Logo Main Color", "Only the logo at the front.", 1, kFront}, {"Rear Logo Main Color", "Only the logo at the back.", 2, kRear},
    {"Front Logo Outline Color", "Only the logo at the front.", 1, kFrontEdge}, {"Front Logo Alternate Color 1", "Only the logo at the front.", 1, 1u << 19}, {"Front Logo Alternate Color 2", "Only the logo at the front.", 1, 1u << 26}, {"Grille Color", kSoon, 1, kGrille},
    {"Headlight Grille Outline 1", kSquare, 1, 1u << 6}, {"Headlight Grille Outline 2", kSquare, 1, 1u << 5}, {"Headlight Grille Outline 3", kSquare, 1, 1u << 4}, {"Headlight Grille Outline 4", kSquare, 1, 1u << 3}, {"Headlight Grille Outline 5", kSquare, 1, 1u << 2}, {"Headlight Grille Outline 6", kSquare, 1, 1u << 1}, {"Headlight Grille Outline 7", kSquare, 1, 1u},
    {"Headlight Color", kNow, 1, 0}, {"Single Headlight", kNow, 1, 0}, {"Rear Light Tint", kNow, 2, 0}, {"Front Glass and Door Tint", kNow, 1, 0}, {"Rear Glass Tint", kNow, 2, 0}, {"Seat Color", kNow, 1, 0}, {"Dashboard Color", kNow, 1, 0}, {"Interior Trim Color", kNow, 1, 0},
    {"Laser Eye", "Shines while the high beam is on. That headlight goes dark then.", 1, 0}, {"Laser Color", kNow, 1, 0}, {"Laser Transparency", "How much you see through the beam.", 1, 0}, {"Front Light Tint", kNow, 1, 0},
    {"Rims", "A rim from Rim Style takes the place of the original ones. Complete when you drive out of the shop.", 1, 0}, {"Rim Color", "Colors the original rims, front and rear. Counts for every car of this kind.", 1, kRim},
    {"Front Bumper Grille Color", "The mesh in the front bumper. Counts for every car of this kind.", 1, kMesh}, {"Exhaust Color", "The exhaust tips. Counts for every car of this kind.", 2, kPipe},
    {"Rear Logo Outline Color", "Only the logo at the back.", 2, kRearEdge}, {"Rear Logo Alternate Color 1", "Only the logo at the back.", 2, 1u << 20}, {"Rear Logo Alternate Color 2", "Only the logo at the back.", 2, 1u << 27},
    {"Curated Liveries", "A livery with its colors. The color pages change it afterwards.", 1, 0},
    {"Custom Livery Main Material", kMat, 2, 0, 1u << 21 | kHawk}, {"Custom Livery Outline Material", kMat, 2, 0, 1u << 22 | kHawkEdge}, {"Custom Livery Alternate Material", kMat, 2, 0, 7u << 23},
    {"Front Logo Material", kMat, 1, 0, kFront | 1u << 19 | 1u << 26}, {"Front Logo Outline Material", kMat, 1, 0, kFrontEdge}, {"Rear Logo Material", kMat, 2, 0, kRear | 1u << 20 | 1u << 27}, {"Rear Logo Outline Material", kMat, 2, 0, kRearEdge},
    {"Grille Material", kMat, 1, 0, kGrille}, {"Rim Material", kMat, 1, 0, kRim}, {"Front Bumper Grille Material", kMat, 1, 0, kMesh}, {"Exhaust Material", kMat, 2, 0, kPipe},
    {"Seat Material", kMat, 1, 0}, {"Dashboard Material", kMat, 1, 0}, {"Interior Trim Material", kMat, 1, 0},
    // the named zones: their names and zone bits come from the car (zonecolors.inc)
    {"Part 1 Color", kNow, 1, 0}, {"Part 2 Color", kNow, 1, 0}, {"Part 3 Color", kNow, 1, 0}, {"Part 4 Color", kNow, 1, 0}, {"Part 5 Color", kNow, 1, 0}, {"Part 6 Color", kNow, 1, 0}, {"Part 7 Color", kNow, 1, 0}, {"Part 8 Color", kNow, 1, 0},
    {"Part 1 Material", kSurfaceHint, 1, 0}, {"Part 2 Material", kSurfaceHint, 1, 0}, {"Part 3 Material", kSurfaceHint, 1, 0}, {"Part 4 Material", kSurfaceHint, 1, 0}, {"Part 5 Material", kSurfaceHint, 1, 0}, {"Part 6 Material", kSurfaceHint, 1, 0}, {"Part 7 Material", kSurfaceHint, 1, 0}, {"Part 8 Material", kSurfaceHint, 1, 0},
#define SETUP_PAGE(i) {rcb::setup::kItems[i].name, rcb::setup::kItems[i].hint, rcb::setup::kItems[i].camera, 0}
    SETUP_PAGE(0), SETUP_PAGE(1), SETUP_PAGE(2), SETUP_PAGE(3), SETUP_PAGE(4), SETUP_PAGE(5), SETUP_PAGE(6), SETUP_PAGE(7), SETUP_PAGE(8), SETUP_PAGE(9), SETUP_PAGE(10), SETUP_PAGE(11), SETUP_PAGE(12), SETUP_PAGE(13), SETUP_PAGE(14), SETUP_PAGE(15), SETUP_PAGE(16)};   // setup.hpp
static_assert(rcb::setup::kN == 17, "a page for each item, here and in kOrder");
#define SETUP_ORDER(i) PageId(kPgSetup1 + rcb::setup::i)
// the order of our tiles in the shop: a color and its material next to each other
constexpr PageId kOrder[] = {kPgVariant,
    SETUP_ORDER(kHeightF), SETUP_ORDER(kHeightR), SETUP_ORDER(kTiltF), SETUP_ORDER(kTiltR), SETUP_ORDER(kTrackF), SETUP_ORDER(kTrackR), SETUP_ORDER(kSound), SETUP_ORDER(kPower), SETUP_ORDER(kSpeed), SETUP_ORDER(kGrip),
    kPgZone1, kPgZoneMat1, PageId(kPgZone1 + 1), PageId(kPgZoneMat1 + 1), PageId(kPgZone1 + 2), PageId(kPgZoneMat1 + 2), PageId(kPgZone1 + 3), PageId(kPgZoneMat1 + 3),
    PageId(kPgZone1 + 4), PageId(kPgZoneMat1 + 4), PageId(kPgZone1 + 5), PageId(kPgZoneMat1 + 5), PageId(kPgZone1 + 6), PageId(kPgZoneMat1 + 6), kPgZone8, kPgZoneMat8,
    kPgCurated, kPgLivery, kPgLvMain, kPgLvMainMat, kPgLvEdge, kPgLvEdgeMat, kPgLvAlt1, kPgLvAlt2, kPgLvAlt3, kPgLvAltMat, kPgShape, kPgMain, kPgAlt1, kPgAlt2, kPgFrontMat, kPgEdge, kPgFrontEdgeMat,
    kPgRear, kPgRearAlt1, kPgRearAlt2, kPgRearMat, kPgRearEdge, kPgRearEdgeMat, kPgMesh, kPgMeshMat, kPgGrille, kPgGrilleMat, kPgSquare1, PageId(kPgSquare1 + 1), PageId(kPgSquare1 + 2), PageId(kPgSquare1 + 3), PageId(kPgSquare1 + 4), PageId(kPgSquare1 + 5), kPgSquare7,
    kPgHead, SETUP_ORDER(kGlow), kPgOne, kPgFrontTint, kPgTail, kPgGlassF, kPgGlassR, kPgSeats, kPgSeatMat, kPgDash, kPgDashMat, kPgTrim, kPgTrimMat, kPgLaser, kPgLaserColor, kPgLaserClear, kPgRims, kPgRimColor, kPgRimMat, kPgPipe, kPgPipeMat,
    SETUP_ORDER(kBody), SETUP_ORDER(kEngine), SETUP_ORDER(kDoors), SETUP_ORDER(kWheels), SETUP_ORDER(kTyres), SETUP_ORDER(kLamps)};
static_assert(std::size(kOrder) == kPgCount && [] { bool once[kPgCount]{}; for (const auto p : kOrder) { if (once[p]) return false; once[p] = true; } return true; }(), "kOrder holds every page once");
constexpr bool zone_color_page(int p) { return p >= kPgZone1 && p <= kPgZone8; }
constexpr bool zone_mat_page(int p) { return p >= kPgZoneMat1 && p <= kPgZoneMat8; }
const ZoneName* named_zone(uint64_t m, int slot) {   // the slot-th of the car's named zones, in the order of the bits; nullptr = it has fewer
    const auto* z = zones_of(m); if (!z) return nullptr;
    for (int bit = kNamedBit; bit < kNamedBit + kNamedBits; ++bit) if (z->zones >> bit & 1) for (const auto& n : zone_names) if (n.bit == bit && finish_key(n.model) == finish_key(m)) { if (!slot--) return &n; break; }
    return nullptr;
}
uint64_t page_zones(uint64_t m, int p) { if (!zone_color_page(p)) return kPageInfo[p].zones; const auto* n = named_zone(m, p - kPgZone1); return n ? 1ull << n->bit : 0; }
uint64_t page_mat(uint64_t m, int p) { if (!zone_mat_page(p)) return kPageInfo[p].mat; const auto* n = named_zone(m, p - kPgZoneMat1); return n ? 1ull << n->bit : 0; }
constexpr bool outline_page(int p) { return p == kPgLvEdge || p == kPgEdge || p == kPgRearEdge; }   // these have "No Outline"
bool squares(uint64_t zones) { return (zones & kGrille) & ((zones & kGrille) - 1); }   // seven outlines between the headlights (Jeep); other cars have one main grille
const char* page_name(int p);
static_assert(kPgCount <= shop::kP && kPgFrontTint - kPgHead == kFrontTint && kPgRims - kPgHead == kRimPick && kPgRims - kPgHead + 1 == kLooksN);
struct RowInfo { std::string text; int value; }; std::vector<RowInfo> shop_page[kPgCount];   // the rows of each page for the car I sit in; "Variants": value = number in bodies
int shop_state = 0;       // 0 not tried, 1 in, -1 not possible here
double shop_wait = 0, out_for = 0, pick_wait = 0; uint64_t shop_model = 0; int picked_row = -1, test_page = 0; NativeHandle picked_car{};   // picked_car: what was bought belongs to this one
struct Job { int page, value; uint32_t at = 0; }; std::vector<Job> jobs;   // what was bought in the shop, done after the body
constexpr uint32_t kOldSlots[] = {kLights, kTint, kFrontWindow, kRearWindow}; uint32_t old_part[std::size(kOldSlots)]{};   // what the car had in the places the stand-ins use
#include "setup.inc"
std::map<uint32_t, std::string> own_words;   // what the borrowed texts say in the game
bool names_ok = true; unsigned words_used = 0;
// Own texts (29 Dec 2026): numbers of our own (shop::kOwn) get their words from VISE::_TEXT_SET. It keeps a copy of each text for the whole session, also when a game is loaded. Limits: 255 bytes, no control characters, 512 numbers.
// Each call writes a line into vise.log, so only words that changed are sent, a few at a time and never longer than 1.5 ms.
constexpr uint64_t kTextOwn = 0x5649534554585354ULL, kTextIs = 0x8BA6C1B45C849525ULL;   // VISE::_TEXT_SET (hash, words) -> 1 = set; HUD::DOES_TEXT_LABEL_EXIST (hash) -> bool
struct Text { std::string words; bool in = false; }; std::map<uint32_t, Text> own_texts; bool texts_in = true; int texts_bad = 0; uint64_t way_since = 0, named_model = 0; bool way_proven = false;
bool put_text(uint32_t label, const std::string& words) { return inv.call<int32_t>(kTextOwn, uint64_t{label}, words.c_str()) == 1; }
Text& want_text(uint32_t label, const char* words) {
    std::string w; for (; *words; ++words) w += static_cast<uint8_t>(*words) < 32 || *words == 127 ? ' ' : *words; if (w.size() > 255) { size_t n = 255; while (n && (static_cast<uint8_t>(w[n]) & 0xC0) == 0x80) --n; w.resize(n); } if (w.empty()) w = " ";
    auto& t = own_texts[label]; if (t.words != w) { t = {std::move(w), false}; texts_in = false; } return t;
}
void send_texts(int most) {
    if (texts_in || shop::text_way != 1) return; const auto start = std::chrono::steady_clock::now(); static int told = 0;
    for (auto& [label, t] : own_texts) { if (t.in) continue; if (!most-- || std::chrono::steady_clock::now() - start > std::chrono::microseconds(1500)) return; if (!put_text(label, t.words)) { ++texts_bad; return; } t.in = true; texts_bad = 0; }
    texts_in = true; if (++told <= 60) say(std::format("own texts: {} set", own_texts.size()));
}
void send_again() { for (auto& [label, t] : own_texts) t.in = false; texts_in = own_texts.empty(); }
int text_way_now() {   // the one place that decides: 1 own texts, -1 borrowed ones as before, 0 not known yet (then there are no pages and no car names for a moment)
    const auto done = [](int way, const std::string& why) { shop::text_way = way; texts_bad = 0; named_model = 0; own_texts.clear(); texts_in = true; if (way < 0) names_ok = false; say(std::string(way > 0 ? "texts: our own (" : "texts: borrowed from the game (") + why + ")"); return way; };
    if (shop::text_way == 1 && texts_bad >= 20 && !shop::indoors) return done(-1, "VISE::_TEXT_SET says no by now"); if (shop::text_way) return shop::text_way;
    const auto now = GetTickCount64(); if (!way_since) way_since = now; const auto tried = now - way_since; const uint32_t first = shop::kOwn.at[0];
    if (!way_proven) { vise::NativeCall nc{}; nc.push_u64(first); nc.push_u64(reinterpret_cast<uintptr_t>("RealCarBodies")); const auto r = vise::Host(host).invoke_native(kTextOwn, nc); const bool set = r == VISE_OK && nc.return_i32() == 1;
        if (!set || !inv.call<bool>(kTextIs, first)) return tried < 5000 ? 0 : done(-1, set ? "the game does not see the text of VISE::_TEXT_SET" : std::format("no VISE::_TEXT_SET, answer {}", int(r))); way_proven = true; }
    const auto has = [](uint32_t label) { char t[128]{}; inv.call<int32_t>(shop::kTextGet, label, static_cast<char*>(t), int32_t{127}); return t[0] != 0; };
    // Our numbers can only be compared once the game's own texts are there. Asked are the two that carry a car's name: they come with the world. Not kWords[1]: the texts of the shops are loaded only near a shop, so on the street that waited for the limit (29 Dec 2026).
    const char* const why = has(kWords[shop::kWordN - 1]) || has(kWords[shop::kWordN - 2]) ? "the game's texts are there" : inv.call<bool>(0xBF3072E0CFFAE89EULL, int32_t{0}) /* IS_PLAYER_CONTROL_ON */ ? "the world is there" : tried >= 60000 ? "waited long enough" : nullptr; if (!why) return 0;
    for (unsigned i = 1; i < shop::kOwnN; ++i) if (has(shop::kOwn.at[i])) return done(-1, std::format("the game has a text with our number {}", i));
    return done(1, std::format("VISE::_TEXT_SET, {} ms after the first try, {}", tried, why));
}
const char* page_name(int p) { if (zone_color_page(p) || zone_mat_page(p)) { static std::string name[2 * kNamedPages]; const bool mat = zone_mat_page(p); const int slot = p - (mat ? kPgZoneMat1 : kPgZone1); auto& t = name[slot + (mat ? kNamedPages : 0)]; const auto* n = named_zone(shop_model, slot); if (n) { std::string base = n->name; if (base.size() > 6 && !_stricmp(base.c_str() + base.size() - 6, " Color")) base.resize(base.size() - 6); t = base + (mat ? " Material" : " Color"); } else t = kPageInfo[p].name; return t.c_str(); }   // "Secondary Color" -> pages "Secondary Color", "Secondary Material"
    const auto* z = p == kPgGrille || p == kPgGrilleMat ? zones_of(shop_model) : nullptr; return z && squares(z->zones) ? p == kPgGrille ? "Headlight Grille Outline, All" : "Headlight Grille Outline Material" : kPageInfo[p].name; }
void shop_names() {   // our words into the borrowed texts; the game has its texts only some time after the start, so this is tried again until it works
    const bool own = shop::text_way == 1; bool ok = true; const auto set = [&](uint32_t label, const char* words) { if (own) { want_text(label, words); return; }
        if (!own_words.count(label)) { char t[128]{}; inv.call<int32_t>(shop::kTextGet, label, static_cast<char*>(t), int32_t{127}); own_words[label] = t; }
        ok &= inv.call<bool>(shop::kTextSet, label, words); };
    for (unsigned p = 1; p < kPgCount; ++p) set(shop::tile_of(p), page_name(int(p)));
    for (unsigned p = 0; p < kPgCount; ++p) if (!shop_page[p].empty()) { const auto& q = shop::pages[p]; set(q.label[shop::kRows], kPageInfo[p].hint); for (size_t r = 0; r < shop_page[p].size(); ++r) set(q.label[r], shop_page[p][r].text.c_str()); }
    if (own) { names_ok = true; return; }   // send_texts() does the rest
    if (ok != names_ok) { names_ok = ok; say(ok ? "names of the rows set" : "names of the rows not set yet"); }
}
// The make and the name of the car I sit in, for the shop's info box. Each model of the game carries the numbers of these two texts, but for added cars the game has no such texts (they lie in vehicles.lang
// next to the cars, startup.env names it). So our models get the numbers of two texts the game does have, and those say what the car in front of the player is called.
bool ours_as_name(uint32_t name, uint32_t make) { constexpr unsigned a = shop::kWordN - 1, b = shop::kWordN - 2; return (name == kWords[a] && make == kWords[b]) || (name == shop::kOwn.at[a] && make == shop::kOwn.at[b]); }
// The shop's info box reads the two numbers from the car's record in the game's list of all models (found in _GET_VEHICLE_MAKE_NAME_HASH_FROM_MODEL, game+0x4AAB990: entry +0x20 model, +0x10 record; record +0xB0 name, +0xB4 make).
uintptr_t car_record(uintptr_t game, uint64_t model) {
    static const unsigned char kList[] = {0x56, 0x57, 0x48, 0x83, 0xec, 0x28, 0x4c, 0x8b, 0x05, 0x93, 0x75, 0xe7, 0x05, 0x4d, 0x85, 0xc0}; static int ok = -1; if (ok < 0) ok = rcb::same_bytes(game + 0x4AAB990, kList, sizeof kList); if (ok != 1) return 0;
    const auto all = rcb::at<uintptr_t>(game + 0xA922F30), base = rcb::at<uintptr_t>(game + 0xAB83EC0); if (!all) return 0; const auto n = rcb::at<uint32_t>(all + 0x14); const auto rows = rcb::at<uintptr_t>(all + 0x18); if (!rows || n > 20000) return 0;
    for (uint32_t i = 0; i < n; ++i) { const auto k = rcb::at<uint32_t>(rows + 4ull * i); if (k && rcb::at<uint64_t>(base + k + 0x20) == model) return rcb::at<uint8_t>(base + k + 0x19) == 1 ? rcb::at<uintptr_t>(base + k + 0x10) : 0; }
    return 0;
}
void car_names(double dt) {
    static std::map<uint32_t, std::string> list; static bool read = false; static double wait = 2; uint64_t& last = named_model; static std::map<uint64_t, std::pair<uint32_t, uint32_t>> own;
    if ((wait -= dt) > 0) return; wait = .3; const int way = text_way_now(); if (!way) return; const uint32_t kCarName = shop::word_of(shop::kWordN - 1), kCarMake = shop::word_of(shop::kWordN - 2);
    if (!read) { read = true; std::ifstream e(dir.parent_path() / "car-bodies/startup.env"); std::string l, f; while (std::getline(e, l)) if (l.starts_with("VISE_VEHICLE_LABELS=")) f = l.substr(20);
        while (!f.empty() && (f.back() == '\r' || f.back() == ' ')) f.pop_back();
        std::ifstream n(std::filesystem::path(std::u8string(f.begin(), f.end())));
        while (std::getline(n, l)) if (const auto t = l.find('\t'); t != std::string::npos) { if (l.back() == '\r') l.pop_back(); list[natives::joaat32(l.substr(0, t).c_str())] = l.substr(t + 1); }
        say(std::format("names of the cars: {} texts", list.size())); }
    const auto v = car(); if (list.empty() || !v.valid()) return; const auto model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v); static const auto game = scarlett::game_image_base();
    if (const auto r = car_record(game, model); r && ((list.count(rcb::at<uint32_t>(r + 0xB0)) && list.count(rcb::at<uint32_t>(r + 0xB4))) || (rcb::at<uint32_t>(r + 0xB0) != kCarName && ours_as_name(rcb::at<uint32_t>(r + 0xB0), rcb::at<uint32_t>(r + 0xB4))))) { rcb::put(r + 0xB0, kCarName); rcb::put(r + 0xB4, kCarMake); say("the shop knows this car's name now"); }
    if (model == last) return;
    const auto e = tints::entity(game, v); const auto type = e ? rcb::at<uintptr_t>(e + 0x20) : 0; if (!type || rcb::at<uint64_t>(type + 0x60) != model) return;
    const auto name = rcb::at<uint32_t>(type + 0x118), make = rcb::at<uint32_t>(type + 0x11C);
    if (list.count(name) && list.count(make)) { own[model] = {name, make}; rcb::put(type + 0x118, kCarName); rcb::put(type + 0x11C, kCarMake); } else if (own.count(model) && name != kCarName && ours_as_name(name, make)) { rcb::put(type + 0x118, kCarName); rcb::put(type + 0x11C, kCarMake); } else if (!own.count(model) || name != kCarName || make != kCarMake) { last = model; return; }
    const auto [a, b] = own[model]; const auto set = [&](uint32_t label, const std::string& words) { if (way < 0) return inv.call<bool>(shop::kTextSet, label, words.c_str()); auto& t = want_text(label, words.c_str()); if (!t.in && !(t.in = put_text(label, t.words))) ++texts_bad; return t.in; };
    if (set(kCarName, list[a]) && set(kCarMake, list[b])) { last = model; say("this car is called " + list[b] + " " + list[a]); }
}
void words_back() { if (shop::text_way == 1) return; /* nothing was borrowed */ const unsigned used = words_used; words_used = 0; for (unsigned i = shop::kP; i < shop::kP + used && i < shop::kWordN; ++i) if (const auto w = own_words.find(kWords[i]); w != own_words.end()) inv.call<bool>(shop::kTextSet, w->first, w->second.c_str()); }
void add_colors(int p, uint32_t kind, int& now, bool original = true, bool none = false) {   // the colors of a piece; value: number in kZonePaints, kLikeBody, kOriginal or kNoColor
    auto& l = shop_page[p]; if (none) l.push_back({"No Outline", kNoColor});
    for (int i = 0; i < static_cast<int>(std::size(kZonePaints)); ++i) { if (kind == kZonePaints[i].kind) now = static_cast<int>(l.size()); l.push_back({kZonePaints[i].label, i}); }
    if (kind == kLikeKind) now = static_cast<int>(l.size());
    l.push_back({"Same as Body", kLikeBody}); if (!original) return; if (!kind) now = static_cast<int>(l.size()); l.push_back({"Original Color", kOriginal});
}
bool under(int p, int parent) { return parent == kPgGrille && p >= kPgSquare1 && p <= kPgSquare7; }   // pages that color a part of what another page colors
int row_with(int p, int value) { for (int r = 0; r < static_cast<int>(shop_page[p].size()); ++r) if (shop_page[p][r].value == value) return r; return -1; }
int livery_named(uint64_t m, const std::string& name) { int n = 0; for (const auto& p : pieces) if (p.model == m && p.kind == 0) { if (p.name == name) return n; ++n; } return -1; }
const Curated* curated_piece(uint64_t m, int i) { if (i < 0) return nullptr; const auto name = piece_name(m, 0, i); if (!name.empty()) for (const auto& u : curated) if (u.model == m && u.name == name) return &u; return nullptr; }   // the curated livery this piece belongs to
// What the curated livery of this piece hides (paint 0 in its line: the Trackhawk's hawk under "Original paint"); it comes back when the livery is left
uint64_t curated_hides(uint64_t m, int piece) { uint64_t bits = 0; if (const auto* u = curated_piece(m, piece)) for (const auto& [bit, paint] : u->sets) if (!paint) bits |= 1ull << bit; return bits; }
bool own_liveries(uint64_t m) { for (const auto& p : pieces) if (p.model == m && p.kind == 0 && std::none_of(curated.begin(), curated.end(), [&](const auto& u) { return u.model == m && u.name == p.name; })) return true; return false; }
void curated_rows(uint64_t m, int (&now)[kPgCount]) {   // "Curated Liveries": the first row "None"
    auto& l = shop_page[kPgCurated]; const auto own = choice_of(m); const auto* on = curated_piece(m, own.piece[0]);
    for (size_t i = 0; i < curated.size(); ++i) if (const auto& u = curated[i]; u.model == m && livery_named(m, u.name) >= 0) { if (l.empty()) l.push_back({"None", kNoPiece}); if (on == &u) now[kPgCurated] = static_cast<int>(l.size()); l.push_back({u.name, static_cast<int>(i)}); }
    if (!l.empty() && !on) now[kPgCurated] = 0;
}
void material_rows(uint64_t m, int (&now)[kPgCount]) {   // "... Material": the finishes a color can have; the color itself stays
    if (live_state < 0) return; const auto fill = [](int p) { for (int f = 0; f < kFinishes; ++f) shop_page[p].push_back({std::string_view(kFinishNames[f]) == "Matte" ? "Matte Black" : kFinishNames[f], f});   /* the game has a matte paint only in black */ };
    if (const auto* z = zones_of(m)) for (int p = kPgLvMainMat; p <= kPgPipeMat; ++p) if (const uint64_t mine = z->zones & kPageInfo[p].mat) { if (p == kPgRimMat && !rims_can()) continue; if (hawk_of(m) >= kFronts && (p == kPgLvMainMat || p == kPgLvEdgeMat)) continue;   // the Trackhawk without its hawk
        int f = -2; for (int k = 0; k < kZones; ++k) if (mine >> k & 1) { const int x = fin_of(m, k); f = f == -2 || f == x ? x : -1; } fill(p); now[p] = f; }
    for (int slot = 0; slot < kNamedPages; ++slot) if (const auto* n = named_zone(m, slot)) { const int p = kPgZoneMat1 + slot; fill(p); now[p] = fin_of(m, n->bit); const int on = surface_of(m, n->bit);
        for (int s = 1; s < kSurfaceN; ++s) for (const auto& x : surfaces) if (finish_key(x.model) == finish_key(m) && x.bit == n->bit && x.surface == s) { if (on == s) now[p] = static_cast<int>(shop_page[p].size()); shop_page[p].push_back({kSurfaces[s], kSurfaceRow + s}); break; } }
    if (const auto* in = live_state == 1 ? inside_of(m) : nullptr) for (int i = 0; i < 3; ++i) if (in->color[i]) { fill(kPgSeatMat + i); now[kPgSeatMat + i] = in_fin_of(m, i); }
}
void also_rows(uint64_t m) {   // after the rows: what a curated livery, or a livery of one's own, sets on the other pages in the moment it is bought
    for (auto& a : shop::also_row) for (auto& r : a) for (auto& x : r) x = -2; shop::also_page[0] = shop::also_page[1] = -1;
    const auto& liv = shop_page[kPgLivery]; const auto& cur = shop_page[kPgCurated]; if (cur.empty()) return; const auto* z = zones_of(m);
    if (!liv.empty() && own_liveries(m)) { shop::also_page[1] = kPgLivery; for (int r = 0; r < static_cast<int>(liv.size()) && r < static_cast<int>(shop::kRows); ++r) shop::also_row[1][r][kPgCurated] = 0; }
    shop::also_page[0] = kPgCurated;
    for (int r = 0; r < static_cast<int>(cur.size()) && r < static_cast<int>(shop::kRows); ++r) { auto& to = shop::also_row[0][r];
        if (!liv.empty() && own_liveries(m)) to[kPgLivery] = static_cast<int8_t>(cur[r].value < 0 ? static_cast<int>(liv.size()) - 1 : -1);
        if (cur[r].value < 0 || !z) continue; const auto& u = curated[cur[r].value];
        for (int p = 0; p < kPgCount; ++p) { if (shop_page[p].empty()) continue; const uint64_t color = z->zones & page_zones(m, p), mat = z->zones & page_mat(m, p); if (!color && !mat) continue;
            int want = -2; for (const auto& [bit, paint] : u.sets) { if (!((color | mat) >> bit & 1)) continue; uint32_t kind = 0; int f = 0, row = -1; if (paint) split_paint(paint, kind, f);
                if (mat) { if (!paint) continue; row = row_with(p, f); } else if (!paint) row = row_with(p, kNoColor); else { for (int c = 0; c < static_cast<int>(std::size(kZonePaints)); ++c) if (kZonePaints[c].kind == kind) row = row_with(p, c); }
                want = want == -2 || want == row ? row : -1; }
            if (want != -2) to[p] = static_cast<int8_t>(want); } }
}
void shop_rows(uint64_t m) {   // what this car can get
    shop_model = m; int now[kPgCount]; std::fill(now, now + kPgCount, -1); for (auto& l : shop_page) l.clear();
    for (unsigned p = 0; p < shop::kP; ++p) { shop::rows[p] = 0; shop::worn_row[p].v = shop::bought_row[p].v = -1; shop::mixed[p] = false; }
    for (auto& b : shop::was_sign) b = false; shop::parent_of = [](int p) { return under(p, kPgGrille) ? int(kPgGrille) : -1; }; shop::also_page[0] = shop::also_page[1] = -1; shop::covered_n = 0;
    shop::put_row = -1; for (auto& b : shop::owner) b = 0; for (auto& b : shop::in_list) b = false;
    const int g = m ? family_of(m) : -1; auto& variants = shop_page[kPgVariant];
    if (g >= 0 && has_bodies(g)) for (const bool stock : {true, false}) for (int i = 0; i < static_cast<int>(bodies.size()); ++i) { const auto& b = bodies[i];
        if (b.group != g || b.stock != stock || !inv.call<bool>(h::IS_MODEL_VALID, b.model)) continue;
        if (b.model == m || (hawk_of(m) >= 0 && b.model == kHawks[hawk_of(m) / kFronts][0])) now[kPgVariant] = static_cast<int>(variants.size());
        variants.push_back({b.label, i}); }
    if (variants.size() < 2) variants.clear();
    if (const auto* z = zones_of(m)) {
        const int hawk = hawk_of(m);
        for (int p = 0; p < kPgCount; ++p) if (const uint64_t mine = z->zones & page_zones(m, p)) { if (hawk >= kFronts && (p == kPgLvMain || p == kPgLvEdge)) continue; if (p >= kPgSquare1 && p <= kPgSquare7 && !squares(z->zones)) continue; if (p == kPgRimColor && !rims_can()) continue;
            uint32_t kind = 0; bool first = true, one = true; for (int k = 0; k < kZones; ++k) if (mine >> k & 1) { const uint32_t here = z->kind[k] ? z->kind[k] : black_grille(m, k) ? kZonePaints[0].kind : 0; if (first) kind = here; else one &= kind == here; first = false; } bool plain = hawk >= 0 && (mine & kGrille); if (mine & (kMesh | kPipe)) if (const auto b = built_as.find(m); b != built_as.end()) { const uint32_t made = b->second.kind[mine & kMesh ? kMeshAt : kPipeAt]; if (std::any_of(std::begin(kZonePaints), std::end(kZonePaints), [&](const auto& x) { return x.kind == made; })) { plain = true; if (!kind) kind = made; } }   // the start color is one of the rows: "Applied" stands there, no second row for the same color
            const bool none = (outline_page(p) || (zone_color_page(p) && starts_hidden(m, mine))) && can_hide(m, mine); add_colors(p, kind, now[p], !plain, none); if (!one) now[p] = -1;   // pieces in several colors: no row is "Applied"
            if (const uint64_t gone = outline_page(p) || zone_color_page(p) ? hidden_of(m) & mine : 0u) now[p] = none && gone == mine ? 0 : -1; }
        if (hawk >= 0) { shop_page[kPgShape] = {{"Jeep Letters", 0}, {"Trackhawk Wings", 1}, {"No Logo", 2}}; now[kPgShape] = hawk % kFronts;
            shop_page[kPgLivery] = {{"Hawk", 1}, {"No Livery", 0}}; now[kPgLivery] = hawk < kFronts ? 0 : 1;
        }
        else if (z->zones & (kFront | kRear) && !pieces_of(m, 1)) shop_page[kPgShape] = {{"Original Logo", 0}, {"No Logo", 2}};
    }
    const auto own = choice_of(m); const auto look = [&](int p, bool there, auto&& fill) { if (!there) return; fill(shop_page[p]); now[p] = (std::min)((std::max)(own.look[p - kPgHead], 0), int(shop_page[p].size()) - 1); };
    const auto colors = [](auto& table) { return [&table](std::vector<RowInfo>& l) { for (const auto& x : table) l.push_back({x.label, int(l.size())}); }; };
    const auto glass = [](std::vector<RowInfo>& l) { for (const int d : kDarks) l.push_back({d ? std::to_string(d) + "% Tint" : "Original Glass", int(l.size())}); };
    look(kPgHead, has_role(m, 'f'), colors(kLampColors)); look(kPgOne, has_role(m, 'f', 'l'), [](std::vector<RowInfo>& l) { l = {{"Both Headlights On", 0}, {"Left Headlight Off", 1}, {"Right Headlight Off", 2}}; });
    look(kPgLaser, has_role(m, 'f', 'l'), [](std::vector<RowInfo>& l) { l = {{"No Laser", 0}, {"Left Headlight", 1}, {"Right Headlight", 2}, {"Both Headlights", 3}}; });
    look(kPgLaserColor, has_role(m, 'f', 'l'), [](std::vector<RowInfo>& l) { for (const auto& x : kLampColors) l.push_back({l.empty() ? "Same as the Headlights" : x.label, int(l.size())}); });
    look(kPgLaserClear, has_role(m, 'f', 'l'), [](std::vector<RowInfo>& l) { for (int i = 0; i < rcb::laser::kClearN; ++i) l.push_back({i ? std::to_string(10 * i) + "% Transparent" : "Solid", i + 1}); });   // saved is the row + 1: 0 = never chosen, the usual one
    if (!shop_page[kPgLaserClear].empty()) now[kPgLaserClear] = own.look[kLaserClear] ? (std::min)((std::max)(own.look[kLaserClear] - 1, 0), rcb::laser::kClearN - 1) : rcb::laser::kClearUsual;
    for (const int p : {int(kPgFrontTint), int(kPgTail)}) look(p, has_role(m, p == kPgTail ? 'r' : 'f'), [](std::vector<RowInfo>& l) { for (int i = 0; i < 10; ++i) l.push_back({i ? std::to_string(10 * i) + "% Tint" : "Clear", i}); });
    const auto* in = live_state == 1 ? inside_of(m) : nullptr; look(kPgGlassF, in && has_role(m, 'w', 'f'), glass); look(kPgGlassR, in && has_role(m, 'w', 'r'), glass);
    look(kPgSeats, in && in->color[0], colors(kSeatColors)); look(kPgDash, in && in->color[1], colors(kSeatColors)); look(kPgTrim, in && in->color[2], colors(kSeatColors));
    look(kPgRims, rims_can() && rim_line(m), [](std::vector<RowInfo>& l) { l = {{"Original Rims", 0}, {"Game Rims", 1}}; }); if (rims_begin(car(), m, !rims_can() || test_page ? -1 : int(kPgRims))) now[kPgRims] = 1;
    for (int k = 0; k < 2; ++k) if (const int n = pieces_of(m, k)) { const int p = k ? kPgShape : kPgLivery; std::vector<RowInfo> l; int i = 0; bool curated_on = false;
        for (const auto& x : pieces) if (x.model == m && x.kind == k) { const bool cur = !k && std::any_of(curated.begin(), curated.end(), [&](const auto& u) { return u.model == m && u.name == x.name; }); if (!cur) l.push_back({x.name, i}); else curated_on |= own.piece[k] == i; ++i; }
        if (l.empty()) { if (!k && hawk_of(m) < 0) shop_page[p].clear(); continue; }   // only curated ones: no page of one's own
        if (const char* none = k ? "No Logo" : "No Livery"; l.back().text != none) l.push_back({none, kNoPiece});
        shop_page[p] = std::move(l); const int at = own.piece[k] >= 0 && own.piece[k] < n ? row_with(p, own.piece[k]) : -1; now[p] = at >= 0 ? at : curated_on ? -1 : int(shop_page[p].size()) - 1; }
    curated_rows(m, now); material_rows(m, now); setup_rows(m, now);
#ifdef RCB_TEST
    if (test_page) { for (auto& l : shop_page) l.clear(); unsigned i = 0; for (int p = 0; p < kPgCount && i < shop::kParts; ++p) for (unsigned r = 0; r < shop::kRows && i < shop::kParts; ++r, ++i) shop_page[p].push_back({"#" + std::to_string(i), 0}); }
#endif
    // the stand-ins: each page takes them from the group with its camera. Pages may use the same ones (variants.hpp, refresh); equal words share one text
    constexpr unsigned from[3] = {0, kWholeN, kWholeN + kFrontN}, count[3] = {kWholeN, kFrontN, kRearN}; unsigned next[3]{}, all = 0, word = shop::kP; std::map<std::string, uint32_t> words;
    const unsigned cap = shop::text_way > 0 ? shop::kOwnN : shop::kWordN - 2; const auto text = [&](const std::string& t) { const auto i = words.find(t); if (i != words.end()) return i->second; if (word == shop::kWordN - 2) word = shop::kWordN; /* the two car names */ return words[t] = shop::word_of(word < cap ? word++ : cap - 1); };
    for (int p = 0; p < kPgCount; ++p) { auto& q = shop::pages[p]; auto& l = shop_page[p]; if (l.empty()) continue; if (l.size() > shop::kRows) { static int told = 0; if (++told <= 5) say(std::format("{}: {} rows, only the first {} fit", kPageInfo[p].name, l.size(), shop::kRows)); l.resize(shop::kRows); if (now[p] >= int(shop::kRows)) now[p] = -1; }
        const size_t n = l.size(); int c = kPageInfo[p].camera; if (count[c] < n || (c == 0 && !test_page && shop::tight(n, p == kPgVariant ? shop_page[kPgLivery].size() : 0))) c = 1;
        for (size_t r = 0; r < n; ++r) q.part[r] = static_cast<uint16_t>(test_page ? all++ : from[c] + next[c]++ % count[c]);
        std::stable_sort(q.part, q.part + n, [](uint16_t a, uint16_t b) { return kStandIns[a].rank < kStandIns[b].rank; });   // the shop sorts by price: so our order stays
        for (size_t r = 0; r < n; ++r) q.label[r] = text(l[r].text);
        q.label[shop::kRows] = text(kPageInfo[p].hint); shop::worn_row[p].v = now[p]; shop::rows[p] = static_cast<unsigned>(n); }
    shop::mine = true; const auto me = car(); for (size_t i = 0; i < std::size(kOldSlots); ++i) shop::on_car[i] = m && me.valid() ? uint32_t(worn(me, kOldSlots[i])) : 0; shop::mine = false; shop::registered = m && me.valid() && tie_of(me).good(); air_right(me, m, true);
    if (!test_page && shop::try_spares) shop::spare_first();
    if (!test_page) for (int p = 0; p < kPgCount; ++p) if (shop::rows[p]) shop::refresh(p);   // each page gets a part of its own for the row the car has
    if (!test_page) also_rows(m);
    words_used = (std::max)(words_used, word - shop::kP);   // until words_back(): a car with fewer rows must not leave words of the one before behind
    if (shop::text_way == 1) shop_names();
}
// The intakes of a registered car, see kAirSlot in variants.hpp. The game cars with a V6 or V8 of today have these two, the Gauntlet Hellfire five of its own (asked in the game, 31 Dec 2026).
constexpr uint32_t kAirUsual[] = {0x30bec6ca, 0x63859d31}, kAirHellfire[] = {0xa4a007dd, 0x9cb7f80d, 0x24164636, 0x3247e299, 0x8f095cb0};
void air_right(NativeHandle v, uint64_t m, bool sitting) {   // the car wears the one that can be seen; sitting: the shop is told, too
    const bool was = shop::mine; shop::mine = true;
    unsigned pairs = 0;   // told at the end: the shop may ask in between
    if (shop::o_remove && v.valid() && m && family_of(m) >= 0 && !is_stock(m) && tie_of(v).good()) {
        const std::span<const uint32_t> sold = base_of_car(v, m) == 0x1e4c5b339626c217ULL ? std::span<const uint32_t>(kAirHellfire) : std::span<const uint32_t>(kAirUsual);
        static std::unordered_map<uint64_t, std::vector<uint32_t>> own; auto& have = own[m]; if (have.empty()) { uint32_t all[32]{}; const unsigned n = shop::parts_for(v.lo, v.hi, shop::kAirSlot, all); have.assign(all, all + n); }
        const size_t n = sold.size(), h = have.size(); const bool same_ones = std::any_of(have.begin(), have.end(), [&](uint32_t x) { return x == sold[0]; });
        if (h >= n && !same_ones) { const auto now = uint32_t(worn(v, shop::kAirSlot));
            for (size_t i = 0; i < n; ++i) { const uint32_t shown = have[(i * (h - 1) + (n - 1) / 2) / (n - 1)]; if (sitting) { shop::air_sold[i] = sold[i]; shop::air_shown[i] = shown; } if (now == sold[i]) { inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, shown, false); static int told = 0; if (++told <= 20) say(std::format("intake of your own car: {:08x} is shown as {:08x}", now, shown)); } }
            pairs = unsigned(n); } }
    if (sitting) shop::air_n = pairs;
    shop::mine = was;
}
void parts_back(NativeHandle v) {    // the parts that stood in for the rows come off again
    shop::mine = true;
    for (size_t i = 0; i < std::size(kOldSlots); ++i) { const uint32_t now = worn(v, kOldSlots[i]), old = carry::never_sold(old_part[i]) ? 0 : old_part[i];
        if (carry::never_sold(now)) { if (old && old != ~0u) inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, old, false); else inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, now); continue; }   // also one left over from an earlier visit
        for (unsigned g = 0; g < shop::kParts; ++g) if (shop::bought(g) && kStandIns[g].part == now && now != old) {
            if (old && old != ~0u) inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, old, false); else inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, now);
            break; } }
    if (shop::registered) for (unsigned g = 0; g < shop::kParts; ++g) if (shop::bought(g) && shop::in_list[g]) for (size_t i = 0; i < std::size(kOldSlots); ++i) if (kOldSlots[i] == kStandIns[g].slot && kStandIns[g].part != old_part[i]) inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, uint32_t(kStandIns[g].part));   // there can be two of one place in the list
    for (auto& b : shop::owner) b = 0;
    shop::mine = false;
}
void watch_rows(NativeHandle v) {    // every quarter of a second in the shop
    static int gone = 0; if (shop::air_n) air_right(v, inv.call<uint64_t>(h::GET_ENTITY_MODEL, v), true); shop::mine = true;
    if (const int r = shop::put_row, p = shop::put_page; r >= 0) { const auto& s = shop::stand_in(p, r); if (worn(v, s.slot) == s.part) gone = 0; else if (shop::viewed == p && shop::put_check.exchange(false)) { gone = 0; inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, s.part, false); }   // a part of the game's own came first
        else if (++gone >= 2) { gone = 0; shop::put_row = -1; } }   // only looked at, and gone back
    else { gone = 0; for (size_t i = 0; i < std::size(kOldSlots); ++i) { const uint32_t now = worn(v, kOldSlots[i]); bool ours = false;
        for (unsigned g = 0; g < shop::kParts; ++g) ours |= shop::bought(g) && kStandIns[g].part == now; if (!ours) { old_part[i] = now; if (shop::registered) shop::on_car[i] = now; } } }   // a kit of the game's own bought in this visit brings its own tint and stickers
    shop::mine = false;
}
void kits_file() {   // modded_bodies_kits.txt: kit <number> <parts that tell it apart>; read once, written when a kit was bought that is not in it yet
    namespace own = shop::own; const auto file = dir / "modded_bodies_kits.txt"; static bool read = false;
    if (!read) { read = true; std::ifstream f(file); std::string line, w; while (std::getline(f, line)) { std::istringstream in(line); own::Kit k; in >> w >> std::hex >> k.item; for (auto& x : k.mark) in >> x; if (w == "kit" && in) own::learn(k); } }
    if (!own::kits_new.exchange(false)) return; std::string t; unsigned n = 0; { const std::lock_guard lock(own::kits_lock); n = own::kits_n; for (unsigned j = 0; j < n; ++j) { t += std::format("kit {:08x}", own::kits[j].item); for (const auto x : own::kits[j].mark) t += std::format(" {:08x}", x); t += '\n'; } }
    const auto fresh = dir / "modded_bodies_kits.new"; { std::ofstream f(fresh); f << t; if (!f.good()) return; } std::error_code ec; std::filesystem::rename(fresh, file, ec); say(std::format("wheel kits known: {}", n));
}
void own_body(NativeHandle v, uint64_t m, bool inside, bool fresh) {   // ownbody.hpp: the game's body parts, interior and wheel sizes stay off our cars
    static int tries = 0, turn = 0; static bool missing = false; namespace own = shop::own;
    if (fresh || missing) { uint32_t number = 0; const bool ours = m && family_of(m) >= 0 && !is_stock(m); const auto e = ours ? tints::entity(sc::game_image_base(), v) : 0; if (e) rd(e + 0x9C, number); missing = ours && !number;
        const Fit* f = nullptr; for (const auto& x : fits) if (x.model == (hawk_of(m) >= 0 ? kTrackhawk : m)) f = &x;
        own::set_car(number, f ? f->items : nullptr, std::size(Fit{}.items), [](uint32_t item) { return reinterpret_cast<uint32_t (*)(uint32_t)>(shop::o_slot.load())(item); }, [&](uint32_t s) { shop::mine = true; const auto w = worn(v, s); shop::mine = false; return w; });
        tries = 24; turn = 0; }
    static int was = 0; if (const int r = own::tab(own::ecs != 0 && own::hide_tab); r != was) { was = r; say(std::format("interior tab away on {} pages", r)); }
    kits_file();
    if (swapping || again || ++turn < 4 || (!inside && turn % 8)) return;   // a second for a car that has just been made; outside every two seconds
    shop::mine = true; const auto t = own::keep(inside, tries, [&](uint32_t s) { return worn(v, s); }, [&](uint32_t i) { inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, i, false); }, [&](uint32_t i) { inv.call<void>(h::SET_VEHICLE_MOD_REMOVE, v, i); }); shop::mine = false;
    if (!t.empty()) say("own body:" + t); if (const auto n = own::kept_off.exchange(0)) say(std::format("own body: {} parts kept off", n));
}
int* place_in(Choice& c, int p) {   // where the choice of a page that changes at once is kept; none for the others
    if (p >= kPgHead && p <= kPgRims) return &c.look[p - kPgHead];
    if (p == kPgLivery && own_liveries(shop_model)) return &c.piece[0];
    return p == kPgShape && pieces_of(shop_model, 1) ? &c.piece[1] : nullptr;
}
void show_rows() {   // in the shop: the car shows the row you look at, or what was bought in this visit
    if (!shop_model) return; auto c = choice_of(shop_model);
    const int looked = shop::put_row >= 0 ? shop::put_page.load() : -1;
    struct Seen { uint32_t at; int page, row; }; Seen seen[kPgCount + shop::kGoneN]; int n = 0;   // in the order they were bought, the one looked at last
    for (unsigned i = 0; i < shop::covered_n && i < shop::kGoneN; ++i) if (const auto& g = shop::covered[i]; g.row < static_cast<int>(shop_page[g.page].size())) seen[n++] = {g.at, g.page, g.row};
    for (int p = 0; p < kPgCount; ++p) { const bool look = shop::put_row >= 0 && shop::put_page == p; const int r = look ? shop::put_row.load() : shop::bought_row[p].v.load(); if (r >= 0 && r < static_cast<int>(shop_page[p].size())) seen[n++] = {look ? ~0u : shop::bought_at[p].load(), p, r}; }
    std::stable_sort(seen, seen + n, [](const Seen& a, const Seen& b) { return a.at < b.at; });
    const auto* z = zones_of(shop_model);
    for (int i = 0; i < n; ++i) { const int p = seen[i].page, value = shop_page[p][seen[i].row].value;
        if (p == kPgCurated || (p == kPgLivery && own_liveries(shop_model))) c.hidden &= ~curated_hides(shop_model, c.piece[0]);
        if (int* at = place_in(c, p)) *at = value;
        else if (p == kPgCurated) { if (value >= 0) { c.piece[0] = livery_named(shop_model, curated[value].name); for (const auto& [bit, paint] : curated[value].sets) if (paint) c.hidden &= ~(1ull << bit); else c.hidden |= 1ull << bit; } else if (curated_piece(shop_model, c.piece[0])) c.piece[0] = kNoPiece; }
        else if (zone_mat_page(p)) { if (const auto* nz = named_zone(shop_model, p - kPgZoneMat1)) set_surface(c.surf, nz->bit, value >= kSurfaceRow ? value - kSurfaceRow : 0); }
        else if ((outline_page(p) || zone_color_page(p)) && z) { const uint64_t which = z->zones & page_zones(shop_model, p); if (value == kNoColor) c.hidden |= which; else c.hidden &= ~which; } }
    setup_clear(); for (int i = 0; i < n; ++i) setup_seen(seen[i].page, shop_page[seen[i].page][seen[i].row].value); setup_show();
    rims_buy(car(), shop_model); const int rim_row = rims_look(car()); if (rim_row >= 0) c.look[kRimPick] = rim_row; rims_try(car(), shop_model, rim_row);
    show_choice(c);
    if (live_state != 1) return; Wanted now{}; const auto v = car(); const bool hawk = hawk_of(shop_model) >= 0;   // the colors of the pieces
    std::fill(std::begin(preview_fin), std::end(preview_fin), int8_t{-1}); std::fill(std::begin(preview_in), std::end(preview_in), int8_t{-1});
    for (int i = 0; i < n; ++i) { const int p = seen[i].page; int value = shop_page[p][seen[i].row].value;
        if (p == kPgCurated) { if (value >= 0) for (const auto& [bit, paint] : curated[value].sets) if (paint) { uint32_t kind = 0; int f = 0; split_paint(paint, kind, f); now.kind[bit] = kind == kLikeKind ? body_kind(v) : kind; preview_fin[bit] = static_cast<int8_t>(f); } continue; }
        if (p >= kPgSeatMat && p <= kPgTrimMat) { preview_in[p - kPgSeatMat] = static_cast<int8_t>(value); continue; }
        if (const uint64_t mat = page_mat(shop_model, p)) { if (value < kSurfaceRow) for (int k = 0; k < kZones; ++k) if (mat >> k & 1) preview_fin[k] = static_cast<int8_t>(value); continue; }
        const uint64_t which = p == kPgShape ? kLogos : page_zones(shop_model, p); if (!which || (p == kPgShape && pieces_of(shop_model, 1)) || under(p, looked) || value == kNoColor) continue;
        if (p == kPgShape) { if (value != 2 && hawk) continue; value = value == 2 ? kLikeBody : kOriginal; }
        const uint32_t kind = value >= 0 ? kZonePaints[value].kind : value == kLikeBody ? body_kind(v) : 1; for (int k = 0; k < kZones; ++k) if (which >> k & 1) now.kind[k] = kind; }
    preview = now; preview_car = v; preview_on = true;
}
#include "shopcam.inc"
#include "preview.inc"
// How much our pages add to the shop, once for each visit. Another mod had trouble with 1,342 entries in a clothes shop; 320 were fine in the car shop (29 Dec 2026), so nothing is cut, the log only says it.
// The free script memory would tell more, but no call for it is known to be safe (VISE::_GAME_MEMORY is the game's main memory, and this VISE does not list it as ready).
unsigned entries_warn = 600;
void say_entries() {
    unsigned rows = 0, tiles = 0; for (unsigned p = 0; p < shop::kP; ++p) if (const unsigned n = shop::rows[p]) { rows += n; ++tiles; }
    say(std::format("shop visit: our pages add {} entries, {} rows on {} pages", rows + tiles, rows, tiles)); if (rows + tiles > entries_warn) say(std::format("warning: {} entries are more than {}; if the shop stays empty or closes, this can be why", rows + tiles, entries_warn));
}
uint64_t building = 0;   // the building my car stands in (0 = none)
#ifdef RCB_TEST
int test_visit = -1;   // "visit 1|0|-1": the shop logic takes the car as inside / outside / as it is, so purchases can be tested without keys
#endif
void shop_more_hooks() {   // the rest of the shop's hooks, in a tick of their own
    std::string page, ask, ties, late;
    { vise::core::NearHook::Batch batch; page = rcb::owned::page_hook(&batch);
#ifdef RCB_TEST
      ask = rcb::owned::hook(&batch); ties = rcb::owned::write_hook(&batch);
#endif
      batch.commit(&late); }
    if (!page.empty()) say("register page: stays until you continue: " + page);
#ifdef RCB_TEST
    say(ask.empty() ? "registration question: followed" : "registration question: left alone, " + ask);
    say("ties and orders: " + (ties.empty() ? std::string("followed") : ties));
#endif
    if (!late.empty()) say("register page and questions: not all put in: " + late);
    say_hooks("register page");
}
void shop_tick(double dt) {
    static bool more = false; if (!more && shop_state == 1 && shop_wait > 0 && hook_turn()) { more = true; shop_more_hooks(); }   // the tick after the pages
    if ((shop_wait -= dt) > 0 || shop_state < 0) return;
    shop_wait = .25;
    if (!shop_state) { if (!shop::db()) return; if (!hook_turn()) { shop_wait = 0; return; }   // next tick
        const auto why = shop::hook(); say_hooks("shop pages"); if (!why.empty()) { shop_state = -1; return say("no pages of ours in the shops: " + why); }
        if (!shop::not_in.empty()) say("shop pages: a part of it is off:" + shop::not_in);
        shop_state = 1; shop::live = true; say("shop pages: ready"); say(shop::early_ms >= 0 ? std::format("stand-ins marked while the game loaded, {} ms after the start of the plugin", shop::early_ms.load()) : "stand-ins not marked before the first tick");
        shop_wait = 0; return;   // the pages themselves are made in the next tick
    }
    const int way = text_way_now(); if (!way) return; static int way_was = 0;
    static unsigned known = 0; if (known < shop::kParts) { const unsigned n = shop::sell_everywhere(); if (n != known) say("stand-ins for every shop: " + std::to_string(n)); known = n; }
    const auto v = car(); const uint64_t m = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0;
    if (!v.valid() && shop_model) return;                      // between two cars, or on foot: the shop may still show the car
    bool fresh = false; if (v.lo != shop::car_lo || v.hi != shop::car_hi || m != shop_model || way != way_was /* the texts have other numbers now */) { shop::car_lo = v.lo; shop::car_hi = v.hi; way_was = way; shop_rows(m); fresh = true; }
    const bool changed = fresh; bool inside = v.valid() && inv.call<int32_t>(0xA89B909E4BE89767ULL, v) > 0;   // GET_INTERIOR_FROM_ENTITY
    {   // our cars count as the player's own (owned.hpp): marks on the physical car, once for each car; nothing goes into an inventory
        namespace ow = rcb::owned; static uint64_t lo = 0, hi = 0; const bool ours = v.valid() && family_of(m) >= 0 && !is_stock(m);
        if (ours && (v.lo != lo || v.hi != hi)) { ow::marks(inv, v); lo = v.lo; hi = v.hi; ow::inventory = inv.call<int32_t>(ow::kInventoryOf, player()); say("marked as the player's own"); }
        if (ours && ow::untrack(inv, v)) { static unsigned n = 0; if (++n <= 20) say("tracker taken off"); }
        if (ours && ow::take_off(inv, v, ow::kBadges)) { static unsigned n = 0; if (++n <= 20) say("lettering of the Phoenix taken off"); }
        static const WORD go = ow::accept_scan(dir.parent_path().parent_path() / "lmb.toml");
        static uint64_t page = 0; const uint64_t page_now = ow::up; if (page && !page_now && ours) { if (asked.size() > 100) asked.erase(asked.begin()); asked.push_back(v); } page = page_now;   // the page is gone: answered
        const bool again = ours && std::any_of(asked.begin(), asked.end(), [&](const auto& a) { return same(a, v); });
        if (const auto s = ow::go_on(again && inside, inside && inv.call<bool>(0xBF3072E0CFFAE89EULL, int32_t{0}), go); !s.empty()) say(s);   // IS_PLAYER_CONTROL_ON
        ow::ours = ours; ow::inside = inside; rcb::laser::indoors = inside; }
    static bool was = false; bool& been = shop_visit;
#ifdef RCB_TEST
    if (test_visit >= 0) { inside = v.valid() && test_visit > 0; if (inside) been = true; }
#endif
    if (inside != was) { was = inside; say(inside ? "car inside" : "car outside"); shop::indoors = false; if (inside) { fresh = true; if (way == 1 && !inv.call<bool>(kTextIs, shop::kOwn.at[0])) { way_proven = put_text(shop::kOwn.at[0], "RealCarBodies"); send_again(); say("own texts are gone: set once more"); } if (!been) shop_rows(m); shop_names(); shop::indoors = true; } else { words_back(); shop::viewed = -1; } }
    if (changed && inside) shop_names();   // another car in the same visit: its rows have other words
    if (v.valid() || fresh) own_body(v, m, inside, fresh);
    if (!shop::ordered) { for (unsigned i = 0; i < shop::kP; ++i) shop::tile_order[i] = uint8_t(i < kPgCount ? unsigned(kOrder[i]) : i); shop::ordered = true; }
    std::bitset<shop::kP> want; for (unsigned p = 0; p < shop::kP; ++p) if (shop::rows[p]) want.set(p);
    static int before_r = -9; static std::bitset<shop::kP> before_want; const int r = shop::show_tiles(want);
    if (r != before_r || want != before_want) { before_r = r; before_want = want; say(std::format("shop tiles: {}, pages {}, variants {}", r, want.count(), shop::rows[0].load())); }
    static unsigned built_was = 0; if (const unsigned n = shop::built; n != built_was) { if (built_was && way == 1) { send_again(); say("the game loaded its shop data again: own texts once more"); } built_was = n; }
    send_texts(inside ? 40 : 10); static bool counted = false; if (!inside) counted = false; else if (!counted) { counted = true; say_entries(); }
    if (inside) { if (!names_ok) shop_names(); watch_rows(v); show_rows(); }
    if (inside && shop::open >= 0) been = true;                // seen in there with a page of ours open: only then can it have come out
    if (!inside && !been && jobs.empty()) preview_on = false;   // a shop left without a page of ours (Pay 'n' Spray)
    static double old_for = 0; if (inside || been || !v.valid() || !m || ((picked_row >= 0 || !jobs.empty()) && same(v, picked_car))) old_for = 0; else if ((old_for += .25) >= 1) { old_for = 0; if (family_of(m) >= 0) shop_rows(m); }   // the shop's script asks before the car counts as inside: the pages must be up to date by then
    static double rim_out = 0; if (inside) rim_out = shop::rim_page >= 0 ? .75 : 0;   // a rim from "Rim Style" also counts when no page of ours was open; before shop_rows() above forgets it
    else if (!been && v.valid()) { if (rim_out > 0) { if ((rim_out -= .25) <= 0) if (const int k = rims_bought(v, shop_model); k >= 0) { auto c = choice_of(shop_model); c.look[kRimPick] = k; save_choice(c); say(k ? "chosen in the shop: a rim of the game" : "chosen in the shop: original rims"); } }
        else if (!swapping && !again && picked_row < 0 && !doomed.valid()) rims_tick(v, m, .25); }
    if (inside || !been || !v.valid()) { out_for = 0; return; }
    if ((out_for += .25) < tune.leave) return;                 // out of the shop for a moment
    if (shop::open.exchange(-1) >= 0) shop::give_back_safe();
    been = false; shop::put_row = -1; parts_back(v); rim_out = 0; const int rim_row_now = rims_bought(v, shop_model); std::string t; auto c = choice_of(shop_model); bool live = false; int took[kLooksN], took_in[3]{-1, -1, -1}; std::fill(took, took + kLooksN, -1);
    if ((picked_row >= 0 || !jobs.empty()) && !same(v, picked_car)) { say("what was bought for another car is dropped"); picked_row = -1; jobs.clear(); }
    picked_car = v;
    struct Buy { uint32_t at; int page, row; bool gone; }; std::vector<Buy> bought;   // in the order of the purchases; gone: a later one wrote over its row on the screen
    for (unsigned i = 0; i < shop::covered_n && i < shop::kGoneN; ++i) bought.push_back({shop::covered[i].at, shop::covered[i].page, shop::covered[i].row, true}); shop::covered_n = 0;
    for (int p = 0; p < kPgCount; ++p) if (const int row = shop::bought_row[p].v.exchange(-1); row >= 0 && (row != shop::worn_row[p].v || kPageInfo[p].zones || zone_color_page(p) || p == shop::also_page[0])) bought.push_back({shop::bought_at[p], p, row, false});
    std::stable_sort(bought.begin(), bought.end(), [](const Buy& a, const Buy& b) { return a.at < b.at; });
    for (const auto& b : bought) { const int p = b.page; if (b.row >= static_cast<int>(shop_page[p].size())) continue;
        const auto& x = shop_page[p][b.row]; t += std::format(" {}: {},", page_name(p), x.text); if (!b.gone) shop::worn_row[p].v = b.row;
        if (setup_bought(p, x.value)) continue;
        if (p == kPgCurated || (p == kPgLivery && own_liveries(shop_model))) if (const uint64_t bits = curated_hides(shop_model, c.piece[0])) {   // the livery that was on is left
            c.hidden &= ~bits; finish_for(shop_model).hidden &= ~bits; save_finishes(); live = true; if (!jobs.empty()) jobs.push_back({kPgCurated, -1, b.at}); }   // -1: also when it was bought in this same visit
        if (int* at = place_in(c, p)) { *at = x.value; live = true; if (p >= kPgHead && p <= kPgRims && p != kPgRims) took[p - kPgHead] = x.value; } else if (p == kPgVariant) picked_row = x.value;
        else if (p >= kPgSeatMat && p <= kPgTrimMat) { finish_for(shop_model).in[p - kPgSeatMat] = static_cast<int8_t>(x.value); took_in[p - kPgSeatMat] = x.value; save_finishes(); live = true; }
        else if (p == kPgCurated) { live = true; if (x.value >= 0) { c.piece[0] = livery_named(shop_model, curated[x.value].name); jobs.push_back({p, x.value, b.at}); } else if (curated_piece(shop_model, c.piece[0])) c.piece[0] = kNoPiece; }
        else jobs.push_back({p, x.value, b.at}); }
    if (!jobs.empty()) if (const auto s = shown_looks.find(base_of(shop_model)); s != shown_looks.end()) c.hidden = s->second.hidden, c.surf = s->second.surf;   // what was looked at stays until the colors are saved
    if (rim_row_now >= 0) { c.look[kRimPick] = rim_row_now; live = true; }   // not for a new body: that one comes with rims of its own
    if (live) save_choice(c); if (shop_model) show_choice(rims_shown(c, v, shop_model));
    if (live && picked_row >= 0) { auto n = choice_of(bodies[picked_row].model); for (int i = 0; i < kLooksN; ++i) if (took[i] >= 0) n.look[i] = took[i]; save_choice(n); show_choice(n); for (int i = 0; i < 3; ++i) if (took_in[i] >= 0) finish_for(bodies[picked_row].model).in[i] = static_cast<int8_t>(took_in[i]), save_finishes(); }   // lamps, windows and seats come along to a new body
    setup_leave(v, shop_model, picked_row >= 0 ? bodies[picked_row].model : 0);
    if (jobs.empty()) preview_on = false;   // else it stays until they are saved
    if (!t.empty()) { pick_wait = 1.0; say("chosen in the shop:" + t); }
}
void relivery(int i); bool recolor(const std::vector<Job>& list); void keep_colors(NativeHandle v); bool take_colors(uint64_t m, const std::vector<Job>& list);
void pick_tick(double dt) {   // the new body, then the rest, once the stand-ins have gone and the car stands
    if ((picked_row < 0 && jobs.empty()) || (pick_wait -= dt) > 0 || swapping || again) return;
    const auto v = car(); if (!exists(picked_car)) { picked_row = -1; jobs.clear(); preview_on = false; return; }
    // Colors need no car that stands when they show live: they are saved at once. Until 1 Jan 2027 they waited for the car to stand, and a game closed before that lost them.
    if (picked_row < 0 && live_state == 1) {
        const auto m = inv.call<uint64_t>(h::GET_ENTITY_MODEL, picked_car); const int hawk = hawk_of(m);
        const bool other_model = hawk >= 0 && std::any_of(jobs.begin(), jobs.end(), [&](const Job& j) { return (j.page == kPgShape && j.value < kFronts) || (j.page == kPgLivery && (j.value != 0) != (hawk < kFronts)); });
        if (!other_model) { const auto list = std::move(jobs); jobs.clear(); preview_on = false; say(take_colors(m, list) ? "colors changed" : "these colors are not possible on this body"); return; } }
    if (!v.valid() || !same(v, picked_car)) { pick_wait = .5; return; }   // out of the car for a moment, or in another one: it waits for the car it was bought for
    if (inv.call<float>(h::GET_ENTITY_SPEED, v) > .9f) { pick_wait = .25; return; }
    if (picked_row >= 0 && !sc::vehicle_spawner_ready()) { pick_wait = .5; return; }
    if (picked_row >= 0) { const int i = picked_row; picked_row = -1; pick_wait = 1.0; keep_colors(v); start(bodies[i].model, true); return; }
    const auto take = [](int page, int& value) { const auto j = std::find_if(jobs.begin(), jobs.end(), [=](const Job& x) { return x.page == page; }); if (j == jobs.end()) return false; value = j->value; jobs.erase(j); return true; };
    const int hawk = hawk_of(inv.call<uint64_t>(h::GET_ENTITY_MODEL, v)); int i = 0;
    if (hawk >= 0 && take(kPgShape, i)) { pick_wait = 1.0; if (i < kFronts) return refront(i); jobs.push_back({kPgShape, i}); }   // the Trackhawk's two logos are two models; "none" is a color
    if (hawk >= 0 && take(kPgLivery, i) && (i != 0) != (hawk < kFronts)) { pick_wait = 1.0; return start(kHawks[i ? 0 : 1][hawk % kFronts], true); }
    const auto list = std::move(jobs); jobs.clear(); recolor(list); preview_on = false;
}
bool guarded(void (*f)(double), double dt) { __try { f(dt); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
#ifdef RCB_TEST
NativeHandle own_car_near(float); vise::Vec3 glide_to{}; double glide_left = 0;   // "go": at walking speed
struct Held { uint32_t control; double left; float value; }; std::vector<Held> held;
#endif
std::string use_part();
double inputs_left = 0, noenter_left = 0;   // see part_controls.inc
void command(const std::string& line) {
    std::istringstream in(line); std::string c; in >> c;
    auto v = exists(last) ? last : car();
    say("> " + line);
    if (c == "front") { int i = 0; in >> i; front_wanted = i; return; }
#ifdef RCB_TEST
    if (setup_command(c, in)) return;
#endif
    if (c == "signs") { in >> shop::try_signs >> shop::try_spares; shop_rows(shop_model); say(std::format("signs {}, spares {}", shop::try_signs, shop::try_spares)); return; }
    if (c == "tune") { std::string n; double x = 0; in >> n >> x; if (n == "flare") lamp.flare = float(x); if (n == "flares") lamp.on = x != 0; if (n == "white") lamp.white = x != 0;
        if (n == "lamps") { say("ticks " + std::to_string(lamp_ticks) + ", flares set " + std::to_string(lamp_sets) + ", last " + std::to_string(lamp_last) + ", cars " + std::to_string(rcb::g_lamp_count)); lamp_ticks = lamp_sets = 0; }
        if (n == "headfall") rcb::g_head_fall = float(x); if (n == "headmilk") rcb::g_head_milk = float(x); if (n == "doom") tune.doom = x; if (n == "leave") tune.leave = x; if (n == "seat") tune.seat = x; if (n == "park") tune.park = x != 0; if (n == "remake") tune.remake = x != 0; say("tuned " + n); }
    else if (c == "swap") { int i = 0; in >> i; if (i >= 0 && i < static_cast<int>(bodies.size())) start(bodies[i].model, true); }
    else if (c == "spawn") { std::string m; in >> m; start(std::stoull(m, nullptr, 16), false); }
    else if (c == "entermine") {   // the nearest registered car: no key needed
        static rcb::PoolCar pool[2048]; const int n = rcb::pool_cars(sc::game_image_base(), pool, int(std::size(pool))); bool in = false;
        for (int i = 0; i < n && !in; ++i) if (family_of(pool[i].model) >= 0) if (const auto x = sc::handle_of_entity(pool[i].at); x.valid() && exists(x) && tie_of(x).good()) { inv.call<void>(h::TASK_WARP_PED_INTO_VEHICLE, player(), x, int32_t{-1}); in = true; say(std::format("into the registered {:016x}", pool[i].model)); }
        if (!in) say("no registered car of ours here"); }
    else if (c == "enter" && exists(last)) inv.call<void>(h::TASK_WARP_PED_INTO_VEHICLE, player(), last, int32_t{-1});
#ifdef RCB_TEST   // test build only: runs probe code from a DLL next to this file, so a test needs no restart
    else if (c == "own") { std::string n; int x = 0; in >> n >> x; return say(shop::own::flag(n, x != 0) ? "own " + n + (x ? " on" : " off") : "own air|handling|tab|pretend|kit 0|1"); }   // see ownbody.hpp; counts for the next car or visit
#ifdef RCB_TEST
    else if (c == "slowwalk") { int x = 0; in >> x; slow_walk = x != 0; job_times.clear(); return say(slow_walk ? "slow walk on" : "slow walk off"); }
    else if (c == "times") { double x = 0; if (in >> x) times_over = x; times_lines = 0; rcb::LampPools p{}; static rcb::PoolCar list[2048]; const int cars = rcb::pool_cars(scarlett::game_image_base(), list, 2048); const bool got = rcb::lamp_pools(p, scarlett::game_image_base());
        std::string t = std::format("times: {} places, {} cars, {} of ours, above {} ms;", got ? p.capacity : 0, cars, rcb::g_lamp_count, times_over); for (const auto& j : job_times) t += std::format(" {} {:.3f}/{:.2f}", j.name, j.sum / double(j.n), j.most); job_times.clear(); return say(t); }
#endif
    else if (c == "visit") { in >> test_visit; shop_wait = 0; return say("visit " + std::to_string(test_visit)); }
    else if (c == "buy") {   // buy <page> <row>: as if the row had just been bought
        int p = -1, r = -1; in >> p >> r; if (p < 0 || p >= kPgCount || r < 0 || r >= int(shop::rows[p])) return say("no such row"); shop::sold(p, r); return say(std::format("bought {}: {}", page_name(p), shop_page[p][r].text)); }
    else if (c == "rows") {   // what each page says is "Applied"
        const auto m2 = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; const auto* z = zones_of(m2); std::string t = std::format("rows {:016x} picked {} jobs {}:", m2, picked_row, jobs.size());
        for (int p = 0; p < kPgCount; ++p) if (shop::rows[p]) { const int r = shop::mixed[p] ? -1 : shop::row_shown(p); t += std::format(" [{} {} {}/{} {}]", p, page_name(p), r, shop::rows[p].load(), r >= 0 && r < int(shop_page[p].size()) ? shop_page[p][r].text : "-"); }
        if (z) { t += " zones"; for (auto k : z->kind) t += std::format(" {:x}", k); t += std::format(" hidden {:x} finishes", hidden_of(m2)); for (int k = 0; k < kZones; ++k) if (z->zones >> k & 1) if (const int f = fin_of(m2, k)) t += std::format(" {}={}", k, f); t += std::format(" body {:x}", v.valid() ? body_kind(v) : 0); const auto a = v.valid() ? tints::entity(sc::game_image_base(), v) : 0; uint32_t id = 0; if (a) rd(a + 0x9C, id); for (const auto& l : live_cars) if (l.ecs == id) { t += " shown"; for (auto k : l.has.kind) t += std::format(" {:x}", k); } } return say(t); }
#ifdef RCB_TEST
    else if (c == "areas") {   // areas: the color areas of this car, their materials ("No Outline" needs them), curated liveries, what is hidden and what is switched off in the game
        const auto m2 = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; const auto* z = zones_of(m2); say(std::format("areas {:016x}: zones {:x}, hidden {:x}, finishes {} ({} kinds), seats {} dashboard {} trim {}, surfaces {}", m2, z ? z->zones : 0u, hidden_of(m2), kFinishes, finishes.size(), in_fin_of(m2, 0), in_fin_of(m2, 1), in_fin_of(m2, 2), surface_parts.size()));
        for (const auto& a : area_lines) if (a.model == m2) { std::string t = std::format("area bit {} materials", a.bit); for (const auto k : a.numbers) { bool off = false; for (uint32_t i = 0; i < rcb::pieces::g_off_count; ++i) off |= rcb::pieces::g_off[i].model == m2 && rcb::pieces::g_off[i].piece == k; t += std::format(" {}{}", k, off ? " (off)" : ""); } say(t); }
        for (const auto& u : curated) if (u.model == m2) { std::string t = std::format("curated {} \"{}\" piece {}:", u.number, u.name, livery_named(m2, u.name)); for (const auto& [bit, paint] : u.sets) t += std::format(" {}={:x}", bit, paint); say(t); }
        return say(std::format("switched: {} materials off, {} parts changed, livery piece {}", rcb::pieces::g_off_count, rcb::pieces::g_swap_count, choice_of(m2).piece[0])); }
    else if (c == "extras") {   // extras: the parts this car wears in the places of carry::kExtra; extras 1: puts one on every place the car has parts for (to see them come along to a new body)
        if (!v.valid()) return say("no car"); int put = 0; in >> put; std::string t;
        if (put) for (const auto s : carry::kExtra) { uint32_t found[32]{}; const unsigned n = shop::parts_for(v.lo, v.hi, s, found);
            for (unsigned i = 0; i < n; ++i) if (!carry::none(found[i]) && !carry::never_sold(found[i]) && found[i] != uint32_t(worn(v, s))) { inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, found[i], false); break; } }
        for (const auto& [slot, item] : extras_on(v)) t += std::format(" {:08x}:{:x}", slot, item);
        return say("extra parts:" + (t.empty() ? std::string(" none") : t)); }
    else if (c == "surface") {   // surface <zone bit 32..43> <0..4>: the surface of a named zone, as if bought and driven out (kSurfaces)
        const auto m2 = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; const auto* z = zones_of(m2); int bit = 0, s = -1; in >> bit >> s;
        if (!z || bit < kNamedBit || bit >= kNamedBit + kNamedBits || !(z->zones >> bit & 1) || s < 0 || s >= kSurfaceN) return say("surface <zone bit 32..43> <0..4>");
        set_surface_saved(finish_for(m2), bit, s); save_finishes(); show_choice(choice_of(m2)); return say(std::format("zone {} now {}", bit, kSurfaces[s])); }
    else if (c == "finish") {   // finish <zone bits, hex> <finish 0..>: as if bought and driven out; finish in <0 seats, 1 dashboard, 2 trim> <finish>
        const auto m2 = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; std::string x; int f = 0; in >> x; if (x == "in") { int i = 0; in >> i >> f; if (!m2 || i < 0 || i > 2 || f < 0 || f >= kFinishes) return say("finish in <0-2> <finish>"); finish_for(m2).in[i] = static_cast<int8_t>(f); save_finishes(); return say(std::format("inside {} gets {}", i, kFinishNames[f])); }
        in >> f; const auto w = static_cast<uint64_t>(std::strtoull(x.c_str(), nullptr, 16)); const auto* z = zones_of(m2); if (!z || !(z->zones & w) || f < 0 || f >= kFinishes) return say("finish <zones hex> <finish>");
        auto& fin = finish_for(m2); for (int k = 0; k < kZones; ++k) if (z->zones & w & 1ull << k) fin.zone[k] = static_cast<int8_t>(f); save_finishes(); fill_zones(m2); return say(std::format("zones {:x} get {}", z->zones & w, kFinishNames[f])); }
#endif
#ifdef RCB_TEST
    else if (c == "sethealth") { float b = 1, e = 1; in >> b >> e; if (b >= 0) inv.call<void>(0x0D73985FAA33551BULL, v, b); if (e >= 0) inv.call<void>(0x74B9AB107423A466ULL, v, e); return say("health set"); }   // for tests
    else if (c == "strong") { int x = 0; in >> x; inv.call<void>(0x36077FC254CEAAEAULL, v, x != 0); return say("strong"); }
    else if (c == "tough") {   // tough: the line of this car, if it has one
        const auto i = toughness.find(v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0); if (float b = 1, e = 1; i != toughness.end() && in >> b >> e) i->second.body = b, i->second.engine = e; return say(i == toughness.end() ? std::format("tough: no line for this car ({} lines)", toughness.size()) : std::format("tough: doors {:x}, tyres {}, wheels {}, lamps {}", i->second.stay, i->second.tyres, i->second.wheels, i->second.lamps)); }
#endif
    else if (c == "rims") {   // rims: what is on the car, saved and shown; rims own|game: as if chosen on the page and driven out; rims buy <item>: a rim of the game, as if bought in "Rim Style" (first "visit 1")
        std::string x, y; in >> x >> y; const auto m2 = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; if (!rim_line(m2)) return say("rims: no line for this car");
        if (x == "own" || x == "game") { auto n = choice_of(m2); n.look[kRimPick] = x == "game"; save_choice(n); rim_again(v, m2, x == "own"); }
        if (x == "buy") { shop::mine = true; inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, static_cast<uint32_t>(std::strtoul(y.c_str(), nullptr, 16)), false); shop::mine = false; if (shop::registered) shop::rim_later = true; else shop::rims_are_games(); }
        return rims_say(v, m2); }
    else if (c == "labels") {   // labels: which way the words go; labels own|borrowed: the other way from now on (own: asked anew, borrowed: as if VISE had said no); labels gone: as after a load
        std::string x; in >> x; if (x == "own") { words_back(); shop::text_way = 0; way_since = 0; way_proven = false; } if (x == "borrowed") { shop::text_way = -1; named_model = 0; own_texts.clear(); texts_in = true; names_ok = false; } if (x == "gone") send_again();
        int n = 0, is = 0; for (const auto& [label, t] : own_texts) { n += t.in; is += inv.call<bool>(kTextIs, label); }
        return say(std::format("labels: way {}, {} words wanted, {} set, the game sees {}; refused {}; tile 1 {:08x}, car name {:08x}", shop::text_way.load(), own_texts.size(), n, is, texts_bad, shop::tile_of(1), shop::word_of(shop::kWordN - 1))); }
    else if (c == "who") {   // who <hex> ...: who sits at this place of the game (reading only)
        std::string x; const auto g = scarlett::game_image_base(); while (in >> x) { const auto at = std::strtoull(x.c_str(), nullptr, 16); say(std::format("who: game+0x{:x} {}", at, rcb::who::sits(g, g + at))); } return; }
    else if (c == "entries") { unsigned n = 0; if (in >> n) entries_warn = n; return say_entries(); }   // entries [<limit for the warning>]
    else if (c == "testpage") { in >> test_page; shop_model = 1; names_ok = false; return say("test page " + std::to_string(test_page)); }
    else if (c == "slots") {   // slots [<number or -1> <hex value>]: a tint number of this car by hand; alone: what the game and we have there
        const auto g = sc::game_image_base(); int n = 0; std::string x; if (in >> n >> x) { const auto w = static_cast<uint32_t>(std::strtoul(x.c_str(), nullptr, 16)); uint32_t all[16]; std::fill(all, all + 16, w); tints::set(g, v, n < 0 ? 0xFFFFu : 1u << n, all); }
        tints::Car k{}; if (!tints::get(g, v, k)) return say("nothing known"); std::string s = std::format("rows {} -> {}, builds {}, wanted {:x}, extra {}:", k.rows, k.rows_now, k.builds, k.wanted, k.extra); for (int i = 0; i < 16; ++i) s += std::format(" {}:{:08x}/{:08x}", i, k.game[i], k.want[i]); say(s); }
    else if (c == "look") { std::string f; Choice x = choice_of(v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0); while (in >> f) { const auto e = f.find('='); if (e == std::string::npos) continue; const int n = std::atoi(f.c_str()), y = std::atoi(f.c_str() + e + 1); if (n >= 0 && n < kLooksN + 2) (n < kLooksN ? x.look[n] : x.piece[n - kLooksN]) = y; } save_choice(x); show_choice(x); return say("look set"); }   // look 0=11 2=9: numbers of LookId (8 laser, 9 its color), 10 livery, 11 logo
    else if (c == "view") { int p = 0; in >> p; if (p < 0 || p >= kPgCount) return; auto& w = views[p]; float* f = w.at; for (int i = 0; i < 7; ++i) in >> f[i]; cam_page = cam_page >= 0 ? kPgCount : -1; return say("view set"); }
    else if (c == "noenter") in >> noenter_left;
    else if (c == "inputs") in >> inputs_left;   // see part_controls.inc
    else if (c == "part") return say(use_part());   // the same as the key
    else if (c == "guards") { namespace cf = rcb::crashfix; { namespace es = rcb::engine_sound; say(std::format("engine sounds {}: {} given, {} missing, {} forced by a script; thread {} (changed {} times)", es::state, es::given.load(), es::missing.load(), es::forced.load(), es::thread.load(), es::threads.load())); } if (cf::g_way[0]) { std::string t = std::format("still listed {} way", cf::still_listed.load()); for (const auto p : cf::g_way) t += std::format(" {:x}", reinterpret_cast<uintptr_t>(p) - cf::g_game); say(t); } { std::string t = std::format("dents: {} asked, {} without a place, {} left out; joints", cf::dent_asked.load(), cf::dent_none.load(), cf::dent_saved.load()); for (const auto& j : cf::dent_joint) if (const auto n = j.load()) t += std::format(" {}", n - 1); say(t); } return say(std::format("guards: color sets {} out, {} put right, {} strange; driving data {} out, {} put right, {} strange; hidden list {}; {} sounds stopped, {} repaired, {} left out, last {:08x}; {} part lists destroyed, {} hidden parts put back, thread {} (this one {})", cf::set_gone.load(), cf::set_saved.load(), cf::set_strange.load(), cf::data_gone.load(), cf::data_saved.load(), cf::data_strange.load(), rcb::pieces::g_swap_count, cf::kills.load(), cf::repaired.load(), cf::skipped.load(), cf::last_bad.load(), cf::gone.load(), cf::put_back.load(), cf::gone_thread.load(), GetCurrentThreadId())); }
    else if (c == "lid") {   // lid <joint> hx hy hz ax ay az degrees sx sy sz: tries a moving part on this car by hand (again: closes); lid: what is open
        rcb::lids::Lid l{}; if (!(in >> l.bone)) return say(std::format("windows down {} of {} known cars, open {}, written {}, still there {}, too late {}, errors {}", rcb::lids::lowered_now, rcb::lids::panes.size(), rcb::lids::open.size(), rcb::lids::writes, rcb::lids::kept, rcb::lids::late, rcb::lids::errors) + rcb::lids::told()); for (auto* f : {l.hinge, l.axis}) in >> f[0] >> f[1] >> f[2]; in >> l.angle >> l.slide[0] >> l.slide[1] >> l.slide[2]; l.model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v); l.role = 9; if (l.bone < 0) l.bone = -l.bone, l.role = 3;   // a joint with a minus: a roof that folds away
        const auto g = scarlett::game_image_base(); rcb::LampPools pools{}; const auto e = tints::entity(g, v); if (!e || !rcb::lamp_pools(pools, g)) return say("car not found"); auto& a = rcb::lids::all; size_t i = 0; while (i < a.size() && !(a[i].role == l.role && a[i].model == l.model && a[i].bone == l.bone)) ++i; if (i == a.size()) a.push_back(l); else a[i] = l;
        return say(rcb::lids::flip(uint32_t((e - pools.cars) / 0x100), rcb::at<uint32_t>(e + 0x9c), i) ? "opens" : "closes"); }
#ifdef RCB_TEST
    else if (c == "air") { const bool was = shop::mine; shop::mine = true; const auto w = worn(v, shop::kAirSlot); shop::mine = was; say(std::format("air: really on {:08x}, pairs {}, inside {}", w, shop::air_n.load(), bool(rcb::owned::inside))); }
    else if (c == "tie") return tell_ties();
#endif
    else if (c == "owned") { int n = 0; if (in >> n) rcb::owned::answer = n; return say("registration answer: " + std::to_string(rcb::owned::answer.load())); }
    else if (c == "press") { int n = 6; in >> n; rcb::owned::press_max = n; return say("continue presses: " + std::to_string(n)); }
    else if (c == "watch") { int on = 1; in >> on; shop::watch = on != 0; rcb::owned::watch = on != 0; return say(on ? "watching the shop" : "not watching"); }
    else if (c == "press") { std::string n; double ms = 200, v2 = 1; in >> n >> ms >> v2; held.push_back({n.rfind("INPUT", 0) == 0 ? natives::joaat32(n.c_str()) : static_cast<uint32_t>(std::stoul(n, nullptr, 16)), ms / 1000, static_cast<float>(v2)}); return; }   // an input of the game itself, no key goes to the window
    else if (c == "probe") {
        std::string f, rest; in >> f; std::getline(in, rest);
        if (f.find_first_of("/\\:") != std::string::npos) return say("name only");
        const auto tmp = dir / ("probe_" + std::to_string(GetTickCount64()) + ".tmp"); std::error_code ec;
        std::filesystem::copy_file(dir / f, tmp, ec);
        const auto lib = LoadLibraryW(tmp.c_str());
        const auto run = lib ? reinterpret_cast<void (*)(natives::Invoker&, NativeHandle, NativeHandle, const char*, void (*)(const char*))>(GetProcAddress(lib, "probe")) : nullptr;
        if (run) run(inv, v, player(), rest.c_str(), [](const char* t) { say(t); }); else say("probe not found");
        if (lib) FreeLibrary(lib);
        std::filesystem::remove(tmp, ec);
    }
#endif
#ifdef RCB_TEST
    else if (c == "wheelbind") {   // the skeleton data the game really uses for this car: file record, own matrix and inverse bind matrix of the right wheels and what they hang on
        const auto v = car(); const auto e = v.valid() ? tints::entity(scarlett::game_image_base(), v) : 0; if (!e) return say("car not found"); uintptr_t a = 0, s = 0; const int b0 = inv.call<int32_t>(0x3893EDB145357016ULL, v, static_cast<int32_t>(natives::joaat32("wheel_rr"))); if (!rcb::lids::joint(e, b0, a, s)) return say("no skeleton");
        const int n = rcb::at<int32_t>(s + 0x1d4); uintptr_t sk = 0; int from = -1; auto good = [](uintptr_t q) { MEMORY_BASIC_INFORMATION m{}; return q > 0x10000 && q < 0x7fffffff0000ull && !(q & 7) && VirtualQuery(reinterpret_cast<void*>(q), &m, sizeof m) && m.State == MEM_COMMIT && !(m.Protect & (PAGE_NOACCESS | PAGE_GUARD)) && q + 128 <= uintptr_t(m.BaseAddress) + m.RegionSize; };
        for (int o = 0; o < 0x260 && !sk; o += 8) { const auto q = rcb::at<uintptr_t>(s + o); if (good(q) && rcb::at<uint16_t>(q + 108) == n && good(rcb::at<uintptr_t>(q + 40)) && good(rcb::at<uintptr_t>(q + 48))) sk = q, from = o; }
        if (!sk) return say("skeleton data not found"); say(std::format("skeleton data at +{:x}, {} joints", from, n));
        for (auto name : {"wheel_lr", "wheel_rr", "wheel_rf"}) { int b = inv.call<int32_t>(0x3893EDB145357016ULL, v, static_cast<int32_t>(natives::joaat32(name)));
            for (int up = 0; up < 4 && b > 0 && b < n; ++up) { const auto r = rcb::at<uintptr_t>(sk + 40) + 80ull * b, inv_m = rcb::at<uintptr_t>(sk + 48) + 64ull * b, loc = rcb::at<uintptr_t>(sk + 56) + 64ull * b; auto f = [](uintptr_t q) { return rcb::at<float>(q); }; uintptr_t w = 0, s2 = 0; rcb::lids::joint(e, b, w, s2);
                say(std::format("{} up {} #{}: quat {:.3f} {:.3f} {:.3f} {:.3f} size {:.2f} {:.2f} {:.2f} | own x {:.2f} {:.2f} {:.2f} z {:.2f} {:.2f} {:.2f} | inverse x {:.2f} {:.2f} {:.2f} z {:.2f} {:.2f} {:.2f} | now {:.3f} {:.3f} {:.3f} {:.3f}", name, up, b, f(r), f(r + 4), f(r + 8), f(r + 12), f(r + 32), f(r + 36), f(r + 40), f(loc), f(loc + 4), f(loc + 8), f(loc + 32), f(loc + 36), f(loc + 40), f(inv_m), f(inv_m + 4), f(inv_m + 8), f(inv_m + 32), f(inv_m + 36), f(inv_m + 40), w ? f(w) : 9, w ? f(w + 4) : 9, w ? f(w + 8) : 9, w ? f(w + 12) : 9)); b = rcb::at<uint16_t>(r + 70); } }
        return;
    }
    else if (c == "wheelflag") { int x = 1; if (in >> x) rcb::wheelturn::on = x != 0; return say(std::format("wheelflag {}: asked {}, given {}, old files {}, cars {}", rcb::wheelturn::on ? "on" : "off", rcb::wheelturn::asked.load(), rcb::wheelturn::given.load(), rcb::wheelturn::old.load(), rcb::wheelturn::count.load())); }
    else if (c == "wheelspin") { int n = 12; in >> n; spin_left = n; return; }   // the turn of the four wheel joints in the next frames
    else if (c == "spoil") { int n = 1, trust = 0; in >> n >> trust; rcb::lids::g_spoil = n; rcb::lids::g_trust = trust != 0; say(std::format("half-written reads: {}, believed: {}, refused so far {}", n, trust != 0, rcb::lids::refused)); }
    else if (c == "beside" || c == "go") {   // beside|go <right> <ahead> [turn]: puts me there next to my car, or lets me walk there; beside 1|2 door: at that rear door
        const auto w = own_car_near(12.f); float x = 0, y = 0, turn = 0; in >> x >> y >> turn; if (!w.valid()) return say("no car of ours near");
        const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, w, true); const float r = inv.call<float>(h::GET_ENTITY_HEADING, w), cs = std::cos(r), sn = std::sin(r); const vise::Vec3 to{p.x + cs * x - sn * y, p.y + sn * x + cs * y, p.z + .35f};
        if (c == "beside") { inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, player(), to, false, false, false, 0.f); inv.call<void>(h::SET_ENTITY_HEADING, player(), r + turn); } else glide_to = to, glide_left = 6;
        return say("walks"); }
    else if (c == "hold") { std::string n; double ms = 200, v2 = 1; in >> n >> ms >> v2; held.push_back({static_cast<uint32_t>(std::stoul(n, nullptr, 16)), ms / 1000, static_cast<float>(v2)}); return; }
#endif
    else if (!v.valid()) say("no car");
    else if (c == "item") { std::string m; in >> m; inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, static_cast<uint32_t>(std::stoul(m, nullptr, 16)), false); }
    else if (c == "paint") {
        int r = 0, g = 0, b = 0; in >> r >> g >> b;
        const auto all = sc::enumerate_paint_mod_items(inv);
        for (auto s : kSlots) { uint32_t item = 0;
            if (sc::find_closest_paint_mod_item(all, uint8_t(r), uint8_t(g), uint8_t(b), s, item)) inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, item, false); }
        say("paints known: " + std::to_string(all.size()));
    }
#ifdef RCB_TEST
    else if (c == "variant") { int n = -1; float low = trial_low; in >> n; if (in >> low) trial_low = low; trial_force = n; say(std::format("variant {}: state {}, floor {}, {} rows, indoors {}, {} MB free", n, trial.state, trial_low, shop_page[kPgVariant].size(), shop::indoors.load(), free_commit() >> 20)); }
#endif
    else if (c == "door") { int d = 0; in >> d; inv.call<void>(h::SET_VEHICLE_DOOR_OPEN, v, int32_t{d}, false, false); }
    else if (c == "turnforce") in >> rcb::g_turn_force;
    else if (c == "turnorder") { std::string o; in >> o; std::snprintf(rcb::g_turn_front, sizeof rcb::g_turn_front, "%s", o.c_str()); for (auto& m : rcb::g_looks) rcb::turn_roles(m); }
    else if (c == "turnlamps") { for (float& x : rcb::g_turn) in >> x; }   // turnlamps <six strengths>: see lights_glass.hpp
    else if (c == "highbeam") { std::string x; in >> x; const bool on = x != "off"; if (on) inv.call<void>(h::SET_VEHICLE_LIGHTS, v, int32_t{2}); inv.call<void>(h::SET_VEHICLE_FULLBEAM, v, on); say(on ? "high beam on" : "high beam off"); }
    else if (c == "laser") {
        const auto low = [](std::string t) { std::erase(t, ' '); for (char& q : t) q = static_cast<char>(std::tolower(static_cast<unsigned char>(q))); return t; };
        std::string x, y; float z = 0; in >> x; const int side = x == "off" ? 0 : x == "left" ? 1 : x == "right" ? 2 : x == "both" ? 3 : -1;
        if (side >= 0) { Choice n = choice_of(inv.call<uint64_t>(h::GET_ENTITY_MODEL, v)); n.look[kLaser] = side; bool found = true;
            if (in >> y) { found = low(y) == "same"; if (found) n.look[kLaserColor] = 0; for (int i = 1; i < static_cast<int>(std::size(kLampColors)); ++i) if (low(kLampColors[i].label) == low(y)) { n.look[kLaserColor] = i; found = true; } }
            save_choice(n); show_choice(n); say(found ? "laser set" : "laser set, but this color is not in the list"); }
        else if (x == "force") { in >> y; rcb::laser::g_force = y == "on" ? 1 : y == "off" ? 0 : -1; }
        else if (x == "clear") { int n = -1; in >> n; if (n >= 0 && n < rcb::laser::kClearN) { Choice q = choice_of(inv.call<uint64_t>(h::GET_ENTITY_MODEL, v)); q.look[kLaserClear] = n + 1; save_choice(q); show_choice(q); say("laser " + std::to_string(10 * n) + "% transparent"); } }   // laser clear 0..9
        else if (x == "tune") { in >> y >> z; say(rcb::laser::tune_to(y, z) ? "tuned " + y : "names: reach ground inward width start longest layer shop shopday glow day point pointrange spot spotrange lead"); }
        else if (x == "try") { int b = -1; in >> b >> z; rcb::laser::g_try = z; rcb::laser::g_try_bone = b > 0 && b < 256 && z > 0 && z < 400 ? b : -1; }
        say(rcb::laser::state()); }
    else if (c == "lights") { int d = 2; in >> d; inv.call<void>(h::SET_VEHICLE_LIGHTS, v, int32_t{d}); }
    else if (c == "livery") { int i = 0; in >> i; if (i >= 0) relivery(i); }
    else if (c == "color") { int i = 0; in >> i; if (i >= 0 && i < static_cast<int>(std::size(kPaints))) repaint(i); }
#ifdef RCB_TEST
    else if (c == "kind") { int k = 0; uint32_t w = 0; in >> k >> std::hex >> w; auto* z = zones_of(v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0); if (!z || k < 0 || k >= kZones) return say("kind <zone 0-31> <paint>"); z->kind[k] = w; return say(std::format("zone {} gets {:08x}, not saved", k, w)); }   // any paint of the game, to compare them
#endif
    else if (c == "zone") { unsigned w = 0; int i = 0; in >> std::hex >> w >> std::dec >> i; rezone(w, i); }
    else if (c == "engine") inv.call<void>(h::SET_VEHICLE_ENGINE_ON, v, true, true, false);
    else if (c == "info") {
        std::ostringstream o; o << std::hex << "model " << inv.call<uint64_t>(h::GET_ENTITY_MODEL, v);
        for (auto s : kSlots) o << " paint " << static_cast<uint32_t>(inv.call<int32_t>(h::GET_CURRENT_MOD_ITEM_IN_SLOT, v, s));
        say(o.str() + " at " + show(inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, v, true)));
        for (auto n : {"wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr", "headlight_l", "headlight_r", "taillight_l", "taillight_r", "door_dside_f", "bonnet", "boot"}) {
            const auto i = inv.call<int32_t>(0x3893EDB145357016ULL, v, static_cast<int32_t>(natives::joaat32(n)));
            say(std::string(n) + " #" + std::to_string(i) + (i >= 0 ? " " + show(inv.call<vise::Vec3>(0xCB97E35A7D305AF1ULL, v, i)) : ""));
        }
    }
}
void VISE_CALL pick(void* user) { wanted = static_cast<int>(reinterpret_cast<intptr_t>(user)); }
void VISE_CALL tint(void* user) { colour = static_cast<int>(reinterpret_cast<intptr_t>(user)); }
void VISE_CALL draw(void* user) { art = static_cast<int>(reinterpret_cast<intptr_t>(user)); }
void relivery(int i) {   // the last row removes the hawk: same car, body without it
    const auto v = car(); const auto now = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; const int body = hawk_of(now);
    if (body < 0) return say("sit in the Trackhawk first");
    if (inv.call<float>(h::GET_ENTITY_SPEED, v) > 1.f) return say("stop the car first");
    if (i >= static_cast<int>(std::size(kLivery))) return body >= kFronts ? say("the hawk is already off") : start(kHawks[1][body % kFronts], true);
    auto* z = zones_of(now); const uint32_t kind = nearest(kLivery[i].item); if (!z || !kind) return say("this color is not known");
    const auto old = z->kind[kHawkAt]; z->kind[kHawkAt] = kind; say(std::string("livery ") + kLivery[i].label);
    if (body < kFronts && !fill_zones(now)) { z->kind[kHawkAt] = old; return say("the hawk can't be colored here"); }
    save_zones(); if (body >= kFronts || live_state != 1) start(kHawks[0][body % kFronts], true, true);
}
void rezone(uint64_t which, int i);
void refront(int i) {   // front logo of the Trackhawk: 0 Jeep letters, 1 winged hawk, 2 hidden (body color)
    const auto v = car(); const int body = v.valid() ? hawk_of(inv.call<uint64_t>(h::GET_ENTITY_MODEL, v)) : -1;
    if (body < 0) return say("sit in the Trackhawk first");
    if (i < 0 || i > kFronts) return;
    if (const auto m = kHawks[body / kFronts][body % kFronts]; pieces_of(m, 1)) { auto c = choice_of(m); c.piece[1] = i; save_choice(c); show_choice(c); return say("front logo changed"); }
    if (i == kFronts) return rezone((kFront | kFrontEdge), kLikeBody);
    auto& kind = zones_of(kTrackhawk)->kind; const bool hidden = kind[7] == kLikeKind && kind[16] == kLikeKind;
    if (body % kFronts == i) return hidden ? rezone((kFront | kFrontEdge), kOriginal) : say("this logo is already on");
    if (hidden) { kind[7] = kind[16] = 0; save_zones(); }   // the other logo must not come up hidden
    start(kHawks[body / kFronts][i], true);
}
void rezone(uint64_t which, int i) {   // i: number in kZonePaints, kOriginal, kLikeBody or kNoColor
    const auto v = car(); const auto now = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; auto* z = zones_of(now);
    if (!z) return say("sit in one of the Modded Bodies cars first");
    if (!(which &= z->zones)) return say("nothing ticked that this car has");
    if (i == kNoColor) { finish_for(now).hidden |= which; save_finishes(); show_choice(choice_of(now)); return say(std::format("zones {:x} hidden", which)); }
    if (inv.call<float>(h::GET_ENTITY_SPEED, v) > 1.f) return say("stop the car first");
    uint32_t kind = 0;
    if (i >= 0 && i < static_cast<int>(std::size(kZonePaints))) kind = kZonePaints[i].kind;
    else if (i == kLikeBody) kind = kLikeKind;
    const auto old = *z; for (int k = 0; k < kZones; ++k) if (which >> k & 1) z->kind[k] = kind;
    if (!fill_zones(now)) { *z = old; return say("grille and logo colors not possible here"); }
    save_zones(); if (hidden_of(now) & which) { finish_for(now).hidden &= ~which; save_finishes(); show_choice(choice_of(now)); }
    if (live_state != 1) start(now, true, true);
    say("zones colored");
}
void mix_colors(ZoneSet& z, Finish& fin, const std::vector<Job>& list) {   // what was bought, in the order it was bought: a later purchase wins
    auto in_order = list; std::stable_sort(in_order.begin(), in_order.end(), [](const Job& a, const Job& b) { return a.at < b.at; });
    uint64_t by_curated = 0;   // hidden by a curated livery earlier in this list: a later one, or leaving it (value -1), shows that again
    for (const auto& j : in_order) {
        if (j.page == kPgCurated) { fin.hidden &= ~by_curated; by_curated = 0; if (j.value < 0 || j.value >= static_cast<int>(curated.size())) continue;
            for (const auto& [bit, paint] : curated[j.value].sets) if (z.zones >> bit & 1) { if (!paint) { fin.hidden |= 1ull << bit; by_curated |= 1ull << bit; continue; } fin.hidden &= ~(1ull << bit); uint32_t kind = 0; int f = 0; split_paint(paint, kind, f); z.kind[bit] = kind; fin.zone[bit] = static_cast<int8_t>(f); } continue; }
        if (const uint64_t mat = z.zones & page_mat(z.model, j.page)) { for (int k = 0; k < kZones; ++k) if (mat >> k & 1) {
            if (j.value >= kSurfaceRow) { set_surface_saved(fin, k, j.value - kSurfaceRow); continue; } fin.zone[k] = static_cast<int8_t>(j.value); if (zone_mat_page(j.page)) set_surface_saved(fin, k, 0); }   // a finish = the painted surface
            continue; }
        const uint64_t which = z.zones & (j.page == kPgShape ? kLogos : page_zones(z.model, j.page)); const int i = j.page != kPgShape ? j.value : j.value == 2 ? kLikeBody : kOriginal;
        if (i == kNoColor) { fin.hidden |= which; continue; } if (j.page != kPgShape) fin.hidden &= ~which;
        const uint32_t kind = i >= 0 ? kZonePaints[i].kind : i == kLikeBody ? kLikeKind : 0; for (int k = 0; k < kZones; ++k) if (which >> k & 1) z.kind[k] = kind; }
}
bool take_colors(uint64_t m, const std::vector<Job>& list) {   // mixed in, checked against the game and saved; false: nothing changed
    auto* z = zones_of(m); if (!z) return false; const auto old = *z; const auto old_fin = finish_for(m); mix_colors(*z, finish_for(m), list);
    if (!fill_zones(m)) { *z = old; finish_for(m) = old_fin; return false; } save_zones(); save_finishes(); show_choice(choice_of(m)); return true;
}
void keep_colors(NativeHandle v) {   // a color and another body bought in one visit: the color was chosen on this body, so it is kept for it; the new body gets it too, if it can (28 Dec 2026: it was lost)
    if (jobs.empty()) return; const auto now = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v);
    auto list = jobs; if (hawk_of(now) >= 0) std::erase_if(list, [](const Job& j) { return j.page == kPgShape && j.value < kFronts; });   // the Trackhawk's two logos are models, not colors
    if (take_colors(now, list)) say("colors kept for the body that goes");
}
bool recolor(const std::vector<Job>& list) {   // everything that is a color of a piece, with one fresh car
    const auto v = car(); const auto now = v.valid() ? inv.call<uint64_t>(h::GET_ENTITY_MODEL, v) : 0; if (!zones_of(now)) return say("this body has no such colors"), false;
    if (!take_colors(now, list)) return say("grille and logo colors not possible here"), false;
    if (live_state != 1) start(now, true, true); say("colors changed"); return true;
}
void repaint(int i) {
    const auto v = car();
    if (!v.valid()) return say("sit in the car first");
    const auto now = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v);
    const bool ok = family_of(now) >= 0;
    if (ok) {
        // these cars come with a red pearl finish, which turns black into dark red and blue into purple
        if (factory_finish(worn(v, kFinish))) inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, kPlainFinish, false);
        inv.call<void>(h::SET_VEHICLE_MOD_ADD, v, kPaints[i].item, false); return say(std::string("painted ") + kPaints[i].label); }
    say("colors work on the Modded Bodies cars");
}
void menu() {
    const auto m = GetModuleHandleW(L"vise-menu.asi");
    if (!m) return;
    const auto get = reinterpret_cast<const vise_menu_ext_v1*(VISE_CALL*)()>(GetProcAddress(m, "vise_menu_get_ext_v1"));
    const auto* ext = get ? get() : nullptr;
    if (!vise_menu_ext_compatible(ext)) return;
    vise_menu_ext_handle_t out{};
    // bodies and paint are picked in the car mod shops (Pro Builds > Variants); this menu keeps only what the shops do not have
    ext->register_submenu("modded_bodies_livery", "Modded Bodies: livery", "Sit in the Trackhawk: color the hawk or remove it.", &out);
    for (intptr_t i = 0; i < static_cast<intptr_t>(std::size(kLivery)); ++i)
        ext->register_action("modded_bodies_livery", kLivery[i].label, "Changes the hawk only.", &draw, reinterpret_cast<void*>(i), &out);
    ext->register_action("modded_bodies_livery", "Remove the hawk", "Pick a color to bring it back.", &draw, reinterpret_cast<void*>(static_cast<intptr_t>(std::size(kLivery))), &out);
    // from the front, left to right: square 1 is zone 7
    static vise_menu_ext_handle_t ticks[9]{};
    const auto tick_fn = +[](void* user, int32_t on) { const auto bit = 1u << reinterpret_cast<intptr_t>(user); if (on) picked |= bit; else picked &= ~bit; };
    const auto colors = [&](const char* page, intptr_t add, const char* about) {
        const auto fn = +[](void* user) { zone_wanted = static_cast<int>(reinterpret_cast<intptr_t>(user)); };
        for (intptr_t i = 0; i < static_cast<intptr_t>(std::size(kZonePaints)); ++i) ext->register_action(page, kZonePaints[i].label, about, fn, reinterpret_cast<void*>(i + add), &out);
        ext->register_action(page, "Same as the body", about, fn, reinterpret_cast<void*>(kLikeBody + add), &out);
        ext->register_action(page, "Original color", about, fn, reinterpret_cast<void*>(kOriginal + add), &out);
    };
    ext->register_submenu("modded_bodies_grille", "Modded Bodies: grille", "Sit in the Trackhawk, tick the squares and pick a color.", &out);
    for (int i = 1; i <= 7; ++i) ext->register_toggle("modded_bodies_grille", ("Square " + std::to_string(i)).c_str(), "Seen from the front, 1 is on the left. Only ticked squares get the color.", 1, tick_fn, reinterpret_cast<void*>(static_cast<intptr_t>(7 - i)), &ticks[7 - i]);
    const auto part = [&](const char* page, const char* label, const char* about, std::atomic<bool>& flag) {
        ext->register_toggle(page, label, about, flag ? 1 : 0, +[](void* user, int32_t on) { *static_cast<std::atomic<bool>*>(user) = on != 0; }, &flag, &out); };
    part("modded_bodies_grille", "Outline (frame)", "The color goes on the frame of the ticked squares.", grille_frame);
    part("modded_bodies_grille", "Fill (behind the mesh)", "The color goes inside the ticked squares.", grille_in);
    ext->register_action("modded_bodies_grille", "Tick all squares", "The next color goes on all seven.", +[](void* user) {
        picked |= kGrille; const auto* e = static_cast<const vise_menu_ext_v1*>(user); for (int k = 0; k < 7; ++k) e->set_toggle_state(ticks[k], 1); }, const_cast<vise_menu_ext_v1*>(ext), &out);
    ext->register_action("modded_bodies_grille", "Untick all squares", "Then tick only the ones you want.", +[](void* user) {
        picked &= ~kGrille; const auto* e = static_cast<const vise_menu_ext_v1*>(user); for (int k = 0; k < 7; ++k) e->set_toggle_state(ticks[k], 0); }, const_cast<vise_menu_ext_v1*>(ext), &out);
    colors("modded_bodies_grille", 0, "Colors the ticked squares.");
    ext->register_submenu("modded_bodies_logo", "Modded Bodies: logos", "Sit in one of the cars, tick front or rear and pick a color.", &out);
    ext->register_toggle("modded_bodies_logo", "Front logo", "Only ticked logos get the color.", 1, tick_fn, reinterpret_cast<void*>(intptr_t{7}), &ticks[7]);
    ext->register_toggle("modded_bodies_logo", "Rear logo", "Only ticked logos get the color.", 1, tick_fn, reinterpret_cast<void*>(intptr_t{8}), &ticks[8]);
    part("modded_bodies_logo", "Outline", "The color goes on the edge of the ticked logos.", logo_edge);
    part("modded_bodies_logo", "Fill", "The color goes on the ticked logos themselves (BMW: the blue quarters).", logo_fill);
    part("modded_bodies_logo", "White quarters (BMW)", "The color goes on the two white quarters of the ticked BMW badges.", logo_white);
    colors("modded_bodies_logo", 1000, "Colors the ticked logos.");
    ext->register_submenu("modded_bodies_front", "Modded Bodies: front logo", "Sit in the Trackhawk and pick its front logo.", &out);
    static constexpr const char* fronts[] = {"Jeep letters", "Trackhawk wings", "Hide the logo (body color)"};
    for (intptr_t i = 0; i <= kFronts; ++i) ext->register_action("modded_bodies_front", fronts[i], "Changes the logo on the nose.", +[](void* user) { front_wanted = static_cast<int>(reinterpret_cast<intptr_t>(user)); }, reinterpret_cast<void*>(i), &out);
    ext->register_submenu("modded_bodies_edge", "Modded Bodies: hawk outline", "Sit in the Trackhawk and pick a color for the edge of the hawk on the doors.", &out);
    colors("modded_bodies_edge", 2000, "Colors the edge of the hawk. Original: same as the hawk.");
    menu_done = true;
    say("menu page added");
}
// One key for everything that opens on our cars. Sitting in the car: the sunroof. Standing at the car: the part next to you (door, rear door, hood, trunk).
struct Part { int door; float x, y; };   // the doors the game knows itself
// Door numbers as seen in the game (1 Jan 2027, picture per number): 0 front left, 2 front right, 4 hood, 5 trunk; 1 and 3 the rear doors. 9, 10 and 11 do nothing.
constexpr Part kParts4[] = {{0, -.95f, .15f}, {2, .95f, .15f}, {4, 0.f, 2.1f}, {5, 0.f, -2.2f}}, kRearDoors[] = {{1, -.95f, -.8f}, {3, .95f, -.8f}};
std::map<std::pair<uint32_t, int>, bool> door_open;
bool our_model(uint64_t m) { for (const auto& b : bodies) if (!b.stock && b.model == m) return true; for (const auto& a : kHawks) for (const auto b : a) if (b == m) return true; return false; }
NativeHandle own_car_near(float best) {   // the closest of our cars. From the game's own list of cars: GET_CLOSEST_VEHICLE closed the game before
    NativeHandle out{}; static rcb::PoolCar pool[2048]; const int pooled = rcb::pool_cars(scarlett::game_image_base(), pool, int(std::size(pool)));
#ifdef RCB_TEST
    if (slow_walk) old_walk();
#endif
    vise::Vec3 p{}; bool ready = false;
    for (int k = 0; k < pooled; ++k) {
        if (!our_model(pool[k].model)) continue; const auto one = sc::handle_of_entity(pool[k].at); if (!one.valid() || !exists(one)) continue;
        if (!ready) { p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, player(), true); ready = true; }
        const auto c = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, one, true); if (const float d = std::hypot(c.x - p.x, c.y - p.y, c.z - p.z); d < best) best = d, out = one;
    }
    return out;
}
std::string use_part() {
    static const auto game = scarlett::game_image_base(); const auto me = player(); auto v = car(); const bool in = v.valid();
    if (!in) v = own_car_near(6.f);
    if (!v.valid()) return "no car here"; const auto model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, v); if (!our_model(model)) return "not one of our cars";
    rcb::LampPools pools{}; const auto e = tints::entity(game, v); if (!e || !rcb::lamp_pools(pools, game) || e < pools.cars || (e - pools.cars) % 0x100) return "car not found"; const auto index = uint32_t((e - pools.cars) / 0x100), ecs = rcb::at<uint32_t>(e + 0x9c);
    if (in) { for (size_t i = 0; i < rcb::lids::all.size(); ++i) if (const auto& l = rcb::lids::all[i]; l.model == model && (l.role == 0 || l.role == 3)) { const bool on = rcb::lids::flip(index, ecs, i); return std::string(l.role ? "roof " : "sunroof ") + (on ? "opens" : "closes"); } return "this car has no sunroof that opens"; }
    const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true), o = inv.call<vise::Vec3>(0xD3651963B68394E5ULL, v, p);   // GET_OFFSET_FROM_ENTITY_GIVEN_WORLD_COORDS
    float best = 1.7f; int door = -1; size_t lid = ~size_t{0}; const auto near_ = [&](float x, float y) { return std::hypot(o.x - x, o.y - y); };
    for (const auto& k : kParts4) if (const float d = near_(k.x, k.y); d < best) best = d, door = k.door;
    if (rear_seats(model)) for (const auto& k : kRearDoors) if (const float d = near_(k.x, k.y); d < best) best = d, door = k.door;
    for (size_t i = 0; i < rcb::lids::all.size(); ++i) { const auto& l = rcb::lids::all[i]; if (l.model != model || !l.role) continue; float lx = 0, ly = -1; rcb::lids::leaf(l, 0, lx, ly); if (const float d = near_(l.hinge[0] * 1.05f, l.hinge[1] + .75f * ly); d < best) best = d, door = -1, lid = i; }
    if (lid != ~size_t{0} && door < 0) return rcb::lids::flip(index, ecs, lid) ? "rear door opens" : "rear door closes";
    if (door < 0) return "stand closer to a door, the hood or the trunk";
    auto& now = door_open[{ecs, door}]; now = !now; if (door_open.size() > 200) door_open.clear();
    if (now) inv.call<void>(h::SET_VEHICLE_DOOR_OPEN, v, int32_t{door}, false, false); else inv.call<void>(0xE02F15F695C3DB46ULL, v, int32_t{door}, false);   // SET_VEHICLE_DOOR_SHUT
    return std::format("door {} {}", door, now ? "opens" : "closes");
}
#include "part_controls.inc"
void part_key(double dt) {
#ifdef RCB_TEST
    inputs_tick(dt);
#endif
    static bool was = false; const auto front = GetForegroundWindow(); DWORD id = 0; if (front) GetWindowThreadProcessId(front, &id);
    const bool down = open_key && id == GetCurrentProcessId() && (GetAsyncKeyState(open_key) & 0x8000); if (down && !was) say(use_part()); was = down;
    static const auto game = scarlett::game_image_base(); static bool hooked = false; if (!hooked && hook_turn()) { hooked = true; const auto e = rcb::lids::hook(game); say(e.empty() ? "rear doors: the game's own door calls are followed" : "rear doors: door calls can't be followed: " + e); say_hooks("doors"); }
    static bool turned = false; if (!turned && hook_turn()) { turned = true; for (const auto& b : bodies) if (!b.stock) rcb::wheelturn::add(b.model); for (const auto& h : kHawks) for (const auto m : h) rcb::wheelturn::add(m);
        const auto e = rcb::wheelturn::hook(game); say(e.empty() ? std::format("right wheels: turned like the game's own on {} cars", rcb::wheelturn::count.load()) : "right wheels: can't be turned: " + e); say_hooks("wheels"); }
    rcb::lids::calls(game); static bool own_ok = true; if (own_ok && !guarded(&part_controls, dt)) { own_ok = false; say("the game's controls for doors and roofs are switched off after an error"); }
    static int glass_bad = 0; if (const int n = rcb::rearglass::tick(game); n < 0 && n != glass_bad) { glass_bad = n; say("rear windows: stopped after an error " + std::to_string(n)); }
#ifdef RCB_TEST
    if (spin_left > 0) { --spin_left; const auto v = car(); const auto e = v.valid() ? tints::entity(game, v) : 0; std::string t = "spin"; static float was[4]{};   // turn of each wheel joint about the car's axle, degrees; + = the top goes forward
        if (e) { const char* n[4] = {"wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr"}; for (int k = 0; k < 4; ++k) { uintptr_t a = 0, s = 0; const int b = inv.call<int32_t>(0x3893EDB145357016ULL, v, static_cast<int32_t>(natives::joaat32(n[k]))); if (!rcb::lids::joint(e, b, a, s)) continue; const auto j = rcb::lids::get(a);
            const float deg = -2 * std::atan2(j.turn[0], j.turn[3]) * 57.29578f; float step = std::remainder(deg - was[k], 360.f); was[k] = deg; t += std::format(" | {} #{} {:.1f} step {:+.1f} q {:.3f} {:.3f} {:.3f} {:.3f} size {:.2f} {:.2f} {:.2f}", n[k] + 6, b, deg, step, j.turn[0], j.turn[1], j.turn[2], j.turn[3], j.size[0], j.size[1], j.size[2]); } } say(t); }
#endif
    static int bad = 0; int lid_n = 0; timed("-lids", [&] { lid_n = rcb::lids::tick(game, dt); }); if (const int n = lid_n; n < 0 && n != bad) { bad = n; say("rear doors and sunroofs: stopped after an error " + std::to_string(n)); }
}
rcb::LampTune lamp;
long long lamp_ticks = 0, lamp_sets = 0; int lamp_last = 0;
void light_up(double dt) {   // white headlights, flares and red tail lights on our own cars
    static const auto ours = [] { std::vector<uint64_t> m; for (const auto& b : bodies) if (!b.stock) m.push_back(b.model); for (const auto& a : kHawks) for (const auto b : a) m.push_back(b); return m; }();
    static const auto game = scarlett::game_image_base();
    lamp_last = rcb::lamps(game, ours.data(), ours.size(), dt, lamp); ++lamp_ticks; if (lamp_last > 0) lamp_sets += lamp_last;
    static bool first = true; if (first && hook_turn()) { first = false; rcb::pieces::game_base = game; rims_start(); show_all();
        vise::core::NearHook::search_below(reinterpret_cast<const void*>(game));
        std::string e, x, late; { vise::core::NearHook::Batch batch; e = rcb::crashfix::install(game, &batch); if (engine_sounds) x = rcb::engine_sound::install(game, sound_pairs(), &batch); batch.commit(&late); }   // one stop for all of them
        if (!late.empty()) { if (e.empty()) e = "not all put in: " + late; if (engine_sounds && x.empty()) x = rcb::engine_sound::state = "not possible: " + late; }
        say(e.empty() ? "crash guards: ready" : "crash guards: not possible: " + e);
        if (engine_sounds) say(x.empty() ? std::format("engine sounds: ready for {} cars", rcb::engine_sound::g_count) : "engine sounds: " + x);
        say_hooks("crash guards"); }
    { namespace cf = rcb::crashfix; static uint32_t was = 0; if (const uint32_t n = cf::repaired + cf::skipped; n != was) { was = n; say(std::format("crash guards: a broken sound was caught ({} repaired, {} left out, last {:08x})", cf::repaired.load(), cf::skipped.load(), cf::last_bad.load())); } }
    { const auto v = car(); const auto e = v.valid() ? tints::entity(game, v) : 0; rcb::g_me = e ? rcb::at<uint32_t>(e + 0x9C) : 0; { static double near_wait = 0; if (e && our_model(inv.call<uint64_t>(h::GET_ENTITY_MODEL, v))) rcb::g_near = rcb::g_me; else if ((near_wait -= dt) <= 0) { near_wait = 1; NativeHandle n{}; timed("-near", [&] { n = own_car_near(60.f); }); const auto a = n.valid() ? tints::entity(game, n) : 0; rcb::g_near = a ? rcb::at<uint32_t>(a + 0x9C) : 0; } }
      rcb::g_back = e && inv.call<vise::Vec3>(0x95BE623A0D24F67EULL, v, true).y < -.4f; }   // GET_ENTITY_SPEED_VECTOR, in the car's own directions
    static double sun_wait = 0; if ((sun_wait -= dt) <= 0) { sun_wait = 1; const auto v = car(); const int hour = inv.call<int32_t>(0x3D4E6E6637D30DF7ULL); const float rain = inv.call<float>(0x3ECFDDB46CE4A0B3ULL);   // GET_CLOCK_HOURS, GET_RAIN_LEVEL
        rcb::g_strong = hour < 7 || hour >= 20 || (v.valid() && inv.call<int32_t>(0xA89B909E4BE89767ULL, v) > 0) ? .5f : hour >= 9 && hour < 17 ? (rain > .05f ? 2.5f : 6.f) : rain > .05f ? 1.f : 2.f; }   // found by eye on the M2's strips, 2026-12-26
    static int laser_was = 0; int laser_n = 0; timed("-laser", [&] { laser_n = rcb::laser::tick(inv, game, car(), dt); }); if (const int n = laser_n; n != laser_was) { laser_was = n; if (n < 0) say(n == -1 ? "laser: not possible on this game version" : "laser: an error was caught"); }
    static int look_was = 0, piece_was = 0; int a = 0, b = 0; timed("-looks", [&] { a = rcb::look_tick(game, dt); }); timed("-pieces", [&] { b = rcb::crashfix::pieces_tick(dt); });
    if (a < 0 && a != look_was) say(a == -1 ? "lamps, windows and seats: not possible on this game version" : "lamps, windows and seats: stopped for a moment after an error"); look_was = a;
    if (b < 0 && b != piece_was) say("liveries and logos can't be switched: " + std::to_string(b)); piece_was = b;
}
void VISE_CALL tick(void*, double dt) {
    if (!inv.ready()) return;
    hooks_taken = false;
#ifdef RCB_TEST
    if (rcb::owned::watch) if (const auto q = rcb::owned::words(); !q.empty()) say("asked: " + q);
    if (const auto q = rcb::owned::wrote_words(); !q.empty()) say(q);
    if (glide_left > 0) { glide_left -= dt; const auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, player(), true); const float x = glide_to.x - p.x, y = glide_to.y - p.y, d = std::hypot(x, y), s = (std::min)(d, float(1.5 * dt)); if (d < .05f) glide_left = 0; else inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, player(), vise::Vec3{p.x + x / d * s, p.y + y / d * s, p.z}, false, false, false, 0.f); }
    for (auto& x : held) { inv.call<bool>(0x045C4FA1175DA798ULL, int32_t{0}, x.control, x.value); x.left -= dt; }
    if (shop::watch) { static uint32_t seen_n = 0; std::string t; for (const uint32_t n = shop::event_n; seen_n != n; ++seen_n) { const auto& e = shop::events[seen_n & 1023]; t += std::format("{}{} {:08x} -> {} ", t.empty() ? "" : "| ", char(e.what), e.a, e.r); } if (!t.empty()) say(t); }
    std::erase_if(held, [](const Held& x) { return x.left <= 0; });
#endif
#ifdef RCB_TEST
    for (auto& j : job_times) j.now = 0; const double t0 = now_ms();
    struct Whole { double a; ~Whole() { const double ms = now_ms() - a; add_time("all", ms); if (ms < times_over || times_lines > 400) return; ++times_lines; std::string t; for (const auto& j : job_times) if (j.now > .15) t += std::format(" {} {:.2f}", j.name, j.now); say("slow tick:" + t); } } whole{t0};
#endif
    timed("lamps", [&] { light_up(dt); });
    static bool names_go = true; if (names_go && !guarded(&car_names, dt)) { names_go = false; say("the names of the cars are switched off: error"); }
    static bool key_ok = true; bool fine = true; timed("parts", [&] { fine = !key_ok || guarded(&part_key, dt); }); if (!fine) { key_ok = false; say("the key for doors and sunroofs is switched off after an error"); }
    if (!menu_done) menu();
    if (shop_state >= 0) timed("pick", [&] { pick_tick(dt); });
    timed("colors", [&] { fine = live_state < 0 || guarded(&live_colors, dt); }); if (!fine) { live_state = -1; say("live colors switched off after an error"); }
    static bool panes_ok = true; if (panes_ok && !guarded(&close_windows, dt)) { panes_ok = false; say("closing the windows is switched off after an error"); }
    static bool tough_ok = true; if (tough_ok && !guarded(&keep_tough, dt)) { tough_ok = false; say("keeping doors, wheels and lamps on is switched off after an error"); }
    static bool anew_ok = true; if (anew_ok && !guarded(&shop_anew, dt)) { anew_ok = false; say("a new look of the shop after a change of the body is switched off: error"); }
    timed("shop", [&] { fine = shop_state < 0 || guarded(&shop_tick, dt); }); if (!fine) { shop_state = -1; shop::live = false; say("Variants switched off: the shop data is not as expected"); }
    static bool views_ok = true; timed("view", [&] { fine = !views_ok || shop_state <= 0 || guarded(&shop_view, dt); }); if (!fine) { views_ok = false; say("the views of our shop pages are switched off after an error"); }
    timed("preview", [&] { fine = (!trial.state && (!trial_ok || shop_state <= 0)) || guarded(&trial_tick, dt); }); if (!fine && trial_ok) { trial_ok = false; say("the preview of the bodies is switched off after an error"); if (!guarded([](double) { trial_end(); }, 0)) say("the car could not be shown again"); }
    static double wait_s = 0; static int32_t inside = 0;   // note each building the car is in, once: that is how a mod shop can be recognised later
    if ((wait_s -= dt) <= 0) { wait_s = 2; const auto v = car(); const int32_t i = v.valid() ? inv.call<int32_t>(0xA89B909E4BE89767ULL, v) : 0;
        if (i != inside) { inside = i; building = 0; if (i > 0) { alignas(16) natives::AlignedVec3 at{}; uint64_t name = 0; inv.call<void>(0xC3D4FD797BAE1782ULL, i, &at, &name); const auto p = at.to_vec3(); building = name; say(std::format("car is in building {:016x} at {:.0f} {:.0f} {:.0f}", name, p.x, p.y, p.z)); } } }
    if (const int i = wanted.exchange(-1); i >= 0) start(bodies[i].model, true);
    if (const int i = colour.exchange(-1); i >= 0) repaint(i);
    if (const int i = art.exchange(-1); i >= 0) relivery(i);
    if (const int i = front_wanted.exchange(-1); i >= 0) refront(i);
    if (const int i = zone_wanted.exchange(-100); i != -100) { const unsigned p = picked;
        if (i > 1500) rezone(kHawkEdge, i - 2000);
        else if (i > 500) rezone((logo_fill ? p & (kFront | kRear) : 0) | (logo_edge ? (p & (kFront | kRear)) << 9 : 0) | (logo_white ? (p & (kFront | kRear)) << 12 : 0), i - 1000);
        else rezone((grille_frame ? p & kGrille : 0) | (grille_in ? (p & kGrille) << 9 : 0), i); }
    if (again && !swapping && !doomed.valid()) { again = false; if (const auto v = car(); v.valid()) start(inv.call<uint64_t>(h::GET_ENTITY_MODEL, v), true, true); }
    show_riders(dt);
    if (doomed.valid() && doom - dt <= 0 && exists(doomed) && anyone_in(doomed)) { doom = .5; if (++doom_tries == 1) say("somebody still sits in the old car: it stays for now"); }
    if (doomed.valid() && (doom -= dt) <= 0) {
        doom_tries = 0;
        if (exists(doomed) && !same(doomed, car()) && (tune.park || !rcb::remove_car(doomed))) {   // only on another game version: move the empty car far below and release it
            auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, doomed, true); p.z = -80.f;   // deeper than about -250 the game puts it back on the street
            inv.call<void>(h::FREEZE_ENTITY_POSITION, doomed, true);
            inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, doomed, p, false, false, false, 0.f);
            natives::AlignedHandle a(doomed);
            inv.call<void>(0xBE729DC69D64058BULL, &a);   // SET_VEHICLE_AS_NO_LONGER_NEEDED
        }
        doomed = {};
    }
    { static bool kept_ok = true; timed("own cars", [&] { fine = !kept_ok || guarded(&kept_tick, dt); }); if (!fine) { kept_ok = false; say("remembering your own cars is switched off after an error"); } }
    { static bool setup_ok = true; timed("setup", [&] { fine = !setup_ok || guarded(&setup_tick, dt); }); if (!fine) { setup_ok = false; say("ride height, power and the other setups are left alone after an error"); } }
    { static bool rims_ok = true; timed("rims", [&] { fine = !rims_ok || guarded(&rims_near, dt); }); if (!fine) { rims_ok = false; say("the rims of the cars around are left alone after an error"); } }
    if (swapping) timed("swap", [&] { step(dt); });
    else if ((look += dt) > .5) { look = 0; if (const auto v = car(); v.valid() && !same(v, fitted)) fit(v, inv.call<uint64_t>(h::GET_ENTITY_MODEL, v)); }
    if ((poll += dt) < .5) return;
    poll = 0;
    const auto file = dir / "modded_bodies.cmd"; std::error_code ec;
    if (swapping || !std::filesystem::exists(file, ec)) return;
    std::ifstream in(file); std::vector<std::string> lines; for (std::string s; std::getline(in, s);) if (!s.empty()) lines.push_back(s);
    in.close(); std::filesystem::remove(file, ec);
    for (const auto& s : lines) try { command(s); } catch (const std::exception& e) { say(std::string("bad command: ") + e.what()); }
}
} // namespace

VISE_PLUGIN_ENTRY(const vise_host_api_v1* api, vise_plugin_info_v1* info) {
    vise::Host a(api);
    if (const auto r = a.check(); r != VISE_OK) return r;
    if (const auto r = vise::fill_info(info, "modded-bodies", "0.1.0", "RealCarBodies"); r != VISE_OK) return r;
    host = api; inv.bind(api);
    HMODULE me{}; wchar_t path[MAX_PATH]{};
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, reinterpret_cast<LPCWSTR>(&tick), &me);
    GetModuleFileNameW(me, path, MAX_PATH);
    dir = std::filesystem::path(path).parent_path();
    say("build " + build_of(path));   // which .asi runs: compare with sha256sum of the build
    load_bodies(); load_zones(); load_finishes(); load_choices(); load_setups(); rcb::tirefix::wanted = !rim_lines.empty();
    std::thread([] { vise::core::NearHook::list_threads(); for (int i = 0; i < 3600 && !vise_menu::scarlett::game_image_base(); ++i) Sleep(250); vise_menu::scarlett::keep_checks(); }).detach();   // ahead of the first ticks: only reads this process
    std::thread([] { rcb::shop::sell_early(); }).detach();
    vise_handle_t t{};
    return a.register_tick(&tick, nullptr, &t);
}
