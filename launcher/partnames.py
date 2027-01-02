"""partnames.py: turns the names of a car file's parts into the words every search knows (GTA 5: door_dside_f, window_lf, windscreen_r, bonnet, boot, ...), once, before all searches.
1. Names in other languages and short forms, from one table; only when every word of a name is known and no part of the file has the GTA name already.
2. A name counts only when the place of the part agrees. When it does not, the place wins and the part is marked less sure. When every left/right name of a file is the other way round, the file is swapped as a whole.
In memory only: launcher.json and the parts lists keep the names of the file."""
import re, unicodedata
import numpy as np

def _plain(s): return "".join(c for c in unicodedata.normalize("NFKD", s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")) if not unicodedata.combining(c)).replace("ı", "i").replace("ł", "l")
# word of the launcher -> what others call it (phrases with "_")
TABLE = {
 "door": "door tuer porte portiere puerta portiera porta dver dveri drzwi kapi kapisi дверь двери 门 車門 车门 ドア",
 "window": "window fenster seitenscheibe seitenfenster vitre glace ventana ventanilla finestrino janela okno окно cam pencere 窗 车窗 車窓 窓 ウィンドウ ウインドウ",
 "windscreen": "windscreen windshield frontscheibe windschutzscheibe pare_brise parebrise parabrisas parabrisa para_brisa parabrezza lobovoe lobovoye lobovoe_steklo лобовое лобовое_стекло 挡风玻璃 风挡 フロントガラス",
 "rearscreen": "heckscheibe lunette lunette_arriere luneta luneta_trasera luneta_traseira lunotto vigia 后挡 后挡风玻璃 后风挡 リアガラス",
 "bonnet": "bonnet hood motorhaube haube capot capo cofano kapot капот maska kaput 引擎盖 机盖 发动机盖 ボンネット",
 "boot": "boot trunk tailgate kofferraum heckklappe kofferraumdeckel coffre hayon maletero baul cajuela bagagliaio baule portellone portamalas porta_malas bagazhnik багажник bagaznik bagaj 后备箱 行李箱 尾门 トランク",
 "bumper": "bumper stossstange stossfaenger pare_chocs pare_choc parechocs paragolpes parachoques parachoque paraurti бампер bamper zderzak tampon 保险杠 バンパー",
 "mirror": "mirror spiegel aussenspiegel retroviseur retrovisor espejo specchietto specchio зеркало zerkalo lusterko ayna 后视镜 ミラー サイドミラー",
 "headlight": "headlight headlamp scheinwerfer phare faro farol фара fara reflektor 大灯 前灯 前大灯 ヘッドライト",
 "taillight": "taillight taillamp ruecklicht rueckleuchte heckleuchte feu_arriere piloto fanale fanalino lanterna stop_lampa 尾灯 后灯 テールライト テールランプ",
 "indicator": "indicator blinker clignotant intermitente freccia pisca povorotnik поворотник kierunkowskaz sinyal 转向灯 ウインカー",
 "brakelight": "brakelight brake_light bremslicht feu_stop luz_freno luz_de_freno luce_stop luz_freio stopsignal 刹车灯 ブレーキランプ",
 "reversinglight": "reversinglight reverse_light rueckfahrlicht feu_recul luz_marcha_atras luce_retro luz_de_re 倒车灯 バックランプ",
 "seat": "seat sitz siege asiento sedile banco sidenie sidene сиденье fotel koltuk 座椅 座位 シート",
 "steeringwheel": "steeringwheel steering_wheel lenkrad volant volante руль rul kierownica direksiyon 方向盘 ステアリング ハンドル",
 "dashboard": "dashboard armaturenbrett tableau_de_bord salpicadero tablero cruscotto torpedo konsol 仪表盘 中控台 ダッシュボード",
 "wheel": "wheel rad roue rueda ruota roda koleso колесо kolo tekerlek 车轮 轮子 ホイール タイヤ",
 "handle": "handle griff tuergriff poignee manija manilla maniglia ruchka ручка klamka 把手 门把手 ドアハンドル",
 "left": "left links linke linker linkes gauche izquierdo izquierda izq sinistra sinistro sx esquerda esquerdo esq lev levyi levyy levaya levoe левый левая левое лев lewy lewa lewe sol 左",
 "right": "right rechts rechte rechter rechtes droite droit derecho derecha der dcha destra destro dx direita direito dir prav pravyi pravyy pravaya pravoe правый правая правое прав prawy prawa prawe sag 右",
 "front": "front vorne vorn vorder vordere vorderer avant delantero delantera del anteriore ant dianteiro dianteira pered peredniy perednyaya perednee передний передняя переднее перед przod przedni przednia przednie oenfront 前",
 "rear": "rear back hinten hinter hintere hinterer arriere trasero trasera tras posteriore post traseiro traseira zad zadniy zadnyaya zadnee задний задняя заднее зад tyl tylny tylna tylne arka 后 後 リア",
 "middle": "middle mid mitte centre center centro cen sredniy srodek orta 中",
 "driver": "drv driver fahrer conducteur conductor conducente voditel водитель kierowca sofor 驾驶 主驾",
 "passenger": "pass passenger beifahrer passager pasajero passeggero passazhir пассажир pasazer yolcu 副驾",
 "lf": "lf fl vl avg", "rf": "rf fr vr avd", "lr": "lr rl hl arg", "rr": "rr hr ard",
}
_FILL = set("mesh obj object geo node lod l0 part the de di da du glass glas verre vidrio vidro vetro cristal steklo стекло 玻璃 玻璃体 ガラス".split())
_PHRASE = {tuple(_plain(w).split("_")): k for k, v in TABLE.items() for w in v.split()}
_MOST = max(map(len, _PHRASE))
_CJK = re.compile(r"[぀-ヿ㐀-鿿]+")
_KNOWN = sorted({p[0] for p in _PHRASE if len(p) == 1 and _CJK.match(p[0])} | {f for f in _FILL if _CJK.match(f)}, key=len, reverse=True)
def words(name):
    """the words of a name as the table knows them, or None when one of them is unknown"""
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name).replace("Ön", "oenfront").replace("ön", "oenfront")
    t = []
    for w in re.findall(r"[^\W\d_]+", _plain(s)):
        if _CJK.search(w):                                   # no spaces there: the longest known word first
            while w:
                k = next((k for k in _KNOWN if w.startswith(k)), None)
                if not k: return None
                t.append(k); w = w[len(k):]
        else: t.append(w)
    out, i = [], 0
    while i < len(t):
        for n in range(min(_MOST, len(t)-i), 0, -1):
            k = _PHRASE.get(tuple(t[i:i+n]))
            if k: out.append(k); i += n; break
        else:
            if t[i] in _FILL: i += 1
            elif t[i] in ("f", "r", "l", "m"): out.append(t[i]); i += 1
            else: return None
    return out
_PARTS = ("steeringwheel", "windscreen", "rearscreen", "bonnet", "boot", "bumper", "mirror", "headlight", "taillight", "indicator", "brakelight", "reversinglight", "handle", "door", "window", "seat", "dashboard", "wheel")

def gta(name):
    """the GTA 5 name of a part called like this, or None"""
    w = words(name)
    if not w: return None
    part = [p for p in _PARTS if p in w]
    if len(part) == 2 and "door" in part and ("handle" in part or "window" in part): part.remove("door")
    elif len(part) == 2 and "window" in part and ("windscreen" in part or "rearscreen" in part): part.remove("window")
    if len(part) != 1: return None
    p = part[0]; side = end = None
    for x in w:
        if x in ("lf", "rf", "lr", "rr"): side, end = x[0], x[1]
        elif x in ("left", "driver", "l"): side = "l"
        elif x in ("right", "passenger"): side = "r"
        elif x in ("front", "f"): end = "f"
        elif x == "rear": end = "r"
        elif x == "middle": end = end or "m"
        elif x == "m": end = end or "m"
        elif x == "r":
            if p in ("windscreen", "window", "bumper") or side or p in ("door", "seat", "handle") and any(q in ("left", "right", "driver", "passenger") for q in w): end = "r"
            else: side = "r"
    d = {"l": "dside", "r": "pside"}
    if p in ("bonnet", "boot", "steeringwheel", "dashboard"): return p
    if p == "windscreen": return "windscreen_r" if end == "r" else p
    if p == "rearscreen": return "windscreen_r"
    if p == "window" and not side: return "windscreen_r" if end == "r" else "windscreen" if end == "f" else None
    if p == "bumper": return f"bumper_{end}" if end in ("f", "r") else None
    if p == "brakelight" and not side and end == "m": return "brakelight_m"
    if not side: return None
    if p in ("door", "seat", "handle"): return f"{p}_{d[side]}_{'r' if end == 'r' else 'f'}"
    if p == "window": return f"window_{side}{end if end in ('r', 'm') else 'f'}"
    if p == "wheel": return f"wheel_{side}{'r' if end == 'r' else 'f'}" if end in ("f", "r") else None
    if p == "indicator": return f"indicator_{side}{end if end in ('f', 'r') else 'f'}"
    return f"{p}_{side}"

# ---------- left and right, front and rear in a GTA name ----------
_SIDE = [(re.compile(r"(?<=_)(dside|pside)(?=_|$)"), {"dside": "pside", "pside": "dside"}), (re.compile(r"(?<=^window_)(l|r)(?=[frm]$)"), {"l": "r", "r": "l"}), (re.compile(r"(?<=^indicator_)(l|r)(?=[fr]$)"), {"l": "r", "r": "l"}),
         (re.compile(r"(?<=^mirror_)(l|r)(?=$)|(?<=^headlight_)(l|r)(?=$)|(?<=^taillight_)(l|r)(?=$)|(?<=^brakelight_)(l|r)(?=$)|(?<=^reversinglight_)(l|r)(?=$)"), {"l": "r", "r": "l"})]
def side_of(n):
    """("l" or "r", the name of the other side) or (None, None)"""
    for rx, swap in _SIDE:
        m = rx.search(n)
        if m: return {"dside": "l", "pside": "r"}.get(m[0], m[0]), n[:m.start()]+swap[m[0]]+n[m.end():]
    return None, None
_CHECKED = re.compile(r"^(door_[dp]side_[fr]|window_[lr][frm]|windscreen(_r)?|bonnet|boot|bumper_[fr]|mirror_[lr]|headlight_[lr]|taillight_[lr]|indicator_[lr][fr]|brakelight_[lr]|reversinglight_[lr]|seat_[dp]side_[fr]|handle_[dp]side_[fr]|steeringwheel)$")

def apply(f, keep=()):
    """renames the nodes of the open file f (edits.Glb); keep: names that stay as they are (left out parts, wheels of import.vehicle).
    Sets f.renamed = {node number: new name}, f.doubted and f.doubted_file = names taken against what they said, f.swapped"""
    nodes = f.g["nodes"]; names = [x.get("name") or "" for x in nodes]; low = [n.lower().strip() for n in names]; have = set(low); keep = set(keep)
    new = {}
    for i, n in enumerate(low):
        if names[i] in keep or _CHECKED.match(n) or re.match(r"(wheel|hub|suspension|brake)_?[lr][fmr]\b", n) or "__" in n: continue
        g = gta(names[i])
        if g and g != n and g not in have: new[i] = g
    taken = {}
    for i, g in list(new.items()):                           # one name for one part: the second keeps its own after a number
        taken[g] = taken.get(g, 0)+1
        if taken[g] > 1: new[i] = f"{g}_{taken[g]}"
    now = [new.get(i, n) for i, n in enumerate(low)]
    # ---------- does the place agree ----------
    want = [i for i, n in enumerate(now) if _CHECKED.match(n) and names[i] not in keep]
    doubted = set(); bad = set(); swapped = False
    if want:
        box = {}; number = {id(x): i for i, x in enumerate(nodes)}
        for x, m, wheel in f.walk():
            if "mesh" not in x or wheel or (x.get("name") or "") in keep: continue
            for q in f.g["meshes"][x["mesh"]]["primitives"]:
                p = f.points(q, m)
                if not len(p): continue
                a, b = p.min(0), p.max(0); k = number[id(x)]; c = box.get(k); box[k] = (a, b) if c is None else (np.minimum(c[0], a), np.maximum(c[1], b))
        if box:
            lo = np.min([a for a, _ in box.values()], 0); hi = np.max([b for _, b in box.values()], 0); size = np.maximum(hi-lo, 1e-6); mid = (lo+hi)/2
            def whole(i):
                """box of a node with all that hangs on it"""
                got = [box[i]] if i in box else []
                for c in nodes[i].get("children", []):
                    b = whole(c)
                    if b is not None: got.append(b)
                return (np.min([a for a, _ in got], 0), np.max([b for _, b in got], 0)) if got else None
            at = {i: whole(i) for i in want}; at = {i: b for i, b in at.items() if b is not None}
            X = {i: float((a[0]+b[0])/2-mid[0])/(size[0]/2) for i, (a, b) in at.items()}; Y = {i: float((a[1]+b[1])/2-lo[1])/size[1] for i, (a, b) in at.items()}; Z = {i: float((a[2]+b[2])/2-mid[2])/(size[2]/2) for i, (a, b) in at.items()}; W = {i: float(b[0]-a[0])/size[0] for i, (a, b) in at.items()}
            wrong, right = [], []
            for i in at:
                s, _ = side_of(now[i])
                if s and not now[i].startswith("indicator_") and abs(X[i]) > .3 and W[i] < .55: (wrong if (X[i] > 0) == (s == "l") else right).append(i)
            swapped = len(wrong) >= 3 and len(wrong) > 4*len(right)
            def rename(i, to, doubt=True):
                new[i] = to; now[i] = to
                if doubt: doubted.add(to); bad.add(i)
            if swapped:
                for i in want:
                    s, other = side_of(now[i])
                    if s and i not in right: rename(i, other, False)
                    elif s: doubted.add(now[i]); bad.add(i)
            else:
                for i in wrong:
                    _, other = side_of(now[i]); there = [k for k in want if now[k] == other]
                    rename(i, other if not there or any(k in wrong for k in there) else f"part_x{i}")
            by = {}
            for i in at: by.setdefault(now[i], i)
            # front and rear: the pair, each at its end
            for front, rear, least in (("door_dside_f", "door_dside_r", .1), ("door_pside_f", "door_pside_r", .1), ("window_lf", "window_lr", .1), ("window_rf", "window_rr", .1), ("seat_dside_f", "seat_dside_r", .1), ("seat_pside_f", "seat_pside_r", .1),
                                       ("windscreen", "windscreen_r", 0.), ("bumper_f", "bumper_r", 0.), ("bonnet", "boot", 0.)):
                a, b = by.get(front), by.get(rear)
                if a is not None and b is not None:
                    if Z[a]-Z[b] > least: rename(a, rear); rename(b, front)
                elif front in ("windscreen", "bumper_f"):      # alone at the wrong end; a lid there is left to the search for lids
                    if a is not None and Z[a] > .25: rename(a, rear)
                    if b is not None and Z[b] < -.25: rename(b, front)
            # height, inside and outside
            for i in list(at):
                n = now[i]; x, y, z = abs(X[i]), Y[i], Z[i]
                off = (y < .45 if re.match(r"window_|windscreen", n) else y < .35 or x < .6 if n.startswith("mirror_") else x > .85 or y > .85 or abs(z) > .7 if n.startswith("seat_") or n == "steeringwheel" else y > .75 if n.startswith("bumper_") else False)
                if off: rename(i, f"part_x{i}")
    for i, n in new.items(): nodes[i]["name"] = n; nodes[i]["_canon"] = True
    f.renamed, f.doubted, f.swapped = new, doubted, swapped      # doubted: the new names (what lids are listed by)
    f.doubted_file = {names[i] for i in bad}-{n for i, n in enumerate(names) if i not in bad}      # names of the file, as parts lists have them
    return new
