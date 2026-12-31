"""audiodata.py: the sound of a car. launcher.json: "audio": {"car": "<name of a car of the game>"} = this car sounds like that one. No key: like its GTA 6 car (the plugin's usual way).
Into the game through one list line, sound|<model hash>|<hash of the car of the game> (plugin/engine_sound.hpp). The game keeps a car's sound settings under its model's name, so engine,
horn and the car's other sounds come together. No window code here."""

# Engine kinds, in the order of the page. The game names no engine layout anywhere we can read: the sorting is by the real car that each car of the game looks like.
KINDS = [("v8", "V8"), ("v6", "V6"), ("i6", "Inline six"), ("i4", "Four or five cylinders"), ("flat", "Flat engine (boxer)"), ("v10", "V10"), ("v12", "V12 and W16"),
         ("electric", "Electric"), ("truck", "Big diesel (trucks, buses, machines)"), ("bike", "Motorcycles and quads"), ("other", "Not sorted")]
_BY = dict(
    v8="aleutian ambulance astron baller2 baller8 bison bison1800 bison3800 bison4 bison900 bobcatxl bogan brigade buccaneer buffalo buffalo6 burrito carbonizzare cavalcade3 chino coquette coquette2 coquette4 "
       "declasse500 devanity deviant dominator dominator7 dominator9 dominatorbuggy dominatorclassic dorado dubsta emerus emperor furia ganado gauntlet4 gauntlet5 granger granger3600lx gresleyxt guardiantx2 hermes hustler impaler5 impaler6 "
       "italirsx jubilee jugular lowline mambagt manana marshall montagne montagnepu montagnexl parkland patriot3 phoenix picador rancher reblagts reclaimer reclaimerclassic riata riataclassic ridgway ruiner rumpo sandking_4dr sandkingxt "
       "schafters schutzen shuttle slamvan stallion stanier stanier55 stanierg2 sungrazer toros transgressor trotter tulip tulip2 vamos vectre vigero3 vstr walton woodland xls yosemite yosemite1500 youga2 yougaxl arcturus lasso grouse",
    v6="caracara4x4 drafter fr36 intruder kamacho landstalker2 meritlx mesa minivan primo speedo willard pmp700",
    i6="crawler cypher elegy hellion zion2",
    i4="asterope2 blista2 chavosxs contender feroci futo penumbra penumbraff rebel sentinelclassic2 sugoi sultan tailgater2 wymankitcar akane",
    flat="bandito bfinjection4 comet7 cometretro growler",
    v10="banshee tempesta",
    v12="cheetah2 infernus2 paragon schafter3 thrax windsor2 zorrusso",
    electric="airtug caddy caddy2 forklift mobilityscooter neon raiden vivanite",
    truck="airbus ambulance2 apc benson biff boxville bulldozer bus2 coach crane digger dump firetruk2 furrowtc2350 hauler journey mb210 mule packer phantom3 rentalbus rhino riot ripley rubble stockade taco tiptruck towtruck tractor2 wastelander",
    bike="eboost lectro")
_KIND = {m: k for k, v in _BY.items() for m in v.split()}


def kind_of(car):
    """car = an entry of gamecars.cars(). Motorbikes and quads are one kind, but an electric one stays electric"""
    k = _KIND.get(car["model"])
    if car["kind"] != "CAR": return "electric" if car["model"] in ("eboost", "mobilityscooter") else "bike"
    return k if k and k != "bike" else "other"


def chosen(doc):
    """the car of the game whose sound this car takes (an entry of gamecars.cars()), or None = its GTA 6 car's"""
    name = ((doc or {}).get("audio") or {}).get("car")
    if not name: return None
    import gamecars
    return next((c for c in gamecars.cars() if c["model"] == name), None)


def lines(car, doc, hash, folder=None):
    """the list line of the chosen sound; nothing when none is chosen (or a name the game does not have)"""
    c = chosen(doc)
    if not c: return []
    import steps
    return [f"sound|{h}|{c['hash']}" for h in (hash, steps.WINGS.get(hash)) if h]      # a Trackhawk with the winged logo is a model of its own
