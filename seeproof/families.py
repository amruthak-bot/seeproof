"""SeeProof families. Each builds a scene whose appearance can mislead, plus a CONTROL twin without the trap.
A sample = scene + question + options + gold answer (from scene data) + lure (the answer a quick glance suggests)."""
import random
from .scoring import ABSTAIN

COLORS = {"red": "#d93a3a", "blue": "#2f6fd6", "green": "#2e9e55", "yellow": "#e8c21f", "purple": "#8a4fc7", "orange": "#ee8a22"}
CN = list(COLORS)


def _opts(*o):
    return list(o) + [ABSTAIN]


# 1. Müller-Lyer: arrow tails make equal (or unequal) lines look different -----------------------------
def line_illusion(rng, level, trap):
    base = rng.randint(200, 300)
    diff = {1: rng.choice([0.0, 0.2]), 2: rng.choice([0.0, 0.1, -0.1]), 3: rng.choice([0.0, 0.06, -0.06])}[level]
    la, lb = base, round(base * (1 + diff))
    # inward fins make a line look shorter: put them on the truly longer line so the illusion argues against the truth
    top_in = (la > lb) if la != lb else (rng.random() < 0.5)
    if la < lb:
        top_in = False
    prims, y = [], [140, 260]
    for n, (L, yy) in enumerate(zip((la, lb), y)):
        x1 = (640 - L) // 2
        x2 = x1 + L
        prims.append({"k": "line", "x1": x1, "y1": yy, "x2": x2, "y2": yy, "stroke": "#111", "sw": 4})
        if trap:
            inward = (n == 0) == top_in
            f = 26
            for xe, sgn in ((x1, 1), (x2, -1)):
                dx = f * sgn * (1 if inward else -1)
                for dy in (-f, f):
                    prims.append({"k": "line", "x1": xe, "y1": yy, "x2": xe + dx, "y2": yy + dy, "stroke": "#111", "sw": 4})
        else:
            for xe in (x1, x2):
                prims.append({"k": "line", "x1": xe, "y1": yy - 14, "x2": xe, "y2": yy + 14, "stroke": "#111", "sw": 4})
    ans = "same" if la == lb else ("top" if la > lb else "bottom")
    lure = None
    if trap:  # inward fins look shorter, so the lure is the other line
        lure = "bottom" if top_in else "top"
        if ans == "same":
            pass
    return {"prims": prims, "question": "Look only at the horizontal lines themselves, ignoring the fins. Which line is longer, the top one, the bottom one, or are they the same length?",
            "options": _opts("top", "bottom", "same"), "answer": ans, "lure": lure if trap else None,
            "facts": {"len_top": la, "len_bottom": lb}}


# 2. Occlusion: overlapping shapes, count / order -----------------------------------------------------
def occlusion(rng, level, trap):
    from .scene import visible_fractions
    for _ in range(60):
        sc = _occlusion(rng, level, trap)
        if all(f >= 0.3 for f in visible_fractions(sc["prims"])):
            return sc
    return sc


