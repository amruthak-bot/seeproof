import argparse, json, os, time
from .build import build
from .verify import verify
from . import models
from .scoring import summarize


def main():
    ap = argparse.ArgumentParser(prog="seeproof")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate"); g.add_argument("--per-cell", type=int, default=8); g.add_argument("--seed", type=int, default=11); g.add_argument("--out", default="data")
    v = sub.add_parser("verify"); v.add_argument("--data", default="data")
    e = sub.add_parser("evaluate"); e.add_argument("--data", default="data"); e.add_argument("--model", required=True, help="oracle | glance | abstain | openai:<model> | file:<preds.jsonl>")
    a = ap.parse_args()
    if a.cmd == "generate":
        print(len(build(a.out, a.per_cell, a.seed)), "samples in", a.out)
    elif a.cmd == "verify":
        r = verify(a.data); print(f"{r['failed']} of {r['samples']} samples failed image-level validation")
    else:
        m = models.get(a.model)
        samples = json.load(open(f"{a.data}/samples.json"))
        cache = f"{a.data}/preds_{a.model.replace(':', '_').replace('/', '_')}.jsonl"
        done = {}
        if os.path.exists(cache):  # resume after a rate-limit stop
            for l in open(cache):
                if l.strip():
                    r = json.loads(l); done[r["id"]] = r["answer"]
        preds = {}
        t0 = time.time()
        budget = float(os.environ.get("SEEPROOF_BUDGET", "1e9"))  # seconds per run; re-run to resume
        todo = [x for x in samples if x["id"] not in done]
        from concurrent.futures import ThreadPoolExecutor
        import threading
        lock = threading.Lock()
        def work(x):
            if time.time() - t0 > budget:
                return
            try:
                ans = m.answer(x, f"{a.data}/{x['image']}")
            except Exception as e:  # keep going; the sample is retried on the next run
                print("error", x["id"], type(e).__name__); return
            with lock:
                done[x["id"]] = ans
                with open(cache, "a") as fh:
                    fh.write(json.dumps({"id": x["id"], "answer": ans}) + "\n")
        with ThreadPoolExecutor(int(os.environ.get("SEEPROOF_WORKERS", "1"))) as ex:
            list(ex.map(work, todo))
        if len(done) < len(samples):
            print(f"paused at {len(done)}/{len(samples)}; run again to resume"); return
        preds = {x["id"]: done[x["id"]] for x in samples}
        res = summarize(samples, preds)
        res["model"] = m.name
        res["predictions"] = preds
        fn = f"{a.data}/results_{a.model.replace(':', '_').replace('/', '_')}.json"
        json.dump(res, open(fn, "w"), indent=1)
        o = res["overall"]
        print(f"{m.name}: acc {o['acc']:.1%} (n={o['n']}), grounded-correct {o['grounded_correct_rate']}, unsupported {o['unsupported_assumption_rate']}, over-abstain {o['over_abstention_rate']}, lure {o['lure_rate']}")
        print("robustness:", res["robustness"])
        print("trap cost by family:", res["trap_cost"])
        print("by level:", {k: v["acc"] for k, v in res["by_level"].items()})

main()
