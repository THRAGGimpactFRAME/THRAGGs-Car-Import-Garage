# Guide: your first car

**THRAGG's Car Import Garage**, from a GTA 5 car file to driving it in GTA VI. First get the launcher: the setup program or the portable zip from [Releases](https://github.com/THRAGGimpactFRAME/THRAGGs-Car-Import-Garage/releases), or build it yourself with [SETUP.md](../SETUP.md).

**This is an early alpha.** Make a backup of your runner's folder and your saves before you start. The page **Guide** in the launcher shows the same steps.

## What you need

- GTA VI 1.0.2.1 and one of these, with VISE: LMB 0.9.1, Tequila 1.1.0 (see step 7) or CNF 2.0.
- A car file for GTA 5 or FiveM (see [Where to get car files](#where-to-get-car-files)): `.yft`, or an `.rpf`, `.zip`, `.rar` or `.7z` with one in it. It must not be locked.
- **Permission to use the model.** Most free models have an author and terms. Read them.
- Free disk space: 2 GB for a build. The first car also needs about 8 GB on the disk with your runner, because a changed copy of the game's start file is made there.
- GTA VI closed while you build.

A normal road car with four wheels is the best first try.

## Where to get car files

You can use modded car models made for GTA 5. One place with many of them is **[LibertyCity.net, GTA 5 vehicles](https://libertycity.net/files/gta-5/vehicles/)**.

1. Press **Get cars from LibertyCity** on the start page of the launcher (from version 0.1.1), or open the section [Cars](https://libertycity.net/files/gta-5/vehicles/cars/) yourself. Choose a car.
2. Look at **Files inside** on its page. There should be a `.yft` or a `dlc.rpf`. Pages with only `.ytd` files are paint jobs or textures, not cars.
3. Read the description: who made the model, and what the author allows.
4. Press **Download** and choose **Archive**, not "Auto-install". Auto-install is meant for GTA 5. The launcher needs the archive itself.
5. When the download is finished, the launcher adds the file by itself. You don't have to unpack it. If nothing happens, drop the `.zip`, `.rar` or `.7z` on the launcher window, as in step 2 below.

"Replace" and "Add-On" files can both be used. Motorbikes, boats, planes and trailers can't.

Not every model works: some are locked, and some have parts that need fixing by hand. The launcher tells you when it can't use a file, and it refuses downloads with a program in them.

This project has nothing to do with LibertyCity.net and doesn't check the files there. The models belong to their authors: please give credit, and don't share a converted car without the author's permission.

## 1. Start the launcher

1. Start "THRAGG's Car Import Garage" (portable version: `THRAGGs Car Import Garage.exe`, built from the source: `Car Launcher.cmd`).
2. The first time, "Set up" opens. Choose the program you play with. If it is not in the list, press "Choose another folder…". The launcher says whether your version fits.
3. Confirm that this is your own copy of the game, and press "Set up". The launcher reads your game once. This takes a few minutes.

## 2. Add the car file

1. Press **Add a car file**, or drop the file on the window.
2. Give the car a name.
3. Choose the GTA VI car it belongs to. In the game you find your car in the mod shop **of that car**. It also gets that car's engine sound.

![The start page](images/launcher-my-cars.jpg)

## 3. Look at the parts

1. Open **Parts**.
2. Press **Show all parts in color**. A wrong part stands out.
3. If a part is wrong, press **Manual** and choose the right one on the car.
4. Pull the slider **Open** below the picture. Do doors, hood and trunk open where they should?

Take most care with doors, lamps and windows.

![Parts in color](images/launcher-parts.jpg)

## 4. Colors and wheels

1. Open **Colors**. The paint should follow the body color. If not, click it and change it.
2. Click parts you don't want and remove them.
3. Open **Wheels**. Choose the rims of the model or rims of the game. Look at the car from the side and from the front. The wheels should stand in the middle of their arches.

For a first car, leave everything else as it is.

## 5. Check and build

1. Look at **Size**: cars are built in their real size. Then open **Tests** and look at what is unsure.
2. Close GTA VI.
3. Open **Build** and press **Build and put into the game**.

On the author's PC one car took about two and a half to three minutes. If it fails, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md#in-the-launcher).

## 6. Drive it

1. Start the game as always, with the program you chose under "Where I play".
2. Get the GTA VI car you chose in step 2.
3. Drive it into a car mod shop. If the shop refuses it because of a tracker, register it at a Pay 'n' Spray first.
4. Open **Pro Builds**, then **Variants**, and buy your car.
5. Drive out. Outside, the car changes to your model.

More about the shop: [GUIDE-MOD-SHOP.md](GUIDE-MOD-SHOP.md).

Then look at these things:

- Do all four wheels stand right, also when you steer?
- Do the doors, the hood and the trunk open and close?
- Do headlights, brake lamps and turn signals light up?
- Does the driver sit right?

Something wrong? Close the game, correct it in the launcher and build again.

## 7. Tequila

Tequila 1.1.0 was played with an engine that is built from its source with our patch. The steps are in [SETUP.md, part 7](../SETUP.md#7-tequila-optional). With Tequila's own engine the launcher uses a small start-up file instead (`car_host.dll`); that way was not played on Tequila yet.

## Take the car out again

First buy "Original ..." for each registered car that wears this body, and let the game save. Then close the game and choose **Take out of the game** in the launcher. Your files stay, so you can put the car back later.
