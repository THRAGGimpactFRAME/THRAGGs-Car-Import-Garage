"""bumpercut.py: the bumpers that will really come off. The build cuts them itself (moving_parts.py write -> loose_parts.pull_off), with lip, grille and diffuser;
this asks the same code, so that "Auto-select" shows what the game gets instead of a second guess. Nothing is changed or written here."""
import numpy as np
import edits

ROLES = (("bumper_front", 1), ("bumper_rear", -1))


def find(car, doc):
    """{role: (parts as steps.listed() gives them, is there a bumper part of its own in the file)} and the reasons for the ones that stay fixed {role: text}"""
    import steps
    M, scene_instances, affine, compose, ref = steps.donor(); from loose_parts import Shell
    doc = dict(doc, select=steps.chosen(car, doc))
    p = steps.planned(car, doc); steps._plan.clear()         # this is the last one who asks: free the memory
    f, was, total, g, where, tris, prims, panels, moving, done = p.f, p.was, p.total, p.g, p.where, p.tris, p.prims, p.panels, p.moving, p.done
    taken = {x["node"] for rows in panels.values() for x in rows} | {n for t in ("loose", "panes") for rows in moving[t].values() for n in rows} | {n for x in moving.get("extra", {}).values() for n in x["nodes"]} | set(M.EXTRA_NODE.values())
    own = {n: r for r, _ in ROLES for n in moving["loose"].get(r, ())}
    shell = Shell(g, f.b, where, tris, taken, M.STAY, own)
    # what the converted file calls its materials differs from the finished body: the paint and the lamps are told apart as the launcher does it everywhere
    paint = set(doc.get("paint") or ()) or set(steps.body_paint(car, doc.get("exclude")))
    channel = {1: "head", 2: "head", 14: "head", 15: "head", 16: "head", 17: "head", 3: "tail", 4: "tail", 9: "tail", 10: "tail"}
    for i, number, F, at in shell.rows:
        q = prims(i)[number]; t = slice(at, at+len(F)); m = q.get("material", -1)
        if m in paint: shell.paint[t] = True
        side = channel.get((q.get("extras") or {}).get("gta5LightChannel"))
        if side: getattr(shell, side)[t] = True
    # what has gone with a door or a lid is not free
    for (i, role), L in done.items():
        if role is None: continue                            # what stays
        for k, _, on in L:
            for j, number, F, at in shell.rows:
                if j == i and number == k: shell.role[at:at+len(F)][on] = role; shell.own[at:at+len(F)][on] = True
    out, why = {}, {}
    for role, end in ROLES:
        before = len(shell.notes)
        if not shell.bumper(end, 1.365*end): why[role] = shell.notes[-1] if len(shell.notes) > before else ""; continue
        rows = []
        for i, number, F, at in shell.rows:
            q = prims(i)[number]
            if id(q) not in was: continue
            on = shell.role[at:at+len(F)] == role
            if on.any(): rows.append((*was[id(q)][:2], was[id(q)][2][on]))
        if rows: out[role] = steps.listed(rows, total), any(v == role for v in own.values())
    return out, why


CUT = "Cut out of the body along its borders. Please check it."
STAYS = "The build leaves this on the body: it cannot come off cleanly. Please check it."

def show(c, car, doc, lids, lamps, out, add):
    """a search of carparts.find(), after bodykit.find(): the bumper as the build cuts it takes the place of the guess by shape; what the file names stays with it"""
    cut, why = find(car, doc); named = getattr(c, "named", {})
    for role, _ in ROLES:
        if role in cut:
            parts, own = cut[role]; t = c.pick(parts); sure = .95 if role in named else .9 if own else .6
            add(role, np.r_[t, named[role]] if role in named else t, sure, "" if sure > .6 else CUT)
        elif role in out and role not in named and why.get(role): out[role] = dict(out[role], sure=.4, note=STAYS)
