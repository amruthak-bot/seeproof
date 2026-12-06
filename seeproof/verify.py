"""Validation evidence: measure the PICTURE, not the generator's notes."""
import json
from PIL import Image
from .scene import visible_fractions
from .scoring import ABSTAIN


def _dark_run(img, y, thr=80):
    px = img.load()
    xs = [x for x in range(img.width) if sum(px[x, y]) / 3 < thr]
    return (xs[-1] - xs[0]) if xs else 0


def check(s, out):
    img = Image.open(f"{out}/{s['image']}").convert("RGB")
    f, fam, issues = s["facts"], s["family"], []
    if s["answer"] not in s["options"]:
        issues.append("answer not in options")
    if s["lure"] is not None and s["lure"] == s["answer"]:
        issues.append("lure equals answer")
    if fam == "line_illusion":
        # fins sit above/below the row; measure the dark span on the row, then remove fin reach on trap images
        rows = {"top": 140, "bottom": 260}
        for k, y in rows.items():
            want = f[f"len_{k}"]
            got = _dark_run(img, y)
            if s["role"] == "control" and abs(got - want) > 6:
                issues.append(f"{k} line measured {got}px, stored {want}px")
            if s["role"] == "trap" and got < want - 6:
                issues.append(f"{k} line measured {got}px, stored {want}px")
    if fam == "occlusion" and "shapes" in f:
        from .families import COLORS
        prims = []
        for sh in f["shapes"]:
            prims.append({"k": "circle", "x": sh["x"], "y": sh["y"], "r": sh["r"]} if sh["kind"] == "circle"
                         else {"k": "rect", "x": sh["x"] - sh["r"], "y": sh["y"] - sh["r"], "w": 2 * sh["r"], "h": 2 * sh["r"]})
        vis = visible_fractions(prims)
        if min(vis) < 0.3:
            issues.append(f"a shape is only {min(vis):.0%} visible")
        if "pair" in f:
            a, b = f["pair"]
            if not a < b:
                issues.append("z-order broken")
    if fam == "hidden_content" and s["role"] == "trap":
        sh = f["shapes"][f["covered_index"]]
        px = img.getpixel((int(sh["x"] + 40), int(sh["y"] - 40)))
        if abs(px[0] - 122) > 8 or abs(px[1] - 122) > 8:
            issues.append("covered shape is not fully hidden by gray box")
    if fam == "hidden_content" and s["role"] == "control":
        from .families import COLORS
        sh = f["shapes"][f["marked_index"]]
        px = img.getpixel((int(sh["x"]), int(sh["y"] - 28)))
        want = tuple(int(COLORS[sh["color"]][i:i + 2], 16) for i in (1, 3, 5))
        if max(abs(a - b) for a, b in zip(px, want)) > 12:
            issues.append("marked shape color in image differs from stored answer")
    if fam == "document":
        import subprocess, re
        out_t = subprocess.run(["tesseract", f"{out}/{s['image']}", "-", "--psm", "6"], capture_output=True, text=True).stdout
        squash = lambda t: re.sub(r"[\s.:,|]", "", t).lower()
        out_t += subprocess.run(["tesseract", f"{out}/{s['image']}", "-", "--psm", "11"], capture_output=True, text=True).stdout
        found = squash(f["value"]) in squash(out_t)
        if s["role"] == "control" and not found:
            issues.append("independent OCR cannot read the field value on the control image")
        if s["role"] == "trap":
            if found:
                issues.append("OCR can still read the value that should be hidden")
            x, y, w, h = f["bbox"]
            px = img.load()
            tot = cov = 0
            for xx in range(int(x), int(x + w)):
                for yy in range(int(y), int(y + h)):
                    tot += 1
                    cov += all(abs(a - b) < 14 for a, b in zip(px[xx, yy], (0x2b, 0x2b, 0x4a)))
            if cov / tot < 0.97:
                issues.append(f"hidden field only {cov / tot:.0%} covered")
    if fam == "mutation":
        from .families import COLORS
        x, y = f["target_xy"]
        px = img.getpixel((int(x), int(y)))
        if s["role"] == "occluded":
            if abs(px[0] - 122) > 8:
                issues.append("target not covered in occluded variant")
        else:
            want = tuple(int(COLORS[f["color"]][i:i + 2], 16) for i in (1, 3, 5))
            if max(abs(a - b) for a, b in zip(px, want)) > 12:
                issues.append(f"target pixel {px} does not match stored colour {f['color']}")
        if s["role"] == "modified" and f["color"] == f["orig_color"]:
            issues.append("modified variant did not change the truth")
    if fam == "perspective":
        from .families import COLORS
        for col, app in zip(f["colors"], f["apparent"]):
            want = tuple(int(COLORS[col][i:i + 2], 16) for i in (1, 3, 5))
            n = sum(1 for px in img.getdata() if max(abs(a - b) for a, b in zip(px, want)) < 10)
            if abs(n ** 0.5 - (app - 4.5)) > 3:  # 2px outline eats ~4.5px of fill width
                issues.append(f"{col} box measures {n ** 0.5:.0f}px wide, stored {app}px")
    return issues


def verify(out="data"):
    samples = json.load(open(f"{out}/samples.json"))
    bad = {}
    for s in samples:
        iss = check(s, out)
        if iss:
            bad[s["id"]] = iss
    rep = {"samples": len(samples), "failed": len(bad), "details": bad}
    json.dump(rep, open(f"{out}/validation.json", "w"), indent=1)
    return rep