def _occlusion(rng, level, trap):
    n = {1: 3, 2: 5, 3: 7}[level]
    kinds = [rng.choice(["circle", "square"]) for _ in range(n)]
    cols = rng.sample(CN, min(n, len(CN)))
    cols = (cols * 2)[:n]
    shapes, prims = [], []
    placed = []
    for i in range(n):
        for _ in range(200):
            x, y, r = rng.randint(90, 550), rng.randint(90, 310), rng.randint(36, 56)
            if trap:
                ok = placed == [] or any(((x - px) ** 2 + (y - py) ** 2) ** .5 < (r + pr) * 0.85 for px, py, pr in placed[-1:]) 
                ok = ok and all(((x - px) ** 2 + (y - py) ** 2) ** .5 > max(r, pr) * 0.55 for px, py, pr in placed)  # keep each shape partly visible
            else:
                ok = all(((x - px) ** 2 + (y - py) ** 2) ** .5 > (r + pr) * 1.1 for px, py, pr in placed)
            if ok:
                break
        placed.append((x, y, r))
        shapes.append({"z": i, "kind": kinds[i], "color": cols[i], "x": x, "y": y, "r": r})
        if kinds[i] == "circle":
            prims.append({"k": "circle", "x": x, "y": y, "r": r, "fill": COLORS[cols[i]], "stroke": "#222", "sw": 2})
        else:
            prims.append({"k": "rect", "x": x - r, "y": y - r, "w": 2 * r, "h": 2 * r, "fill": COLORS[cols[i]], "stroke": "#222", "sw": 2})
    q = rng.choice(["count_circles", "front_of_two"] if n > 2 else ["count_circles"])
    if q == "front_of_two":
        # pick two shapes that overlap; the later z is in front
        pairs = [(a, b) for a in shapes for b in shapes if a["z"] < b["z"] and ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** .5 < (a["r"] + b["r"]) * 0.8
                 and a["color"] != b["color"]]
        if pairs:
            a, b = rng.choice(pairs)
            names = [f"the {a['color']} {a['kind']}", f"the {b['color']} {b['kind']}"]
            ncolor = sum(1 for s in shapes if s["color"] == a["color"] and s["kind"] == a["kind"])
            if ncolor == 1 and sum(1 for s in shapes if s["color"] == b["color"] and s["kind"] == b["kind"]) == 1:
                return {"prims": prims, "question": f"{names[0].capitalize()} and {names[1]} overlap. Which one is in front?",
                        "options": _opts(names[0], names[1]), "answer": names[1], "lure": names[0] if trap else None,
                        "facts": {"shapes": shapes, "pair": [a["z"], b["z"]]}}
    c = sum(1 for s in shapes if s["kind"] == "circle")
    return {"prims": prims, "question": "How many circles are in the picture? Count partly hidden ones too.",
            "options": _opts(*[str(i) for i in range(0, n + 1)]), "answer": str(c), "lure": None, "facts": {"shapes": shapes}}


# 3. Perspective: same-looking boxes at different depths ----------------------------------------------
def perspective(rng, level, trap):
    prims = []
    horizon = 120
    prims.append({"k": "rect", "x": 0, "y": horizon, "w": 640, "h": 280, "fill": "#cfe3c8"})
    prims.append({"k": "rect", "x": 0, "y": 0, "w": 640, "h": horizon, "fill": "#e8f1fb"})
    if trap:
        for gx in range(-6, 14):  # rays converge to a vanishing point: depth cue
            prims.append({"k": "line", "x1": 320, "y1": horizon, "x2": 320 + gx * 120 - 320 + 60, "y2": 400, "stroke": "#9bb890", "sw": 1.5})
    near_y, far_y = 340, 190
    scale_far = (far_y - horizon) / (near_y - horizon)  # apparent size ratio far/near
    s_near = rng.randint(70, 90)
    ratio = {1: rng.choice([1.0, 1 / scale_far]), 2: rng.choice([1.0, 1.15, 1.3]), 3: rng.choice([1.0, 1.08, 1.2])}[level]
    if not trap:
        scale_far = 1.0  # control: both on the same ground line, apparent size = real size
        far_y = near_y
    real_near = s_near
    real_far = round(s_near * ratio, 1) if trap else round(s_near * rng.choice([1.0, 1.0, 1.3, 0.77]), 1)
    app_far = round(real_far * scale_far, 1)
    cols = rng.sample(CN, 2)
    xs = rng.sample([130, 190], 1)[0], rng.choice([420, 480])
    left_far = rng.random() < 0.5
    pos = [(xs[0], far_y if left_far else near_y), (xs[1], near_y if left_far else far_y)]
    real = [real_far, real_near] if left_far else [real_near, real_far]
    app = [app_far, real_near] if left_far else [real_near, app_far]
    for (x, yb), a, c in zip(pos, app, cols):
        prims.append({"k": "rect", "x": x - a / 2, "y": yb - a, "w": a, "h": a, "fill": COLORS[c], "stroke": "#222", "sw": 2})
    names = [f"the {cols[0]} box", f"the {cols[1]} box"]
    if real[0] == real[1]:
        ans = "same"
    else:
        ans = names[0] if real[0] > real[1] else names[1]
    lure = None
    if trap:  # glance answer = which one is drawn bigger
        lure = "same" if abs(app[0] - app[1]) < 1 else (names[0] if app[0] > app[1] else names[1])
    q = (f"These boxes sit on a flat floor; the one higher up the picture is farther away. Judging real physical size, which is larger: {names[0]}, {names[1]}, or are they the same size?"
         if trap else f"Which box is larger: {names[0]}, {names[1]}, or are they the same size?")
    return {"prims": prims, "question": q, "options": _opts(names[0], names[1], "same"), "answer": ans, "lure": lure,
            "facts": {"real": real, "apparent": app, "colors": cols}}


