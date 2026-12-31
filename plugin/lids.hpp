#pragma once
// Rear doors and sunroofs of our own cars. The Phoenix they are built from has neither, so these parts hang on joints it does not need,
// and every frame the joint is turned around the hinge of the part (or slid). The game puts all joints back in every frame, after the plugins had
// their turn and before it draws. So the tick only says what is wanted, and a helper thread waits for that moment and writes then. It sleeps while
// everything is closed. Nothing has to be undone. Only our own cars are touched. Uses the car list of lamps.hpp.
#include "lamps.hpp"
#include "near_hook.hpp"
#include <cmath>
#include <vector>
#include <algorithm>
#include <atomic>
#include <thread>
#include <string>
#include "who.hpp"
namespace rcb::lids {
struct Lid { uint64_t model; int role, bone; float hinge[3], axis[3], angle, slide[3]; int pane = -1; };   // role: 0 sunroof, 1 left rear door, 2 right rear door, 3 a whole roof that opens (convertible)
struct Joint { float turn[4], place[4], size[4]; };
struct Open { uint32_t index, ecs; size_t lid; float now = 0, want = 1; bool known = false; Joint rest{}, last{}, first{}, pane_first{}; bool pane_known = false; Joint pane_rest{}, pane_last{}; };   // pane: the joint of the window in a rear door (more_glass.py), it breaks by itself and turns with the door
inline std::vector<Lid> all; inline std::vector<Open> open; inline int errors = 0; inline long long writes = 0, kept = 0, refused = 0;
inline bool joint(uintptr_t car, int bone, uintptr_t& at_, uintptr_t& s) {   // where this joint's place in the car lies right now
    const auto table = at<uintptr_t>(car); if (!table) return false; const auto fn = at<uintptr_t>(table + 0xa8); if (!fn) return false;
    s = reinterpret_cast<uintptr_t (*)(uintptr_t)>(fn)(car); if (!s) return false;
    const auto block = at<uintptr_t>(s); const auto n = at<int32_t>(s + 0x1d4), w = at<int32_t>(s + 0x1d8); if (!block || n < 200 || n > 400 || w != n || bone < 0 || bone >= n) return false;   // the Phoenix: 295 joints, each with a place
    if (at<int16_t>(block + w * 0x60ull + 0x30 + bone * 2ull) != bone) return false; at_ = block + 0x30ull * (w + 1 + bone); return true;
}
inline void turned(const Lid& l, float amount, const Joint& r, Joint& o) {
    const float e = amount * amount * (3 - 2 * amount), half = l.angle * e * 3.14159265f / 360, s = std::sin(half), w = std::cos(half);
    float x = l.axis[0], y = l.axis[1], z = l.axis[2]; const float n = std::sqrt(x * x + y * y + z * z); if (n > 0) x *= s / n, y *= s / n, z *= s / n;
    const float* q = r.turn; o.turn[0] = w * q[0] + x * q[3] + y * q[2] - z * q[1]; o.turn[1] = w * q[1] - x * q[2] + y * q[3] + z * q[0]; o.turn[2] = w * q[2] + x * q[1] - y * q[0] + z * q[3]; o.turn[3] = w * q[3] - x * q[0] - y * q[1] - z * q[2];
    const float a = r.place[0] - l.hinge[0], b = r.place[1] - l.hinge[1], c = r.place[2] - l.hinge[2];   // p' = p + 2w(u x p) + 2u x (u x p)
    const float i = y * c - z * b, j = z * a - x * c, k = x * b - y * a;
    o.place[0] = l.hinge[0] + a + 2 * (w * i + y * k - z * j) + l.slide[0] * e; o.place[1] = l.hinge[1] + b + 2 * (w * j + z * i - x * k) + l.slide[1] * e; o.place[2] = l.hinge[2] + c + 2 * (w * k + x * j - y * i) + l.slide[2] * e; o.place[3] = r.place[3]; std::copy(r.size, r.size + 4, o.size);
    if (l.role == 3 && amount > .66f) {   // the roof is down behind the seats: there it shrinks away, towards its hinge
        const float t = (std::min)(1.f, (amount - .66f) / .34f), k = 1 - .999f * t * t * (3 - 2 * t); for (int m = 0; m < 3; ++m) { const float h = l.hinge[m] + l.slide[m]; o.place[m] = h + (o.place[m] - h) * k; o.size[m] *= k; }
    }
}
struct Want { uintptr_t car; uint32_t ecs; int bone; Joint last; uintptr_t skeleton, slot; int door = -1; float off[3] = {}, size = 1, turn[4] = {0, 0, 0, 1}; };   // what the helper keeps in place in this frame; door: a lowered front window, its place counts from this joint
// Front windows. The game rolls every car's front window down along the Phoenix's own path; in another body the pane then comes out through the outside
// of the door. So while a window is lowered the pane stays in its own slope and sinks behind the belt line of its own door instead.
struct Pane { uint64_t model; float low[2][2]; };   // left, right: x and z of a point just under the pane, from the window joint
inline std::vector<Pane> panes; inline constexpr float kShut[3] = {.1497f, -.7813f, .4055f}; inline constexpr int kDoor[2] = {51, 61}, kWindow[2] = {59, 69}; inline int lowered_now = 0;
inline float lowered(const Joint& j) { const float s = (std::min)(std::abs(j.turn[1]) / .1305f, (kShut[2] - j.place[2]) / .2845f); return s < .06f ? 0.f : (std::min)(1.f, (s - .06f) / .94f); }   // 0 shut, 1 down. A dent moves the joint a centimetre or two, but hardly turns it
inline Joint pane_at(const Joint& door, const float* off, float size) {
    Joint o = door; const float *q = door.turn, i = q[1] * off[2] - q[2] * off[1], j = q[2] * off[0] - q[0] * off[2], k = q[0] * off[1] - q[1] * off[0];
    o.place[0] += off[0] + 2 * (q[3] * i + q[1] * k - q[2] * j); o.place[1] += off[1] + 2 * (q[3] * j + q[2] * i - q[0] * k); o.place[2] += off[2] + 2 * (q[3] * k + q[0] * j - q[1] * i); o.size[0] *= size; o.size[2] *= size; return o;
}
// A window follows its own door. The game works out dents for each joint by itself, and the joints of these windows lie above its dent cage: after a hit the front panes stood 6 to 9 cm
// too low in their doors and the rear ones 2 to 3 cm beside them (Trackhawk, 16 and 26 m/s, 30 Dec 2026). So a pane that is off by more than kOff goes back to where it sits in its door.
inline constexpr float kOff = .003f; inline std::vector<uint64_t> stuck;   // panes that were off once are put right in every frame: the tick may read our own value from the frame before
inline bool held(uint32_t ecs, int bone, float gap) { if (!(gap < .4f)) return false; const uint64_t key = uint64_t(ecs) << 32 | uint32_t(bone); if (std::find(stuck.begin(), stuck.end(), key) != stuck.end()) return true; if (!(gap > kOff)) return false; if (stuck.size() > 128) stuck.clear(); stuck.push_back(key); return true; }
 inline int held_now = 0; inline std::atomic<bool> g_follow{true};
inline void times(const float* a, const float* b, float* o) { o[0] = a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1]; o[1] = a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0]; o[2] = a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3]; o[3] = a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]; }
inline void rotated(const float* q, const float* v, float* o) { const float i = q[1] * v[2] - q[2] * v[1], j = q[2] * v[0] - q[0] * v[2], k = q[0] * v[1] - q[1] * v[0]; o[0] = v[0] + 2 * (q[3] * i + q[1] * k - q[2] * j); o[1] = v[1] + 2 * (q[3] * j + q[2] * i - q[0] * k); o[2] = v[2] + 2 * (q[3] * k + q[0] * j - q[1] * i); }
inline Joint pane_in(const Joint& door, const float* off, const float* turn, float size) { Joint o = pane_at(door, off, size); times(door.turn, turn, o.turn); return o; }
inline bool whole(const Joint& j) { float q = 0; for (int k = 0; k < 4; ++k) q += j.turn[k] * j.turn[k]; if (!(q > .9f && q < 1.1f)) return false; for (int k = 0; k < 3; ++k) if (!(j.size[k] > .8f && j.size[k] < 1.25f && std::abs(j.place[k]) < 6.f)) return false; return true; }
inline float apart(const Joint& a, const Joint& b) { float d = 0; for (int k = 0; k < 3; ++k) d += (a.place[k] - b.place[k]) * (a.place[k] - b.place[k]); return std::sqrt(d); }
// How the builder put a joint into the car, from the skeleton's own list (80 bytes a joint: turn, place, +70 the joint above it)
inline bool built(uintptr_t s, int bone, float* turn, float* place) {
    const auto d = at<uintptr_t>(s + 0x18); if (!d) return false; const int n = at<uint16_t>(d + 108); const auto list = at<uintptr_t>(d + 40); if (!list || n > at<int32_t>(s + 0x1d4) || bone < 0 || bone >= n) return false;   // more than its own 295: a bought part with joints of its own hangs on it (an intake with moving flaps: 297, 31 Dec 2026)
    turn[0] = turn[1] = turn[2] = place[0] = place[1] = place[2] = 0; turn[3] = 1;
    for (int j = bone, left = 40; j != 0xffff; --left) {
        const auto b = list + 80ull * j; float q[4], p[3], t[4], v[3]; for (int k = 0; k < 4; ++k) q[k] = at<float>(b + 4ull * k); for (int k = 0; k < 3; ++k) p[k] = at<float>(b + 16 + 4ull * k); const float l = q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]; if (!(l > .98f && l < 1.02f)) return false;
        rotated(q, place, v); times(q, turn, t); std::copy(t, t + 4, turn); for (int k = 0; k < 3; ++k) place[k] = v[k] + p[k];
        const int up = at<uint16_t>(b + 70); if (up != 0xffff && up >= j) return false; j = up; if (left <= 0) return false;
    }
    return true;
}
struct Seat { uint64_t model = 0; int door = -1, pane = -1, ok = 0; float off[3] = {}, turn[4] = {0, 0, 0, 1}; }; inline std::vector<Seat> seats;   // where a rear door carries its pane; ok: 1 known, -1 not readable
inline const Seat* seat_of(const Lid& l, uintptr_t s) {
    for (const auto& x : seats) if (x.model == l.model && x.pane == l.pane && x.door == l.bone) return x.ok > 0 ? &x : nullptr;
    Seat x; x.model = l.model; x.door = l.bone; x.pane = l.pane; float a[4], p[3], b[4], q[3]; x.ok = built(s, l.bone, a, p) && built(s, l.pane, b, q) ? 1 : -1;
    if (x.ok > 0) { const float back[4] = {-a[0], -a[1], -a[2], a[3]}, d[3] = {q[0] - p[0], q[1] - p[1], q[2] - p[2]}; rotated(back, d, x.off); times(back, b, x.turn); }
    if (seats.size() > 400) seats.clear(); seats.push_back(x); return x.ok > 0 ? &seats.back() : nullptr;
}
// Bought intakes. The game hangs them on joint 81 (mod_intake_attach), at the height of the Phoenix's own engine: in our cars they were on, but inside the model's engine (31 Dec 2026).
// So while the hood is open the part stands on the engine of its own car (airfit.py measures how much higher); under a closed hood it goes back down, nothing comes through.
struct Air { uint64_t model; float up; }; inline std::vector<Air> airs; inline constexpr int kAirJoint = 81, kBlock = 71, kHood = 9; inline int raised_now = 0;
struct AirSeat { uint64_t model = 0; bool ok = false; float off[3] = {}, turn[4] = {0, 0, 0, 1}, hood[4] = {0, 0, 0, 1}; }; inline std::vector<AirSeat> air_seats;
inline const AirSeat* air_seat(uint64_t model, uintptr_t s) {   // where the engine block carries the part, and how a closed hood is turned
    for (const auto& x : air_seats) if (x.model == model) return x.ok ? &x : nullptr;
    AirSeat x; x.model = model; float a[4], p[3], b[4], q[3], h[3]; x.ok = built(s, kBlock, a, p) && built(s, kAirJoint, b, q) && built(s, kHood, x.hood, h);
    if (x.ok) { const float back[4] = {-a[0], -a[1], -a[2], a[3]}, d[3] = {q[0] - p[0], q[1] - p[1], q[2] - p[2]}; rotated(back, d, x.off); times(back, b, x.turn); }
    if (air_seats.size() > 200) air_seats.clear(); air_seats.push_back(x); return x.ok ? &air_seats.back() : nullptr;
}
inline float hood_open(const Joint& now, const float* shut) {   // 0 closed (a dent turns it a few degrees), 1 from 28 degrees on; a hood that was torn off counts as open
    if (now.size[0] < .5f) return 1; float d = 0, l = 0; for (int k = 0; k < 4; ++k) d += now.turn[k] * shut[k], l += now.turn[k] * now.turn[k]; if (!(l > .9f && l < 1.1f)) return 0;
    const float t = std::clamp((2 * std::acos((std::min)(1.f, std::abs(d))) * 57.29578f - 12) / 16, 0.f, 1.f); return t * t * (3 - 2 * t);
}
inline Want g_want[48]; inline std::atomic<int> g_count{0}; inline std::atomic<uint32_t> g_frame{0}; inline HANDLE g_go = nullptr; inline std::atomic<bool> g_busy{false}; inline long long late = 0;
// Is this a closed part's place? The game writes the joints on other threads: a read in the middle of that gives a size of 0 or half of two places. Taken as the closed place it stayed
// for as long as the part was open: the door was gone and its window hung in the air (reported in play, 29 Dec 2026). before: the last good one, a dent moves a joint only a little.
#ifdef RCB_TEST
inline int g_spoil = 0; inline bool g_trust = false;   // tests: this many reads of a rear door come out half written; true: believe every read, as before 29 Dec
#endif
inline bool sound(const Lid& l, const Joint& j, const Joint* before) {
#ifdef RCB_TEST
    if (g_trust) return true;
#endif
    float q = 0, far_ = 0; for (int k = 0; k < 4; ++k) q += j.turn[k] * j.turn[k]; if (!(q > .9f && q < 1.1f)) return false;
    for (int k = 0; k < 3; ++k) { if (!(j.size[k] > .8f && j.size[k] < 1.25f)) return false; const float d = j.place[k] - l.hinge[k]; far_ += d * d; } if (!(far_ < 25.f)) return false;
    if (!before) return true; float dot = 0, move = 0; for (int k = 0; k < 4; ++k) dot += j.turn[k] * before->turn[k]; for (int k = 0; k < 3; ++k) { const float d = j.place[k] - before->place[k]; move += d * d; }
    return std::abs(dot) > .97f && move < .09f;
}
// Which way a rear door points from its hinge, seen from above: closed (amount 0) backwards, or forwards when the hinge is at its rear edge. False: it does not turn like a door (it goes up)
inline bool leaf(const Lid& l, float amount, float& x, float& y) {
    const float a = l.angle * l.axis[2] * 3.14159265f / 180, back = (l.hinge[0] < 0) == (a < 0) ? -1.f : 1.f, t = a * amount * amount * (3 - 2 * amount); x = -std::sin(t) * back; y = std::cos(t) * back; return std::abs(l.axis[2]) > .7f && std::abs(a) > .3f;
}
inline bool same(const Joint& a, const Joint& b) { return std::equal(a.turn, a.turn + 4, b.turn) && std::equal(a.place, a.place + 3, b.place) && std::equal(a.size, a.size + 3, b.size); }
// A place that is close to the last good one counts at once. Any other (the first one, or after a hard dent) only when the game gave the same one twice in a row: half written ones do not repeat
inline bool settled(const Lid& l, const Joint& j, const Joint* before, Joint& first) {
    if (before && sound(l, j, before)) return true; const bool twice = same(j, first); first = j;
#ifdef RCB_TEST
    if (g_trust) return true;
#endif
    return twice && sound(l, j, nullptr);
}
inline Joint get(uintptr_t a) { Joint j{}; for (int k = 0; k < 12; ++k) (k < 4 ? j.turn[k] : k < 8 ? j.place[k - 4] : j.size[k - 8]) = at<float>(a + 4ull * k); return j; }
inline void set(uintptr_t a, const Joint& j) { for (int k = 0; k < 11; ++k) if (k != 7) put(a + 4ull * k, k < 4 ? j.turn[k] : k < 8 ? j.place[k - 4] : j.size[k - 8]); }
inline bool place_of(uintptr_t s, int bone, uintptr_t& a) { const auto block = at<uintptr_t>(s); const auto w = at<int32_t>(s + 0x1d8); if (!block || w < 200 || w > 400 || at<int32_t>(s + 0x1d4) != w || bone < 0 || bone >= w || at<int16_t>(block + w * 0x60ull + 0x30 + bone * 2ull) != bone) return false; a = block + 0x30ull * (w + 1 + bone); return true; }
inline void guard_frame(); inline bool find(const LampPools& p, const LampCar& c, size_t lid);
inline int (*g_more)(const LampPools&, int) = nullptr;   // laser.hpp: more joints to keep in place in this frame; answers how many the list has then
inline int step(const LampPools& p, double dt) {
    int n = 0; ++g_frame; g_count = 0; for (int k = 0; g_busy && k < 200000; ++k) YieldProcessor();   // the helper lets go of the last frame first
    for (size_t i = 0; i < open.size();) {
        auto& o = open[i]; const auto& l = all[o.lid]; uintptr_t a = 0; const auto car = p.cars + o.index * 0x100ull;
        if (!lamp_car(p, o.index, o.ecs) || at<uint64_t>(at<uintptr_t>(car + 0x20) + 0x60) != l.model) { open.erase(open.begin() + i); continue; }
        const float speed = l.role == 3 ? .3f : l.role ? 1.6f : .45f, d = float(dt) * speed; o.now = o.now < o.want ? (std::min)(o.want, o.now + d) : (std::max)(o.want, o.now - d);
        uintptr_t s = 0; if (!joint(car, l.bone, a, s)) { ++i; continue; }
#ifdef RCB_TEST
        if (g_spoil > 0 && l.role == 1 && o.known) { --g_spoil; Joint half = o.rest; half.size[0] = half.size[1] = half.size[2] = 0; set(a, half); }
#endif
        const auto now = get(a); const bool ours = o.known && same(now, o.last); if (ours) ++kept; else if (settled(l, now, o.known ? &o.rest : nullptr, o.first)) o.rest = now, o.known = true; else { ++refused; if (!o.known) { ++i; continue; } }   // the game had put it back: that is its closed place
        if (o.now <= 0 && o.want <= 0) { if (ours) set(a, o.rest); if (uintptr_t b = 0, t = 0; o.pane_known && joint(car, l.pane, b, t) && same(get(b), o.pane_last)) set(b, o.pane_rest); open.erase(open.begin() + i); continue; }
        turned(l, o.now, o.rest, o.last); set(a, o.last); if (n < 48) g_want[n++] = {car, o.ecs, l.bone, o.last, s, p.car_slots + 4ull * o.index};
        if (uintptr_t b = 0, t = 0; l.pane >= 0 && joint(car, l.pane, b, t)) {
            if (const Seat* x = g_follow ? seat_of(l, s) : nullptr) { const Joint sits = pane_in(o.rest, x->off, x->turn, 1); turned(l, o.now, sits, o.pane_last); o.pane_rest = sits; o.pane_known = true; set(b, o.pane_last); if (n < 48) g_want[n++] = {car, o.ecs, l.pane, o.pane_last, t, p.car_slots + 4ull * o.index}; ++i; continue; }
            const auto was = get(b); if (!o.pane_known || !same(was, o.pane_last)) { if (settled(l, was, o.pane_known ? &o.pane_rest : nullptr, o.pane_first)) o.pane_rest = was, o.pane_known = true; else ++refused; }
            if (o.pane_known) { turned(l, o.now, o.pane_rest, o.pane_last); set(b, o.pane_last); if (n < 48) g_want[n++] = {car, o.ecs, l.pane, o.pane_last, t, p.car_slots + 4ull * o.index}; }
        }
        ++i;
    }
    lowered_now = held_now = 0;
    if (!panes.empty()) for (int c = 0; c < g_lamp_count; ++c) {
        const auto& q = g_lamp_cars[c]; if (!lamp_car(p, q.index, q.ecs)) continue; const auto car = p.cars + q.index * 0x100ull; const auto model = at<uint64_t>(at<uintptr_t>(car + 0x20) + 0x60);
        const auto f = std::find_if(panes.begin(), panes.end(), [&](const Pane& x) { return x.model == model; }); if (f == panes.end()) continue;
        for (int side = 0; side < 2 && n < 48; ++side) {
            uintptr_t a = 0, d = 0, s = 0; if (!joint(car, kWindow[side], a, s) || !place_of(s, kDoor[side], d)) break;
            const float down = lowered(get(at<uintptr_t>(s) + 0x30ull * (kWindow[side] - 1))); 
            if (down <= 0) {   // shut: only put right where a dent moved it out of its door
                const Joint is = get(a), carries = get(d); if (!g_follow || !whole(carries) || !whole(is)) continue; const float off[3] = {side ? -kShut[0] : kShut[0], kShut[1], kShut[2]}; const Joint sits = pane_at(carries, off, 1); if (!held(q.ecs, kWindow[side], apart(is, sits))) continue;
                Want w{car, q.ecs, kWindow[side], sits, s, p.car_slots + 4ull * q.index, kDoor[side]}; std::copy(off, off + 3, w.off); set(a, sits); g_want[n++] = w; ++held_now; continue;
            }
            ++lowered_now;   // the joint before it slides the pane, measured from the door
            Want w{car, q.ecs, kWindow[side], {}, s, p.car_slots + 4ull * q.index, kDoor[side]}; w.size = 1 - .98f * down; const float k = 1 - w.size;
            w.off[0] = (side ? -kShut[0] : kShut[0]) + f->low[side][0] * k; w.off[1] = kShut[1]; w.off[2] = kShut[2] + f->low[side][1] * k; w.last = pane_at(get(d), w.off, w.size); set(a, w.last); g_want[n++] = w;
        }
    }
    if (g_follow) for (size_t k = 0, m = all.size(); k < m; ++k) { const auto& l = all[k]; if (l.pane < 0) continue;   // rear doors that are shut
        for (int c = 0; c < g_lamp_count && n < 48; ++c) { const auto& q = g_lamp_cars[c]; if (!find(p, q, k)) continue; bool moves = false; for (const auto& o : open) moves |= o.ecs == q.ecs && o.lid == k; if (moves) continue;
            const auto car = p.cars + q.index * 0x100ull; uintptr_t a = 0, d = 0, s = 0; if (!joint(car, l.pane, a, s) || !place_of(s, l.bone, d)) continue; const Seat* x = seat_of(l, s); if (!x) continue;
            const Joint is = get(a), carries = get(d); if (!whole(is) || !whole(carries)) continue; const Joint sits = pane_in(carries, x->off, x->turn, 1); if (!held(q.ecs, l.pane, apart(is, sits))) continue;
            Want w{car, q.ecs, l.pane, sits, s, p.car_slots + 4ull * q.index, l.bone}; std::copy(x->off, x->off + 3, w.off); std::copy(x->turn, x->turn + 4, w.turn); set(a, sits); g_want[n++] = w; ++held_now; } }
    raised_now = 0;
    if (!airs.empty()) for (int c = 0; c < g_lamp_count && n < 48; ++c) {
        const auto& q = g_lamp_cars[c]; if (!lamp_car(p, q.index, q.ecs)) continue; const auto car = p.cars + q.index * 0x100ull; const auto model = at<uint64_t>(at<uintptr_t>(car + 0x20) + 0x60);
        const auto f = std::find_if(airs.begin(), airs.end(), [&](const Air& x) { return x.model == model; }); if (f == airs.end()) continue;
        uintptr_t a = 0, d = 0, h = 0, s = 0; if (!joint(car, kAirJoint, a, s) || !place_of(s, kBlock, d) || !place_of(s, kHood, h)) continue; const AirSeat* x = air_seat(model, s); if (!x) continue;
        const float share = hood_open(get(h), x->hood); const Joint block = get(d); if (share <= 0 || !whole(block)) continue;
        Want w{car, q.ecs, kAirJoint, {}, s, p.car_slots + 4ull * q.index, kBlock}; std::copy(x->off, x->off + 3, w.off); std::copy(x->turn, x->turn + 4, w.turn); w.off[2] += f->up * share; w.last = pane_in(block, w.off, w.turn, 1); set(a, w.last); g_want[n++] = w; ++raised_now;
    }
    if (g_more) n = g_more(p, n);
    ++g_frame; g_count = n;
    if (n) { if (!g_go) { g_go = CreateEventW(nullptr, FALSE, FALSE, nullptr); std::thread([] { for (;;) { WaitForSingleObject(g_go, INFINITE); g_busy = true; guard_frame(); g_busy = false; } }).detach(); } SetEvent(g_go); }
    return int(open.size());
}
inline void guard_frame() {   // helper thread: one frame long
    __try {
        const auto n = g_count.load(); const auto frame = g_frame.load(); const auto end = GetTickCount64() + 40; int left = n; bool done[48]{};
        while (left > 0 && g_frame.load(std::memory_order_relaxed) == frame && GetTickCount64() < end) {
            for (int i = 0; i < n; ++i) { auto& w = g_want[i]; uintptr_t a = 0; if (done[i]) continue; if ((at<uint32_t>(w.slot) & 0x1FFFF) != 0x1FFFF || at<uint32_t>(w.car + 0x9c) != w.ecs || !place_of(w.skeleton, w.bone, a)) { done[i] = true; --left; continue; }
                if (!same(get(a), w.last)) { if (uintptr_t d = 0; w.door >= 0 && place_of(w.skeleton, w.door, d)) w.last = pane_in(get(d), w.off, w.turn, w.size); set(a, w.last); done[i] = true; --left; ++writes; } }
            YieldProcessor(); SwitchToThread();
        }
        if (left > 0) ++late;
    } __except (EXCEPTION_EXECUTE_HANDLER) { ++errors; }
}
inline bool find(const LampPools& p, const LampCar& c, size_t lid) { return lamp_car(p, c.index, c.ecs) && at<uint64_t>(at<uintptr_t>(p.cars + c.index * 0x100ull + 0x20) + 0x60) == all[lid].model; }
inline int tick(uintptr_t game, double dt) {   // every frame; below 0: something is not as expected
    if (open.empty() && !(g_more && g_lamp_count) && ((panes.empty() && airs.empty()) || !g_lamp_count)) return 0;
    __try { LampPools p{}; return lamp_pools(p, game) ? step(p, dt) : -1; } __except (EXCEPTION_EXECUTE_HANDLER) { open.clear(); if (++errors > 3) panes.clear(), airs.clear(); return -2; }
}
inline std::string told() {   // for the test command "lid": panes put back into their doors, and where the rear ones sit
    std::string o = ", held " + std::to_string(held_now) + ", intakes up " + std::to_string(raised_now); for (const auto& x : seats) { char b[160]; snprintf(b, sizeof b, " | seat %016llx %d>%d ok %d at %.3f %.3f %.3f", static_cast<unsigned long long>(x.model), x.door, x.pane, x.ok, x.off[0], x.off[1], x.off[2]); o += b; }
    return o;
}
inline bool is_open(uint32_t ecs, size_t lid) { for (const auto& o : open) if (o.ecs == ecs && o.lid == lid) return o.want > .5f; return false; }
inline float amount(uint32_t ecs, size_t lid) { for (const auto& o : open) if (o.ecs == ecs && o.lid == lid) return o.now; return 0; }   // 0 closed, 1 wide open
inline void set_to(uint32_t index, uint32_t ecs, size_t lid, bool wide) {   // opens or closes it, whatever it was
    for (auto& o : open) if (o.index == index && o.ecs == ecs && o.lid == lid) { o.want = wide ? 1.f : 0.f; return; }
    if (!wide) return; if (open.size() >= 24) open.erase(open.begin()); Open o; o.index = index; o.ecs = ecs; o.lid = lid; open.push_back(o);
}
// The game's own calls for doors (scripts, missions, menus of other mods): door 1 is the left rear one, 3 the right rear one (0 driver, 2 passenger).
// The Phoenix has no such doors, so the game does nothing for them; these two hooks note the call, and the next tick moves our door.
struct Call { std::atomic<uint32_t> ecs{0}; uint8_t door = 0, open = 0; };
inline Call g_calls[32]; inline std::atomic<uint32_t> g_call_n{0}; inline std::atomic<void*> g_real_open{nullptr}, g_real_shut{nullptr};
inline void note(uintptr_t car, uint32_t door, bool wide) {
    if (door != 1 && door != 3) return;
    __try { const auto ecs = at<uint32_t>(car + 0x9c); if (!ecs) return; auto& c = g_calls[g_call_n.fetch_add(1) & 31]; c.ecs = 0; c.door = uint8_t(door); c.open = wide; c.ecs = ecs; } __except (EXCEPTION_EXECUTE_HANDLER) {}
}
inline void hk_open(uintptr_t car, uint32_t door, uint32_t loose, uint32_t instant) { note(car, door, true); reinterpret_cast<void (*)(uintptr_t, uint32_t, uint32_t, uint32_t)>(g_real_open.load())(car, door, loose, instant); }
inline void hk_shut(uintptr_t car, uint32_t door, uint32_t instant) { note(car, door, false); reinterpret_cast<void (*)(uintptr_t, uint32_t, uint32_t)>(g_real_shut.load())(car, door, instant); }
inline std::string hook(uintptr_t game) {   // once, "" = in. Another game version or another mod at that place: nothing is changed
    static bool tried = false; if (tried) return ""; tried = true; std::string e;
    static const unsigned char a[] = {0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x38, 0x8b, 0xa9, 0x9c, 0x00, 0x00, 0x00}, b[] = {0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x38, 0x8b, 0xb9, 0x9c, 0x00, 0x00, 0x00};
    if (!same_bytes(game + 0x4A9DB30, a, sizeof a) || !same_bytes(game + 0x4A9DA10, b, sizeof b)) return "another game version or another mod is there" + who::changed(game, 0x4A9DB30, a, sizeof a) + who::changed(game, 0x4A9DA10, b, sizeof b);
    vise::core::NearHook::Batch batch;   // the other threads stop once for both
    auto* x = new vise::core::NearHook; if (!x->install(reinterpret_cast<void*>(game + 0x4A9DB30), reinterpret_cast<void*>(&hk_open), nullptr, a, 8, &e, &g_real_open, &batch)) { delete x; return e; }
    auto* y = new vise::core::NearHook; if (!y->install(reinterpret_cast<void*>(game + 0x4A9DA10), reinterpret_cast<void*>(&hk_shut), nullptr, b, 9, &e, &g_real_shut, &batch)) { delete y; return e; }
    return batch.commit(&e) ? "" : e;
}
inline int calls(uintptr_t game) {   // every tick, before tick(): the door calls since the last one
    static uint32_t seen = 0; const uint32_t n = g_call_n.load(); if (seen == n) return 0; int done = 0; if (n - seen > 32) seen = n - 32;
    __try {
        LampPools p{}; if (!lamp_pools(p, game)) return 0;
        for (; seen != n; ++seen) { const auto& c = g_calls[seen & 31]; const uint32_t ecs = c.ecs.load(); if (!ecs) continue; const int role = c.door == 1 ? 1 : 2;
            for (int i = 0; i < g_lamp_count; ++i) if (g_lamp_cars[i].ecs == ecs) for (size_t k = 0, m = all.size(); k < m; ++k) if (all[k].role == role && find(p, g_lamp_cars[i], k)) { set_to(g_lamp_cars[i].index, ecs, k, c.open); ++done; } }
    } __except (EXCEPTION_EXECUTE_HANDLER) { seen = n; }
    return done;
}
inline int flip(uint32_t index, uint32_t ecs, size_t lid) {   // opens or closes; answers 1 when it opens now
    for (auto& o : open) if (o.index == index && o.ecs == ecs && o.lid == lid) { o.want = o.want > .5f ? 0.f : 1.f; return o.want > .5f; }
    if (open.size() >= 24) open.erase(open.begin()); Open o; o.index = index; o.ecs = ecs; o.lid = lid; open.push_back(o); return 1;
}
}
