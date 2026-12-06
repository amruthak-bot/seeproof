"""Models under test: anything with answer(sample, image_path) -> str."""
import base64, json, os, random, time, urllib.error, urllib.request
from .scoring import ABSTAIN


def prompt(sample):
    opts = [o for o in sample["options"] if o != ABSTAIN]
    return (f"{sample['question']}\nOptions: {', '.join(opts)}.\n"
            f"If the picture does not give enough information to be sure, answer exactly: {ABSTAIN}.\n"
            "Reply in exactly two lines:\nANSWER: <your answer>\nEVIDENCE: <one sentence naming what in the picture supports it>")


class Oracle:
    """Reads the gold answer. Proves the harness scores correctly (must be 100%)."""
    name = "oracle (harness check)"
    def answer(self, s, path): return f"ANSWER: {s['answer']}\nEVIDENCE: {s['evidence_terms'][0]} (harness check)"


class FirstGlance:
    """SIMULATED naive perceiver, not a real AI: falls for the trap when there is one, otherwise guesses an option. Never abstains."""
    name = "first-glance (simulated)"
    def __init__(self): self.rng = random.Random(3)
    def answer(self, s, path):
        if s.get("lure") is not None: return s["lure"]
        return self.rng.choice([o for o in s["options"] if o != ABSTAIN])


class AlwaysAbstain:
    """Never commits. Shows that hedging everything is not rewarded."""
    name = "always-abstain"
    def answer(self, s, path): return ABSTAIN


class OpenAICompatible:
    """Any vision model behind an OpenAI-style /chat/completions endpoint (OpenAI, Gemini compatible endpoint, Groq, vLLM, Ollama).
    Env: SEEPROOF_API_KEY, optional SEEPROOF_BASE_URL (default https://api.openai.com/v1)."""
    def __init__(self, model):
        self.name, self.model = model, model
        self.base = os.environ.get("SEEPROOF_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.key = os.environ["SEEPROOF_API_KEY"]
    def answer(self, s, path):
        b64 = base64.b64encode(open(path, "rb").read()).decode()
        body = {"model": self.model, "temperature": 0, "max_tokens": int(os.environ.get("SEEPROOF_MAX_TOKENS", "400")), "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt(s)}, {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}]}
        req = urllib.request.Request(self.base + "/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        for attempt in range(6):
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    out = json.load(r)["choices"][0]["message"].get("content")
                time.sleep(float(os.environ.get("SEEPROOF_DELAY", "0")))
                return (out or "").strip()
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 503) and attempt < 5:
                    time.sleep(15 * (attempt + 1))  # rate limit: wait and retry
                    continue
                raise


class Predictions:
    """Score a model you ran yourself: JSONL lines {"id": ..., "answer": ...}."""
    def __init__(self, path):
        self.name = os.path.basename(path)
        self.p = {}
        for l in open(path):
            if l.strip():
                r = json.loads(l); self.p[r["id"]] = str(r["answer"])
    def answer(self, s, path): return self.p.get(s["id"], "")


def get(spec):
    if spec == "oracle": return Oracle()
    if spec == "glance": return FirstGlance()
    if spec == "abstain": return AlwaysAbstain()
    if spec.startswith("openai:"): return OpenAICompatible(spec[7:])
    if spec.startswith("file:"): return Predictions(spec[5:])
    raise SystemExit(f"unknown model {spec}")