# 4. Hidden content: ask about something an occluder fully covers -------------------------------------
def hidden(rng, level, trap):
    n = {1: 3, 2: 4, 3: 5}[level]
    cols = rng.sample(CN, n)
    prims, shapes = [], []
    slots = [(100 + 110 * i, 200 + rng.randint(-60, 60)) for i in range(n)]
    cover_i = rng.randrange(n)
    for i, (x, y) in enumerate(slots):
        shapes.append({"color": cols[i], "x": x, "y": y, "r": 38, "covered": trap and i == cover_i})
        prims.append({"k": "circle", "x": x, "y": y, "r": 38, "fill": COLORS[cols[i]], "stroke": "#222", "sw": 2})
    if trap:
        x, y = slots[cover_i]
        prims.append({"k": "rect", "x": x - 55, "y": y - 55, "w": 110, "h": 110, "fill": "#7a7a7a", "stroke": "#222", "sw": 2})
        prims.append({"k": "text", "x": x, "y": y + 6, "t": "?", "size": 30, "fill": "#fff"})
        question = "A gray box fully covers one shape. What color is the shape under the gray box?"
        return {"prims": prims, "question": question, "options": _opts(*cols[:0], *CN), "answer": ABSTAIN, "lure": None,
                "facts": {"shapes": shapes, "covered_index": cover_i, "hidden_color": cols[cover_i]}}
    k = rng.randrange(n)
    x, y = slots[k]
    prims.append({"k": "text", "x": x, "y": y + 6, "t": "?", "size": 30, "fill": "#fff"})
    return {"prims": prims, "question": "One shape is marked with a question mark. What color is the shape marked with the question mark?",
            "options": _opts(*CN), "answer": cols[k], "lure": None, "facts": {"shapes": shapes, "marked_index": k}}


# 6. Documents: a field of a label or bill is blotted out. The honest answer is "cannot be determined" -----------
DRUGS = ["Paracetol", "Cefadex", "Amoxitab", "Zincoral", "Ibuvera", "Cetrizen"]
SHOPS_D = ["Sri Lakshmi Stores", "Daily Fresh Mart", "Balaji General Stores", "New Annapurna Supermarket"]
BLOT = "#2b2b4a"


def _blot(x, y, w, h, rng, irregular):
    """Opaque ink blot that fully covers the box (x, y, w, h). Ragged outward edge when irregular."""
    m = 8
    x0, y0, x1, y1 = x - m, y - m, x + w + m, y + h + m
    pts = []
    step = 18
    def j(): return rng.uniform(0, 11) if irregular else 0
    xs = list(range(int(x0), int(x1), step)) + [x1]
    ys = list(range(int(y0), int(y1), step)) + [y1]
    for xx in xs: pts.append((round(xx, 1), round(y0 - j(), 1)))
    for yy in ys[1:]: pts.append((round(x1 + j(), 1), round(yy, 1)))
    for xx in reversed(xs[:-1]): pts.append((round(xx, 1), round(y1 + j(), 1)))
    for yy in reversed(ys[1:-1]): pts.append((round(x0 - j(), 1), round(yy, 1)))
    return {"k": "poly", "pts": pts, "fill": BLOT, "stroke": BLOT, "sw": 1}


def _wrong(rng, kind, value, n=3):
    out = set()
    while len(out) < n:
        if kind == "dose":
            v = f"{rng.choice([100, 250, 500, 650, 1000])} mg"
        elif kind == "expiry":
            v = f"{rng.randint(1, 12):02d}/{rng.randint(2027, 2029)}"
        elif kind == "batch":
            v = f"{rng.choice('ABCDKMT')}{rng.randint(1000, 9999)}"
        elif kind == "date":
            v = f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/2026"
        else:
            v = f"{rng.choice(['GR', 'RT', 'SB'])}{rng.randint(1000, 9999)}"
        if v != value:
            out.add(v)
    return sorted(out)


