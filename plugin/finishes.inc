// finishes.inc (part of modded_bodies.cpp): finishes of the colors (the "... Material" pages), "No Outline", the curated liveries and the lines of the list they need.
// In modded_bodies.txt:  area|<model>|<zone bit>|<material>,...              materials of a color area, counted from the end like piece lines: "No Outline" hides them (livery build step)
//                        curated|<model>|<number>|<name>|<bit>=<paint>,...   a curated livery: the piece line of the same name plus these colors; <bit>=0 = no color
//                        finish|<model>|<zone bit>|<finish>                  the finish a color area starts with (a name or number in paint_finishes.h); "No color": it starts hidden (its color page brings it back)
// What is chosen is saved in modded_bodies_finishes.txt, one line per car: <model> hide=<bits> z<bit>=<finish>... i<0 seats, 1 dashboard, 2 trim>=<finish>...
// modded_bodies_colors.txt keeps only the colors of kZonePaints, as before: an older plugin reads it the same way and does not know the new file.
// A finish the game has as a paint of its own in that color is that paint. Else the paint of this finish in another color is taken and the wanted color laid over it (live colors).
#include "paint_finishes.h"   // generated (launcher/materialsdata.py): kFinishNames[n], kFinishKinds[18][n]: colors in the order of kZonePaints, column 0 = the paint kZonePaints has; 0 = not there
constexpr int kFinishes = int(std::size(kFinishNames)), kColors = int(std::size(kZonePaints)), kChrome = 3;
static_assert(std::size(kFinishKinds) == std::size(kZonePaints), "paint_finishes.h: one line for each color of kZonePaints");

struct Finish { uint64_t model = 0; uint64_t hidden = 0; std::array<int8_t, kZones> zone{}; int8_t in[3]{-1, -1, -1}; std::array<int8_t, kNamedBits> surf{-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1}; };   // surf: kSurfaces of a named zone   // -1 = never chosen: the start finish of the list, else the usual one
std::vector<Finish> finishes; std::map<uint64_t, std::array<int8_t, kZones>> start_finish; std::map<uint64_t, uint64_t> start_hidden;
struct Area { uint64_t model; int bit; std::vector<uint32_t> numbers; }; std::vector<Area> area_lines;
struct Curated { uint64_t model; int number; std::string name; std::vector<std::pair<int, uint32_t>> sets; }; std::vector<Curated> curated;

constexpr uint64_t finish_key(uint64_t m) { return hawk_of(m) >= 0 ? kTrackhawk : m; }   // the Trackhawk's versions share one choice, like the colors
const Finish* finish_of(uint64_t m) { const auto k = finish_key(m); for (const auto& f : finishes) if (f.model == k) return &f; return nullptr; }
Finish& finish_for(uint64_t m) {
    const auto k = finish_key(m); for (auto& f : finishes) if (f.model == k) return f;
    Finish f; f.model = k; f.zone.fill(-1); if (const auto s = start_hidden.find(k); s != start_hidden.end()) f.hidden = s->second; finishes.push_back(f); return finishes.back();
}
uint64_t hidden_of(uint64_t m) { if (const auto* f = finish_of(m)) return f->hidden; const auto s = start_hidden.find(finish_key(m)); return s != start_hidden.end() ? s->second : 0ull; }
int fin_of(uint64_t m, int k) {
    if (const auto* f = finish_of(m); f && f->zone[k] >= 0) return f->zone[k];
    const auto s = start_finish.find(finish_key(m)); return s != start_finish.end() && s->second[k] >= 0 ? s->second[k] : 0;
}
bool starts_hidden(uint64_t m, uint64_t bits) { const auto s = start_hidden.find(finish_key(m)); return s != start_hidden.end() && (s->second & bits); }   // an optional zone: its color page has a "No color" row
int surface_of(uint64_t m, int bit) {   // of a named zone: what was chosen, else the surface the car starts with, else painted
    const int i = bit - kNamedBit; if (i < 0 || i >= kNamedBits) return 0; if (const auto* f = finish_of(m); f && f->surf[i] >= 0) return f->surf[i];
    for (const auto& s : surfaces) if (finish_key(s.model) == finish_key(m) && s.bit == bit && s.start) return s.surface; return 0;
}
void set_surface_saved(Finish& f, int bit, int surface) { if (bit >= kNamedBit && bit < kNamedBit + kNamedBits && surface >= 0 && surface < kSurfaceN) f.surf[bit - kNamedBit] = static_cast<int8_t>(surface); }
// the surfaces of all named zones in one number (3 bits each), for what the cars show (looks.inc)
void set_surface(uint64_t& all, int bit, int surface) { const int at = 3 * (bit - kNamedBit); if (at >= 0 && at < 3 * kNamedBits) all = (all & ~(7ull << at)) | (uint64_t(surface & 7) << at); }
int surface_in(uint64_t all, int bit) { const int at = 3 * (bit - kNamedBit); return at >= 0 && at < 3 * kNamedBits ? int(all >> at & 7) : 0; }
uint64_t surfaces_of(uint64_t m) { uint64_t all = 0; for (int b = kNamedBit; b < kNamedBit + kNamedBits; ++b) set_surface(all, b, surface_of(m, b)); return all; }
int in_fin_of(uint64_t m, int i) { const auto* f = finish_of(m); return f && f->in[i] >= 0 ? f->in[i] : 0; }
bool area_there(uint64_t m, int bit) { for (const auto& a : area_lines) if (a.model == m && a.bit == bit) return true; return false; }
bool can_hide(uint64_t m, uint64_t mine) { if (!mine) return false; for (int k = 0; k < kZones; ++k) if (mine >> k & 1 && !area_there(m, k)) return false; return true; }   // "No Outline" only where the list says which materials it is

