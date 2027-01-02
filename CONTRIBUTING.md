# Contributing

Contributions of any kind to **THRAGG's Car Import Garage** are appreciated: ideas, bug reports, tests, pictures, better texts, translations, code. The project is an **early alpha** and still needs polishing, so small things help too.

## Tell us what you think

**Bug reports and feature ideas are both wanted.** Use [GitHub Issues](../../issues/new/choose). There is a form for each.

### Report a bug

Please write down:

1. What you did, what you expected, and what came instead. A screenshot helps a lot.
2. **Versions**: the game, the runner (LMB, Tequila or CNF) with its version, other mods.
3. **The car**: the name of the model and where it is offered, the GTA VI car it belongs to, and whether it was registered.
4. **The log**: "Report a bug" in the launcher collects it. By hand: the end of `modded_bodies.log` for a fault in the game, or the page "Logs" of the launcher for a fault in a build. Where they are: [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md#where-the-logs-are).

Take your user name and folder names out of a log first. Don't attach car models or game files.

Look at the [known issues](docs/TROUBLESHOOTING.md#known-issues) first. If yours is there, more details are still welcome.

### Suggest a feature

Say what you want to do in the game or in the launcher, and why. An example or a picture is better than a long text.

## Good first tasks

| Task | What you need |
|---|---|
| Follow [SETUP.md](SETUP.md) on another PC and write down where it fails | Time, no code |
| Test the installer on a PC without Python | A second PC |
| Try different models and report which parts are found wrongly | The launcher |
| Test what has not been tested enough, see [known issues](docs/TROUBLESHOOTING.md#not-tested-enough) | The game |
| Row "Stock Calibration" that always says "Not owned" | C++ |
| Headlight that sits wrong after a very hard crash | Python, C++, crash tests |
| Play with the cars in Tequila with its own engine, or in another runner, and write down what happens | The game |
| Script for the paint tables that are only stand-ins now, see [SETUP.md](SETUP.md#tables-from-the-game) | Python, C++ |
| Launcher tests that run without the author's files | Python |

Larger open work: rear windows that roll down, colors for one single car instead of all cars of a model.

## Build and test

1. Set everything up with [SETUP.md](SETUP.md).
2. Read [ARCHITECTURE.md](docs/ARCHITECTURE.md) and [HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).
3. **Make a second copy of LMB for tests.** Never test in the copy you play with. The variable `RCB_LMB` tells the tools which copy to use.
4. Build the plugin with `-DRCB_TEST=ON` and put it only into the test copy.
5. After a change on a body or in the builder, run the checks on at least one car: [Testing](docs/ARCHITECTURE.md#testing).

A change in one copy of the builder usually belongs in the other one too. Send changes to `src/` as changed files in `patches/`, because `src/` is not part of this repository.

## Pull requests

- One topic for each pull request.
- Say what you changed, why, and **how you tested it**: which car, which runner, what you saw. "Not tested in the game" is fine if you say so.
- For something large, open an issue first.
- Words the player sees are short and plain.
- When a feature changes, change its page in `docs/` too.

## Rules

- **No game files.** Nothing taken from GTA V or GTA VI, and no tables with game data.
- **No car models**, and no pictures of others without their permission.
- **No code of other people without a license that allows it.** Name the source, and add it to [THIRD-PARTY.md](THIRD-PARTY.md).
- **No private data**: no user names, keys or personal folders.
- A hook in the game compares the bytes first and stays off when they differ.
- Never change the player's save game or the files in the game folder.

## License

This project is under the **GPL-3.0**, see [LICENSE](LICENSE). What you contribute is published under the same license.

The project has no connection to Rockstar Games, Take-Two or any car maker.
