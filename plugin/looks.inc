// looks.inc: lamps, windows, seats and pieces that can be switched (liveries, logo shapes). These change at once, on the car as it stands: no fresh car, and
// the shop shows them while you only look at a row. Like the colors of the pieces they count for every car of the model (modded_bodies_looks.txt).
// In modded_bodies.txt:  look|<model>|<materials>|<index>:<role>...      which material is a lamp, a window, a seat (tools/scripts/matroles.py)
//                        piece|<model>|livery or logo|<name>|<number>,... one livery or logo of a body (launcher/pieces.py); the first one is on from the start
struct Named { const char* label; uint32_t rgb; };
constexpr uint32_t kAsBuilt = ~0u;
// The places in these lists are what is saved: add new colors only at the end.
constexpr Named kLampColors[] = {{"Original Color", kAsBuilt}, {"Pure White", 0xFFFFFF}, {"Ice White", 0xE4F2FF}, {"Cool White", 0xCFE4FF}, {"Warm White", 0xFFE0B4}, {"Halogen Yellow", 0xFFCB6B}, {"Golden", 0xFFB818}, {"Yellow", 0xFFF000}, {"Amber", 0xFF9000}, {"Orange", 0xFF6000},
    {"Burnt Orange", 0xFF3C00}, {"Red", 0xFF0000}, {"Blood Red", 0xA80000}, {"Hot Pink", 0xFF1080}, {"Pink", 0xFF6AB4}, {"Magenta", 0xFF00FF}, {"Purple", 0x8000FF}, {"Violet", 0xB060FF}, {"Lavender", 0xCDB0FF}, {"Indigo", 0x4000FF}, {"Blue", 0x0010FF}, {"Royal Blue", 0x2050FF},
    {"Electric Blue", 0x0080FF}, {"Sky Blue", 0x40B0FF}, {"Ice Blue", 0x90E0FF}, {"Cyan", 0x00FFFF}, {"Turquoise", 0x00E0C0}, {"Teal", 0x00A090}, {"Mint", 0x80FFC0}, {"Emerald", 0x00C050}, {"Green", 0x00FF00}, {"Lime", 0x80FF00}, {"Acid Green", 0xC0FF00}};
constexpr Named kSeatColors[] = {{"Original Color", kAsBuilt}, {"Black", 0x0C0C0D}, {"Charcoal", 0x2A2B2E}, {"Gray", 0x6A6B6E}, {"Silver", 0xB0B1B5}, {"White", 0xEDEDEA}, {"Cream", 0xE8DCC2}, {"Beige", 0xC6AB84}, {"Tan", 0xA87646}, {"Cognac", 0x8A4820}, {"Brown", 0x4C2C1A}, {"Red", 0xB01018}, {"Dark Red", 0x560A10},
    {"Orange", 0xDE560E}, {"Yellow", 0xE6B60E}, {"Green", 0x1E6A32}, {"Dark Green", 0x0F2E1B}, {"Turquoise", 0x149E9E}, {"Light Blue", 0x5A9EDE}, {"Blue", 0x143FA6}, {"Dark Blue", 0x0C1B42}, {"Purple", 0x58289A}, {"Pink", 0xDE589A}};