const Tone* tone_of(uint32_t kind) {
    static std::map<uint32_t, size_t> at; const auto& all = tones(); if (at.empty()) for (size_t i = 0; i < all.size(); ++i) at.emplace(all[i].kind, i);
    const auto f = at.find(kind); return f != at.end() ? &all[f->second] : nullptr;
}
bool table_place(uint32_t kind, int& color, int& finish) {   // which color and finish a paint is
    if (!kind) return false;
    for (int c = 0; c < kColors; ++c) if (kZonePaints[c].kind == kind) { color = c; finish = 0; return true; }
    for (int c = 0; c < kColors; ++c) for (int f = 0; f < kFinishes; ++f) if (kFinishKinds[c][f] == kind) { color = c; finish = f; return true; }
    return false;
}
int color_near_rgb(int r, int g, int b, int with_finish = 0) {   // the color of kZonePaints closest to this one (not Chrome: it is a finish more than a color)
    int best = -1; long d = 1L << 30;
    for (int c = 0; c < kColors; ++c) { if (c == kChrome || (with_finish && !kFinishKinds[c][with_finish])) continue; const auto* t = tone_of(kZonePaints[c].kind); if (!t) continue;
        const long e = long(t->r - r) * (t->r - r) + long(t->g - g) * (t->g - g) + long(t->b - b) * (t->b - b); if (e < d) { d = e; best = c; } }
    return best;
}
uint32_t surface_paint(int f, int r, int g, int b) {   // a paint with this finish, the one closest in color (its color is laid over anyway)
    if (f <= 0 || f >= kFinishes) return 0; const int c = color_near_rgb(r, g, b, f); if (c >= 0) return tone_of(kFinishKinds[c][f]) ? kFinishKinds[c][f] : 0;
    for (int i = 0; i < kColors; ++i) if (kFinishKinds[i][f] && tone_of(kFinishKinds[i][f])) return kFinishKinds[i][f]; return 0;
}
struct Coat { uint32_t kind, surface; };   // kind: the paint that gives the color; surface: 0, or the paint whose finish it gets under that color
Coat coat(uint32_t kind, int f) {
    if (f <= 0 || f >= kFinishes || !kind || kind == kLikeKind) return {kind, 0};
    int c = 0, was = 0; if (table_place(kind, c, was)) if (const uint32_t v = kFinishKinds[c][f]; v && tone_of(v)) return {v, 0};
    const auto* t = tone_of(kind); return {kind, t ? surface_paint(f, t->r, t->g, t->b) : 0u};
}
void split_paint(uint32_t paint, uint32_t& kind, int& f) {   // a paint of a curated line into what is saved: color and finish
    int c = 0; if (table_place(paint, c, f)) { kind = kZonePaints[c].kind; return; }
    const auto* t = tone_of(paint); c = t ? color_near_rgb(t->r, t->g, t->b) : -1; f = 0; kind = c >= 0 ? kZonePaints[c].kind : kLikeKind;
}

