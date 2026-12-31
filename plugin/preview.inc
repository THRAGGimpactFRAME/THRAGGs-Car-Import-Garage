// preview.inc (part of modded_bodies.cpp): the page "Variants" shows the body you look at before you buy it.
// A car of that body is made below the floor, frozen and without collision, and put where the player's car stands; the player's car is only made invisible. The shop keeps its own car the whole time and hears nothing of this,
// so nothing of it can be bought, saved or registered by mistake. The real change still happens after driving out (pick_tick).
struct Trial { int state = 0; /* 0 nothing, 1 model loads, 2 car is being made, 3 shown */ int body = -1; double wait = 0, spent = 0; int refused = -1; NativeHandle own{}, made{}, seen{}; uint64_t m = 0, memory = 0; vise::Vec3 at{}, low{}; float heading = 0; bool drop = false; sc::VehiclePoolSnapshot before; } trial;
float trial_low = -5; int trial_force = -1; int trial_body = -1; double trial_calm = 0; bool trial_ok = true;   // force: test command "variant <row>"
uint64_t free_commit() { MEMORYSTATUSEX s{sizeof s}; return GlobalMemoryStatusEx(&s) ? s.ullAvailPageFile : 0; }
void trial_end() {   // the player's car first, whatever else goes wrong
    auto& t = trial; if (t.state == 3 && exists(t.own)) inv.call<void>(h::SET_ENTITY_VISIBLE, t.own, true);   // also shows who sits in it
    if (t.state == 2) { t.drop = true; return; }   // it can't be called back: it is taken away as soon as it is there
    if (exists(t.made) && !rcb::remove_car(t.made)) { auto p = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, t.made, true); p.z = -80.f; inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, t.made, p, false, false, false, 0.f); natives::AlignedHandle a(t.made); inv.call<void>(0xBE729DC69D64058BULL, &a); }
    if (t.m) inv.call<void>(h::SET_MODEL_AS_NO_LONGER_NEEDED, t.m); t.state = 0; t.made = t.own = t.seen = {}; t.m = 0; t.body = -1; t.drop = false;
}
int trial_wanted(NativeHandle v) {   // the body to show now, -1 = the car itself
    if (!v.valid() || !shop_model || swapping || again || doomed.valid() || !shop::indoors || shop_state <= 0 || !trial_ok) return -1;
    int row = trial_force; if (row < 0) { if (shop::viewed != kPgVariant || shop::put_page != kPgVariant) return -1; row = shop::put_row; }
    const auto& rows = shop_page[kPgVariant]; if (row < 0 || row >= int(rows.size())) return -1; const int b = rows[row].value;
    return b < 0 || b >= int(bodies.size()) || bodies[b].model == shop_model || (hawk_of(shop_model) >= 0 && bodies[b].model == kHawks[hawk_of(shop_model) / kFronts][0]) ? -1 : b;
}
void trial_dress(NativeHandle made, NativeHandle own, uint64_t m) {   // the paint the real change would give it, and its wheels
    shop::mine = true; uint32_t p[std::size(kSlots)]{}; for (size_t i = 0; i < std::size(kSlots); ++i) if (is_paint_slot(i)) p[i] = worn(own, kSlots[i]);
    const bool twin = one_shape(m, inv.call<uint64_t>(h::GET_ENTITY_MODEL, own)); if (twin) for (size_t i = 0; i < std::size(kSlots); ++i) p[i] = worn(own, kSlots[i]);   // the Trackhawk without its hawk: everything stays as it is
    if (const auto c = own_color.find(m); !twin && c != own_color.end()) { p[0] = c->second; p[3] = kPlainFinish; p[20] = p[21] = 0; }
    const auto was = fitted; fit(made, m); fitted = was; for (const auto i : p) if (i && i != ~0u) inv.call<void>(h::SET_VEHICLE_MOD_ADD, made, i, false);
    for (int32_t i = 0; i < 2; ++i) inv.call<void>(0xDA11EA31D6B94BA3ULL, made, i);   // ROLL_UP_WINDOW: the Phoenix comes with open ones
    rims_made(made, m, twin && p[5] != ~0u ? p[5] : 0); shop::mine = false;
}
void trial_tick(double dt) {
    auto& t = trial; const auto v = car();
    if (shop::viewed == kPgVariant && inv.call<bool>(0x6A8DA5B50C5DE432ULL, int32_t{0}, 0x308588e6u)) shop::viewed = -1;   // INPUT_GAME_MENU_CANCEL, as in shop_view
    const int b = trial_wanted(v); if (b != trial_body) { trial_body = b; trial_calm = 0; } else trial_calm += dt;
    if (t.state && (b != t.body || (t.state == 3 && !same(v, t.own)))) trial_end();
    if (!t.state) {
        int& refused = t.refused; if (b < 0) { refused = -1; return; } if (b == refused || trial_calm < .3) return;   // scrolling through the list loads nothing
        if (!sc::vehicle_spawner_ready() || !inv.call<bool>(h::IS_MODEL_VALID, bodies[b].model)) { refused = b; return; }
        if (const auto f = free_commit(); f < 400ull << 20) { refused = b; return say(std::format("no preview: Windows has only {} MB left", f >> 20)); }   // LMB closes when Windows cannot give memory; Windows makes its page file bigger by itself, so this is only the last reserve
        t.memory = free_commit(); t.m = bodies[b].model; t.body = b; t.own = v; t.state = 1; t.spent = t.wait = 0; t.drop = false; inv.call<void>(h::REQUEST_MODEL, t.m); return;
    }
    t.spent += dt; if ((t.wait -= dt) > 0) return; t.wait = .1;
    if (t.state == 1) {
        if (t.spent > 15) { say("no preview: the body did not load"); t.refused = t.body; return trial_end(); }
        if (!inv.call<bool>(h::HAS_MODEL_LOADED, t.m) || !sc::snapshot_vehicle_pool(t.before)) return;
        t.at = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, t.own, true); t.heading = inv.call<float>(h::GET_ENTITY_HEADING, t.own); t.low = t.at; t.low.z += trial_low;
        uint32_t id = ~0u; int status = -1; if (sc::submit_vehicle_create(t.m, t.low, t.heading, id, status)) { t.state = 2; t.spent = 0; } else if (status != 1) { say("no preview: the game refused the car"); t.refused = t.body; trial_end(); }
        return;
    }
    if (t.state == 2) {
        NativeHandle made{}; const int n = sc::find_spawned_vehicle(inv, t.before, t.m, t.low, made);
        if (n != 1) { if (n != 0 || t.spent > 15) { say(std::format("no preview: the new car was not found, code {}", n)); t.refused = t.body; t.state = 1; trial_end(); } return; }
        if (!same(made, t.seen)) { t.seen = made; inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, made, true, true); inv.call<void>(h::FREEZE_ENTITY_POSITION, made, true); t.wait = tune.seat; return; }   // a moment to finish, as in step()
        t.made = made; inv.call<void>(h::SET_ENTITY_AS_MISSION_ENTITY, made, true, true); inv.call<void>(h::FREEZE_ENTITY_POSITION, made, true); inv.call<void>(h::SET_ENTITY_COLLISION, made, false, false, false);
        t.state = 3; if (t.drop || !exists(t.own)) { const auto own = t.own; t.own = {}; trial_end(); (void)own; return; }
        trial_dress(made, t.own, t.m); t.spent = -.15; return;   // a part counts a moment later
    }
    if (family_of(t.m) >= 0 && !is_stock(t.m)) { shop::mine = true; rcb::owned::take_off(inv, t.made, rcb::owned::kBadges); shop::mine = false; }   // lettering of the Phoenix, as shop_tick does for the player's car
    if (t.spent < 0 || t.spent >= 1e6) return;
    if (t.spent < 1e5) { t.spent = 1e6;
        const auto rot = inv.call<vise::Vec3>(h::GET_ENTITY_ROTATION, t.own, int32_t{2}); t.at = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, t.own, true);
        inv.call<void>(h::SET_ENTITY_COORDS_NO_OFFSET, t.made, t.at, false, false, false, 0.f); inv.call<void>(0x0121BBE16337CEB2ULL, t.made, rot, int32_t{2}, true);
        if (const auto room = inv.call<int32_t>(0xA89B909E4BE89767ULL, t.own); room > 0) inv.call<void>(0xB36896BA43D65676ULL, t.made, room);   // FORCE_ROOM_FOR_ENTITY, or an indoor car is not drawn
        inv.call<void>(h::SET_ENTITY_VISIBLE, t.own, false); say(std::format("preview: {}, took {} MB, {} left", bodies[t.body].label, int64_t(t.memory >> 20) - int64_t(free_commit() >> 20), free_commit() >> 20)); }
}
