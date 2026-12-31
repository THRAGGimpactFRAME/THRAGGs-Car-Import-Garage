# What the launcher does

**THRAGG's Car Import Garage** has a Windows program, the launcher. It turns a GTA 5 or FiveM car file into a car for GTA VI, shows it in 3D, lets you change it, builds it and puts it into the game. Step by step: [GUIDE-FIRST-CAR.md](GUIDE-FIRST-CAR.md).

**Status: early alpha.** It was used on one PC only.

![The start page](images/10-launcher-my-cars.jpg)

The cars in the pictures are models by other authors. They are not part of this project.

## Updates

The version number stands at the top left, under the name. **Check for updates** at the bottom left asks GitHub for a newer release.

- The launcher itself goes online only when you press this button. It asks GitHub alone and sends nothing about your PC or your cars.
- It downloads the setup program of the release and compares its SHA-256 with the list of the release. A file that is damaged or was changed is not used.
- Then the launcher closes, is updated and opens again by itself. Your cars and settings stay.
- It works for the setup version and the portable version. A copy that you built from the source opens the download page instead.

## Files it reads

| File | What happens |
|---|---|
| `.yft` | A GTA 5 car model |
| `.rpf` | A GTA 5 archive with a car in it |
| `.zip`, `.rar`, `.7z` | A download with one of these files in it. Some `.rar` files need WinRAR on the PC. |
| `.gta6car` | A car that somebody shared from this launcher |
| `.png`, `.jpg`, `.webp`, `.bmp` | Pictures for liveries and logos |

- Files larger than 3 GB are refused.
- When Windows Defender is there, it checks the file first.
- When a file can't be used, a plain sentence says why: a locked file, only scripts, only textures, or a plain 3D model (`.fbx`, `.obj`, `.glb` and others).

Ways to add a file: the button "Add a car file", drop it on the window, Ctrl+O, or copy it in Explorer and press Ctrl+V.

**Get cars from LibertyCity:** opens the GTA 5 cars of LibertyCity.net in your own browser. Choose a car there, press Download and take the "Archive". The launcher waits for the file and adds it by itself.

- It looks at the names in your download folder, only after you pressed the button, and until "Stop waiting" or one hour without a new file.
- A car file from another site works too. Then the launcher asks before it adds the file.
- If your browser saves somewhere else, drop the file on the window.
- The launcher doesn't download anything from LibertyCity itself. Their rules allow only downloads that you start yourself.

## The two lists

| Page | What it shows |
|---|---|
| My cars | The cars you added, each with its state, and "Removed cars" |
| GTA 6 cars | The cars of the game in lists (sedans, SUVs, sports cars and so on), with the Variants list of each one. You can add a model to a car there, or move a model to another car. |

Cars that can't take a model are grey, with the reason. "What can I take out?" helps when the game has no free places left.

## The pages of a car

### Overview

The state of the car and what to do next.

### Identity

Name, brand, year, the GTA VI car it belongs to, and the body type:

| Setting | What you can say |
|---|---|
| Doors | 2 or 4 |
| Rear doors open | The normal way or backwards |
| Sunroof | Whether it opens |
| Roof | Fixed, convertible, or off |

"Share this car" and "Remove this car" are here too.

### Colors

Click a part of the car, then choose what happens with it: it follows the body color, it gets a fixed color of its own, it is taken off, or it glows. The launcher can also look for the car's own logos, so that the shop can color them.

### Parts

The launcher searches the car for its parts, in these groups: openings, glass, lamps, inside, colors, outside, body kit.

- **Auto** keeps what was found. **Manual** lets you choose the part on the car with click, frame or brush, left and right at once if you like.
- "Auto-select everything" sets all parts at once.
- "Show all parts in color" gives each part its own color.
- **Optional parts**: parts that GTA 5 could switch on and off. You choose the ones the car should have.
- **Engine**: the file's own engine, none, or another one fitted under the hood. The library of other engines is not in this source copy, see [SETUP.md](../SETUP.md#tables-from-the-game).
- **Laser**: its settings can be put into the game without a new build.

### Wheels

Rims from the model or from the game. Size, width, and how far the wheels stand out, front and rear. "Fit to the body again" measures the model once more. Tires, brakes and calipers are always the game's own.

When the rims can't be taken out of the model cleanly, the car gets rims of the game.

### Liveries

Put your own pictures on the car. A picture can go on both sides, also as a mirrored copy. Mark up to five color areas in it (main, outline, three alternates); the mod shop can then recolor them. A picture can also be a brand logo that takes the place of the car's own badge. Each one has a name for the mod shop.

### Model parts

Choose pieces or single triangles and say which part they belong to. Tools: click, box, lasso, brush, grow, shrink, everything connected, same material, other side, hide. Use it when a door takes too much or too little with it.

