"""guide.py: the words of the guide: the steps to the first car, and what to do when something is wrong. No window code (guidepage.py shows it).
A step is done when the launcher sees that it is done (done()), only the two steps in the game are ticked by the player."""
from pathlib import Path
from ui import memory, remember
PICTURES = Path(__file__).parent/"guide"
# (id, name in the list, title, sentences, picture)
STEPS = [("setup", "Where you play", "Choose where you play", "The launcher needs to know which program starts your GTA 6: LMB, Tequila or CNF (another one is possible, as an experiment). It finds the game folder through it, then reads your own game once. That takes a few minutes, and your game files stay as they are.", "setup"),
         ("file", "Get a car file", "Get a car file", "You need a car made for GTA 5 or FiveM (.zip, .rar, .7z, .rpf or .yft). A normal road car with four wheels is the best first try. On LibertyCity press \"Download\" and take the \"Archive\"; the launcher adds it by itself when the download is finished.", "file"),
         ("add", "Add the car", "Add the car", "Choose your car file, give the car a name and pick its GTA 6 car. In the game you find your car in the mod shop of that GTA 6 car. You can also drop the file on the window.", "add"),
         ("check", "Check the car", "Check what the launcher found", "The launcher finds doors, lamps, colors and wheels by itself. Look at each page once: what it is not sure about is written there, and everything can be changed.", "check"),
         ("build", "Build it", "Build it and put it into the game", "Close GTA 6, open the page Build and press the yellow button at the bottom. It builds the car and puts it into the game, in a few minutes.", "build"),
         ("find", "Find it in the game", "Find your car in the game", "", ""),
         ("shop", "Colors and more", "Colors, lamps and liveries", "Drive out of the shop once, so the new body is on, then drive in again. Pro Builds now has more pages for your car: colors, lamps, liveries, logos and more, as far as the car has them.", "")]
TICKS = {"file": "I have a car file", "find": "I found my car", "shop": "I have seen them"}      # what the player says, the launcher can't see it
WAY = {"find": ["Start GTA 6", "Get into the {car}", "Car mod shop", "Pro Builds", "Variants", "Buy your car", "Drive out"], "shop": ["Drive in again", "Pro Builds", "Choose a page", "Buy", "Drive out: now it is saved"]}
MORE = {"find": "If the shop does not let the car in because of a tracker, register it at a Pay 'n' Spray first.", "shop": "To go back to the GTA 6 car, buy the row \"Original …\" under Variants."}

# (id, question, [sentences], [(button, what to do)]): what to do = a word that guidepage.Guide.do() knows
HELP = [("missing", "My car is not in the mod shop", ["Your car is a variant of one GTA 6 car. Get into exactly that car, then look under Pro Builds, Variants. The page \"GTA 6 cars\" shows which one it is.", "It has to say \"In the game\" under \"My cars\". If not, open the car and build it.", "Start the game with the program that is chosen under \"Where I play\". The cars are only in that one."], [("Show the lists of the GTA 6 cars", "lists"), ("Where I play", "setup")]),
        ("black", "Black screen when the game starts", ["Most often the program that starts your game was updated, and your save has a registered car with one of our bodies. Without the cars the game waits for it forever.", "Close the game and open \"Where I play\". It says whether the new version works with the cars. When the update took them out, \"Put my cars in again\" is there too.", "The first start after a build can take longer than usual. Wait two minutes before you close it."], [("Where I play", "setup"), ("Report a bug", "bug")]),
        ("update", "LMB, Tequila or CNF was updated", ["The launcher looks at the version again by itself. At the bottom, beside the yellow button, and under \"Where I play\" you see: tested, looks good but not tested, or not sure. If the update took the cars out, \"Put my cars in again\" is there too.", "Before an update: buy \"Original …\" for every registered car that wears one of our bodies, let the game save, and make a backup of your saves."], [("Where I play", "setup")]),
        ("colors", "My colors are not saved", ["What you buy is saved when the car leaves the shop. Drive out before you close the game.", "Colors, lamps and liveries count for all cars of the same model, not only for yours."], []),
        ("wrong", "The car looks wrong", ["Wheels too big, too small or in the wrong place: page Wheels. Doors, lamps, windows or seats: page Parts, switch to \"Manual\" and click the right part. Wrong color: page Colors.", "Then build it again with the game closed.", "A grey, very simple car in the game also needs a new build. Is it still wrong? Try another file of the same car: some models have faults of their own."], [("Open Wheels", "wheels"), ("Open Parts", "parts"), ("Open Colors", "colors")]),
        ("out", "I want to take a car out again", ["First buy \"Original …\" for each registered car that wears this body, drive out and let the game save. Then close the game.", "Choose the car under \"My cars\" and press \"Take out of the game\". Its files stay here, so you can put it back later."], [("My cars", "home")]),
        ("file", "My car file is refused", ["Locked files can't be opened: only their maker can give you an open one. Paint jobs and textures (.ytd) are no cars, and motorbikes, boats and planes don't work.", "Some .rar files need WinRAR. Or unpack the file yourself and add the .yft or the dlc.rpf."], [("Get cars from LibertyCity", "cars")]),
        ("crash", "The game or the launcher crashes", ["Close other large programs first: the game needs up to 20 GB of memory with everything open.", "Take out the car you added last and try again. If it still crashes, please send a report: the launcher fills in what helps and takes private things out. You see the whole text before anything leaves this PC."], [("Report a bug", "bug")])]

def state():
    """what is kept between two starts: {"state": "on" | "later" | "off" | "done", "at": step, "ticks": [ids], "size": car}. Missing = the guide was never open"""
    return dict(memory().get("guide") or {})
def keep(**kw): remember("guide", {**state(), **kw})

def done(f):
    """[True or False for each step]. f: what the window knows, see guidepage.Guide.facts()"""
    t = set(state().get("ticks", [])); inside = bool(f["inside"]); return [f["ready"], f["cars"] > 0 or "file" in t, f["cars"] > 0, inside or bool(f["looked"]) and all(f["looked"].values()), inside, "find" in t, "shop" in t]
