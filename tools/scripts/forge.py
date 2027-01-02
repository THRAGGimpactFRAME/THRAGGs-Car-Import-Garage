"""Run Vehicle Forge steps without its window. Everything stays in RealCarBodies\\appdata.
usage: forge.py resources | game-env <runner key>"""
import sys, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
F = ROOT/"src/vehicle-forge"
assert Path(os.environ["LOCALAPPDATA"]).is_relative_to(ROOT), "source tools/env.sh first"
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT/"tools/scripts"), str(F), str(F/"studio"), str(F/"compiler"), str(F/"research")]
import places       # where LMB and the game are (setup.json)
ZONES = {**{f"grille{i+1}": p for i, p in enumerate((110, 111, 116, 117, 119, 123, 124))}, "logo_f": 125, "logo_r": 106, "edge_f": 132, "edge_r": 134, "edge_hawk": 100, "hawk": 126, "white_f": 103, "white_r": 104,
         "rim": 163, "rim2": 167,   # the model's own rims: main color ("Rim Color" in the shop) and second color
         "mesh": 168, "pipe": 179,   # mesh in the front bumper, exhaust tips
         "livery_main": 110, "livery_edge": 111, "livery_alt1": 116, "livery_alt2": 117, "livery_alt3": 119, "alt2_f": 123, "alt2_r": 124,   # cars from the launcher; they share the numbers of the Trackhawk's grille
         "in_dash": 181, "in_seat": 182, "in_seat2": 183, "in_trim": 188,   # inside of the car (insideglass.py)
         **{f"fill{i+1}": p for i, p in enumerate((103, 104, 107, 108, 113, 114, 115))}}   # part numbers that take any paint and follow no slot (white chart 2026-12-25: these show a paint cleanly; 225-236 are rough metal, where white looks gray)
