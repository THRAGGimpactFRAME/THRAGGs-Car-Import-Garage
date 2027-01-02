# Architecture

How the parts of **THRAGG's Car Import Garage** fit together. For people who want to change the code. The way of one car through the build steps, and things that cost us time, are in [HOW-IT-WORKS.md](HOW-IT-WORKS.md). The files of the launcher are described in [launcher/DESIGN.md](../launcher/DESIGN.md).

## The parts

| Part | Language | What it does |
|---|---|---|
| Launcher (`launcher/`) | Python, PySide6, OpenGL | Window, 3D view, choices, build, install |
| Build steps (`tools/scripts/`) | Python | Cut out the body, sort lamps, glass and doors, fit seats, write lists |
| Builder (`src/vehicle-forge`, `src/vehicle-forge-rims`) | Python, Rust | Vehicle Forge by zexrox with our patches. Reads GTA 5 files, writes GTA VI files. |
| Plugin (`plugin/`) | C++20 | Everything that happens in the running game |
| Runtime (LMB or Tequila with our patch) | Rust, C++ | Gives the game the changed start files and more places for models |
| Start-up part (`src/cnf-host`) | C++ | The same from outside, for a runner that is not changed: CNF, Tequila with its own engine |

All of `src/` except `src/cnf-host` is made by you, see [SETUP.md](../SETUP.md). Other people's projects: [THIRD-PARTY.md](../THIRD-PARTY.md).

## Data flow

```
GTA 5 car file
   |  launcher: steps.py, builder
   v
cars/<car>/vehicle.glb  +  launcher.json (your choices)
   |  steps.prepare: build steps in tools/scripts
   v
cars/<car>/body.glb
   |  builder: compile
   v
game files of this car
   |  builder: stage (all cars together)      steps.py: lines for the plugin
   v                                          v
car set + changed start file              plugin/modded_bodies.txt
   |                                          |
   +--------- launcher/runners.py install ----+
                         v
        LMB (through tolmb.py), Tequila, CNF or an added runner
```

All bodies are built on one car of the game, the '77 Phoenix. They use its skeleton, which has two seats. This is the reason for several limits. A car with rear doors gets real ones, and two rear seats, from `compiler/rear_doors.py`. `compiler/real_size.py` moves the axles to where the real car has them.

There are two copies of the builder. `vehicle-forge` makes cars with the game's rims, `vehicle-forge-rims` cars with the model's own rims. A change usually belongs in both.

## The launcher

| File | Job |
|---|---|
| `app.py` | The window |
| `steps.py` | Import, build and install, without a window |
| `view3d.py` | The 3D picture |
| `carparts.py`, `bodykit.py` | Find the parts of a car |
| `toolpages.py` | The contract for a tool page, and the list `MODULES` |
| `...page.py` | The window side of one page |
| `...data.py` | Its data and its part of the build |
| `buildhooks.py` | The list `HOOKS`: where a page joins the build |
| `share.py`, `removecar.py` | `.gta6car` files, removing a car |
| `setupwin.py`, `firstrun.py` | First setup |
| `runners.py`, `runnercheck.py`, `otherrunner.py`, `runnerbox.py` | Put cars into a runner, check its version, runners the launcher does not know, the card "Where I play" |
| `runner-tested.json`, `runner-sites.json` | Checksums of versions that were played, places in the game that our parts use |
| `partnames.py`, `unmerge.py`, `insidefix.py` | Help the search: other part names, all parts in one mesh, the inside |
| `guide.py`, `guidepage.py`, `report.py`, `reportwin.py` | Guide, reports |
| `previewbar.py`, `lampview.py`, `crashpreview.py`, `hideparts.py`, `viewextra.py` | What the 3D view can show beside the car |
| `theme/` | The look |
| `play....py` | The test drive |