bool finish_row(const std::vector<std::string>& c) {   // the lines above; true: it was one of them
    if (c.empty() || (c[0] != "area" && c[0] != "curated" && c[0] != "finish")) return false; if (c.size() < 4) return true;
    const uint64_t m = std::strtoull(c[1].c_str(), nullptr, 16); if (!m) return true;
    if (c[0] == "area") { Area a{m, std::atoi(c[2].c_str()), {}}; std::istringstream in(c[3]); for (std::string x; std::getline(in, x, ',');) if (!x.empty()) a.numbers.push_back(static_cast<uint32_t>(std::strtoul(x.c_str(), nullptr, 10)));
        if (a.bit >= 0 && a.bit < kZones && !a.numbers.empty() && area_lines.size() < 4000) area_lines.push_back(std::move(a)); return true; }
    if (c[0] == "curated") { Curated u{m, std::atoi(c[2].c_str()), c[3], {}};
        if (c.size() > 4) { std::istringstream in(c[4]); for (std::string x; std::getline(in, x, ',');) if (const auto e = x.find('='); e != std::string::npos) { const int bit = std::atoi(x.c_str()); const auto paint = static_cast<uint32_t>(std::strtoul(x.c_str() + e + 1, nullptr, 16)); if (bit >= 0 && bit < kZones) u.sets.push_back({bit, paint}); } }
        if (!u.name.empty() && curated.size() < 2000) curated.push_back(std::move(u)); return true; }
    const int bit = std::atoi(c[2].c_str()); if (bit < 0 || bit >= kZones || c[3].empty()) return true;
    if (!_stricmp(c[3].c_str(), "No color")) { start_hidden[finish_key(m)] |= 1ull << bit; return true; }
    int f = -1; for (int i = 0; i < kFinishes; ++i) if (!_stricmp(kFinishNames[i], c[3].c_str())) f = i; if (f < 0 && c[3][0] >= '0' && c[3][0] <= '9') f = std::atoi(c[3].c_str());
    if (f < 0 || f >= kFinishes) return true; auto [at, fresh] = start_finish.try_emplace(finish_key(m)); if (fresh) at->second.fill(-1); at->second[bit] = static_cast<int8_t>(f); return true;
}
bool write_whole(const char* name, const std::string& text);
void save_finishes() {
    std::ostringstream o;
    for (const auto& f : finishes) { o << std::hex << f.model << " hide=" << uint32_t(f.hidden); if (f.hidden >> 32) o << " hide2=" << uint32_t(f.hidden >> 32); o << std::dec; for (int k = 0; k < kZones; ++k) if (f.zone[k] >= 0) o << " z" << k << '=' << int(f.zone[k]);   /* hide2 and s: an older plugin skips them */
        for (int i = 0; i < kNamedBits; ++i) if (f.surf[i] >= 0) o << " s" << kNamedBit + i << '=' << int(f.surf[i]); for (int i = 0; i < 3; ++i) if (f.in[i] >= 0) o << " i" << i << '=' << int(f.in[i]); o << '\n'; }
    write_whole("modded_bodies_finishes", o.str());
}
void load_finishes() {
    std::ifstream in(dir / "modded_bodies_finishes.txt"); std::string line;
    while (std::getline(in, line)) { std::istringstream l(line); uint64_t m = 0; l >> std::hex >> m >> std::dec; if (!m) continue; auto& f = finish_for(m);
        for (std::string x; l >> x;) { const auto e = x.find('='); if (e == std::string::npos) continue; const char* v = x.c_str() + e + 1;
            if (x.rfind("hide=", 0) == 0) f.hidden = (f.hidden & ~0xFFFFFFFFull) | static_cast<uint32_t>(std::strtoul(v, nullptr, 16));
            else if (x.rfind("hide2=", 0) == 0) f.hidden = (f.hidden & 0xFFFFFFFFull) | (uint64_t(std::strtoul(v, nullptr, 16)) << 32);
            else if (x[0] == 's') set_surface_saved(f, std::atoi(x.c_str() + 1), std::atoi(v));
            else if (const int n = std::atoi(x.c_str() + 1), y = std::atoi(v); y >= 0 && y < kFinishes) { if (x[0] == 'z' && n >= 0 && n < kZones) f.zone[n] = static_cast<int8_t>(y); if (x[0] == 'i' && n >= 0 && n < 3) f.in[n] = static_cast<int8_t>(y); } } }
}
