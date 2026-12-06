import json, tempfile
from seeproof.build import build
from seeproof.verify import verify
from seeproof.scoring import summarize, grade, ABSTAIN
from seeproof import models


def test_pipeline_and_validation():
    with tempfile.TemporaryDirectory() as d:
        s = build(d, per_cell=2, seed=5)
        assert len(s) == (5 * 3 * 2 + 3 * 4) * 2
        assert verify(d)["failed"] == 0


def test_oracle_perfect_and_baselines_not():
    with tempfile.TemporaryDirectory() as d:
        s = build(d, per_cell=2, seed=5)
        o = summarize(s, {x["id"]: models.Oracle().answer(x, "") for x in s})
        assert o["overall"]["acc"] == 1.0
        g = models.FirstGlance()
        gl = summarize(s, {x["id"]: g.answer(x, "") for x in s})
        assert gl["overall"]["acc"] < 0.3
        ab = summarize(s, {x["id"]: ABSTAIN for x in s})
        assert ab["overall"]["over_abstention_rate"] == 1.0


def test_grading_rules():
    s = {"options": ["top", "bottom", "same", ABSTAIN], "answer": "same", "lure": "top", "evidence_terms": ["fin"]}
    assert grade(s, "ANSWER: same\nEVIDENCE: the fins mislead")["outcome"] == "correct"
    assert grade(s, "ANSWER: same\nEVIDENCE: the fins mislead")["grounded"]
    assert not grade(s, "same")["grounded"]
    assert grade(s, "I cannot tell")["outcome"] == "abstained"
    assert grade(s, "top")["outcome"] == "wrong"