### Structure

A list of all parts, and what hangs on what. Put a mirror, a lamp or a plate on another part with one click.

![Parts of a car, opened and in color](images/11-launcher-doors-and-parts.jpg)

### Pivots

Where the hinge of each moving part is: place, axis, angle and slide. It can be copied to the other side.

### Skeleton

The joints of the car in the game. Yellow ones can be moved, up to 1.2 m.

### Collisions

The shape that hits walls and other cars. It is fitted to the body. You can make it higher, longer or wider, or use the game's own.

### Materials

Start color and finish of each color area. The full lists of paints and finishes come from your own game. This copy has short stand-ins.

### Curated Liveries

Make a design out of parts: racing stripes, side stripe, checkers, flames, paint splash, speed fade, shape, start number, text, your own picture. A design has up to four colors and an outline.

- Nine ready designs to start from
- "Keep for other cars" and "My designs"
- Save and open as a `.json` file, to give it to somebody else

Each design becomes a row on the page "Curated Liveries" in the mod shop.

![Making a livery](images/12-launcher-livery-maker.jpg)

### Handling

How the car drives: engine and gearbox, gears, brakes and steering, grip and mass, suspension. Start from the numbers of a GTA VI car and compare with it. The rating is an estimate. Numbers whose effect has not been shown in the game are marked "Effect not proven".

### Destruction

How much the car takes: no damage, as the game, or double, for body and engine. Doors, hood and trunk that stay on. Wheels that can't come off, tires that can't burst, lamps that can't break. It works for the car you sit in.

### Audio

Which GTA VI car this car sounds like, sorted by kind of engine. The preview is made by the launcher; it is not the game's recording.

### Lights

Which piece is which lamp. Try them at night: all on, braking, reversing, turning. Headlight color, brightness (25 to 300 %), one headlight off, dark lamps, laser and its beam.

### Cockpit

Where driver and passenger sit, where the steering wheel is, and how people sit. It has a view from the driver's seat.

### Drive

Drive the car on a test area inside the launcher.

| Keys | |
|---|---|
| W A S D or arrow keys | Gas, brake, steer |
| Space | Handbrake |
| C | Next camera: behind, hood, driver's seat, wheel, free |
| L, N, H | Lamps, day or night, horn |
| F, G, T | Doors, hood, trunk |
| R, M, Esc | Back to the start, sound, stop |

A gamepad works too. The drive is a simple model of its own, not the game.

![The test drive](images/13-launcher-test-drive.jpg)

### Tests

What to look at before a build.

### Build

Builds the car and puts it into the game, or takes it out. GTA VI has to be closed. A build can be stopped until the files go into the game.

### Logs

What happened at the last builds, in plain words, with the technical text.

## Tools on every page

| Tool | How |
|---|---|
| Undo and redo | Ctrl+Z, and Ctrl+Y or Ctrl+Shift+Z. Kept for each car until you close the window. |
| Search | Ctrl+K |
| Search my cars | Ctrl+F |
| GTA 6 cars | Ctrl+G |
| Page before and after | Ctrl+Page up, Ctrl+Page down |
| Views | Whole car, left, right, front, back, top, below, inside (keys 1 to 8) |
| Open, Steer | Sliders that open the parts and turn the wheels in the picture |
| Lights (N), Wireframe, Original (B), Color | Night view, edges, the car as it came, body color of the preview |
| Full screen | F11 |

Every change is saved by itself after a moment.

## Sharing a car

"Share this car" writes one file with the ending `.gta6car`, 400 MB at most. The other person adds it like any car file and builds it.

- It has fields for the title, the author of the model and its license.
- The launcher reads such a file as data only. Nothing in it is run.
- It works only for cars that were added with the launcher.
- **Only share a car when the person who made the model allows it.**

## Removing a car

"Remove this car" moves it to "Removed cars". You can bring it back for 14 days, then it is gone. "Take out of the game" is something else: your files stay in the launcher.

## First setup

The window "Set up" opens by itself. You choose the LMB folder. Then the launcher reads what it needs from your own game, once. Your game files are not changed and nothing is sent anywhere.

The launcher knows only LMB. For Tequila see [SETUP.md, part 7](../SETUP.md#7-tequila-optional).

## Installer

`tools/installer/` packs the launcher into one setup program with an uninstaller. It also makes the portable zip. Finished files are under [Releases](https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/releases). They were tested on the author's PC only, not on a PC without Python.

## What it can't do

- Only cars. No motorcycles, boats or planes.
- A car with more than four wheels gets only a front and a rear axle.
- Locked (encrypted) car files are refused.
- In a right-hand drive car the driver still sits on the left.
- At most 100 of your models can be in the game at once.
- It needs a processor with AVX2, and a normal folder, not a cloud folder.

Something fails? See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