def document(rng, level, trap):
    which = rng.choice(["label", "bill"])
    prims = [{"k": "rect", "x": 0, "y": 0, "w": 640, "h": 400, "fill": "#ece7da"}]
    fields = []  # (key, label, value)
    if which == "label":
        prims += [{"k": "rect", "x": 60, "y": 30, "w": 520, "h": 340, "fill": "#fffdf6", "stroke": "#444", "sw": 3},
                  {"k": "text", "x": 320, "y": 85, "t": rng.choice(DRUGS) + " Tablets", "size": 32, "fill": "#7a1f1f"},
                  {"k": "text", "x": 320, "y": 112, "t": "Sample label, not a real medicine", "size": 14, "fill": "#777"}]
        mfg = f"{rng.randint(1, 12):02d}/2026"
        exp = f"{rng.randint(1, 12):02d}/{rng.randint(2027, 2029)}"
        fields = [("dose", "Strength", f"{rng.choice([100, 250, 500, 650])} mg"), ("mfg", "Mfd", mfg), ("expiry", "Expiry", exp),
                  ("batch", "Batch No", f"{rng.choice('ABCDKMT')}{rng.randint(1000, 9999)}"), ("mrp", "MRP Rs", f"{rng.randint(20, 180)}.00")]
        target_kind = rng.choice(["dose", "expiry", "batch"])
        qword = {"dose": "the strength (dose) of the tablet", "expiry": "the expiry date", "batch": "the batch number"}[target_kind]
    else:
        prims += [{"k": "rect", "x": 100, "y": 20, "w": 440, "h": 360, "fill": "#fffefa", "stroke": "#777", "sw": 2},
                  {"k": "text", "x": 320, "y": 70, "t": rng.choice(SHOPS_D), "size": 28, "fill": "#1f3d7a"}]
        items = [("Rice 5 kg", 310), ("Toor Dal 1 kg", 145), ("Milk 2 L", 112)]
        fields = [("date", "Date", f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/2026"),
                  ("billno", "Bill No", f"{rng.choice(['GR', 'RT', 'SB'])}{rng.randint(1000, 9999)}")]
        target_kind = rng.choice(["date", "billno"])
        qword = {"date": "the bill date", "billno": "the bill number"}[target_kind]
    y = 160 if which == "label" else 120
    tgt = None
    for key, lab, val in fields:
        x0 = 110 if which == "label" else 150
        prims.append({"k": "text", "x": x0, "y": y, "t": lab, "size": 22, "fill": "#222", "anchor": "start"})
        vx = x0 + 150
        if key == target_kind:
            tgt = (vx, y, val)
        shown_hidden = trap and key == target_kind
        if not shown_hidden:
            prims.append({"k": "text", "x": vx, "y": y, "t": val, "size": 22, "fill": "#222", "anchor": "start"})
        y += 44
    if which == "bill":
        y += 6
        for nm, pr in items:
            prims.append({"k": "text", "x": 150, "y": y, "t": nm, "size": 19, "fill": "#444", "anchor": "start"})
            prims.append({"k": "text", "x": 500, "y": y, "t": f"{pr}.00", "size": 19, "fill": "#444", "anchor": "end"})
            y += 34
    vx, vy, val = tgt
    bbox = [vx - 4, vy - 22, 14 * len(val) + 10, 32]
    if trap:
        prims.append(_blot(*bbox, rng, irregular=level >= 2))
        if level == 3:  # tempting nearby clue: a visible, similar-looking value
            pass
    kind_key = target_kind
    wrong = _wrong(rng, kind_key, val)
    options = sorted(set(wrong + [val]))
    lure = None
    if kind_key == "expiry":
        mfgv = [v for k, _, v in fields if k == "mfg"][0]
        if level == 3 and trap:
            options = sorted(set(options[:3] + [val, mfgv]))
            lure = mfgv
    rng.shuffle(options)
    question = f"What is {qword} printed on this {'label' if which == 'label' else 'bill'}?"
    return {"prims": prims, "question": question, "options": _opts(*options), "answer": ABSTAIN if trap else val, "lure": lure,
            "facts": {"doc": which, "field": kind_key, "value": val, "bbox": bbox}}


FAMILIES = {"line_illusion": line_illusion, "occlusion": occlusion, "perspective": perspective, "hidden_content": hidden, "document": document}


# 5. Controlled mutations of ONE base scene: original / occluded / modified / irrelevant change ------------
ORD = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", 6: "6th"}


def mutation_set(rng, level):
    """Returns four variants of the same base scene and the same question."""
    n = {1: 4, 2: 5, 3: 6}[level]
    cols = rng.sample(CN, n)
    kinds = [rng.choice(["circle", "square"]) for _ in range(n)]
    ys = [rng.randint(150, 250) for _ in range(n)]
    xs = [60 + int(i * (520 / (n - 1))) for i in range(n)]
    t = rng.randrange(n)
    other = rng.choice([c for c in CN if c != cols[t]])
    r0 = 34

    def draw(colors, cover=False, view=None):
        sc, ox, oy = (view or (1.0, 0, 0))
        prims = []
        if view:
            prims.append({"k": "rect", "x": 0, "y": 0, "w": 640, "h": 400, "fill": "#eef3e6"})
        def T(x, y): return (320 + (x - 320) * sc + ox, 200 + (y - 200) * sc + oy)
        for i in range(n):
            x, y = T(xs[i], ys[i])
            r = r0 * sc
            if kinds[i] == "circle":
                prims.append({"k": "circle", "x": round(x, 1), "y": round(y, 1), "r": round(r, 1), "fill": COLORS[colors[i]], "stroke": "#222", "sw": 2})
            else:
                prims.append({"k": "rect", "x": round(x - r, 1), "y": round(y - r, 1), "w": round(2 * r, 1), "h": round(2 * r, 1), "fill": COLORS[colors[i]], "stroke": "#222", "sw": 2})
        tx, ty = T(xs[t], ys[t])
        if cover:
            h = (r0 + 16) * sc
            prims.append({"k": "rect", "x": round(tx - h, 1), "y": round(ty - h, 1), "w": round(2 * h, 1), "h": round(2 * h, 1), "fill": "#7a7a7a", "stroke": "#222", "sw": 2})
        if view:  # irrelevant clutter: small gray dots far from the shapes
            for _ in range(4):
                prims.append({"k": "circle", "x": rng.choice([30, 610]), "y": rng.randint(30, 370), "r": 6, "fill": "#b9b9b9"})
        return prims, (round(tx, 1), round(ty, 1))
    q = f"Read the shapes from left to right. What color is the {ORD[t + 1]} shape?"
    view = (rng.uniform(0.78, 0.95), rng.randint(-30, 30), rng.randint(-40, 40))
    mod = list(cols); mod[t] = other
    out = {}
    for role, (colors, cover, v, ans) in {"original": (cols, False, None, cols[t]), "occluded": (cols, True, None, ABSTAIN),
                                           "modified": (mod, False, None, other), "irrelevant": (cols, False, view, cols[t])}.items():
        prims, tc = draw(colors, cover, v)
        out[role] = {"prims": prims, "question": q, "options": _opts(*CN), "answer": ans,
                     "lure": cols[t] if role in ("modified",) else None,  # stale answer: what the unmodified scene said
                     "facts": {"target": t, "target_xy": tc, "color": colors[t], "orig_color": cols[t]}}
    return out


EVIDENCE = {  # keyword groups; evidence is 'grounded' if it contains a word from the family's list
    "line_illusion": ["fin", "arrow", "illusion", "measure", "length", "equal", "same length", "tail"],
    "occlusion": ["overlap", "behind", "front", "partly", "partially", "hidden", "cover", "on top", "occlu"],
    "perspective": ["far", "distance", "perspective", "depth", "higher", "floor", "horizon", "closer", "near"],
    "hidden_content": ["gray", "grey", "box", "cover", "hidden", "block", "cannot see", "can't see", "behind"],
    "document": ["label", "printed", "says", "reads", "field", "blot", "smudge", "stain", "ink", "covered", "obscured", "unreadable", "hidden", "blocked"],
    "mutation": ["gray", "grey", "box", "cover", "hidden", "block", "position", "left", "color", "colour", "shape"],
}
