// shopcam.inc (part of modded_bodies.cpp): while one of our shop pages is open, a camera of our own looks at the part the page changes.
struct View { float at[3], to[3], fov; };   // right, ahead, up. Right and ahead count in half widths and half lengths of the car, up in metres from its middle
View views[kPgCount];                       // filled below; the test build can change one ("view <page> <7 numbers>")
void fill_views() {
    const View side{{-3.9f, .1f, .75f}, {0, -.05f, .1f}, 46}, front{{-1.35f, 1.5f, .4f}, {-.45f, .85f, .08f}, 40}, lamps{{0, 1.8f, .5f}, {0, .8f, .1f}, 44}, logo{{-.35f, 1.6f, .55f}, {0, .92f, .15f}, 38},
        tail{{-1.0f, -1.65f, .55f}, {-.1f, -.85f, .15f}, 42}, glass_f{{-2.7f, 1.35f, .95f}, {0, .1f, .35f}, 44}, glass_r{{-2.2f, -1.75f, 1.0f}, {0, -.3f, .4f}, 44}, seats{{.15f, .16f, .62f}, {.05f, -.3f, .1f}, 82}, dash{{.1f, -.2f, .72f}, {-.05f, .4f, .25f}, 72}, wheels{{-3.3f, .3f, .3f}, {-.6f, .12f, -.15f}, 44},
        bumper{{-.45f, 1.7f, .1f}, {0, .9f, -.25f}, 42}, pipes{{-.8f, -1.6f, .05f}, {-.1f, -.9f, -.3f}, 42};
    for (auto& v : views) v = side;
    views[kPgShape] = views[kPgMain] = views[kPgEdge] = views[kPgAlt1] = views[kPgAlt2] = logo; views[kPgRear] = tail; for (int p = kPgGrille; p <= kPgSquare7; ++p) views[p] = lamps;
    views[kPgHead] = views[kPgFrontTint] = front; views[kPgOne] = views[kPgLaser] = views[kPgLaserColor] = views[kPgLaserClear] = lamps; views[kPgTail] = tail; views[kPgGlassF] = glass_f; views[kPgGlassR] = glass_r; views[kPgSeats] = seats; views[kPgDash] = views[kPgTrim] = dash; views[kPgRims] = views[kPgRimColor] = wheels; views[kPgMesh] = bumper; views[kPgPipe] = pipes;
    views[kPgRearEdge] = views[kPgRearAlt1] = views[kPgRearAlt2] = tail;
    const int like[][2] = {{kPgLvMainMat, kPgLvMain}, {kPgLvEdgeMat, kPgLvEdge}, {kPgLvAltMat, kPgLvAlt1}, {kPgFrontMat, kPgMain}, {kPgFrontEdgeMat, kPgEdge}, {kPgRearMat, kPgRear}, {kPgRearEdgeMat, kPgRearEdge}, {kPgGrilleMat, kPgGrille}, {kPgRimMat, kPgRimColor}, {kPgMeshMat, kPgMesh}, {kPgPipeMat, kPgPipe}, {kPgSeatMat, kPgSeats}, {kPgDashMat, kPgDash}, {kPgTrimMat, kPgTrim}};
    for (const auto& x : like) views[x[0]] = views[x[1]];   // a material page looks where its color page looks
    {   // the setups (setup.inc): the height from the side, a wheel's tilt and place from ahead or behind, close to the ground
        using namespace rcb::setup; const View low{{-4.1f, 0, .1f}, {0, 0, -.1f}, 46}, axle_f{{-1.5f, 2.1f, -.05f}, {-.45f, .6f, -.3f}, 40}, axle_r{{-1.5f, -2.1f, -.05f}, {-.45f, -.6f, -.3f}, 40};
        views[kPgSetup1 + kHeightF] = views[kPgSetup1 + kHeightR] = low; views[kPgSetup1 + kTiltF] = views[kPgSetup1 + kTrackF] = axle_f; views[kPgSetup1 + kTiltR] = views[kPgSetup1 + kTrackR] = axle_r; views[kPgSetup1 + kGlow] = views[kPgSetup1 + kLamps] = lamps; views[kPgSetup1 + kWheels] = views[kPgSetup1 + kTyres] = wheels; }
}
int32_t shop_cam = 0; int cam_page = -1; bool lights_ours = false; uint64_t cam_size_of = 0; vise::Vec3 car_min{}, car_max{};
void cam_off(NativeHandle v) {
    if (cam_page < 0) return; cam_page = -1;
    if (shop_cam > 0 && inv.call<bool>(h::DOES_CAM_EXIST, shop_cam)) inv.call<void>(h::SET_CAM_ACTIVE, shop_cam, false);
    inv.call<void>(h::RENDER_SCRIPT_CAMS, false, false, int32_t{0}, true, false, int32_t{0});
    if (lights_ours && v.valid()) inv.call<void>(h::SET_VEHICLE_LIGHTS, v, int32_t{0}); lights_ours = false;
}
void shop_view(double dt) {    // every tick
    const int p = shop::viewed; const bool on = shop_model && p > kPgVariant && p < kPgCount;   // "Variants" keeps the shop's own view
    rcb::laser::g_show = on && (p == kPgLaser || p == kPgLaserColor || p == kPgLaserClear);
    if (!on && cam_page < 0) return;
    const auto v = car(); if (!on || !v.valid()) return cam_off(v);
    if (cam_page == p && inv.call<bool>(0x6A8DA5B50C5DE432ULL, int32_t{0}, 0x308588e6u)) { shop::viewed = -1; rcb::laser::g_show = false; return cam_off(v); }   // IS_CONTROL_PRESSED, INPUT_GAME_MENU_CANCEL: after something was bought nothing else tells us that the page is closed
    // The shop switches its own camera on when a page opens, sometimes a moment after ours: then the view is taken back
    static double look_in = 0; if (p == cam_page) { if ((look_in -= dt) > 0) return; look_in = .15; if (shop_cam > 0 && inv.call<bool>(0x3AC92C60BBEA0759ULL, shop_cam)) return; }   // IS_CAM_RENDERING
    look_in = .15;
    static bool ready = false; if (!ready) { ready = true; fill_views(); }
    if (cam_size_of != shop_model) { cam_size_of = shop_model; alignas(16) natives::AlignedVec3 a{}, b{}; inv.call<void>(h::GET_MODEL_DIMENSIONS, shop_model, &a, &b); car_min = a.to_vec3(); car_max = b.to_vec3(); }
    const float wide = std::clamp((car_max.x - car_min.x) / 2, .7f, 1.4f), half = std::clamp((car_max.y - car_min.y) / 2, 1.6f, 3.4f), mid = (car_max.y + car_min.y) / 2;
    const auto pos = inv.call<vise::Vec3>(h::GET_ENTITY_COORDS, v, true); const float r = inv.call<float>(h::GET_ENTITY_HEADING, v), c = std::cos(r), s = std::sin(r);
    const auto at = [&](const float* q) { const float x = q[0] * wide, y = q[1] * half + mid; return vise::Vec3{pos.x + c * x - s * y, pos.y + s * x + c * y, pos.z + q[2]}; };
    const View& w = views[p];
    if (shop_cam > 0 && !inv.call<bool>(h::DOES_CAM_EXIST, shop_cam)) shop_cam = 0;
    if (shop_cam <= 0) shop_cam = inv.call<int32_t>(h::CREATE_CAMERA_WITH_PARAMS, 0x019286a9u, at(w.at), vise::Vec3{0, 0, 0}, w.fov, true, int32_t{2});   // one camera for all pages: the game has only about 28
    else { inv.call<void>(h::SET_CAM_ACTIVE, shop_cam, true); inv.call<void>(0x611B6219061182BEULL, shop_cam, at(w.at), false); inv.call<void>(0x77262BD6D89991A6ULL, shop_cam, w.fov); }
    if (shop_cam <= 0) return;
    inv.call<void>(0xE3C5BF3D6B74C6CBULL, shop_cam, at(w.to)); inv.call<void>(h::RENDER_SCRIPT_CAMS, true, false, int32_t{0}, true, false, int32_t{0}); cam_page = p;
    const bool lamps = p == kPgHead || p == kPgOne || p == kPgTail || p == kPgFrontTint || p == kPgLaser || p == kPgLaserColor || p == kPgLaserClear || p == kPgSetup1 + rcb::setup::kGlow; if (lamps != lights_ours) { lights_ours = lamps; inv.call<void>(h::SET_VEHICLE_LIGHTS, v, int32_t{lamps ? 2 : 0}); }
}
