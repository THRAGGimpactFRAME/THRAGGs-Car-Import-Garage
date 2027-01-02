# Guide: your cars in the mod shop

This guide belongs to **THRAGG's Car Import Garage**. You have built a car and put it into the game. If not, start with [GUIDE-FIRST-CAR.md](GUIDE-FIRST-CAR.md). All pages and their choices are listed in [FEATURES-GAME.md](FEATURES-GAME.md#mod-shop-pages).

## 1. Drive the right car into a shop

Your model is a variant of one GTA VI car. You chose that car in the launcher.

1. Get into that GTA VI car.
2. Drive it into a car mod shop.
3. Open **Pro Builds**.
4. Open **Variants**.

If the page "Variants" is missing, you probably sit in another car. In the launcher, the page "GTA 6 cars" shows which car your model belongs to.

The mod shops refuse cars that carry a standard tracker. If that happens, register the car at a Pay 'n' Spray first.

## 2. Change the body

1. Go through the rows. Each one is shown in place of your car while you look at it. This needs some free memory; without it you see no preview, but buying works.
2. Buy the row you want.
3. **Drive out.** The car gets the new body outside, about a second later.

Good to know:

- The car changes only when it stands still.
- Bodies without rear doors have two seats. Whoever sits in the back then gets out first.
- A new body comes in the color of its model. After that you can paint it as you like.
- To go back, buy the row "Original ...".

![Choosing a variant](images/05-mod-shop-variants.jpg)

## 3. Colors, lamps, liveries and rims

After you have driven out with the new body, drive in again. The shop now shows the pages of the new car.

- You see each row on the car while you look at it.
- What you bought is saved when the car **leaves** the shop. If you close the game inside, that visit is lost.
- Most choices count for **every car of this kind**, not only for yours. This is written on the page.
- A curated livery sets several color pages at once. You can change these colors afterwards.
- "Rim Color" colors the model's own rims. It does nothing while a rim of the game is on.
- "Laser Eye" shows only while the high beam is on.

### Height, wheels and power

The pages "Ride Height", "Wheel Tilt", "Track Width", "Engine Power", "Top Speed", "Tire Grip" and those for damage count for **your registered car alone**. On a car that is not registered they count for its kind. All choices are in [FEATURES-GAME.md](FEATURES-GAME.md#setup).

## 4. Prices, "Applied" and "Not owned"

| Word | Meaning |
|---|---|
| Applied | The car has this now |
| Not owned | Everything else, also things you bought before |

There is no third word. Going back to an earlier choice costs money again, as with the game's own parts.

The rows borrow places from real parts of the game, so they have the price of those parts. In the tests, color rows cost $75 to $90. The plugin sets no prices of its own.

"Applied" can be missing on a page when its parts have different colors, for example seven grille openings in three colors.

## Registered cars

### Register a car

1. Drive the GTA VI car to a **Pay 'n' Spray**. Choose Services, then Register. You need a free place in your storage.
2. Drive it to a mod shop and buy a variant.

If the shop lets the car in, you can also buy the body first and register it afterwards.

### What is kept

- The car stays the same registered car. No second one appears.
- Body, parts, plate text and plate design are kept.
- After a restart, or when the car is delivered to you, it comes back with its body.
- Colors, liveries and lamps are kept for the kind of car.

### What to keep in mind

- **Before you update your runner or take the mod out, buy "Original ..." for your registered cars and let the game save.** On Tequila, a save with such a car makes the game hang with a black screen when our engine is missing. See [TROUBLESHOOTING.md](TROUBLESHOOTING.md#black-screen-after-an-update-of-the-runner).
- Don't delete the files `modded_bodies_*.txt` beside the plugin. They hold your choices and the bodies of your registered cars.
- After a change of the body, the game may show its hint about unregistered cars for a few seconds. The car stays registered.
- The shop needs some seconds longer to open for a registered car.
- Intakes: for a registered car the shop sells those of its GTA VI car. The car shows one that fits our engine bay and stands for the same step.

## Rear doors and roof

Rear doors open as on the game's own four-door cars. Only on a car built with an earlier version you hold "enter vehicle" next to the door. At the wheel: hold the button for the vehicle roof. F6 is the spare key.
