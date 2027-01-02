# Parts by other people

No file of these projects is copied here as a whole project. `patches/` holds our changes to them; two files in `plugin/` are changed copies. License texts: `licenses/`.

This is a list, not legal advice.

| Project | Version used | License | What we do with it | What it asks for |
|---|---|---|---|---|
| [Vehicle Forge](https://github.com/zexrox/vehicle-forge) (zexrox) | `08246b9` | GPL-3.0-only | Builds the cars. Changed: `patches/vehicle-forge.patch`, `patches/vehicle-forge-rims.patch` (both also hold new files of ours). The launcher and many scripts load its Python code into their own process. | Changed versions and works based on it, when passed on, have to be under GPL-3.0 with full source. Keep notices, say what was changed. |
| [LarpMoreBetter](https://github.com/larp-more-better/larp-more-better) | v0.9.1, `8e9044a` | GPL-3.0-or-later | Runs the game. Changed: `patches/lmb-0.9.1.patch`. Result: our own `larp_runtime.dll`. | Whoever passes on the changed DLL has to offer its full source under the GPL. |
| [Tequila](https://github.com/recompdev/tequila) | v1.1.0, `156812b` | GPL-3.0-or-later | Optional second runner. Changed: `patches/tequila-1.1.0.patch`. Result: our own `tequila_native.dll`. | As LarpMoreBetter |
| [Vise Forge](https://github.com/zexrox/vise-forge) (zexrox) | `67910bc` | MIT | The plugin is compiled with its headers. `plugin/scarlett_runtime.cpp` is a changed copy. Changed: `patches/vise-forge.patch`. | Keep copyright and license text. |
| [VISE](https://github.com/letilav0/VISE) (letilav0) | `764aece` | MIT | `plugin/near_hook.cpp` and `near_hook.hpp` are changed copies. Five headers are taken from it at build time. `tools/scripts/rcb_jason.luau` follows one of its examples. | Keep copyright and license text. |
| [Kerosene](https://github.com/ACDevkit/Kerosene) (ACDevkit) | through Vise Forge | MIT | Named in `scarlett_runtime.cpp` as the source of some parts | Keep copyright and license text. |
| OpenRage | through Vehicle Forge | MIT | Record layouts in our GTA 5 reader (inside the Vehicle Forge patches) and in `tools/scratch-view/hostsizes.py`, mesh code in Vehicle Forge | Keep copyright and license text. |
| [SixNG](https://github.com/holdmysocks/SixNG) | through Vehicle Forge | GPL-3.0-only | Reads the needed parts of the user's own game files. Not included and not changed by us. | As Vehicle Forge |
| [CodeWalker](https://github.com/dexyfex/CodeWalker) (dexyfex) | `485d56b` | No license for the whole project found, only notices for parts | Not included. Only the optional old reader of GTA 5 files uses it (`RCB_READER=old`). The built-in reader is the default. | Unclear: do not pass it on. |
| PySide6 / Qt, NumPy, Pillow, PyOpenGL, mmh3, zstandard, zopfli | `requirements.txt` | Qt: LGPL-3.0 or GPL-3.0; the others: permissive, according to Vehicle Forge's notes | Installed with pip, not included | Only matters when they are packed into a setup program |

Vise Forge's own notes say that the source of the list of native functions (`vise_natives.hpp`) is not fully cleared for passing on. It is not included here; `SETUP.md` takes it from VISE.

## Not checked

- `plugin/scarlett_runtime.cpp` names two more sources as MIT: "ACDevkit/ViceHook" and "joeplenty/menyoo-dx12". Their license texts were not on this PC.
- `plugin/kept.inc` and `plugin/probe.cpp` say that data formats were checked against PandaMart v8 (MIT, Copyright (c) 2026 Leering). Whether code was taken over was not looked into.

## Names and rights

Grand Theft Auto and all game content belong to their owners. Car makes and models are trademarks of their makers. Neither is included, and this project has no connection to them. Car models belong to the people who made them.

License of our own code: GPL-3.0 (`LICENSE`), because it is built on and together with GPL-3.0 projects. Files marked MIT above keep their own notices.
