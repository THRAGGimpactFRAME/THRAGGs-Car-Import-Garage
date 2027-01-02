"""otherrunner.py: a runner the launcher does not know by name (experimental). No window code.
look(folder, game) reads the folder and says what can be tried: {"ok", "why", "tries", "recipe", "game"}. It never writes and never starts anything.
The recipe is kept in setup.json ("others", places.add_other) and used by places.py, runners.py and runnercheck.py:
  bin      folder of VISE: plugins/ and car-bodies/ are there
  host     where our start-up part (car_host.dll) goes: DWrite.dll beside the program when it loads that file, else its mods folder
  program  the program, image: the same when it is a changed copy of the game program, exe: names to see whether it runs, main: files that change with its version
  game, data   folder of GTA 6; folder with the saves ("" = not found)
Two ways are known. Without one of them, or without VISE, the answer is no: nothing is pretended."""
import os, re
from pathlib import Path
import runners, places
from runnercheck import Exe, TITLE, sites, CORE, VFS

TEXTS = {".txt", ".ini", ".json", ".toml", ".cfg", ".env"}
COMMON = re.compile(r"^(msvcp|vcruntime|concrt|vccorlib|sdl|d3d|dstorage|nvngx|sl\.|amd_|ffx|xinput|vise|dxgi|libxe|dwrite|steam)", re.I)      # parts of others: they say nothing about the runner's version

def _walk(top, depth=3, most=8000):
    out, now = [], [top]
    for _ in range(depth+1):
        after = []
        for d in now:
            try: rows = list(os.scandir(d))
            except OSError: continue
            for r in rows:
                try:
                    if r.is_file(): out.append(Path(r.path))
                    elif r.is_dir(follow_symlinks=False) and not r.is_junction() and r.name.lower() not in places.SKIP: after.append(Path(r.path))
                except OSError: pass
                if len(out) > most: return out
        now = after
    return out
def is_game(d):
    try: return (d/"packs.rpf").is_file() and (d/TITLE).is_file()
    except OSError: return False
def _game(files):
    """the game folder, out of the small text files that programs keep"""
    for f in files:
        try:
            if f.suffix.lower() not in TEXTS or f.stat().st_size > 1 << 16: continue
            t = f.read_text(encoding="utf-8-sig", errors="replace")
        except OSError: continue
        for m in re.findall(r"[A-Za-z]:[\\/][^\"'\r\n<>|*?]{2,240}", t):
            p = Path(m.replace("\\\\", "\\").strip())
            for d in (p, p.parent):
                if is_game(d): return d
    return None
def _speaks(f):
    try: return f.stat().st_size < 300 << 20 and (b"game_scarlett_master" in (b := f.read_bytes()) or "game_scarlett_master".encode("utf-16-le") in b)
    except OSError: return False

def look(folder, game=None):
    top = Path(folder); no = lambda why, **k: dict(ok=False, why=why, tries=[], recipe=None, game=game, **k)
    if not top.is_dir(): return no("This folder does not exist.")
    known = places.kind(places.base(top))
    if known and known != "other": return no(f"This is {places.NAMES[known]}. Use \"Choose another folder\" for it: it is not experimental.")
    if (top/"bin/larp.exe").is_file(): return no("This is an old LMB. Update LMB to 0.9.1, then choose it with \"Choose another folder\".")
    if is_game(top): return no("This is the folder of the game itself. Choose the folder of the program that starts it.")
    if top == Path(top.anchor): return no("This is a whole disk. Choose the folder of the program itself.")
    files = _walk(top); S = sites(); found = []
    for f in files:
        if f.suffix.lower() != ".exe": continue
        try: x = Exe(f)
        except (OSError, ValueError): continue
        if x.stamp == S.get("stamp"): found.append((0, f, x))      # a changed copy of the game program
        elif _speaks(f): found.append((1, f, x))                    # names the game program: starts it or reads it
    if not found: return no("There is no program in this folder that starts GTA 6, as far as we can see. There is no way to bring the cars in.")
    vise = next((f.parent for f in files if f.name.lower() == CORE and (f.parent/VFS).is_file()), None); ways = []
    for rank, f, x in found:
        asks = next((v for n, v in x.imports().items() if n == "dwrite.dll"), None); there = f.parent/"DWrite.dll"
        if asks is not None and set(asks) == {"DWriteCreateFactory"} and (not there.is_file() or runners.MARK in there.read_bytes()): ways.append((rank, 0, f, x, there))
        for m in {f.parent/"mods", top/"mods"}:
            if m.is_dir(): ways.append((rank, 1 if m.parent == f.parent else 2, f, x, m/"car_host.dll"))
    if not ways: return no("This program has no way in that we know: it has no folder \"mods\", and it does not load DWrite.dll. The cars can't be brought in.")
    if not vise: return no("The cars need VISE, and it is not in this folder. Install VISE for this program first, then try again.")
    rank, way, f, x, host = min(ways, key=lambda w: (w[0], w[1], len(w[2].parts), str(w[2]).lower())); game = Path(game) if game else _game(files)
    if game and not is_game(game): return no("There is no GTA 6 in the game folder you chose: packs.rpf or the game program is missing.", ask=True)
    if not game: return no("The launcher found no note of which GTA 6 this program plays. Show the game folder.", ask=True)
    beside = {g.name.lower(): g for g in files if g.parent == f.parent and g.suffix.lower() == ".dll"}; rel = lambda p: p.relative_to(top).as_posix()
    main = ([] if rank == 0 else [rel(f)])+[rel(beside[n]) for n in sorted(x.imports()) if n in beside and not COMMON.match(n)]; saves = next((p for p in {g.parents[k] for g in files for k in range(min(3, len(g.parents)))} if p.name == "7952987A"), None)
    recipe = dict(path=str(top), bin=rel(vise), host=rel(host), program=rel(f), image=rel(f) if rank == 0 else "", exe=sorted({g.name.lower() for _, g, _ in found}), main=main, game=str(game), data=str(saves.parent) if saves else "")
    tries = [f"{f.name} starts your GTA 6 in {game}.",
             f"Our start-up part goes in as {host.relative_to(top)}. This program loads that file by itself." if way == 0 else f"Our start-up part goes into its folder {host.parent.relative_to(top)}. We guess that it loads mods from there.",
             f"The cars go into {(vise/'car-bodies').relative_to(top)}, our mod shop pages into {(vise/'plugins').relative_to(top)}.",
             "No file of this program is changed. \"Take the cars out again\" removes everything that we put in.",
             "Your saves there are copied first." if saves else "We did not find its saves, so there is no copy of them. Make one yourself before you play."]
    return dict(ok=True, why="", tries=tries, recipe=recipe, game=game)
def add(folder, found): places.add_other(folder, found["recipe"])
