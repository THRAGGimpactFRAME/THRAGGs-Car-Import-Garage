# Troubleshooting

Known faults of **THRAGG's Car Import Garage**, their causes and what to do. This is an early alpha, so expect some of them.

Nothing here helps? Open a [bug report](../../../issues/new/choose). [CONTRIBUTING.md](../CONTRIBUTING.md#report-a-bug) says what to put in.

## Where the logs are

| File | What is in it |
|---|---|
| `modded_bodies.log`, beside the plugin | What the plugin did in the game, and what it switched off |
| Page "Logs" in the launcher | The last builds, in plain words |
| `tools/logs/` in the project | The technical text of each build step, `launcher-error.log`, `launcher-crash.log` |

On LMB and CNF the plugin is in `bin/plugins`, on Tequila in `native/plugins`.

"Report a bug" at the bottom left of the launcher collects the useful lines and takes names and folders out.

## Before you update a runner

1. Buy "Original ..." for every registered car that wears one of our bodies.
2. Let the game save, then close it.
3. Take the cars out: "Take out of the game" in the launcher.
4. Make a backup, then update.

Better still: wait until this project says that it fits the new version.

## The game does not start or hangs

### Black screen after an update of the runner

- **Cause:** the update put the runner's own engine back. That engine does not know our car models. A save with a registered car that wears one of our bodies then never finishes loading. This was seen on Tequila.
- **What to do on Tequila, same version:** close it, then `intotequila.py update <backup name>`, see [SETUP.md, part 7](../SETUP.md#7-tequila-optional). For a newer version the patch has to be fitted first. Until then, go back to the version that worked, from your backup.
- **What to do on LMB:** this project fits 0.9.1 only. Go back to your backup of 0.9.1.

### Tequila still uses its own engine

- **Cause:** `tequila.exe` writes its own engine back at each start unless it carries the checksum of ours.
- **What to do:** don't copy the engine by hand. Use `intotequila.py`; it changes the checksum too.

### The game closes at the start after files were mixed

- **Cause:** parts of one body were put on a registered car with another body.
- **What to do:** go back to your backup. Never edit `modded_bodies_owned.txt` by hand.

## In the game

| What you see | Cause | What to do |
|---|---|---|
| None of the new pages, no variants | The game is not 1.0.2.1, or the plugin is not loaded. The plugin compares the game's code first and switches off what does not fit. | Look into `modded_bodies.log`. Other game versions are not supported. |
| No page "Variants" | You sit in a GTA VI car without a model of yours | Look in the launcher, page "GTA 6 cars" |
| One page is missing | The car has nothing for it, for example no livery. Or the grille was not found. | Choose the part by hand in the launcher (Parts), build again |
| The shop says it won't service vehicles with standard trackers | A rule of the game | Register the car at a Pay 'n' Spray first |
| The place to register is locked | Your storage is full | Make a place free |
| "No preview" on the page Variants | Windows has less than 400 MB of memory left to give | Close other programs. Buying works without the preview. |
| The person in the back seat gets out when the body changes | The new body has no seats in the back | This is on purpose. If somebody gets stuck instead, you have an older build of the plugin. |
| The car is grey and very simple | The game fell back to its simplest shape. Seen with broken joints or dents of an old build. | Build the car again |
| Windows never break | A trainer option such as god mode, auto repair or an indestructible car is on | Switch it off |
| The key for the roof and the turn signal does nothing | Kerosene can take the same button for its own window | Set "Pad Combo Window" to 0 in Kerosene |
| Rear lamps are dark | The engine is off | Start the engine |
| Rim Color does nothing | A rim of the game is on | Choose "Original Rims" first |
| Game stripes don't show on a black hood or roof | That part does not take the body paint | Use a livery |
| The laser does not show | It shines only with the high beam on | Switch the high beam on |
| What I bought is gone | The game was closed while the car was in the shop. Choices are saved when the car leaves. | Drive out before you close the game |
| Another car changed too | Colors, lamps and liveries count for all cars of that model | This is how it works for now |
| The shop needs 5 to 10 seconds for a registered car | It is slower there | Wait |
| The game shows a hint about unregistered vehicles after a change | A hint of the game | Harmless. The car stays registered. |
| The plate is gone after a hard hit from behind and a repair | The game does the same with its own cars | No cure known |

## In the launcher

| What you see | Cause | What to do |
|---|---|---|
| It does not start | `launcher/gamecars.json` is missing, or the processor has no AVX2 | [SETUP.md, step 5](../SETUP.md#5-the-list-of-gta-vi-cars) |
| The file is refused | It is locked, or it is not a GTA 5 car | Only the author of a locked file can give you an open one |
| A `.rar` does not open | Some need WinRAR | Install WinRAR, or unpack the file yourself |
| "All 100 places are taken" | The limit of car models | Take a car out of the game first |
| "The game's start files are full" | All cars together are too large for the changed start file | Take a car out of the game |
| "The game files changed since the first setup" | GTA VI was updated or repaired | Start the launcher again; it sets itself up once more. This project fits 1.0.2.1 only. |
| Yellow or red under "Where I play" | This version of your runner was not tested, or something is missing | Read "What was checked". The tested versions are LMB 0.9.1, Tequila 1.1.0 and CNF 2.0. |
| My car is larger than before | Cars are now built in real size | Page Size: "Small, as in earlier versions" |
| The page Size shows no GTA VI car beside mine | This copy has no list of sizes | [SETUP.md, "Tables from the game"](../SETUP.md#tables-from-the-game) |
| The disk is too full | A build needs 2 GB, the first car about 8 GB on the disk with your runner | Make room |
| The build is refused because the game runs | Game and build can't run together | Close GTA VI |
| The builder refuses the folder | The project is in a cloud folder or behind a link | Move it to a normal folder |
| The model's rims are not offered, or the car gets rims of the game | The rims could not be cut out cleanly | Use rims of the game |
| Only "Standard" as a finish, few colors | This copy has short stand-ins for tables from the game | [SETUP.md, "Tables from the game"](../SETUP.md#tables-from-the-game) |

## Low memory

The game was seen using 11 to 22 GB. A build needs memory too. Close the game before you build, and close other large programs before you play. With little memory the preview on the page "Variants" is missing first.

## Tequila

- Choose it under "Where I play". Tequila was played with our own engine in it, see [SETUP.md, part 7](../SETUP.md#7-tequila-optional). With Tequila's own engine the cars were not played yet.
- After every update of Tequila its own engine is back. See above.
- The patch fits 1.1.0 only.
- Long sessions on Tequila have not been tested.

## Known issues

### In the shop

- The row "Stock Calibration" in Wheel Kits always says "Not owned", also when nothing else is on.
- Going back to an earlier choice costs money again.
- Wheel Kits don't change the size and width of the wheels.
- **Intakes on a registered car:** the shop sells only the intakes of its GTA VI car. The car shows a matching one that fits our engine bay.
- The game's own "Front Tint" does nothing you can see on our cars. Use "Front Glass and Door Tint".
- Up to about 20 of the game's 175 window stickers are missing from its pages while one of our cars is in the shop.
- Once, the mod shop menu did not open in the evening (game time). The cause is not known.

### On the car

- After a very hard crash (seen at 30 m/s) a headlight can sit inside the body or stick out of the bent front.
- Windows break sooner in hard crashes than on the game's cars.
- On SUVs, the tailgate does not open any more after a hard crash, until the car is repaired.
- On cars without rear doors only the two front seats can be used.
- Rear windows don't roll down.
- Fenders don't come off.
- Colors, lamps and liveries count for all cars of a model.
- Matte exists only in black.
- Two cars of the same model blink and brake together.
- Now and then the plugin holds the game up for 20 to 50 ms. Once it was 0.8 s, at the first load.

### Not tested enough

- A second PC. Everything was built and tested on one.
- The installer on a PC without Python.
- Handling, damage settings, materials and curated liveries: seen in the game on one or two cars only.
- Bought in the mod shop, but not checked while driving: wheel tilt, engine power, top speed, grip, engine sound, tires that can't burst.
- Part colors and the original paint after a restart of the game.
- A person sitting in the back.
- Runners other than LMB, Tequila and CNF ("Other runners", experimental), and CNF on a second PC.
- Real convertibles, turn signals of cars in traffic, long drives with a gamepad, the horn.

You can help with all of this: [CONTRIBUTING.md](../CONTRIBUTING.md).
