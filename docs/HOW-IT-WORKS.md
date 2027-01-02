# How it works

Everything here was found with game version 1.0.2.1 and LMB 0.9.1. Addresses in the code are for that version only. The code compares the bytes at a place first and switches itself off when they differ.

## The way of a car

1. **Read.** `forge.py gta5` (Vehicle Forge) turns the `.yft` and its textures into `vehicle.glb`.
2. **Sort.** `launcher/steps.py` reads names, optional parts, lamps, colors and liveries, and measures the wheels.
3. **Prepare the body** (`steps.prepare`). The order matters:
   `bodyonly.py` (cut out the body) > `lampfix.py`, `lampauto.py`, `lampbright.py` > `closeholes.py` > liveries and logos > `lightglass.py` (lamps, windows, seats) > `moving_parts.py` (doors, hood, trunk) > `closeholes.py --panels`, then `--bays` > `refit.py`, `lampskin.py`, `platefit.py`, `seatfit.py` > the model's rims.
4. **Compile.** `forge.py compile` makes the game files, on the base of one car of the game, the '77 Phoenix.
5. **Start files.** `forge.py stage` adds all cars to a changed copy of the game's start package. The game folder stays as it is.
6. **Install.** `launcher/runners.py install` copies the set, our start-up part and the plugin into the runner (LMB: through `tolmb.py`, with our runtime). The start-up part or the runtime gives the game the changed start files, so that it knows the new models from the beginning.
7. **In the game.** The plugin puts the page "Variants" into the mod shop and changes the player's car to the new model.

## Things that cost us time

- **Rain inside the car.** The base car has a removable roof. A flag in its vehicle record (field `flags`, +532, bit 58) lets rain in. `vehicle_runtime/roofs.py` clears it for cars with a closed roof.
- **Heads through the roof.** Seats, steering wheel and people come from the base car, which is low. `refit.py` and `seatfit.py` move them.
- **Parts that are not drawn.** The game draws a mesh section only when its joint has a number from 1 to 255. Lamps and glass on higher joints get a low number (`low_joints.py`); the right front rim trades numbers with another joint (`addrims.py`).
- **The model's own rims.** The game's rim is taken off and the model's rims hang on the wheel joints. The tire then closes in, because its inner edge follows the game's rim. `plugin/tirefix.hpp` cures that.
- **Never pure black paint.** The paint with 0,0,0 gives no light back and looks like a hole. A very dark, glossy one looks right.
- **Livery over a window.** The part of a drawing that lies on a window has to belong to the window's joint, otherwise it stays in the air when the glass breaks (`more_glass.py`).
- **Engine sound.** A new model has no sound record. `plugin/engine_sound.hpp` answers with the one of the car it is a variant of.
- **Two builder copies.** A change in `src/vehicle-forge` usually belongs in `src/vehicle-forge-rims` too.
- **Number of models.** The launcher stops at 100 cars (`MAX` in `steps.py`). 123 were tried once, mostly copies of one car.

## Testing without disturbing anyone

Use a second copy of LMB as test copy, never the one you play with. The test build of the plugin reads commands from `modded_bodies.cmd` in its folder and answers in `modded_bodies.log` (`tools/scripts/say.sh`). Most scripts that take pictures or drive a car need that build. They were written for our own test copy in `build/main/rehearsal` and may need changes for yours.
