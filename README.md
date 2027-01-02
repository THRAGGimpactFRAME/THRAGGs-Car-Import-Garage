![A Jeep Trackhawk, one half in the launcher and the other half in GTA VI](docs/images/header.jpg)

# THRAGG's Car Import Garage

A Windows program that turns a GTA 5 car file into an extra car for GTA VI. You change it in the launcher or in the game's own mod shops.

<a href="https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/releases"><img src="docs/images/download.png" width="280" alt="Download for Windows"></a>

Setup program or portable zip. Free and open source. [Your first car](docs/GUIDE-FIRST-CAR.md) explains the rest.

> [!WARNING]
> **This is an early alpha.** It works in my own game, on one PC. Expect rough edges and back up your saves first.

## In the launcher

![The launcher shows the parts it found on a BMW M4, each in its own color](docs/images/launcher-parts.jpg)

- **Opens GTA 5 car files:** `.yft`, also inside `.rpf`, `.zip`, `.rar` or `.7z`.
- **Finds the parts by itself:** doors, hood, lamps, glass. What it is not sure about, it asks you to check.
- **Lets you change the car:** colors, finishes, liveries, logos, wheels, lamps, handling, engine sound.
- **Shows it before you build it**, in 3D and on a test drive.
- **Saves a finished car as one file**, so you can share it.

[Everything in the launcher](docs/FEATURES-LAUNCHER.md)

## In the game

![The same BMW M4 in a GTA VI mod shop, on the page Rim Color](docs/images/game-mod-shop.jpg)

- **Up to 100 extra cars.** The game's own cars stay as they are; each new car is a variant of one of them.
- **More than 70 new mod shop pages** for body, liveries, logos, lamps, lasers, glass, interior and rims, and for ride height, wheel tilt and track width.
- **Real damage:** the body dents, glass breaks and parts come off.
- **Rims from the model**, in a color you choose, or rims from the game.

| ![A BMW M4 after a crash, with a dented hood and a hanging bumper](docs/images/game-crash.jpg) | ![A Lamborghini Urus with blue rims](docs/images/game-rims.jpg) |
|---|---|
| After a crash | With its own rims, in blue |

[Everything in the game](docs/FEATURES-GAME.md)

## Your first car in four steps

1. **Install** the launcher and tell it where your runner is.
2. **Add a car file.** You can get one from [LibertyCity](https://libertycity.net/files/gta-5/vehicles/): press "Get cars from LibertyCity" and download the archive of a GTA 5 car.
3. **Look over the parts** the launcher found, then press "Build and put into the game".
4. **Start GTA VI** and drive to a mod shop in the GTA VI car that yours belongs to. Open "Pro Builds", then "Variants".

## What it runs on

Windows 10 or 11 (64-bit, a processor with AVX2) and GTA VI **1.0.2.1**.

| Runner | Version | State |
|---|---|---|
| LarpMoreBetter with VISE | 0.9.1 | Tested |
| Tequila | 1.1.0 | Tested. Needs an engine that [you build yourself](SETUP.md) |
| CNF | 2.0 | Tested on one PC |
| Any other | | "Other runners" in the launcher, experimental |

> [!IMPORTANT]
> A runner or game update can stop the cars from working. Wait with the update, or take your cars out first.

## What does not work yet

- On SUVs, the tailgate does not open any more after a hard crash, until the car is repaired.
- Rear windows do not roll down.
- Handling, damage and materials were checked in the game on one or two cars only.
- New in 0.1.2 and not checked while driving: wheel tilt, engine power, top speed, grip and engine sound bought in the mod shop.
- Nobody has run the steps in [SETUP.md](SETUP.md) from start to finish on a second PC.

More in the [known issues](docs/TROUBLESHOOTING.md#known-issues).

## Is it safe?

- The program is not signed, so Windows will probably warn you. Every release lists the **SHA-256 checksums** of its files. Compare yours in PowerShell with `Get-FileHash <file>`.
- The launcher goes online only when you press "Check for updates". It asks GitHub and sends nothing about you or your cars.
- There are no game files and no car models in here. Use your own game, and car files you are allowed to use.

## Something broken, or an idea?

- [Report a bug](https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/issues/new?template=bug_report.yml) with the name of the car, your runner and its version, and the log. Take folder names with your own name out of the log first.
- [Suggest a feature](https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/issues/new?template=feature_idea.yml).
- First aid for a black screen or a missing car: [Troubleshooting](docs/TROUBLESHOOTING.md).

## For developers

Code, tests on other PCs and better texts are all welcome. Start with [Contributing](CONTRIBUTING.md) and [Building it yourself](SETUP.md), then [How it works](docs/HOW-IT-WORKS.md) and [Architecture](docs/ARCHITECTURE.md).

<details>
<summary>What is in which folder</summary>

| Folder | Content |
|---|---|
| `launcher/` | The Windows program (Python, PySide6) |
| `plugin/` | The plugin for the running game (C++) |
| `tools/` | Build steps, checks, the Tequila engine, the installer |
| `patches/` | Changes to other people's projects |
| `docs/`, `licenses/` | Documentation and license texts |

Some tables made from the game's data are not included; short stand-ins are in their place. See [SETUP.md](SETUP.md). Comments sometimes name notes or tests that are not part of this copy.

</details>

## Credits and license

Built on Vehicle Forge and Vise Forge (zexrox), VISE (letilav0), LarpMoreBetter, Tequila (recompdev), Kerosene (ACDevkit), OpenRage and SixNG. Details: [THIRD-PARTY.md](THIRD-PARTY.md).

The cars in the pictures are free models by other authors, among them Quan, Collective and Smuud, TR and BadBlood. They belong to them and are not part of this project.

[GPL-3.0](LICENSE). Not connected to Rockstar Games, Take-Two or any car maker. Names and trademarks belong to their owners. See also the [changelog](CHANGELOG.md).