**A new page:** write a class that inherits `ToolPage`, with `ID`, `TITLE`, `HINT` and `ORDER`. Methods it can have: `show_car`, `enter`, `leave`, `clicked`, `stage`, `notes`. Add its module to `MODULES`. If it changes the built car, add a hook. The hooks run at three points: `body` (the 3D body before the compile), `package` (the finished files) and `lines` (the plugin's list).

## Install into a runner

`launcher/runners.py install | remove | status [folder]` puts the cars into the chosen runner. For LMB 0.9.1 it calls `tolmb.py`. The others get `car-bodies/startup.env` (where the cars are), the plugin with its list, the cars, and `car_host.dll`: in Tequila as `native/mods/car_host.dll`, in CNF as `bin/DWrite.dll`. A Tequila with our own engine needs no `car_host.dll`.

### LMB

`tools/scripts/tolmb.py install | remove | status`:

- Our runtime and the changed start file go into `bin/car-bodies`.
- One line in `lmb.toml`, under `[overrides]`, points to the runtime. LMB's own files are not changed.
- The plugin and its list go into `bin/plugins`.
- The cars go into LMB's data folder as an add-on set for VISE.
- `startup.env` in `bin/car-bodies` says which files are used. Without it the game starts without the cars.

The runtime also raises the number of places for models from 350 to 500. The game uses 327 itself. The launcher stops at 100.

In Tequila the same things can be built into the engine. That is what `patches/tequila-1.1.0.patch` and `tools/tequila/` are for.

## The plugin

It is an `.asi` for VISE. Once per frame it gets a tick.

| Files | Job |
|---|---|
| `modded_bodies.cpp` | Reads the list, changes the body, owns the pages |
| `variants.hpp`, `standins.h`, `ownbody.hpp` | Shop pages and rows |
| `owned.hpp`, `kept.inc`, `identity.hpp` | Registered cars, plate, name |
| `lids.hpp`, `part_controls.inc` | Rear doors, sunroof, roof and their buttons |
| `lights_glass.hpp`, `lamps.hpp`, `signals.hpp`, `laser.hpp` | Lamps, turn signals, laser |
| `rearglass.hpp`, `tint_slots.hpp` | Glass and tint |
| `pieces.hpp`, `looks.inc`, `finishes.inc`, `live.inc` | Liveries, logos, inside colors, finishes, live view |
| `rims.inc`, `tirefix.hpp`, `wheelturn.hpp` | Rims, tires, wheels |
| `setup.hpp`, `setup.inc`, `stance.hpp` | Height, tilt, track width, power, speed, grip, strength: table, pages, wheels |
| `zonecolors.inc` | Named part colors |
| `carry.hpp` | What goes along when a car changes its body |
| `engine_sound.hpp` | Sound |
| `preview.inc`, `shopcam.inc` | Preview of a variant, camera in the shop |
| `crashfix.hpp` | Guards against broken data |
| `probe.cpp` | A DLL for tests |

### Rules in the code

- Every place in the game is compared byte by byte before it is hooked. If it differs, that feature stays off and the log says so.
- Hooks are put in in groups. A group is complete or off.
- Parts of the tick run guarded. After an error that part switches itself off, and the game goes on.

### How the shop pages work

1. The shop's pages are a tree in the game's item data. The plugin adds its own pages to it when one of our cars, or a car with variants, comes in.
2. Each row needs a real item. The plugin borrows real shop items that fit every car (`standins.h`) and shows its own text for them. That is why the prices are the game's.
3. While you look at a row, the plugin shows it on the car.
4. When you buy, the game does its normal purchase. The plugin notes which row it was.
5. When you drive out, the plugin applies it and saves.
6. "Applied" comes from the shop's own copy of the car's parts list. The plugin puts a sign for the current choice into it.

## The list `modded_bodies.txt`

The launcher writes it; the plugin reads it at the start. One entry per line, fields separated by `|`, `#` starts a comment. `<model>` is the hash of a model in hex.

| Line | Meaning |
|---|---|
| `host\|<model>\|<group>\|<name>` | A GTA VI car that has variants |
| `body\|<model>\|<group>\|<rims, sizes>\|<zones, hex>\|<name>\|<sentence>` | One of our cars. The same group as its host. |
| `color\|<model>\|<paint>` | Start color of the body |
| `enginesound\|on` | Our cars use the sound of their GTA VI car |
| `sound\|<model>\|<game car>` | ... or the sound of this one |
| `key\|<key code>` | Spare key for rear doors and roof, 0 = off. Without this line it is F6. |
| `lid\|<model>\|<part>\|<joint>\|<hinge x,y,z>\|<axis x,y,z>\|<degrees>\|<slide x,y,z>[\|<window joint>]` | A part the plugin moves: `sunroof`, `roof`, `door_left_rear`, `door_right_rear` |
| `pane\|<model>\|<left x,z>\|<right x,z>[\|<intake up>]` | How front windows roll down, and how far an intake is raised |
| `look\|<model>\|<material count>\|<index>:<role>[:<color>],...[\|turn:x]` | What each material is: which lamp, which glass |
| `inside\|<model>\|<part>:<color>,...` | Start colors inside: 181 dashboard, 182 seats, 188 trim |
| `laser\|<model>\|<materials>\|<left tube>\|<right tube>\|<left joint>\|<right joint>\|<length>\|<width>` | The laser beam, in meters |
| `piece\|<model>\|livery or logo\|<name>\|<numbers>` | A picture that can be switched. Numbers count from the end. |
| `area\|<model>\|<zone bit>\|<materials>` | An outline area that can be hidden |
| `curated\|<model>\|<number>\|<name>\|<bit>=<paint>,...` | A curated livery |
| `finish\|<model>\|<zone bit>\|<finish>` | Start finish of a color area, or "No color" |
| `surface\|<model>\|<zone bit>\|<part number>` | This area uses another part number |
| `rim\|<model>\|<part number>\|<materials>\|<size>[:<rear>][\|<way>]` | The model's own rims |
| `glow\|<model>\|<percent>` | Headlight brightness, 25 to 300 |
| `tough\|<model>\|<doors>\|<tires>\|<wheels>\|<lamps>[\|<body>\|<engine>]` | What can't break. Doors as a mask: 1, 2, 4, 8 doors, 16 hood, 32 trunk. |
| `doors\|<model>\|4` | Built with real rear doors and rear seats |
| `stance\|<model>\|<front height>\|<rear height>\|<front tilt>\|<rear tilt>\|<front track>\|<rear track>` | How the car stands at the start: mm, tenths of a degree, mm for each side |
| `setup\|<model>\|<word>=<value>,...` | Start values of the setup pages |
| `zonename\|<model>\|<zone bit 32 to 43>\|<name>` | A named part color |
| `zonemat\|<model>\|<zone bit>\|<surface>\|<materials>\|<1 = starts with it>` | One surface of it |

A car has at most 44 color zones, 12 of them for named part colors (the launcher uses up to 8). The list takes at most 512 bodies.

An example with made-up numbers:

```
host|1A2B3C4D|7|Example Sedan
body|5E6F7081|7|0|3|My Car|A car made with the launcher.
color|5E6F7081|12
enginesound|on
```

### What the plugin saves

These files stand beside the plugin: `modded_bodies_colors.txt`, `_looks.txt`, `_pieces.txt`, `_finishes.txt` (choices for each model), `_owned.txt` (bodies of registered cars), `_kits.txt` (Wheel Kits), `_setup.txt` (height, wheels, power, strength). The save game is not touched by the plugin; it keeps the game's own car.

## Testing

Use a second copy of LMB, never the one you play with.

```bash
cmake -S plugin -B build/plugin -A x64 -DRCB_TEST=ON
cmake --build build/plugin --config Release --target modded_bodies
```

### Command file

The plugin reads `modded_bodies.cmd` in its folder twice a second, runs each line, deletes the file and answers in `modded_bodies.log`. `say.sh` does this for you:

```bash
PLUG="<test LMB>/bin/plugins" bash tools/scripts/say.sh "spawn 5E6F7081" "enter"
```

| Command | What it does |
|---|---|
| `spawn <hash>` | Makes a car |
| `enter` | Puts the player into it |
| `swap <number>` | Changes the body |
| `visit 1`, `visit 0`, `visit -1` | The plugin takes the car as inside the shop, outside, or as it really is. So purchases can be tested without keys. |
| `rows`, `buy <page> <row>` | Lists shop rows, buys one |
| `laser both`, `lights`, `highbeam on`, `door <n>` | Lamps and doors |
| `info`, `guards` | State of the car, state of the guards |
| `probe probe.dll <what>` | Runs code from the test DLL |

Most of them exist only in the test build. `probe.dll` is loaded for each call, so test code can be changed without starting the game again.

### Checks

| Script in `tools/scripts/` | Looks at |
|---|---|
| `fullcheck.py name=hash` | Laser, rims, crash at 16 and 30 m/s, repair |
| `colorcheck.py name=hash` | Colors, stripes, wheels |
| `crashfast.py name=hash` | Crashes only |
| `platecrash.py name=hash` | The plate in a crash |
| `windcheck.py <body.glb>` | Triangles that face the wrong way |

They were written for the author's own test copy and may need changes for yours. The tests of the launcher are not in this copy.
