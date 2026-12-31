#pragma once
// Lamp colors, smoked tail lamps, one headlight off, darker windows and colored seats for the Modded Bodies cars, without another model or a respawn.
// A loaded car keeps a few numbers for each of its materials (tint, glow, picture) in memory, with a second copy that the graphics card reads. The game changes
// both itself; this has the game do it for single materials of our own cars. Which material is what comes from the "look" lines (tools/matroles.py).
// The lamps' light beams are separate records of each car (see lamps.hpp).
// Beware: materials belong to the MODEL. Two cars of the same model on the street share windows, seats and lamp glass; only the beams are per car.
// Every address is checked against the material's own tables before writing; the two functions of the game are compared byte by byte (game 1.0.2.1).
#include "lamps.hpp"
#include "signals.hpp"
#include "remove_car.hpp"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <string_view>
#include <vector>
namespace rcb {
struct Rgb { float r = -1, g = -1, b = -1; bool set() const { return r >= 0; } };        // 0..1 as on the screen; -1: leave the original
struct Look {                                                                              // what the player picked for one car
    Rgb front;                       // headlights and daytime lights, with their beam
    float glow = 1.f;                // brightness of the front lamps
    bool left_off = false, right_off = false;
    float tail = 0;                  // tail lamps: 0 clear .. .9 dark
    float head = 0;                  // front lamps, the same
    float glass_front = 0, glass_rear = 0;   // windows: 0 original .. .98; windscreen and front doors / the rest
    Rgb seats, dash, trim;
    bool plain() const { return !front.set() && glow == 1.f && !left_off && !right_off && tail <= 0 && head <= 0 && glass_front <= 0 && glass_rear <= 0 && !seats.set() && !dash.set() && !trim.set(); }
};
struct LookPart { uint16_t index; char role[4]; float tone[3]; };                          // tone: average color of the picture, linear
struct LookModel { uint64_t model = 0; uint16_t count = 0; bool twin = false; std::vector<LookPart> parts; Look look; bool active = false, signals = false; int lit = 0; char turn[2] = {}, front = 0; };   // signals: it has lamps that shine only now and then; lit: 1 brakes, 2 reverses, kSide...; turn: third letter of the lamps that blink in front and behind; front: the car's own choice for in front (turnlamps.py)
inline uint32_t g_near = 0;   // our car closest to me while I drive none of ours (set by the plugin)
inline uint32_t g_me = 0; inline bool g_back = false;   // the car I drive, and whether it goes backwards (set by the plugin): a material belongs to all cars of a model, so my car decides
inline std::vector<LookModel> g_looks;
inline float to_linear(float c) { return c <= .04045f ? c / 12.92f : std::pow((c + .055f) / 1.055f, 2.4f); }
inline char g_turn_front[8] = "idh";
inline void turn_roles(LookModel& m) {   // which lamps blink: a body without turn signals of its own uses the daytime lamps (or headlights), orange, and behind the brake or tail lamps, red
    const auto pair = [&](char end, char what) { bool l = false, r = false; for (const auto& q : m.parts) if (q.role[0] == end && q.role[2] == what) { l |= q.role[1] == 'l'; r |= q.role[1] == 'r'; } return l && r; };
    for (int k = 0; k < 2; ++k) { m.turn[k] = 0; for (const char* w = k ? "ibBt" : g_turn_front; *w && !m.turn[k]; ++w) if (pair(k ? 'r' : 'f', *w)) m.turn[k] = *w; }
    if (m.front && pair('f', m.front)) m.turn[0] = m.front;
}
inline LookModel* look_of(uint64_t model) { for (auto& m : g_looks) if (m.model == model) return &m; return nullptr; }
// One "look|..." line of modded_bodies.txt. A second line for the same car replaces the first and keeps what the player picked.
inline bool look_line(std::string_view s) {
    if (s.substr(0, 5) != "look|") return false;
    const std::string t(s.substr(5)); char* e = nullptr; LookModel m; m.model = std::strtoull(t.c_str(), &e, 16); if (*e != '|') return false;
    m.count = static_cast<uint16_t>(std::strtoul(e + 1, &e, 10)); if (*e != '|' || !m.count) return false;
    while (*e == '|' || *e == ',') {
        char* n = nullptr; LookPart p{}; p.index = static_cast<uint16_t>(std::strtoul(e + 1, &n, 10)); if (n == e + 1 || *n != ':') break;
        e = n + 1; for (int i = 0; *e && *e != ',' && *e != ':'; ++e) if (i < 3) p.role[i++] = *e;
        if (*e == ':') { const auto c = std::strtoul(e + 1, &e, 16); for (int i = 0; i < 3; ++i) p.tone[i] = to_linear(static_cast<float>(c >> (16 - 8 * i) & 255) / 255.f); }
        if (p.index >= m.count) return false;
        if (p.role[0] == 'w' && p.role[2] == 'n') m.twin = true;
        if (p.role[0] == 'r' || p.role[0] == 'f') m.signals = true;
        m.parts.push_back(p);
    }
    if (const auto k = t.find("|turn:"); k != std::string::npos && k + 6 < t.size()) m.front = t[k + 6];
    turn_roles(m);
    if (auto* old = look_of(m.model)) { m.look = old->look; m.active = old->active; *old = std::move(m); } else g_looks.push_back(std::move(m));
    return true;
}
inline bool set_look(uint64_t model, const Look& l) { auto* m = look_of(model); if (!m) return false; m->look = l; m->active = true; return true; }   // from the menu, any time; look_tick does the rest

// ---- materials ----
constexpr uint32_t kTint = 0xF08653A5u, kGlow = 0x5EEBED48u, kGlowColor = 0x7AB0FD74u, kPicture = 0xC8E8C282u, kDay = 0x605D899Eu;   // Glow counts with the headlights on, Day (3000) by itself while the engine runs: thin daytime strips stay lit through it (seen 2026-12-26)
constexpr uint32_t kShLamp = 0x5A693BBEu, kShPlain = 0x412DA645u, kShGlass = 0xFA9CC069u, kShFar = 0x476AC73Au, kShInside = 0x4AA38282u;   // Inside: seats, dashboard and trim since insideglass.py (part colors)
struct Place { uintptr_t cpu = 0, gpu = 0; uint32_t count = 0; };
inline uint32_t shader_of(uintptr_t mat) { return at<uint32_t>(at<uintptr_t>(mat) + 0xD10); }
inline uintptr_t param_of(uintptr_t mat, uint32_t hash, uint8_t type) {
    const auto r = at<uintptr_t>(at<uintptr_t>(mat)); const auto n = at<uint8_t>(r + 4); const auto list = at<uintptr_t>(r + 0x50);
    for (uint32_t i = 0; i < n; ++i) if (at<uint32_t>(list + 16ull * i) == hash && at<uint8_t>(list + 16ull * i + 0xC) == type) return list + 16ull * i;
    return 0;
}
// The graphics card reads a block of numbers that must not change while it is in use: the game's own two functions make a new block then (0x144F96890 numbers, 0x144F669B0 pictures).
// Writing into the old block changes the memory, but never the picture on the screen (tried in the game).
inline uintptr_t g_setters = 0;
inline uint8_t param_number(uintptr_t mat, uint32_t hash, uint8_t type) { const auto e = param_of(mat, hash, type); return e ? static_cast<uint8_t>((e - at<uintptr_t>(at<uintptr_t>(at<uintptr_t>(mat)) + 0x50)) / 16 + 1) : 0; }   // from 1; 0: the game does nothing
inline Place constant(uintptr_t mat, uint32_t hash) {   // where a number of the material lies, and its copy for the graphics card
    Place p; const auto e = param_of(mat, hash, 3); if (!e) return p;
    const auto d = at<uintptr_t>(mat), r = at<uintptr_t>(d), t = at<uintptr_t>(d + 0xC88); const auto buffer = at<uint16_t>(e + 8), k = at<uint16_t>(e + 0xA); if (buffer >= at<uint8_t>(r)) return p;
    const auto desc = t + 24ull * at<uint16_t>(t) + 24ull * k; const auto off = at<uint16_t>(desc + 0xC); const uint32_t n = at<uint16_t>(desc + 0xA), size = at<uint16_t>(at<uintptr_t>(r + 0x18) + 2ull * buffer);
    const auto cpu = at<uintptr_t>(at<uintptr_t>(mat + 8) + 8ull * buffer), all = at<uintptr_t>(mat + 0x30); if (!cpu || !all || off + 4u > size) return p;
    const auto gpu = at<uintptr_t>(all + 16ull * buffer); if (!gpu) return p;
    p.cpu = cpu + off; p.gpu = gpu + off; p.count = (size - off) / 4; if (n > 1 && n < p.count) p.count = n; return p;
}
// Remembers the original of everything that was changed. If the game loads the car again, the value is no longer the one written here: then it is a new original.
struct Kept { uintptr_t key; uint64_t seen; uint32_t orig[4], wrote[4]; };
inline Kept g_kept[8192]; inline uint32_t g_kept_n = 0;
inline Kept* kept(uintptr_t key, bool make) {
    static uint16_t slot[32768]; static uint32_t built = 0;   // slot: number in g_kept + 1
    const auto start = [](uintptr_t k) { return static_cast<uint32_t>((k >> 2) * 0x9E3779B97F4A7C15ull >> 49); };
    if (make && g_kept_n >= 8191) {   // full: forget what has not been seen for a minute
        const auto now = GetTickCount64(); uint32_t n = 0; for (uint32_t i = 0; i < g_kept_n; ++i) if (now - g_kept[i].seen < 60000) g_kept[n++] = g_kept[i];
        g_kept_n = n; built = 0; std::memset(slot, 0, sizeof slot); if (n >= 8000) return nullptr;
    }
    for (; built < g_kept_n; ++built) { auto h = start(g_kept[built].key); while (slot[h]) h = (h + 1) & 32767; slot[h] = static_cast<uint16_t>(built + 1); }
    auto h = start(key); while (slot[h]) { if (g_kept[slot[h] - 1].key == key) return &g_kept[slot[h] - 1]; h = (h + 1) & 32767; }
    if (!make) return nullptr;
    g_kept[g_kept_n] = {}; g_kept[g_kept_n].key = key; slot[h] = static_cast<uint16_t>(g_kept_n + 1); ++built; return &g_kept[g_kept_n++];
}
// Writes n numbers; want == nullptr puts the original back; times: want is multiplied with the original. Answers 1 if something changed.
inline int write_constant(uintptr_t mat, uint32_t hash, const float* want, uint32_t n, bool times = false) {
    const auto p = constant(mat, hash); if (!p.cpu || p.count < n || n > 4) return 0;
    uint32_t now[4]{}; for (uint32_t i = 0; i < n; ++i) now[i] = at<uint32_t>(p.cpu + 4 * i);
    auto* k = kept(p.cpu, want != nullptr); if (!k) return 0;
    if (!k->seen || std::memcmp(now, k->wrote, 4 * n)) { if (!want) return 0; std::memcpy(k->orig, now, sizeof now); std::memcpy(k->wrote, now, sizeof now); }
    k->seen = GetTickCount64();
    uint32_t v[4]; for (uint32_t i = 0; i < n; ++i) { float f, o; std::memcpy(&o, &k->orig[i], 4); f = !want ? o : times ? want[i] * o : want[i]; std::memcpy(&v[i], &f, 4); }
    if (!std::memcmp(v, now, 4 * n)) return 0;
    if (g_setters) reinterpret_cast<void (*)(uintptr_t, uint8_t, const void*, uint64_t)>(g_setters + 0x4F96890)(mat, param_number(mat, hash, 3), v, 4ull * n);
    else for (uint32_t i = 0; i < n; ++i) { put(p.cpu + 4 * i, v[i]); put(p.gpu + 4 * i, v[i]); }   // only the test without a game
    std::memcpy(k->wrote, v, 4 * n); return 1;
}
struct Pic { uintptr_t cpu = 0, gpu = 0; uint32_t place = 0; };
inline Pic picture(uintptr_t mat, uint32_t hash) {   // the place of the material's picture, and its number in the table of the graphics card
    Pic p; const auto e = param_of(mat, hash, 0); if (!e) return p;
    const auto r = at<uintptr_t>(at<uintptr_t>(mat)); const auto s = at<uint16_t>(e + 8); if (s >= at<uint8_t>(r + 1)) return p;
    const auto g = at<uint8_t>(at<uintptr_t>(r + 8) + s); const auto all = at<uintptr_t>(mat + 0x30); if (g == 0xFF || !all || g >= at<uint8_t>(at<uintptr_t>(mat) + 0xCFD)) return p;
    const auto table = at<uintptr_t>(all + 16ull * at<uint8_t>(r)); if (!table) return p;
    p.cpu = at<uintptr_t>(mat + 0x10) + 8ull * s; p.gpu = table + 4ull * g; p.place = s; return p;
}
inline int swap_picture(uintptr_t mat, uintptr_t from) {   // from: material whose picture is taken, 0: the original again
    const auto p = picture(mat, kPicture); if (!p.cpu) return 0;
    const auto now = at<uint64_t>(p.cpu); if (static_cast<int64_t>(now) < 0) return 0;   // counted by the game: not ours
    auto* k = kept(p.cpu, from != 0); if (!k) return 0;
    uint64_t wrote; std::memcpy(&wrote, k->wrote, 8);
    if (!k->seen || wrote != now) { if (!from) return 0; std::memcpy(k->orig, &now, 8); k->orig[2] = at<uint32_t>(p.gpu); std::memcpy(k->wrote, &now, 8); }
    k->seen = GetTickCount64();
    uint64_t want; uint32_t number; if (from) { const auto q = picture(from, kPicture); if (!q.cpu) return 0; want = at<uint64_t>(q.cpu); number = at<uint32_t>(q.gpu); if (!want || static_cast<int64_t>(want) < 0) return 0; } else { std::memcpy(&want, k->orig, 8); number = k->orig[2]; }
    if (want == now) return 0;
    put(p.cpu, want); if (g_setters) reinterpret_cast<void (*)(uintptr_t, uint32_t)>(g_setters + 0x4F669B0)(mat, p.place); else put(p.gpu, number);
    std::memcpy(k->wrote, &want, 8); return 1;
}

// ---- from a car to its materials ----
struct Drawn { uint32_t cap, n; uintptr_t list; alignas(16) unsigned char room[0x30 * 0x70]; };
struct Group { uintptr_t mats; uint32_t count; };
inline bool own_or_hooked(uintptr_t a, const unsigned char* want, size_t n) { return same_bytes(a + 6, want + 6, n - 6) && (same_bytes(a, want, 6) || at<unsigned char>(a) == 0xE9); }   // the runner has its own jump at the start of both setters (its hook, then the original)
inline bool look_functions(uintptr_t game) {
    static const unsigned char kList[] = {0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x28, 0x66, 0x83, 0xb9, 0x14, 0x0b, 0x00, 0x00, 0x10, 0x75, 0x3e, 0x8b, 0xb9, 0x54, 0x08, 0x00, 0x00, 0x48, 0x85, 0xff};
    static const unsigned char kAdd[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x81, 0xec, 0x28, 0x01, 0x00, 0x00, 0x8b, 0x41, 0x14, 0x48, 0x85, 0xc0, 0x0f, 0x84, 0x66};
    static const unsigned char kFree[] = {0xe9, 0x1b, 0x00, 0x00, 0x00, 0xcc, 0xcc, 0xcc};
    static const unsigned char kSet[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x40, 0x84, 0xd2}, kSetPic[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x48, 0x48, 0x8b, 0x41, 0x30, 0x48, 0x85, 0xc0};
    static int ok = -1; if (ok < 0 && game) ok = own_or_hooked(game + 0x4F96890, kSet, sizeof kSet) && own_or_hooked(game + 0x4F669B0, kSetPic, sizeof kSetPic) && same_bytes(game + 0x1CD020, kList, sizeof kList) && same_bytes(game + 0x7AA0F0, kAdd, sizeof kAdd) && same_bytes(game + 0x4D9C130, kFree, sizeof kFree); if (ok == 1) g_setters = game; return ok == 1;
}
inline int groups_of(uintptr_t game, uintptr_t entity, Group* out, int room) {   // every detail level that is loaded now
    const auto h = at<uintptr_t>(entity + 0x28); if (!h) return 0;
    const auto kind = at<uint8_t>(h + 0x138); if ((kind != 1 && kind != 0x10 && kind != 0xD) || at<uint16_t>(h + 0xB14) != 0x10 || at<uint32_t>(h + 0x854) > 64) return 0;
    static Drawn d; d.cap = 0x30; d.n = 0; d.list = reinterpret_cast<uintptr_t>(d.room);
    reinterpret_cast<void (*)(uintptr_t, Drawn*)>(game + 0x1CD020)(h, &d);
    int n = 0;
    for (uint32_t i = 0; i < d.n && i < 256; ++i) {
        const auto q = at<uintptr_t>(d.list + 0x70ull * i + 8); if (!q) continue;
        const auto g = at<uintptr_t>(q + 0x10); if (!g) continue;
        const Group x{at<uintptr_t>(g + 0x10), at<uint16_t>(g + 0x18)}; bool have = !x.mats || !x.count || x.count > 512; for (int j = 0; j < n; ++j) have |= out[j].mats == x.mats;
        if (!have && n < room) out[n++] = x;
    }
    if (d.list != reinterpret_cast<uintptr_t>(d.room) && d.list) reinterpret_cast<void (*)(uintptr_t)>(game + 0x4D9C130)(d.list);
    return n;
}
inline bool fits(const LookModel& m, const Group& g) {   // lamps and windows must be where the table says, in this detail level too
    if (g.count < m.count) return false;
    const auto base = g.count - m.count; int good = 0, bad = 0;
    for (const auto& p : m.parts) {
        const auto s = shader_of(at<uintptr_t>(g.mats + 8ull * (base + p.index))); const char r = p.role[0];
        const bool ok = r == 'w' || r == 'l' || r == 's' ? s == kShGlass : r == 'f' || r == 'r' || r == 'p' ? s == kShLamp || s == kShFar : s == kShPlain || s == kShInside || s == kShFar;
        ok ? ++good : ++bad;
    }
    return good && !bad;
}
inline int tint(uintptr_t mat, const Rgb& c, const float* tone) {   // a color on top of a picture: its average becomes the wanted color
    if (!c.set()) return write_constant(mat, kTint, nullptr, 4);
    const float w[3] = {to_linear(c.r), to_linear(c.g), to_linear(c.b)}; float v[4] = {0, 0, 0, 1};
    for (int i = 0; i < 3; ++i) v[i] = (std::min)(w[i] / (std::max)(tone[i], .01f), 12.f);
    return write_constant(mat, kTint, v, 4);
}
inline float g_strong = 1.f;   // times the brightness of strong colors: too bright and red turns salmon and amber yellow, too dark and they look gray in the sun. Set by the plugin (light_up) from hour, rain and building; pale colors get less of it
inline float g_head_milk = 0.f;   // milky part of the tinted glass over the headlights; more than 0: the high beam right behind it lights the glass up as a white patch (seen 28 Dec)
inline float g_head_fall = 3.f;   // front tint: 3 = a thousandth of the light at 100 %. A plain 1 - tint can hardly be seen: the lamps shine a hundred times brighter than white on the screen (Trackhawk, 28 Dec)
inline float g_turn[6] = {1500, 200000, 400, 60000, 1500, 200000};   // turn signals while lit, glow and day: of their own; daytime lamps in front; brake or tail lamps. Day is for the night (g_strong .5) and grows with its square: at noon 144 times as much, or nothing shows in the sun (seen on the M2: 1e6 weak, 1e7 clear)
inline int look_materials(const LookModel& m, const Group& g) {
    if (!fits(m, g)) return 0;
    const auto base = g.count - m.count; const auto& l = m.look; int done = 0;
    const auto mat = [&](uint32_t i) { return at<uintptr_t>(g.mats + 8ull * (base + i)); };
    bool cover = false, cover_f = false; for (const auto& p : m.parts) { cover |= p.role[0] == 'l' && p.role[1] == 't'; cover_f |= p.role[0] == 'l' && p.role[1] == 'f'; }
    const float smoke = cover ? 1.f - std::sqrt(1.f - l.tail) : l.tail;   // a clear cover over the lamp and the lamp itself: each takes half of the work
    const float light_f = l.head > 0 ? std::pow(10.f, -g_head_fall * l.head) / (cover_f ? 1.f - l.head : 1.f) : 1.f, face_f = cover_f ? 1.f : 1.f - l.head;   // front lamps: what is left of their light, and of their painted picture. A glass over them (live.inc) takes 1 - tint of both
    const float sun = 4.f * g_strong * g_strong;   // signals, brake and reverse lamps against the daylight: 1 at night, 144 at noon
    for (const auto& p : m.parts) {
        const auto x = mat(p.index); const char a = p.role[0], b = p.role[1], c = p.role[2];
        const int side = b == 'l' ? kSideLeft : b == 'r' ? kSideRight : 0; const bool turning = side && (m.lit & side), lit = m.lit & kSideLit;
        if (c == 'i' || (turning && c == m.turn[a == 'r'])) {   // turn signals: dark (.001) in the body; the lamps' own look comes back when the signal ends
            if (a != 'f' && a != 'r') continue;
            const float g = g_turn[c == 'i' ? 0 : a == 'f' ? 2 : 4], d = g_turn[c == 'i' ? 1 : a == 'f' ? 3 : 5] * sun, zero = .001f; static const float orange[3] = {1.f, .4f, .01f};
            if (a == 'f' && c != 'i') done += write_constant(x, kGlowColor, turning ? orange : nullptr, 3);
            done += write_constant(x, kGlow, turning ? lit ? &g : &zero : nullptr, 1); done += write_constant(x, kDay, turning ? lit ? &d : &zero : nullptr, 1); continue;
        }
        if (a == 'f') {
            const bool off = b == 'l' ? l.left_off : b == 'r' ? l.right_off : l.left_off && l.right_off; const float power = off ? 0.f : l.glow * light_f;
            done += write_constant(x, kGlow, power != 1.f ? &power : nullptr, 1, true);
            const float top = (std::max)({l.front.r, l.front.g, l.front.b, .01f}), pale = (std::max)(1.f, g_strong * .5f), day = power * (l.front.set() ? pale + (g_strong - pale) * (top - (std::min)({l.front.r, l.front.g, l.front.b})) / top : 1.f);
            done += write_constant(x, kDay, day != 1.f ? &day : nullptr, 1, true);
            const float v[3] = {to_linear(l.front.r), to_linear(l.front.g), to_linear(l.front.b)}; done += write_constant(x, kGlowColor, l.front.set() ? v : nullptr, 3);
            const float dark[4] = {face_f, face_f, face_f, 1}; done += write_constant(x, kTint, face_f < 1 ? dark : nullptr, 4, true);
        } else if (a == 'r') {
            const float k = 1.f - smoke, v[4] = {k, k, k, 1}; const bool on = l.tail > 0, brake = m.lit & 1, back = m.lit & 2;
            if ((c == 'b' && brake) || (c == 'v' && back)) { const float g = (c == 'b' ? 1500.f : 1000.f) * k, d = (c == 'b' ? 200000.f : 100000.f) * k * sun; done += write_constant(x, kGlow, &g, 1); done += write_constant(x, kDay, &d, 1); }   // brake and reverse lamps: dark (.001) in the body, lit here (strengths found by eye at night on the Urus 2018, 2026-12-26: 200 and 60 can't be seen from behind)
            else { const bool w = on || (c == 'B' && brake); const float b = c == 'B' && brake ? k * 40.f : k, d = c == 'B' && brake ? k * 60.f * sun : k; done += write_constant(x, kGlow, w ? &b : nullptr, 1, true); done += write_constant(x, kDay, w ? &d : nullptr, 1, true); }   // B: a tail lamp that is the brake lamp too
            done += write_constant(x, kTint, on ? v : nullptr, 4);
        }   // windows, tail lamp covers and seats: tint slots and part colors of each car (live.inc). Other pictures or numbers in their materials change nothing on the screen (seen 2026-12-26)
    }
    return done;
}

// ---- does this car brake? The game gives a car its brake lights only while it brakes ----
inline bool brakes(const LampPools& p, const LampCar& c) {
    const auto slot = at<uint16_t>(p.index + 2ull * (51ull * c.index + 0x1C)); if (slot == 0xFFFF) return false;
    const auto e = p.cars + c.index * 0x100ull, o = p.owners + slot * 0xF0ull; const auto list = at<uintptr_t>(o + 0x80); const auto cap = at<uint32_t>(o + 0x78), n = at<uint32_t>(o + 0x7C);
    if (at<uintptr_t>(o) != p.base + 0x06544BB0u || (at<uintptr_t>(o + 8) & ~uintptr_t(15)) != e || n > cap || cap > 256 || !list) return false;
    for (uint32_t k = 0; k < n; ++k) {
        const auto r = at<uintptr_t>(list + 8ull * k); if (r < p.lights || (r - p.lights) % 0x130) continue;
        const auto j = (r - p.lights) / 0x130; if (j >= p.light_capacity || (at<uint32_t>(p.light_slots + 4 * j) & 0x1FFFF) != 0x1FFFF) continue;
        const auto bone = at<uint32_t>(r + 0x110); if (bone == 0xDF57ADC1u || bone == 0x0785FE1Du || bone == 0xC10E7133u) return true;
    }
    return false;
}

// ---- the light beams ----
inline int look_beams(const LampPools& p, const LampCar& c, const Look& l) {
    if (!lamp_car(p, c.index, c.ecs)) return 0;
    const auto e = p.cars + c.index * 0x100ull; const auto slot = at<uint16_t>(p.index + 2ull * (51ull * c.index + 0x1C)); if (slot == 0xFFFF) return 0;
    const auto o = p.owners + slot * 0xF0ull; const auto list = at<uintptr_t>(o + 0x80); const auto cap = at<uint32_t>(o + 0x78), n = at<uint32_t>(o + 0x7C); int done = 0;
    if (at<uintptr_t>(o) != p.base + 0x06544BB0u || (at<uintptr_t>(o + 8) & ~uintptr_t(15)) != e || n > cap || cap > 256 || !list) return 0;
    for (uint32_t k = 0; k < n; ++k) {
        const auto r = at<uintptr_t>(list + 8ull * k); if (r < p.lights || (r - p.lights) % 0x130) continue;
        const auto j = (r - p.lights) / 0x130; if (j >= p.light_capacity || (at<uint32_t>(p.light_slots + 4 * j) & 0x1FFFF) != 0x1FFFF) continue;
        const auto bone = at<uint32_t>(r + 0x110);
        const bool left = bone == 0x8F403980u || bone == 0x16EE16B2u, right = bone == 0xE7ACEA50u || bone == 0xB1BBCC4Fu, tail = bone == 0xB356FC4Du || bone == 0x367D8298u || bone == 0xDF57ADC1u || bone == 0x0785FE1Du || bone == 0xC10E7133u;
        if (!left && !right && !tail) continue;
        const float power = tail ? 1.f - l.tail : (left && l.left_off) || (right && l.right_off) ? 0.f : l.glow * (1.f - .5f * l.head);   // the front beam loses only half as much as the lamp: you still have to see the road
        const auto scale = [&](uintptr_t a) {   // times the original; 1: the original again
            const auto now = at<uint32_t>(a); auto* m = kept(a, power != 1.f); if (!m) return;
            if (!m->seen || m->wrote[0] != now) { if (power == 1.f) return; m->orig[0] = m->wrote[0] = now; }
            m->seen = GetTickCount64(); float v; std::memcpy(&v, &m->orig[0], 4); v *= power; uint32_t w; std::memcpy(&w, &v, 4); if (w != now) { put(a, w); m->wrote[0] = w; ++done; } };
        scale(r + 0x2C); if (!tail) scale(r + 0xA8);
        if (tail) continue;
        const auto now = at<uint32_t>(r + 0x3C); auto* m = kept(r + 0x3C, l.front.set()); if (!m) continue;
        if (!m->seen || m->wrote[0] != now) { if (!l.front.set()) continue; m->orig[0] = m->wrote[0] = now; }
        const auto byte = [](float f) { return static_cast<uint32_t>((std::min)((std::max)(f, 0.f), 1.f) * 255.f + .5f); };
        const uint32_t want = l.front.set() ? 0xFF000000u | byte(l.front.b) << 16 | byte(l.front.g) << 8 | byte(l.front.r) : m->orig[0]; m->seen = GetTickCount64();
        if (want != now) { put(r + 0x3C, want); m->wrote[0] = want; ++done; }
    }
    return done;
}

// Every tick, right after rcb::lamps() (that one finds the cars and makes the lamps white first). Answers how many values were written, -1 on another game version, -2 after a fault.
inline bool mine(const LampPools& p, uint64_t name) {   // is the car I drive one of this model?
    for (int i = 0; i < g_lamp_count; ++i) if (g_lamp_cars[i].ecs == g_me && lamp_car(p, g_lamp_cars[i].index, g_me)) { const auto m = at<uintptr_t>(p.cars + g_lamp_cars[i].index * 0x100ull + 0x20); return m && at<uint64_t>(m + 0x60) == name; }
    return false;
}
inline uint32_t leader(const LampPools& p, uint64_t name) {   // the car whose lamps all cars of this model show: mine, else the closest one, else the first
    if (mine(p, name)) return g_me;
    uint32_t first = 0; for (int i = 0; i < g_lamp_count; ++i) { const auto& c = g_lamp_cars[i]; if (!lamp_car(p, c.index, c.ecs)) continue; const auto m = at<uintptr_t>(p.cars + c.index * 0x100ull + 0x20); if (!m || at<uint64_t>(m + 0x60) != name) continue; if (c.ecs == g_near) return g_near; if (!first) first = c.ecs; }
    return first;
}
inline double g_look_wait = 0;
inline int look_tick(uintptr_t game, double dt) {
    int done = 0;
    __try {
        LampPools p{}; if (!look_functions(game) || !lamp_pools(p, game)) return -1;
        const bool all = (g_look_wait -= dt) <= 0; if (all) g_look_wait = .2;   // materials: five times a second, so a newly loaded detail level is right before it is noticed
        for (int i = 0; i < g_lamp_count; ++i) {
            const auto& c = g_lamp_cars[i]; if (!lamp_car(p, c.index, c.ecs)) continue;
            const auto e = p.cars + c.index * 0x100ull, model = at<uintptr_t>(e + 0x20); if (!model) continue;
            const auto name = at<uint64_t>(model + 0x60); LookModel* m = nullptr; for (size_t k = 0, n = g_looks.size(); k < n; ++k) if (g_looks[k].model == name) m = &g_looks[k];
            if (!m || (!m->active && !m->signals)) continue;
            bool now = all; if (m->signals && c.ecs == leader(p, name)) { const int s = (brakes(p, c) ? 1 : 0) | (c.ecs == g_me && g_back ? 2 : 0) | signals_of(game, p, c); now |= s != m->lit; m->lit = s; }
            if (m->active) done += look_beams(p, c, m->look);
            if (now) { Group g[8]; const int n = groups_of(game, e, g, 8); for (int k = 0; k < n; ++k) done += look_materials(*m, g[k]); }
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { g_look_wait = 5; return -2; }
    return done;
}
}