constexpr int kDarks[] = {0, 20, 35, 50, 65, 75, 85, 90, 95, 98};
enum LookId { kHead, kOne, kTail, kGlassF, kGlassR, kSeats, kDash, kTrim, kLaser, kLaserColor, kLaserClear, kFrontTint, kRimPick, kLooksN };   // in the order of the pages from kPgHead on; kRimPick: 0 the model's own rims, 1 the game's (rims.inc)
constexpr int kNoPiece = -1;
struct Choice { uint64_t model = 0; int look[kLooksN]{}; int piece[2]{}; uint64_t hidden = 0, surf = 0; };   // numbers of rows; piece: 0 livery, 1 logo; kNoPiece or a number past the last one = none; hidden: color areas with "no color" (kept in finishes.inc, not in this file)
std::vector<Choice> choices;
struct Piece { uint64_t model; int kind; std::string name; std::vector<uint32_t> numbers; }; std::vector<Piece> pieces;
constexpr uint64_t base_of(uint64_t m) { return hawk_of(m) >= 0 ? kTrackhawk : m; }     // the Trackhawk's versions share one choice
Choice choice_of(uint64_t m) { Choice c; c.model = base_of(m); for (const auto& x : choices) if (x.model == c.model) c = x; c.hidden = hidden_of(c.model); c.surf = surfaces_of(c.model); return c; }
std::map<std::pair<uint64_t, uint32_t>, bool> area_off;      // {model, material}: hidden because its color area has no color
std::map<uint64_t, float> front_glow;                       // glow|<model>|<percent>: brightness of the front lamps and their beam (launcher, page Lights)
bool glow_row(const std::vector<std::string>& c) {
    if (c.empty() || c[0] != "glow") return false; if (c.size() < 3) return true; const uint64_t m = std::strtoull(c[1].c_str(), nullptr, 16); if (m) front_glow[m] = float(std::clamp(std::atoi(c[2].c_str()), 25, 300)) / 100.f; return true;
}
int pieces_of(uint64_t m, int kind) { int n = 0; for (const auto& p : pieces) n += p.model == m && p.kind == kind; return n; }
std::map<std::pair<uint64_t, int>, std::string> piece_names;   // {model, 0 livery / 1 logo}: its name, "" = none
std::string piece_name(uint64_t m, int kind, int i) { for (const auto& p : pieces) if (p.model == m && p.kind == kind && i-- == 0) return p.name; return ""; }
int piece_at(uint64_t m, int kind, const std::string& name) { if (name.empty()) return kNoPiece; int n = 0; for (const auto& p : pieces) if (p.model == m && p.kind == kind) { if (p.name == name) return n; ++n; } return 0; }   // gone: the first one, like on a new car
void save_choice(const Choice& c) {
    bool there = false; for (auto& x : choices) if (x.model == c.model) { x = c; there = true; } if (!there) choices.push_back(c);
    std::ostringstream f; for (const auto& x : choices) { f << std::hex << x.model << std::dec; for (const int i : x.look) f << ' ' << i; for (const int i : x.piece) f << ' ' << i; f << '\n'; }
    write_whole("modded_bodies_looks", f.str());
    // the numbers are places in a list that changes when the car is built again with another livery: so the names are kept too, and they win
    for (int k = 0; k < 2; ++k) if (pieces_of(c.model, k)) piece_names[{c.model, k}] = piece_name(c.model, k, c.piece[k]);
    std::ostringstream n; for (const auto& [at, name] : piece_names) n << std::hex << at.first << '|' << std::dec << at.second << '|' << name << '\n'; write_whole("modded_bodies_pieces", n.str());
}
void load_choices() {
    std::ifstream f(dir / "modded_bodies_looks.txt"); std::string line;
    while (std::getline(f, line)) { std::istringstream in(line); Choice c; if (!(in >> std::hex >> c.model >> std::dec)) continue; std::vector<int> n; for (int i = 0; in >> i;) n.push_back(i);
        const int looks = int(n.size()) - 2; for (int i = 0; i < looks && i < kLooksN; ++i) c.look[i] = n[i]; for (int i = 0; i < 2 && looks >= 0; ++i) c.piece[i] = n[looks + i]; if (c.model) choices.push_back(c); }
    std::ifstream g(dir / "modded_bodies_pieces.txt");
    while (std::getline(g, line)) { if (!line.empty() && line.back() == '\r') line.pop_back(); const auto a = line.find('|'), b = a == std::string::npos ? a : line.find('|', a + 1); if (b == std::string::npos) continue;
        const uint64_t m = std::strtoull(line.c_str(), nullptr, 16); const int k = std::atoi(line.c_str() + a + 1); if (!m || k < 0 || k > 1) continue; const auto name = line.substr(b + 1); piece_names[{m, k}] = name;
        for (auto& c : choices) if (c.model == m && pieces_of(m, k) && piece_name(m, k, c.piece[k]) != name) c.piece[k] = piece_at(m, k, name); }
}
rcb::Rgb rgb_of(uint32_t c) { return c == kAsBuilt ? rcb::Rgb{} : rcb::Rgb{float(c >> 16 & 255) / 255.f, float(c >> 8 & 255) / 255.f, float(c & 255) / 255.f}; }
template <size_t N> const auto& row_in(const Named (&t)[N], int i) { return t[i >= 0 && i < int(N) ? i : 0]; }
std::map<uint64_t, Choice> shown_looks;          // what the cars show now, also a row that is only looked at (live.inc reads it for seats and glass)
void show_choice(const Choice& c) {   // makes it visible; does nothing when it is what is shown already
    auto& shown = shown_looks; if (const auto i = shown.find(c.model); i != shown.end() && !std::memcmp(i->second.look, c.look, sizeof c.look) && !std::memcmp(i->second.piece, c.piece, sizeof c.piece) && i->second.hidden == c.hidden && i->second.surf == c.surf) return;
    shown[c.model] = c; const auto dark = [](int i) { return float(kDarks[i >= 0 && i < int(std::size(kDarks)) ? i : 0]) / 100.f; };
    rcb::Look l; l.front = rgb_of(row_in(kLampColors, c.look[kHead]).rgb); l.left_off = c.look[kOne] == 1; l.right_off = c.look[kOne] == 2; l.tail = float((std::min)((std::max)(c.look[kTail], 0), 9)) / 10.f; l.head = float((std::min)((std::max)(c.look[kFrontTint], 0), 9)) / 10.f;
    l.glass_front = dark(c.look[kGlassF]); l.glass_rear = dark(c.look[kGlassR]); l.seats = rgb_of(row_in(kSeatColors, c.look[kSeats]).rgb); l.dash = rgb_of(row_in(kSeatColors, c.look[kDash]).rgb); l.trim = rgb_of(row_in(kSeatColors, c.look[kTrim]).rgb);
    const auto beam = c.look[kLaserColor] ? rgb_of(row_in(kLampColors, c.look[kLaserColor]).rgb) : l.front;   // row 0: same as the headlights
    for (const auto& m : rcb::g_looks) if (base_of(m.model) == c.model) { auto g = front_glow.find(m.model); if (g == front_glow.end()) g = front_glow.find(c.model); l.glow = g != front_glow.end() ? g->second : 1.f; rcb::set_look(m.model, l); rcb::laser::set(m.model, c.look[kLaser], beam, l.left_off, l.right_off, c.look[kLaserClear] - 1); }
    std::map<uint64_t, std::pair<int, int>> n; std::map<std::pair<uint64_t, uint32_t>, bool> on;   // the Trackhawk's versions have the same pieces under different numbers
    for (const auto& p : pieces) if (base_of(p.model) == c.model) { auto& at = n[p.model]; const bool yes = (p.kind ? at.second : at.first)++ == c.piece[p.kind]; for (const auto k : p.numbers) on[{p.model, k}] |= yes; }
    // a color area with "no color": its materials go, also those of a design that is on; they come back with a color (a design that is off stays off)
    for (const auto& a : area_lines) if (base_of(a.model) == c.model) { const bool hide = c.hidden >> a.bit & 1;
        for (const auto k : a.numbers) { const std::pair<uint64_t, uint32_t> key{a.model, k}; if (hide) { on[key] = false; area_off[key] = true; } else if (const auto was = area_off.find(key); was != area_off.end() && was->second) { on.try_emplace(key, true); was->second = false; } } }
    // a named zone shows the materials of its one surface, none of them while the zone is hidden; a weave lists the zone's paint too (it lies over it), so one "yes" is enough
    for (const auto& s : surfaces) if (base_of(s.model) == c.model) { const bool yes = !(c.hidden >> s.bit & 1) && surface_in(c.surf, s.bit) == s.surface; for (const auto k : s.numbers) on[{s.model, k}] |= yes; }
    static std::map<std::pair<uint64_t, int>, std::vector<rcb::pieces::Want>> batch; batch.clear();   // {model, way}: each model's files are walked once
    for (const auto& r : rim_lines) if (base_of(r.model) == c.model) for (const auto k : r.numbers) batch[{r.model, r.way}].push_back({k, !c.look[kRimPick] && rcb::tirefix::state == rcb::tirefix::kIn});
    for (const auto& [at, yes] : on) batch[{at.first, rcb::pieces::kStandIn}].push_back({at.second, yes});   // not the masks: hidden paint takes the paint of the whole body with it at middle distance
    for (const auto& [at, list] : batch) rcb::pieces::set_pieces(at.first, list.data(), static_cast<uint32_t>(list.size()), at.second);
}
void show_all() {   // once after the start
    for (const auto& c : choices) show_choice(c);
    for (const auto& p : pieces) show_choice(choice_of(p.model));
    for (const auto& r : rim_lines) show_choice(choice_of(r.model));
    for (const auto& s : surfaces) show_choice(choice_of(s.model));
    for (const auto& a : area_lines) if (hidden_of(a.model)) show_choice(choice_of(a.model));
    for (const auto& g : front_glow) show_choice(choice_of(g.first));
}
bool has_role(uint64_t m, char a, char b = 0) { if (const auto* x = rcb::look_of(m)) for (const auto& p : x->parts) if (p.role[0] == a && (!b || p.role[1] == b)) return true; return false; }
bool look_row(const std::vector<std::string>& c) {   // a "piece" line of the list
    if (c.size() < 5 || c[0] != "piece" || pieces.size() >= 4000) return false;
    Piece p{std::strtoull(c[1].c_str(), nullptr, 16), c[2] == "logo" ? 1 : 0, c[3], {}}; std::istringstream in(c[4]); for (std::string x; std::getline(in, x, ',');) p.numbers.push_back(static_cast<uint32_t>(std::strtoul(x.c_str(), nullptr, 10)));
    if (p.model && !p.numbers.empty()) pieces.push_back(std::move(p)); return true;
}
