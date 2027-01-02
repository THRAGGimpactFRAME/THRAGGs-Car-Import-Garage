// zonecolors.inc (part of modded_bodies.cpp, before finishes.inc): a car's own named color zones ("Secondary Color" and more), made on the launcher's page Part Colors (1 Jan 2027).
// In modded_bodies.txt:  zonename|<model>|<zone bit 32..43>|<name>                               shop pages "<name> Color" and "<name> Material"; only when the bit is in the body line's zones
//                        zonemat|<model>|<zone bit>|<surface>|<material>,...|<1 = car starts with it>   the materials of one surface of the zone, counted from the end like piece lines
// Exactly one surface of a zone is shown, the materials of the others are hidden; a material may stand in several surfaces (a weave = the paint's materials + its own layer). A zone without zonemat lines has only its paint. Chosen surfaces are saved with the finishes
// (modded_bodies_finishes.txt, s<bit>=<surface>); colors and finishes like every other zone. The zone's paint lies on part number kZonePart[bit].
constexpr int kNamedBit = 32, kNamedBits = 12, kNamedPages = 8;
constexpr const char* kSurfaces[] = {"Painted", "Carbon Fibre", "Forged Carbon", "Brushed", "Textured Plastic"};
constexpr int kSurfaceN = int(std::size(kSurfaces)), kSurfaceRow = 100;   // a row of a Material page: a finish (0..), or kSurfaceRow + surface
struct ZoneName { uint64_t model; int bit; std::string name; };
struct Surface { uint64_t model; int bit, surface; std::vector<uint32_t> numbers; bool start; };
std::vector<ZoneName> zone_names; std::vector<Surface> surfaces;

bool zonecolor_row(const std::vector<std::string>& c) {   // true: it was one of the two lines
    if (c.empty() || (c[0] != "zonename" && c[0] != "zonemat")) return false; if (c.size() < 4) return true;
    const uint64_t m = std::strtoull(c[1].c_str(), nullptr, 16); const int bit = std::atoi(c[2].c_str()); if (!m || bit < kNamedBit || bit >= kNamedBit + kNamedBits) return true;
    if (c[0] == "zonename") { if (!c[3].empty() && zone_names.size() < 1000) zone_names.push_back({m, bit, c[3]}); return true; }
    if (c.size() < 5) return true; int s = -1; for (int i = 0; i < kSurfaceN; ++i) if (!_stricmp(kSurfaces[i], c[3].c_str())) s = i; if (s < 0) return true;
    Surface x{m, bit, s, {}, c.size() > 5 && c[5] == "1"}; std::istringstream in(c[4]); for (std::string n; std::getline(in, n, ',');) if (!n.empty()) x.numbers.push_back(static_cast<uint32_t>(std::strtoul(n.c_str(), nullptr, 10)));
    if (!x.numbers.empty() && surfaces.size() < 4000) surfaces.push_back(std::move(x)); return true;
}
