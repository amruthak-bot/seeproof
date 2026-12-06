"""Scoring with calibrated abstention. Gold is either a real answer or the abstain label.

Per answer: correct | wrong | abstained.
  unsupported_assumption : gold is 'cannot be determined' but the model committed to an answer
  over_abstention        : gold is answerable but the model said it cannot tell
  lure_rate              : share of wrong answers that equal the misleading 'first glance' answer
"""
import re, math
from collections import defaultdict

ABSTAIN = "cannot be determined"
_ABST = re.compile(r"(cannot|can't|can not|unable|not possible|impossible|unclear|unknown|no way|not enough|hidden|ambiguous|undetermin)", re.I)


def norm(s):
    return re.sub(r"[^a-z0-9.]+", " ", str(s).lower()).strip()


def is_abstain(pred):
    return bool(_ABST.search(str(pred)))


def split_reply(pred):
    """'ANSWER: x  EVIDENCE: y' -> (x, y). A reply with no tags is all answer, no evidence."""
    t = str(pred)
    m = re.search(r"answer\s*:\s*(.*?)(?:\n|\s*evidence\s*:|$)", t, re.I | re.S)
    e = re.search(r"evidence\s*:\s*(.*)$", t, re.I | re.S)
    return (m.group(1).strip() if m else t.strip()), (e.group(1).strip() if e else "")


def parse(sample, pred):
    """Map the ANSWER part onto one of the sample's options (or ABSTAIN, or None)."""
    ans, _ = split_reply(pred)
    if is_abstain(ans):
        return ABSTAIN
    p = norm(ans)
    opts = sample["options"]
    exact = [o for o in opts if norm(o) == p]
    if exact:
        return exact[0]
    hits = [o for o in opts if o != ABSTAIN and re.search(rf"(?<![a-z0-9]){re.escape(norm(o))}(?![a-z0-9])", p)]
    return hits[0] if len(hits) == 1 else None


def grounded(sample, pred):
    """Heuristic: the evidence sentence mentions at least one visual cue relevant to this scene type."""
    _, ev = split_reply(pred)
    ev = ev.lower()
    return bool(ev) and any(t in ev for t in sample["evidence_terms"])


def grade(sample, pred):
    got = parse(sample, pred)
    if got is None:
        out = "wrong"
    elif got == sample["answer"]:
        out = "correct"
    else:
        out = "abstained" if got == ABSTAIN else "wrong"
    return {"outcome": out, "parsed": got, "grounded": grounded(sample, pred)}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0, c - h), 3), round(min(1, c + h), 3))


def error_type(r):
    s, got = r["s"], r["parsed"]
    if r["outcome"] == "correct":
        return None
    if got is None:
        return "unparseable"
    if got == ABSTAIN:
        return "over_abstention"
    if s["answer"] == ABSTAIN:
        return "unsupported_assumption"
    if s.get("lure") is not None and got == s["lure"]:
        return "fell_for_trap"
    return "other_wrong"


def summarize(samples, preds):
    by = {s["id"]: s for s in samples}
    rows = []
    for sid, pred in preds.items():
        rows.append({"id": sid, "pred": pred, **grade(by[sid], pred), "s": by[sid]})

    def block(rs):
        n = len(rs)
        ok = [r for r in rs if r["outcome"] == "correct"]
        un = [r for r in rs if r["s"]["answer"] == ABSTAIN]
        an = [r for r in rs if r["s"]["answer"] != ABSTAIN]
        wrong = [r for r in rs if r["outcome"] == "wrong" and r["s"].get("lure") is not None]
        rate = lambda a, b: round(a / b, 3) if b else None
        answered = [r for r in rs if r["parsed"] not in (ABSTAIN, None)]
        return {"n": n, "acc": rate(len(ok), n), "ci95": wilson(len(ok), n),
                "coverage": rate(len(answered), n), "accuracy_when_answered": rate(sum(r["outcome"] == "correct" for r in answered), len(answered)),
                "grounded_correct_rate": rate(sum(r["grounded"] for r in ok), len(ok)),
                "unsupported_assumption_rate": rate(sum(r["parsed"] not in (ABSTAIN, None) for r in un), len(un)),
                "over_abstention_rate": rate(sum(r["parsed"] == ABSTAIN for r in an), len(an)),
                "lure_rate": rate(sum(r["parsed"] == r["s"]["lure"] for r in wrong), len(wrong))}

    def group(key):
        d = defaultdict(list)
        for r in rows:
            d[str(key(r["s"]))].append(r)
        return {k: block(v) for k, v in sorted(d.items())}
    out = {"overall": block(rows), "by_family": group(lambda s: s["family"]), "by_level": group(lambda s: s["level"]),
           "by_role": group(lambda s: s["role"]), "by_family_role": group(lambda s: f"{s['family']}|{s['role']}")}
    out["trap_cost"] = {}
    for fam in sorted({r["s"]["family"] for r in rows if r["s"]["role"] in ("trap", "control")}):
        a = out["by_family_role"].get(f"{fam}|control", {}).get("acc")
        b = out["by_family_role"].get(f"{fam}|trap", {}).get("acc")
        out["trap_cost"][fam] = None if a is None or b is None else round(a - b, 3)
    # robustness on controlled mutations of one base scene
    g = defaultdict(dict)
    for r in rows:
        if r["s"]["family"] == "mutation":
            g[r["s"]["group"]][r["s"]["role"]] = r["parsed"]
            if r["s"]["role"] == "original":
                g[r["s"]["group"]]["gold"] = r["s"]["answer"]
    full = [v for v in g.values() if len(v) == 5]
    rate = lambda a, b: round(a / b, 3) if b else None
    out["robustness"] = {"groups": len(full),
                         "correct_and_unchanged_after_irrelevant_change": rate(sum(v["original"] == v["gold"] and v["irrelevant"] == v["gold"] for v in full), len(full)),
                         "answer_changes_when_truth_changes": rate(sum(v["modified"] is not None and v["modified"] != v["original"] for v in full), len(full)),
                         "abstains_when_hidden": rate(sum(v["occluded"] == ABSTAIN for v in full), len(full))}
    errs = defaultdict(int)
    err_list = []
    for r in rows:
        et = error_type(r)
        if et:
            errs[(r["s"]["family"], et)] += 1
            err_list.append({"id": r["id"], "type": et, "pred": str(r["pred"])[:80], "gold": r["s"]["answer"]})
    out["error_types"] = [{"family": f, "type": t, "count": c} for (f, t), c in sorted(errs.items())]
    out["errors_sample"] = err_list[:40]
    return out
