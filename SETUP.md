# Setup: from the source to a car in the game

**You only want to use it?** Take the setup program or the portable zip from [Releases](https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/releases) and go on with [Your first car](docs/GUIDE-FIRST-CAR.md). This page is for building everything yourself.

`<project>` is this folder, `<LMB folder>` is the one with `larp-launcher.exe` in it. Put the project into a normal folder, not into a cloud folder and not behind a link: Vehicle Forge refuses those. Commands are for Git Bash, started in `<project>`.

These steps were written from the code and the working project. They were not run from start to finish on a second PC.

## 1. The game

1. Install LMB 0.9.1 and VISE. Start the game once and play for a moment. You play with Tequila 1.1.0 or CNF 2.0? Then that one, with VISE; see also parts 7 and 8.
2. Make a backup of its folder and of your saves.

## 2. Other people's projects

They go into `src/`, each at exactly this version. `autocrlf=false` matters, otherwise the patches may not fit.

```bash
mkdir -p src
git clone -c core.autocrlf=false https://github.com/zexrox/vehicle-forge src/vehicle-forge
git -C src/vehicle-forge checkout 08246b9cc8b062ef3d542cd7403f879e65134fc0
cp -r src/vehicle-forge src/vehicle-forge-rims
git -C src/vehicle-forge apply "$PWD/patches/vehicle-forge.patch"
git -C src/vehicle-forge-rims apply "$PWD/patches/vehicle-forge-rims.patch"

git clone -c core.autocrlf=false https://github.com/zexrox/vise-forge src/vise-forge
git -C src/vise-forge checkout 67910bce3b398c4c36bfa54c441cc5b17ed8afe8
git -C src/vise-forge apply "$PWD/patches/vise-forge.patch"

git clone -c core.autocrlf=false https://github.com/letilav0/VISE src/vise
git -C src/vise checkout 764aecefc931fa30550fa62450709a759dd66bb7

mkdir -p build/main091 build/r1
git clone -c core.autocrlf=false https://github.com/larp-more-better/larp-more-better build/main091/source
git -C build/main091/source checkout 8e9044a022072158ce0f7ff0b7ecd2151727cf10
git -C build/main091/source apply "$PWD/patches/lmb-0.9.1.patch"
```

There are two copies of Vehicle Forge on purpose: `vehicle-forge` builds cars with the game's rims, `vehicle-forge-rims` builds cars with the model's own rims. A change in one usually belongs in the other too.

Vise Forge leaves five header files out. Take them from VISE:

```bash
cp -r src/vise-forge build/r1/vise-source
V=build/r1/vise-source
cp src/vise/plugins/vise-menu/src/{ped_catalog_data,wardrobe_catalog_data,leonida_landmarks,vehicle_catalog}.hpp $V/plugins/vise-menu/src/
cp src/vise/sdk/include/vise_natives.hpp $V/sdk/include/
```

## 3. Python

```bash
py -3.12 -m venv tools/venv
tools/venv/Scripts/python.exe -m pip install -r requirements.txt
```

## 4. Build the programs

**The packer of Vehicle Forge** (in PowerShell, in `src/vehicle-forge`): `./tools/Start-Studio.ps1 -BuildEncoder`. It opens Vehicle Forge's own window at the end; close it. Then copy the result into the second copy:

```bash
cp src/vehicle-forge/tools/vehicle-texture-dictionary.exe src/vehicle-forge-rims/tools/
```

**The fast part of the builder** (Rust). Without it a slower Python way is used:

```bash
bash src/vehicle-forge/compiler/native/build.sh
bash src/vehicle-forge-rims/compiler/native/build.sh
```

**The runtime of LMB with our car start:**

```bash
bash tools/scripts/build091.sh
cp build/main091/target/x86_64-pc-windows-msvc/dist/larp_runtime.dll build/main091/
```

Look at the end of the output of `build091.sh` for the real place if the file is not there.

**The plugin:**

```bash
cmake -S plugin -B build/plugin-final -A x64
cmake --build build/plugin-final --config Release --target modded_bodies
```

**The start-up part for CNF and Tequila** (only for these two):

```bash
cmake -S src/cnf-host -B build/cnf-host -A x64
cmake --build build/cnf-host --config Release
```

`-DRCB_TEST=ON` (use another folder, `build/plugin`) adds the test commands and `probe.dll`. Use it only in a separate test copy of LMB.

The code expects the results at `build/main091/larp_runtime.dll`, `build/plugin-final/Release/modded_bodies.asi` and `build/cnf-host/Release/car_host.dll`.

## 5. The list of GTA VI cars

The launcher does not start without `launcher/gamecars.json`. It is made from your own game:

```bash
source tools/env.sh
cp setup.example.json setup.json      # then write your LMB folder into it, with \\ between the folders
tools/venv/Scripts/python.exe -B tools/scratch-view/hostdata.py
```

## 6. A car

