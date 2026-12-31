# THRAGG's Car Import Garage

**Put car models from GTA 5 into GTA VI as extra cars, and change them in the game's own mod shops.**

> **Early alpha.** It works in my own game, but the car mod still needs polishing. Expect rough edges, make backups, and please tell me what breaks.

![A car with its own body and livery in the game](docs/images/01-jeep-trackhawk-street.jpg)

The project has two parts:

- **The launcher** (`launcher/`): a Windows program. Load a GTA 5 car file (`.yft`, also inside `.rpf`, `.zip`, `.rar`, `.7z`), check it in 3D, choose parts, colors, wheels and liveries, build it and put it into the game.
- **Modded Bodies** (`plugin/`): a C++ plugin for the running game. It adds the new pages to the mod shop and makes lamps, doors, glass, rims, damage and colors of the new cars work.

The game's own cars stay as they are. A new car is a variant of a GTA VI car, chosen on the page "Variants" in the mod shop.

| | |
|---|---|
| ![Mod shop pages](docs/images/04-mod-shop-pages.jpg) | ![Crash damage](docs/images/08-crash-damage.jpg) |
| ![Laser headlights](docs/images/07-laser-headlights-night.jpg) | ![Own rims](docs/images/02-urus-own-rims.jpg) |
| ![Launcher: structure](docs/images/11-launcher-doors-and-parts.jpg) | ![Launcher: livery maker](docs/images/12-launcher-livery-maker.jpg) |

## Download

**[Get the newest version here](https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/releases)**, as a setup program or as a portable zip. Both contain the launcher and the mod. Then read [Your first car](docs/GUIDE-FIRST-CAR.md).

The files are not signed, so Windows will probably warn you. Each release lists the SHA-256 checksums of its files, and the source of everything is here. No car models are included.

To update, press **Check for updates** at the bottom left in the launcher. It gets the new version from this page, compares its SHA-256 and keeps your cars and settings. The launcher goes online only when you press that button.

## Documentation

| Read this | For |
|---|---|
| [Building it yourself](SETUP.md) | From the source to a car in the game: what to fetch, build and start |
| [Your first car](docs/GUIDE-FIRST-CAR.md) | The launcher step by step |
| [In the mod shop](docs/GUIDE-MOD-SHOP.md) | How to use the new pages in the game |
| [Everything in the game mod](docs/FEATURES-GAME.md) | All pages and features |
| [Everything in the launcher](docs/FEATURES-LAUNCHER.md) | All pages and tools |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Black screen, missing cars, known issues |
| [How it works](docs/HOW-IT-WORKS.md) and [Architecture](docs/ARCHITECTURE.md) | For people who want to change it |
| [Contributing](CONTRIBUTING.md) | How to help |
| [Changelog](CHANGELOG.md) | What is in this version |

## What it needs

- Windows 10 or 11, 64-bit, a processor with AVX2
- GTA VI, version **1.0.2.1** only. The plugin compares the game first and switches off what does not fit
- LarpMoreBetter (LMB) **0.9.1** with VISE. Optional: Tequila **1.1.0** with an engine you build yourself
- Only to build it yourself: Python 3.12, Git for Windows, Rust, Visual Studio with C++ and CMake

There are no game files and no car models here. You need your own game and car files that you are allowed to use.

**Where to get car files:** for example from [LibertyCity.net, GTA 5 vehicles](https://libertycity.net/files/gta-5/vehicles/). Press **Get cars from LibertyCity** in the launcher, choose a GTA 5 car in your browser and download the **archive**. The launcher adds the finished file by itself. Details: [Where to get car files](docs/GUIDE-FIRST-CAR.md#where-to-get-car-files).

## Help wanted

Any contribution is appreciated: code, tests on other PCs, documentation, ideas.

- **Something is broken?** Open a [bug report](../../issues/new/choose) with the log file and the name of the car.
- **Missing something?** Open a [feature idea](../../issues/new/choose). I want to know what to build next.
- **Want to write code?** Start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Honest limits

- Only the two front seats can be used, and rear windows do not roll down.
- Some newer features (handling, damage, materials) have been seen in the game on one or two cars only.
- An update of LMB, Tequila or the game can mean work before the cars run again. **Take the cars out, or wait, before you update a runner.**
- It was built and tested on one PC. The steps in `SETUP.md` were not run from start to finish on a second one yet.
- Some tables made from the game's data are not included; short stand-ins are in their place. See `SETUP.md`, "Tables from the game".
- Comments sometimes name notes, tests or logs that are not part of this copy.

## Folders

| Folder | What is in it |
|---|---|
| `launcher/` | The launcher. `app.py` is the window, `steps.py` does the work without a window, `DESIGN.md` explains the files |
| `plugin/` | The plugin. Main file: `modded_bodies.cpp` |
| `tools/scripts/` | Build steps the launcher calls, checks for finished cars, test scripts |
| `tools/tequila/` | Engine and install tool for Tequila |
| `tools/installer/` | Packs everything into one setup program |
| `patches/` | Our changes to other people's projects |
| `docs/`, `licenses/` | Documentation, license texts of those projects |

## Credits and license

This stands on the work of others: Vehicle Forge and Vise Forge (zexrox), VISE (letilav0), LarpMoreBetter, Tequila (recompdev), Kerosene (ACDevkit), OpenRage and SixNG. Details: [THIRD-PARTY.md](THIRD-PARTY.md).

The cars in the pictures are free models by other authors, among them Quan, Collective and Smuud, TR and BadBlood. The models belong to them and are not part of this project.

License: **GPL-3.0**, see [LICENSE](LICENSE). Not connected to Rockstar Games, Take-Two or any car maker. Names and trademarks belong to their owners.
