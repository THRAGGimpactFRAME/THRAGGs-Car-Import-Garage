// Test code for turn signals and the game's own controls, run inside the test copy by "probe probe_sig.dll <what>".
#include "natives.hpp"
#include "scarlett_runtime.hpp"
#include "lights_glass.hpp"
#include "remove_car.hpp"
#include "tint_slots.hpp"
#include <windows.h>
#include <atomic>
#include <thread>
#include <fstream>
#include <filesystem>
#include <sstream>
#include <string>
#include <vector>
#include <algorithm>
using namespace vise_menu;
using vise::NativeHandle;
namespace h = natives::hash;
template <class T> bool rd(uintptr_t a, T& v) { SIZE_T n = 0; return a > 0x10000 && ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(a), &v, sizeof v, &n) && n == sizeof v; }
template <class T> T gt(uintptr_t a) { T v{}; rd(a, v); return v; }
static std::string hx(uint64_t v) { std::ostringstream o; o << std::hex << v; return o.str(); }
static const auto kLogs = std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs";
static constexpr uint32_t kLeft = 0xE91D4563u, kRight = 0xF9C8D7FCu, kHazard = 0x45497C0Du;
static int group(uintptr_t g, uint32_t hash) { const auto n = gt<uint32_t>(g + 0x763B514), l = uint32_t(0); (void)l; const auto a = gt<uintptr_t>(g + 0x763B528); for (uint32_t i = 0; i < n && i < 64; ++i) if (gt<uint32_t>(a + 4 * i) == hash) return int(i); return -1; }
static uint32_t jo(const char* s) { uint32_t x = 0; for (; *s; ++s) { x += uint8_t(*s | 0x20 * (*s >= 'A' && *s <= 'Z')); x += x << 10; x ^= x >> 6; } x += x << 3; x ^= x >> 11; return x + (x << 15); }
static uintptr_t owner(const rcb::LampPools& p, uint32_t i) { const auto s = gt<uint16_t>(p.index + 2ull * (51ull * i + 0x1C)); return s == 0xFFFF ? 0 : p.owners + s * 0xF0ull; }
static std::atomic<bool> busy{false};
static void sc_near(natives::Invoker& inv, NativeHandle& v, vise::Vec3 p) { scarlett::VehiclePoolSnapshot q; if (!scarlett::snapshot_vehicle_pool(q)) return; float best = 8; for (size_t i = 0; i < q.states.size(); ++i) { uint8_t type = 0; uintptr_t arch = 0; uint64_t m = 0; const auto a = q.storage + i * q.stride; if (!rd(a + 0x30, type) || type != 2 || !rd(a + 0x20, arch) || !arch || !rd(arch + 0x60, m)) continue; if (gt<uint32_t>(a + 0x9c) == 0) continue; const auto was = q.states[i]; if ((was & 0x1FFFF) != 0x1FFFF) continue; q.states[i] = ~was; NativeHandle one{}; const int n = scarlett::find_spawned_vehicle(inv, q, m, p, one); q.states[i] = was; if (n != 1) continue; const auto c = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, one, true); if (const float d = std::hypot(c.x - p.x, c.y - p.y, c.z - p.z); d < best) best = d, v = one; } }
extern "C" __declspec(dllexport) void probe(natives::Invoker& inv, NativeHandle car, NativeHandle me, const char* arg, void (*say)(const char*)) {
    std::istringstream in(arg); std::string what; in >> what; auto out = [&](const std::string& s) { say(s.c_str()); };
    const auto game = scarlett::game_image_base(); rcb::LampPools p{}; if (!rcb::lamp_pools(p, game)) return out("pools not as expected");
    const int gl = group(game, kLeft), gr = group(game, kRight), gz = group(game, kHazard);
    const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, me, true);
    auto entity = [&]() -> uint32_t { if (!car.valid()) return ~0u; const auto e = rcb::tints::entity(game, car); return e < p.cars || (e - p.cars) % 0x100 ? ~0u : uint32_t((e - p.cars) / 0x100); };
    if (what == "raw") { const auto e = p.cars + entity() * 0x100ull; std::ostringstream o; for (int k = 0; k < 64; ++k) o << (k % 4 ? " " : k ? " | " : "") << gt<float>(e + 4ull * k); o << " me " << pos.x << ' ' << pos.y; return out(o.str()); }
    if (what == "near") {   // near <metres>: every car around with its signals
        float m = 80; in >> m; int k = 0; std::ostringstream o; o << "groups L" << gl << " R" << gr << " H" << gz;
        for (uint32_t i = 0; i < p.capacity; ++i) { if ((gt<uint32_t>(p.car_slots + 4ull * i) & 0x1FFFF) != 0x1FFFF) continue; const auto e = p.cars + i * 0x100ull; const float x = gt<float>(e + 0x70), y = gt<float>(e + 0x74), z = gt<float>(e + 0x78); const float d = std::hypot(x - pos.x, y - pos.y, z - pos.z); if (d > m) continue;
            const auto w = owner(p, i); const auto s = gt<uint64_t>(w + 0x20); ++k; o << " | " << i << ' ' << hx(gt<uint64_t>(gt<uintptr_t>(e + 0x20) + 0x60)) << ' ' << int(d) << "m " << hx(s) << (s >> gl & 1 ? " LEFT" : "") << (s >> gr & 1 ? " RIGHT" : "") << (s >> gz & 1 ? " HAZARD" : ""); }
        return out(o.str() + " = " + std::to_string(k)); }
    if (what == "ind") { int l = 0, r = 0; in >> l >> r; if (!car.valid()) return out("no car"); inv.call<void>(0x1561A233A564614AULL, car, true, l != 0); inv.call<void>(0x1561A233A564614AULL, car, false, r != 0); return out("signals set"); }
    if (what == "indnear") { int l = 0, r = 0; in >> l >> r; NativeHandle v{}; sc_near(inv, v, pos); if (!v.valid()) return out("no car near"); inv.call<void>(0x1561A233A564614AULL, v, true, l != 0); inv.call<void>(0x1561A233A564614AULL, v, false, r != 0); return out("signals of the car next to me set"); }
    if (what == "haz") { int l = 0; in >> l; if (!car.valid()) return out("no car"); inv.call<void>(0x330984446DA4D737ULL, car, l != 0); return out("hazard set"); }
    if (what == "set") { std::string g; int on = 0; in >> g >> on; const uint32_t q = g == "h" ? kHazard : g == "l" ? kLeft : g == "r" ? kRight : uint32_t(std::stoul(g, nullptr, 16)); inv.call<void>(0x322DBCF7D628E999ULL, car, q, on != 0, int32_t{0}, int32_t{0}); return out("group " + hx(q) + " " + std::to_string(on)); }
    if (what == "seat") { std::ostringstream o; o << "in a car " << car.valid() << " entering " << inv.call<bool>(0xA8DDB87144F9D4D4ULL, me) << " seat wanted " << inv.call<int32_t>(0x29BE432D90B37A53ULL, me) << " seat used " << inv.call<int32_t>(0xDDD5FF1AB18934A8ULL, me); if (car.valid()) o << " passengers at most " << inv.call<int32_t>(0xEA19D1F9563AA0E3ULL, car); return out(o.str()); }
    if (what == "enterseat") { int n = 1; in >> n; NativeHandle v{}; sc_near(inv, v, pos); if (!v.valid()) return out("no car near"); inv.call<void>(0xB92F63573DF1AF55ULL, me, v, int32_t{-1}, int32_t{n}, 1.f, int32_t{1}); return out("asked to get in, seat " + std::to_string(n)); }
    if (what == "stand") { vise::Vec3 g{}; in >> g.x >> g.y >> g.z; if (std::hypot(pos.x - g.x, pos.y - g.y) > 30) return out("too far"); inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, me, vise::Vec3{g.x, g.y, g.z}, false, false, false, 0.f); inv.call<void>(h::SET_ENTITY_HEADING, me, -1.57f); return out("standing there"); }
    if (what == "brk") {   // the light records of my car, whether brakes() sees it braking, speed, seat
        const auto i = entity(); if (i == ~0u) return out("no car"); const auto o1 = owner(p, i); std::ostringstream o; const auto list = gt<uintptr_t>(o1 + 0x80); const auto n = gt<uint32_t>(o1 + 0x7C); rcb::LampCar c{}; c.index = i; c.ecs = gt<uint32_t>(p.cars + i * 0x100ull + 0x9c);
        o << "brakes " << rcb::brakes(p, c) << " speed " << inv.call<float>(h::GET_ENTITY_SPEED, car) << " records " << n; for (uint32_t k = 0; k < n && k < 40; ++k) { const auto r = gt<uintptr_t>(list + 8ull * k); o << ' ' << hx(gt<uint32_t>(r + 0x110)); }
        return out(o.str()); }
    if (what == "face") { float a = 0; in >> a; inv.call<void>(h::SET_ENTITY_HEADING, me, a); return out("turned"); }
    if (what == "opend" || what == "shutd") { int d = 0; in >> d; if (!car.valid()) return out("no car"); if (what == "opend") inv.call<void>(h::SET_VEHICLE_DOOR_OPEN, car, int32_t{d}, false, false); else inv.call<void>(0xE02F15F695C3DB46ULL, car, int32_t{d}, false); return out("door asked"); }
    if (what == "roof") { std::ostringstream o; o << "convertible " << inv.call<bool>(0x4393C2F18484220CULL, car, false) << " roof " << inv.call<bool>(0x1D786AA96BCE2FAFULL, car) << " state " << inv.call<int32_t>(0xB0FD0B996326BA85ULL, car); for (int d = 0; d < 6; ++d) o << " door" << d << ' ' << inv.call<bool>(0x668E1BDBC2DA5019ULL, car, int32_t{d}); return out(o.str()); }
    if (what == "raise" || what == "lower") { inv.call<void>(what == "raise" ? 0x7B979FB614C5499EULL : 0x2B04D92D74EB602DULL, car, false); return out(what); }
    const uint32_t i = entity(); if (i == ~0u) return out("sit in a car"); const auto e = p.cars + i * 0x100ull, w = owner(p, i); if (!w) return out("no light part");
    if (what == "state") {
        std::ostringstream o; o << "car " << i << " state " << hx(gt<uint64_t>(w + 0x20)) << " flags " << hx(gt<uint64_t>(w + 0x28)) << " bytes " << hx(gt<uint32_t>(w + 0x60)) << " groups L" << gl << " R" << gr << " H" << gz << " lights " << gt<uint32_t>(w + 0x7C) << " entries";
        const auto n = gt<uint32_t>(w + 0x6C); const auto a = gt<uintptr_t>(w + 0x70); for (uint32_t k = 0; k < n && k < 40; ++k) { const auto r = a + 0x28ull * k, d = gt<uintptr_t>(r + 8); o << ' ' << hx(gt<uint32_t>(d + 0x10)) << '@' << gt<uint32_t>(r + 0x20) << ':' << hx(gt<uint16_t>(r + 0x24)); }
        o << " now " << gt<uint32_t>(game + 0xABBEF40); out(o.str());
        std::string t = "joints"; const auto list = gt<uintptr_t>(w + 0x80); for (uint32_t k = 0; k < gt<uint32_t>(w + 0x7C) && k < 256; ++k) { const auto l = gt<uintptr_t>(list + 8ull * k); t += ' ' + hx(gt<uint32_t>(l + 0x110)) + ':' + std::to_string(int(gt<float>(l + 0x2C))); } return out(t); }
    if (what == "log") {   // log <seconds> [file]: 200 times a second: signal bits, records on indicator joints, into tools/logs/<file>.txt
        double sec = 6; std::string f = "sig"; in >> sec >> f; if (busy.exchange(true)) return out("already logging");
        HMODULE mod = nullptr; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<const char*>(&group), &mod);
        std::thread([=] { std::vector<uint32_t> ind; for (const char* n : {"indicator_lf", "indicator_rf", "indicator_lr", "indicator_rr", "indicator_lm1", "indicator_rm1"}) ind.push_back(jo(n));
            std::ofstream o(kLogs / (f + ".txt")); const auto t0 = GetTickCount64(); std::string was;
            while (GetTickCount64() - t0 < uint64_t(sec * 1000)) { const auto s = gt<uint64_t>(w + 0x20); std::ostringstream l; l << (s >> gl & 1) << (s >> gr & 1) << (s >> gz & 1) << " n" << gt<uint32_t>(w + 0x7C);
                const auto list = gt<uintptr_t>(w + 0x80); for (uint32_t k = 0; k < gt<uint32_t>(w + 0x7C) && k < 256; ++k) { const auto r = gt<uintptr_t>(list + 8ull * k); const auto b = gt<uint32_t>(r + 0x110); for (size_t q = 0; q < ind.size(); ++q) if (ind[q] == b) l << " i" << q << '=' << gt<float>(r + 0x2C) << '/' << hx(gt<uint32_t>(r + 0x3C)); }
                if (l.str() != was) { was = l.str(); o << GetTickCount64() - t0 << ' ' << was << '\n'; } Sleep(5); }
            busy = false; }).detach();
        return out("logging"); }
    if (what == "tick") {   // tick <seconds>: the click of the relay (sound flag 20 of the car) and its times
        using F = uintptr_t (*)(uint32_t); const auto a = reinterpret_cast<F>(game + 0x4EC34B0)(gt<uint32_t>(e + 0x9C)); if (!a) return out("no sound part"); double sec = 6; in >> sec; if (busy.exchange(true)) return out("already logging");
        HMODULE mod = nullptr; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<const char*>(&group), &mod);
        std::thread([=] { std::ofstream o(kLogs / "tick.txt"); const auto t0 = GetTickCount64(); uint32_t was = 9; while (GetTickCount64() - t0 < uint64_t(sec * 1000)) { const auto b = gt<uint32_t>(a + 0x18) >> 20 & 1, s = uint32_t(gt<uint64_t>(w + 0x20) >> gl & 1) * 2 + uint32_t(gt<uint64_t>(w + 0x20) >> gr & 1) * 4; if ((b | s) != was) { was = b | s; uint32_t on = 0; const auto en = gt<uintptr_t>(w + 0x70); for (uint32_t k = 0; k < 40 && k < gt<uint32_t>(w + 0x6C); ++k) if (const auto q = gt<uint32_t>(gt<uintptr_t>(en + 0x28ull * k + 8) + 0x10); q == kLeft || q == kRight || q == kHazard) on = (std::max)(on, gt<uint32_t>(en + 0x28ull * k + 0x20)); o << GetTickCount64() - t0 << " tick " << b << " LR " << (s >> 1) << " since on " << gt<uint32_t>(game + 0xABBEF40) - on << '\n'; } Sleep(3); } busy = false; }).detach();
        return out("listening"); }
    if (what == "anim") {   // the game's own light animations of this car: group and value now
        using F = uintptr_t (*)(uint32_t); const auto a = reinterpret_cast<F>(game + 0x509F480)(gt<uint32_t>(e + 0x9C)); if (!a) return out("no light animations"); const auto n = gt<uint32_t>(a + 0x14); const auto b = gt<uintptr_t>(a + 0x18); std::ostringstream o; o << "animations " << n;
        for (uint32_t k = 0; k < n && k < 40; ++k) { const auto r = b + 0x28ull * k; const auto g = gt<uint32_t>(r + 0x14) & 0x7F; o << ' ' << g << (int(g) == gl ? "L" : int(g) == gr ? "R" : "") << ':' << gt<float>(r + 8) << '/' << gt<float>(r + 0xC) << '/' << gt<float>(r + 0x10) << " m" << int(gt<uint8_t>(r + 0x26)) << " h" << hx(gt<uint16_t>(r + 0x24)) << " c" << gt<uint16_t>(r + 0x1C) << " d" << hx(gt<uint64_t>(gt<uintptr_t>(r))); float v[2]{}; if (int(g) == gl || int(g) == gr) { reinterpret_cast<void (*)(uintptr_t, float*)>(game + 0x4EC3CF0)(r, v); o << " phase " << v[0] << ' ' << v[1]; } } return out(o.str()); }
    if (what == "pad") {   // pad <buttons hex> <ms> [lt rt]: a gamepad button through VISE's own xinput file, no key and no window
        struct Pad { uint16_t b; uint8_t lt, rt; int16_t x, y, rx, ry; } q{}; int ms = 200, lt = 0, rt = 0; std::string b; in >> b >> ms >> lt >> rt; q.b = uint16_t(std::stoul(b, nullptr, 16)); q.lt = uint8_t(lt); q.rt = uint8_t(rt);
        const auto x = GetModuleHandleA("xinput1_4.dll"); const auto f = x ? reinterpret_cast<void (*)(const Pad*, int32_t)>(GetProcAddress(x, "vise_xinput_set_virtual_pad")) : nullptr; if (!f) return out("no virtual gamepad");
        HMODULE mod = nullptr; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<const char*>(&group), &mod); ms = std::clamp(ms, 20, 4000);
        std::thread([=] { f(&q, 1); Sleep(ms); f(nullptr, 0); }).detach(); return out("pad " + b); }
    out("unknown");
}
