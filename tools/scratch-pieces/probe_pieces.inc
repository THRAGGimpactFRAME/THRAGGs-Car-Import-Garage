    // Paste into probe() of plugin/probe.cpp behind the "arch" command, with #include "pieces.hpp" at the top (test copy only).
    // pieces list                       every part of the car I sit in, into tools/logs/pieces.txt; the last 40 materials also into the log
    // pieces hide|show <piece> [way]    piece number from the list; way 1 mask (normal), 2 mask with mirrors, 3 stand-in part
    // pieces tick                       once more on files that were loaded since (the finished plugin does this every tick)
    if (what == "pieces") {
        namespace pc = rcb::pieces; pc::game_base = scarlett::game_image_base();
        struct Keep { pc::Car cars[pc::kMaxCars]; pc::Off off[pc::kMaxOff]; pc::Swap swaps[pc::kMaxSwaps]; uint32_t n[3]; };   // this DLL is unloaded after every command
        char at_[32]{}; GetEnvironmentVariableA("RCB_PIECES", at_, sizeof at_); auto* keep = reinterpret_cast<Keep*>(std::strtoull(at_, nullptr, 16));
        if (!keep) { keep = static_cast<Keep*>(VirtualAlloc(nullptr, sizeof(Keep), MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)); if (!keep) return out("no memory"); SetEnvironmentVariableA("RCB_PIECES", hx(reinterpret_cast<uint64_t>(keep)).c_str()); }
        memcpy(pc::g_cars, keep->cars, sizeof keep->cars); memcpy(pc::g_off, keep->off, sizeof keep->off); memcpy(pc::g_swaps, keep->swaps, sizeof keep->swaps); pc::g_car_count = keep->n[0]; pc::g_off_count = keep->n[1]; pc::g_swap_count = keep->n[2];
        std::string how; in >> how; const auto model = inv.call<uint64_t>(h::GET_ENTITY_MODEL, car);
        if (how == "hide" || how == "show") { uint32_t n = 0; int way = 1; if (!(in >> n)) return out("which piece?"); in >> way; if (way < 1 || way > 3) way = 1;
            out("pieces " + how + ' ' + std::to_string(n) + " way " + std::to_string(way) + ": done in " + std::to_string(pc::show_piece(model, n, how == "show", way)) + " files"); }
        else if (how == "tick") { for (int i = 0; i < 40; ++i) pc::tick(1); out("pieces tick " + std::to_string(pc::tick(1))); }
        else if (how == "list") {
            pc::Store s{}; const bool known = [&] { __try { return pc::store(s); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }(); if (!known) return out("pieces: not the game version we know");
            static uintptr_t d[8]; static int n; n = 0; static pc::Car* c; c = pc::car_of(model); if (!c) return out("too many cars");
            const bool read = [&] { __try { if (c->name[0] || pc::learn(s, *c)) { c->next = 0; pc::seek(s, *c, s.count + 1); n = pc::loaded(s, *c, d); } return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }();
            out(std::string("pieces of ") + c->name + ": files loaded " + std::to_string(n) + (read ? "" : " (memory could not be read)") + ", places near " + std::to_string(int(c->slot[0])) + " middle " + std::to_string(int(c->slot[1])) + " far " + std::to_string(int(c->slot[2])) + " of " + std::to_string(s.count));
            struct Row { int file, level; uint32_t part, mat, piece, mask, effect, tri; float box[8]; }; static Row rows[8192]; static uint32_t count; count = 0;
            for (int f = 0; f < n; ++f) [&] { __try { pc::Materials m{}; if (!pc::materials(d[f], m)) return;
                    pc::each_part(d[f], [&](int l, uintptr_t x, uint32_t i, uint32_t mat, uintptr_t box) { if (count == 8192 || mat >= m.count) return; auto& r = rows[count++]; const auto e = pc::at<uintptr_t>(m.list + 8ull * mat);
                        r = {f, l, i, mat, m.count - 1 - mat, pc::at<uint32_t>(e + 0x3C), pc::at<uint32_t>(pc::at<uintptr_t>(e) + 0xD10), pc::triangles(pc::at<uintptr_t>(pc::at<uintptr_t>(x + 8) + 8ull * i)), {}};
                        if (box) for (int k = 0; k < 8; ++k) r.box[k] = pc::at<float>(box + 4ull * k); }); } __except (EXCEPTION_EXECUTE_HANDLER) {} }();
            std::ofstream o(std::filesystem::path(__FILE__).parent_path().parent_path() / "tools/logs/pieces.txt"); o << "file level part material piece mask effect triangles box\n"; o.precision(3); std::map<uint32_t, std::array<uint32_t, 3>> sum;
            for (uint32_t i = 0; i < count; ++i) { const auto& r = rows[i]; o << r.file << ' ' << r.level << ' ' << r.part << ' ' << r.mat << ' ' << r.piece << ' ' << hx(r.mask) << ' ' << hx(r.effect) << ' ' << r.tri; for (float v : r.box) o << ' ' << v; o << '\n';
                auto& t = sum[r.piece]; if (!r.file) { t[0] += r.tri; t[1] = r.mask; } ++t[2]; }
            for (const auto& [p, t] : sum) if (p < 40) out("piece " + std::to_string(p) + ": " + std::to_string(t[0]) + " triangles in the first file, mask " + hx(t[1]) + ", parts in all files " + std::to_string(t[2]));
            out("parts " + std::to_string(count) + ", in tools/logs/pieces.txt");
        } else out("pieces list | hide <n> [way] | show <n> | tick");
        memcpy(keep->cars, pc::g_cars, sizeof keep->cars); memcpy(keep->off, pc::g_off, sizeof keep->off); memcpy(keep->swaps, pc::g_swaps, sizeof keep->swaps); keep->n[0] = pc::g_car_count; keep->n[1] = pc::g_off_count; keep->n[2] = pc::g_swap_count; return;
    }
