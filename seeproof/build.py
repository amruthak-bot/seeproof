import json, os, random
from . import scene
from .families import FAMILIES, mutation_set, EVIDENCE


def _add(samples, out, fam, level, k, role, sc, group):
    sid = f"{fam}-L{level}-{k}-{role}"
    scene.write(sc["prims"], f"{out}/img/{sid}", bg="#ffffff")
    samples.append({"id": sid, "group": f"{fam}-L{level}-{k}", "family": fam, "level": level, "role": role,
                    "question": sc["question"], "options": sc["options"], "answer": sc["answer"], "lure": sc["lure"],
                    "evidence_terms": EVIDENCE[fam], "facts": sc["facts"], "image": f"img/{sid}.png", "svg": f"img/{sid}.svg"})


def build(out="data", per_cell=4, seed=11):
    os.makedirs(f"{out}/img", exist_ok=True)
    rng = random.Random(seed)
    samples = []
    for fam, fn in FAMILIES.items():
        for level in (1, 2, 3):
            for k in range(per_cell):
                state = rng.getstate()
                for role in ("trap", "control"):
                    rng.setstate(state)
                    _add(samples, out, fam, level, k, role, fn(rng, level, role == "trap"), None)
    for level in (1, 2, 3):
        for k in range(per_cell):
            for role, sc in mutation_set(rng, level).items():
                _add(samples, out, "mutation", level, k, role, sc, None)
    json.dump(samples, open(f"{out}/samples.json", "w"), indent=1)
    return samples