1. Start `Car Launcher.cmd`.
2. The window "Set up" opens. Choose the program you play with and let it read your game. The game folder is only read.
3. "Add a car file": choose the GTA 5 car. Use only models you are allowed to use. [Where to get car files](docs/GUIDE-FIRST-CAR.md#where-to-get-car-files)
4. Choose the GTA VI car it should be a variant of. Check the parts in 3D.
5. Build and put it into the game, with the game closed.
6. In the game: drive that GTA VI car into a car mod shop and open "Variants".

A build of one car takes minutes and a few hundred MB on the disk. To take cars out again: "Take out of the game" in the launcher, or all at once with `tools/venv/Scripts/python.exe -B tools/scripts/tolmb.py remove`. On LMB its own files are not changed: our runtime goes into `bin/car-bodies`, and one line in `lmb.toml` points to it. Take the cars out before you update your runner.

## 7. Tequila (optional)

The launcher can put cars into Tequila by itself ("Where I play"). With Tequila's own engine it uses `car_host.dll` for the start-up. That way has not been played yet. What was played is the way below: Tequila 1.1.0 (tag `v1.1.0`, commit `156812b6f3e6`) with its native engine, built with our car start in it. This was done and played on the author's PC on 31 December 2026; the public scripts below are a cleaned copy of what was used there and were not run in this form.

```bash
git clone -c core.autocrlf=false --depth 1 --branch v1.1.0 https://github.com/recompdev/tequila src/tequila-1.1.0
git -C src/tequila-1.1.0 apply "$PWD/patches/tequila-1.1.0.patch"
rustup toolchain install 1.98.1 --target x86_64-pc-windows-msvc
bash tools/tequila/build.sh
```

1. Install the cars into LMB first (step 6): cars, list and start files are taken from there.
2. Write the folder of Tequila as `"tequila"` into `setup.json`. In it are `tequila.exe` and the folder `native`.
3. Start Tequila once without the cars, then close it.
4. `tools/venv/Scripts/python.exe -B tools/tequila/intotequila.py check`, then `... install <name for the backup>`.

`tequila.exe` writes its own engine back at each start unless the file has the checksum it carries. `starter.py` puts the checksum of the new engine in its place.

**After every update of Tequila** its own engine is back. A save with one of these cars registered then stays on a black screen, because the engine does not know the cars. For the same version: `intotequila.py update <name>`. For a newer version the patch has to be fitted to it first, so don't update before that.

## 8. CNF (optional)

1. Build `car_host.dll` (step 4) and install VISE in CNF. Start CNF once and choose the game there.
2. In the launcher choose the CNF folder under "Where I play", then build a car as usual.

The launcher puts `car_host.dll` into the folder `bin` of CNF under the name `DWrite.dll`. A file with this name that is not ours is never replaced. "Take out of the game" removes ours again when no car is left. This was played on the author's PC with CNF 2.0 only.

## Where paths are kept

`tools/scripts/places.py` is the one place that knows the folders of the runner and of the game. It reads `setup.json`; the variable `RCB_LMB` wins over it (for a test copy), and `RCB_TEQUILA` for Tequila. `tools/env.sh` keeps everything Vehicle Forge writes inside the project.

## Tables from the game

These files come from the game's data and are not shared. (`plugin/standins.h`, the numbers of 181 shop items that the page "Variants" uses, is included. It fits GTA VI 1.0.2.1 only.)

| File | In this copy | Without the full one | How to get the full one |
|---|---|---|---|
| `launcher/gamecars.json` | missing | The launcher does not start | `tools/scratch-view/hostdata.py` (step 5) |
| `launcher/gamesizes.json` | missing | The page Size shows your car alone, without the GTA VI car beside it | `tools/scratch-view/hostsizes.py`, after step 5. It reads your own game for about 10 minutes. |
| `launcher/gamepaints.txt` | stand-in, 17 colors | Rims, logos and trims get the nearest of 17 paints; the colors in the window are close, not exact | Test plugin, command `tones` (writes `tools/logs/tones.txt`: item, slot, red, green, blue). Bringing it into the form `number rrggbb` is not scripted. |
| `tools/logs/paint-items.txt` | stand-in, 27 colors | A new car gets the nearest of the 16 body paints the plugin names | Same command. Form: `item <number> slot <slot> rgb <r>,<g>,<b>` |
| `launcher/finishes.json`, `plugin/paint_finishes.h` | stand-ins | Only "Standard" (and matte black) as a finish; no "Solid" or "Metallic" | Test plugin, command `paintdata`, then `launcher/materialsdata.py make`. Needs the full `gamepaints.txt`. |
| `plugin/probe_words.inc` | stand-in | Only the test command `shop words` | Not needed |
| `plugin/flake_colors.h` | stand-in, no real entry | "Same as Body" can miss the color on a car with a factory finish | No script that can be shared yet |
| `launcher/rims/*.jpg` | missing | The page Wheels shows no rims of the game to pick from. The model's own rims work without them. | One picture for each rim, named after its number in the game. We took them in the game (`tools/scripts/rimshow.sh`). |
| `launcher/engines/` | missing | No other engines to put under the hood | Own models as `<id>.glb` plus `engines.json` |
| `tools/scripts/gamelivery.npz` | missing | Nothing: the first build makes it | |

Test commands are sent with `PLUG="<test LMB>/bin/plugins" bash tools/scripts/say.sh "probe probe.dll <command>"`.

`tools/scripts/roundel.py` has its letter shapes left out (`roundel_letters.json`). Only cars whose settings ask for a "roundel" need them; cars from the launcher do not.