say = lambda m: print(m, flush=True)
if __name__ == "__main__":
    what = sys.argv[1]
    if what == "resources":
        from resource_dialog import scan_resources
        row, notes = scan_resources(places.game(), "GTA VI 1.0.2.1",
                                    authorized_protected_read=True, progress=say)
        for n in notes: say("- " + str(n))
        for k, v in row.items(): say(f"{k}: {str(v)[:200]}")
    elif what == "compile":
        import json, subprocess
        car = Path(sys.argv[2]).resolve(); rims = json.loads(car.read_text(encoding="utf-8-sig")).get("config", {}).get("rims")
        if rims:      # the model's own rims: only the copy of Vehicle Forge that knows them; the original would build the car without rims and say nothing
            if not (car.parent/rims["file"]).is_file(): raise SystemExit(f"{rims['file']} is missing next to {car}: the car would have no rims")
            raise SystemExit(subprocess.call([sys.executable, "-B", str(ROOT/"tools/scratch-rims/build/forge.py"), *sys.argv[1:]]))
        import project, build_events
        from vehicle_runtime import library
        project.ALSO = [ROOT/"tools/scripts"/n for n in ("forge.py", "insideglass.py", "lightglass.py")]   # with these the geometry of an unchanged car is used again
        build_events.on_stage = lambda n: say("@@ " + n)
        # Forge ties body paint to colour entry 36, a fixed dark grey. Entries 0 and 1 follow the
        # car's first paint slot (seen in the game with the paint chart), so our body paint uses 0.
        import automotive, vehicle_paint
        find, write, body, art, zone = automotive.graphite_profile, vehicle_paint.paint_attributes, set(), set(), {}
        livery = int(os.environ.get('LIVERY_PART', '126'))   # the hawk's own number. Until 27 Dec it was 46, which follows the paint slot 32a87bf6: the shop's upholstery page fills that slot too
        import json, insideglass
        src = Path(sys.argv[2]).resolve(); inside, extra, tints = insideglass.install(src.parent/json.loads(src.read_text(encoding="utf-8"))["source"], say)   # inside colors and window tint
        if (src.parent/"settings.json").exists():   # brushed color areas of the launcher sit on other part numbers (materialsdata.py)
            ZONES.update({n: int(v) for n, v in json.loads((src.parent/"settings.json").read_text(encoding="utf-8")).get("own_zones", {}).items()})      # named part colors (partcolordata.py)
            ZONES.update({n: int(v) for n, v in json.loads((src.parent/"settings.json").read_text(encoding="utf-8")).get("zone_parts", {}).items() if n in ZONES})
        def graphite(rows):
            body.clear(); body.update(i for i, r in enumerate(rows) if r["name"].startswith("carpaint body"))
            art.clear(); art.update(i for i, r in enumerate(rows) if r["name"].startswith("carpaint livery"))
            zone.clear(); zone.update({i: ZONES[r["name"].split()[2]] for i, r in enumerate(rows) if r["name"].startswith("carpaint zone")})
            zone.update({i: 98 for i, r in enumerate(rows) if r["name"].startswith("carpaint hood")})   # dark hoods and roofs (hoodpaint.py): near black, not in the menu
            found = find(rows); own = extra(rows); zone.update(own)
            woven = {i for i, r in enumerate(rows) if r["name"].startswith("carpaint zone x") and " weave" in r["name"]}   # part colors with a surface picture: find() leaves textured materials out
            if found: found["material_indices"] = sorted({*found["material_indices"], *own, *woven})
            elif own: raise SystemExit("no body paint found: the inside can't take colors")
            return found
        def attributes(section, graphics, count, slots):
            slots = {i: 0 if i in body else livery if i in art else zone.get(i, p) for i, p in slots.items()}
            say(f"repaintable materials: {sorted(i for i, p in slots.items() if p == 0)}"); say(f"part numbers: {slots} zones {zone}")
            import struct
            ptr = lambda o: struct.unpack_from("<Q", section, o)[0] - 0x50000000
            draw = ptr(24); base = struct.unpack_from("<H", section, ptr(draw+16)+24)[0] - count
            for lod in range(4):
                if struct.unpack_from("<Q", section, draw+80+8*lod)[0]:
                    m = ptr(ptr(ptr(draw+80+8*lod))); n = struct.unpack_from("<H", section, m+16)[0]; there = struct.unpack_from(f"<{n}H", section, ptr(m+32))
                    say(f"detail level {lod}: {n} parts, zones here {[p for i, p in zone.items() if base+i in there]}")
            class Parts(dict):   # small zones may be missing in the far-away versions of the car; all others must be there
                def __iter__(self): return iter([i for i in self.keys() if i not in zone])
            if base == 3: slots = {i: p for i, p in slots.items() if i not in inside}   # far file: the inside keeps its picture
            return tints(section, write(section, graphics, count, Parts(slots)), count)
        automotive.graphite_profile, vehicle_paint.paint_attributes = graphite, attributes
        import struct
        info, kinds = vehicle_paint.paint_info, {}
        if (src.parent/"settings.json").exists(): kinds = {ZONES[z["name"]]: int(z["kind"], 16) for z in json.loads((src.parent/"settings.json").read_text(encoding="utf-8")).get("zones", [])}
        kinds.update({ZONES[n]: int(k, 16) for n, k in (("edge_f", "2a13d29a"), ("edge_r", "2a13d29a"), ("edge_hawk", "48fd1864"), ("hawk", "48fd1864")) if ZONES[n] not in kinds})
        if (src.parent/"settings.json").exists():   # starting colors of the launcher's color areas (zones.py)
            kinds.update({ZONES[n]: int(k, 16) for n, k in json.loads((src.parent/"settings.json").read_text(encoding="utf-8")).get("area_kinds", {}).items()})
        kinds.update({98: 0x2a13d29a})
        sys.path.append(str(ROOT/"launcher")); import zones as shop
        for x in inside.values():   # nearest plain paint; the plugin sets the exact color
            kinds[x["part"]] = int(shop.nearest([int(x["color"][k:k+2], 16) for k in (0, 2, 4)])[0], 16)
        for part in ZONES.values(): kinds.setdefault(part, 0x2a13d29a)   # near black, as the numbers 225-231 had; the other numbers would bring the donor's own colors
        def paints(data):   # each zone has a part number of its own; the table says which paint that number gets
            from late_vehicle_package import directory, system
            d = bytearray(info(data)); at = 16 + system(directory(data[16:])[7][2])
            for part, kind in kinds.items(): struct.pack_into("<I", d, at + 12*part, kind)
            say(f"zone paints: {len(kinds)}"); return bytes(d)
        vehicle_paint.paint_info = paints
        os.chdir(src.parent)
        p = project.load(src)
        p["source"] = str((src.parent/p["source"]).resolve())
        project.validate_with_output(p)
        out = project.compile_project(p)
        try: import gamelivery; gamelivery.package(out)   # the game's own picture liveries: place in the picture and panel number for the body paint, last step on the finished files
        except Exception as e: say(f"note: without the game's liveries: {e!r}")
        library.check_build(out)
        say(f"PACKAGE {out}")
    elif what == "gta5-list":
        from gta5_archive import discover
        from gta5_convert import models
        files = discover(Path(sys.argv[2]))
        for n, d in files.items(): say(f"{len(d):>10} {n}")
        say(list(models(files)))
    elif what == "gta5-convert":  # <download folder> <car folder> [model name]
        import json, project
        from gta5_archive import discover
        from gta5_convert import models, convert, make_project
        files = discover(Path(sys.argv[2])); rows = list(models(files))
        want = sys.argv[4].lower() if len(sys.argv) > 4 else ""
        if not rows: raise SystemExit("This car file is locked (encrypted) by its maker, or damaged. Only unlocked car files work.")
        stem = want.removesuffix(".yft"); key, edition = next((r for r in rows if r[0].rsplit("/", 1)[-1].removesuffix(".yft").removesuffix("_hi") == stem), None) or next(r for r in rows if want in r[0].rsplit("/", 1)[-1])      # the exact name first: "m4" is also in "m4_bumper"
        out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
        glb = out/"vehicle.glb"
        import gta5paint
        info = convert(files, key, glb, gta5paint.painter(sys.argv[2], key)); info["edition"] = edition   # with the colors the model has in the old game
        p = make_project(glb, info); p["source"] = glb.name
        project.save(out/"import.vehicle", p)
        say(json.dumps({k: v for k, v in info.items() if k != "vehicle"}, indent=1)[:3000])
    elif what == "runner":  # register the built larp.exe and make the separate game copy
        import project
        from vehicle_runtime import runners, game_environment
        key = runners.add(ROOT/"build/r1/evaluation-pair/larp.exe")
        game_environment.prepare(project.HOME, key, say)
        info = runners.inspect(key)
        say({k: info[k] for k in ("path", "abi", "missing", "game", "error") if k in info})
        base = runners.directory(key)
        assert not (base/"shared-player-data.json").exists(), "saves would be shared"
        assert "originalRunner" not in (base/"runner.json").read_text(), "linked to normal LMB"
        (ROOT/"tools/runner-key.txt").write_text(key); say("KEY " + key)
    elif what == "install":  # <compiled package folder> <model id>
        import project
        from vehicle_runtime import runners, library, reference_host
        from vehicle_runtime.package_preflight import review
        import carhost; carhost.use(); key = (ROOT/"tools/runner-key.txt").read_text().strip(); base = runners.directory(key)
        import handling_info
        for f in (Path(sys.argv[2]).resolve(), *sorted(d.parent for d in library.installation_folder(base).glob("rcb_*/package.json"))):   # older builds: the car's own name in the driving data (crash of 26 Dec 17:03)
            if handling_info.own_name(f): say("own name written: " + f.name + " in " + f.parent.name)
        rep = review(Path(sys.argv[2]).resolve(), key, sys.argv[3])
        for f in ("notes", "warnings", "errors"):
            for m in rep[f]: say(f"{f}: {m}")
        if rep["errors"]: raise SystemExit(1)
        reference_host.idle(project.load(base/"multi-host.json"))
        library.publish(sys.argv[3], Path(sys.argv[2]).resolve(), base, reviewed=rep["revisions"])
        if "later" not in sys.argv: carhost.mend(key); say("staged: " + str(reference_host.stage(key)))
    elif what == "remove":  # <model id>: take one car out of the test copy (the next "play" applies it)
        import project
        from vehicle_runtime import runners, library, reference_host
        key = (ROOT/"tools/runner-key.txt").read_text().strip(); base = runners.directory(key)
        reference_host.idle(project.load(base/"multi-host.json"))
        library.publish(sys.argv[2], None, base); say("removed " + sys.argv[2])
    elif what == "stage":  # prepare the start files for everything that is installed
        from vehicle_runtime import reference_host
        import build_events; build_events.on_stage = lambda n: say("@@ " + n)
        from vehicle_runtime import runners, library
        import handling_info; key = (ROOT/"tools/runner-key.txt").read_text().strip()
        for d in sorted(library.installation_folder(runners.directory(key)).glob("rcb_*/package.json")):
            if handling_info.own_name(d.parent): say("own name written: " + d.parent.name)
        import carhost; carhost.use()
        if carhost.mend(key): say("the start files were left half done: made anew")
        say("staged: " + str(reference_host.stage(key)))
    elif what == "play":  # start the separate copy with a copy of the normal LMB settings; waits until it closes
        import os, project
        from vehicle_runtime import runners, reference_host
        from vehicle_runtime.runner_storage import apply_runtime_paths
        key = (ROOT/"tools/runner-key.txt").read_text().strip(); base = runners.directory(key)
        assert not (base/"shared-player-data.json").exists() and "originalRunner" not in (base/"runner.json").read_text()
        apply_runtime_paths({"lmbConfig": ""}, os.environ, places.lmb()/"bin/larp.exe")
        os.environ.update(LARP_CONFIG=str(ROOT/"tools/lmb-copy.toml"), LARP_SKIP_NV_PROFILE_PROMPT="1")
        say("starting"); say(reference_host.launch_prepared(key, wait=True))
