"""Scene core: a scene is a list of drawing primitives. One list renders to both SVG and PNG,
so the picture and the stored truth cannot drift apart. Families build scenes; this file only draws."""
from PIL import Image, ImageDraw, ImageFont

W, H, SS = 640, 400, 3  # canvas size, supersampling factor for PNG


def svg(prims, bg="#ffffff", w=W, h=H):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           f'<rect width="{w}" height="{h}" fill="{bg}"/>']
    for p in prims:
        k = p["k"]
        st = f'fill="{p.get("fill", "none")}" stroke="{p.get("stroke", "none")}" stroke-width="{p.get("sw", 0)}"'
        if k == "rect":
            out.append(f'<rect x="{p["x"]}" y="{p["y"]}" width="{p["w"]}" height="{p["h"]}" {st}/>')
        elif k == "circle":
            out.append(f'<circle cx="{p["x"]}" cy="{p["y"]}" r="{p["r"]}" {st}/>')
        elif k == "poly":
            pts = " ".join(f"{x},{y}" for x, y in p["pts"])
            out.append(f'<polygon points="{pts}" {st}/>')
        elif k == "line":
            out.append(f'<line x1="{p["x1"]}" y1="{p["y1"]}" x2="{p["x2"]}" y2="{p["y2"]}" stroke="{p.get("stroke", "#000")}" stroke-width="{p.get("sw", 2)}" stroke-linecap="round"/>')
        elif k == "text":
            out.append(f'<text x="{p["x"]}" y="{p["y"]}" font-family="DejaVu Sans, Arial, sans-serif" font-size="{p.get("size", 18)}" fill="{p.get("fill", "#000")}" text-anchor="{p.get("anchor", "middle")}">{p["t"]}</text>')
    out.append("</svg>")
    return "\n".join(out)


def _s(v):
    return v * SS


def png(prims, path, bg="#ffffff", w=W, h=H):
    img = Image.new("RGB", (w * SS, h * SS), bg)
    d = ImageDraw.Draw(img)
    for p in prims:
        k = p["k"]
        fill, stroke, sw = p.get("fill"), p.get("stroke"), p.get("sw", 0)
        fill = None if fill in (None, "none") else fill
        stroke = None if stroke in (None, "none") else stroke
        if k == "rect":
            d.rectangle([_s(p["x"]), _s(p["y"]), _s(p["x"] + p["w"]), _s(p["y"] + p["h"])], fill=fill, outline=stroke, width=_s(sw) if stroke else 0)
        elif k == "circle":
            x, y, r = p["x"], p["y"], p["r"]
            d.ellipse([_s(x - r), _s(y - r), _s(x + r), _s(y + r)], fill=fill, outline=stroke, width=_s(sw) if stroke else 0)
        elif k == "poly":
            d.polygon([(_s(x), _s(y)) for x, y in p["pts"]], fill=fill, outline=stroke)
        elif k == "line":
            d.line([_s(p["x1"]), _s(p["y1"]), _s(p["x2"]), _s(p["y2"])], fill=p.get("stroke", "#000"), width=int(_s(p.get("sw", 2))))
        elif k == "text":
            try:
                f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", _s(p.get("size", 18)))
            except OSError:
                f = ImageFont.load_default()
            a = {"middle": "ms", "start": "ls", "end": "rs"}[p.get("anchor", "middle")]
            d.text((_s(p["x"]), _s(p["y"])), p["t"], font=f, fill=p.get("fill", "#000"), anchor=a)
    img = img.resize((w, h), Image.LANCZOS)
    img.save(path, optimize=True)
    return img


def write(prims, stem, bg="#ffffff"):
    open(stem + ".svg", "w").write(svg(prims, bg))
    return png(prims, stem + ".png", bg)


def visible_fractions(prims):
    """For each primitive (in draw order): visible pixels / its own area, measured on a label canvas."""
    lab = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(lab)
    alone = []
    for i, p in enumerate(prims, 1):
        solo = Image.new("L", (W, H), 0)
        sd = ImageDraw.Draw(solo)
        for dd in (d, sd):
            if p["k"] == "circle":
                dd.ellipse([p["x"] - p["r"], p["y"] - p["r"], p["x"] + p["r"], p["y"] + p["r"]], fill=i)
            elif p["k"] == "rect":
                dd.rectangle([p["x"], p["y"], p["x"] + p["w"], p["y"] + p["h"]], fill=i)
        alone.append(sum(1 for v in solo.getdata() if v == i))
    counts = {}
    for v in lab.getdata():
        counts[v] = counts.get(v, 0) + 1
    return [counts.get(i, 0) / a if a else 0 for i, a in enumerate(alone, 1)]
