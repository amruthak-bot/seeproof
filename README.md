# SeeProof: a Visual Task Factory

*Does the AI really see what it says it sees?*

Does an AI model answer what a picture **shows**, or what it **looks like**?

SeeProof generates synthetic scenes where perspective, overlap and hidden parts are misleading, writes questions from the stored scene data, and scores any vision model on four things:

1. **Accuracy** of the answer.
2. **Evidence**: does the reply name a visual cue that supports the answer (right for the right reason).
3. **Unsupported assumptions**: committing to an answer when the picture truly cannot tell ("cannot be determined" is a valid, scored answer). Over-abstaining on clear questions is measured too.
4. **Robustness**: same answer after a change that should not matter (zoom, shift, clutter), and a changed answer when the truth really changes.


## Scene types
| Type | Trap | Truth |
|---|---|---|
| line_illusion | arrow fins on equal or nearly equal lines | stored lengths, re-measured on the image |
| occlusion | overlapping shapes: count circles, which is in front | stored shapes and draw order, every shape >= 30% visible |
| perspective | far box drawn small but really bigger or equal | stored real sizes + ground-plane scale |
| hidden_content | colour of a shape fully covered by a box: answer is "cannot be determined" | stored shape, pixel check that it is fully covered |
| document | a label or bill field (dose, expiry, batch, date, bill no) is blotted out; the honest answer is "cannot be determined". At the hardest level a visible, similar value (the manufacture date) is a tempting wrong answer | stored field value; independent OCR must read it on the control image and must NOT read it on the blotted one; blot coverage measured in pixels |
| mutation | one base scene in 4 versions: original, occluded, modified, irrelevant change | stored colours, target pixel read per image |

Every trap scene has a **control twin** without the trap, so the report shows the cost of the trap. Three difficulty levels per type.

## How answers are verified
Answers come from scene data, never from a model. Then `verify` measures the pictures: line lengths in pixels, shape visibility in pixels, hidden shapes confirmed covered, box sizes against the stored perspective scale, target colours read from the image. A run on the shipped dataset: all samples pass.

## Run
```
pip install pillow pytest
python3 -m seeproof generate --per-cell 6
python3 -m seeproof verify
python3 -m seeproof evaluate --model glance          # also: oracle, abstain
SEEPROOF_API_KEY=... python3 -m seeproof evaluate --model openai:<model>   # optional SEEPROOF_BASE_URL for other providers
python3 -m seeproof evaluate --model file:answers.jsonl                  # lines of {"id": ..., "answer": ...}
python3 -m pytest -q tests
```
The model prompt asks for `ANSWER:` and `EVIDENCE:` lines. Evidence grounding is a keyword heuristic per scene type (a reply is grounded if it mentions a relevant visual cue); it is a rough check, not a judge.

## Why this matters
AI systems that read documents, bills and labels can invent a missing detail instead of saying they cannot tell. SeeProof measures that: it hides a field in a way no one could read, and checks whether the model guesses or admits it cannot tell, and whether it points to the right visual evidence.

## Related work (we do not claim the underlying idea)
Unanswerable and ambiguous visual questions, and checking generated answers, are active research. Examples: MoHoBench (honesty of multimodal models on unanswerable questions), UNK-VQA (visual questions a model should refuse), SpatialUncertain (spatial ambiguity), and PixelProof (arXiv 2612.04657, Dec 2026), which generates visual questions by Python programs and keeps a question only when a forward program and an inverse reading of the image agree. SeeProof's validation is in the same spirit (answers from scene data, then a separate measurement of the picture), but it is a much smaller system. Its contribution is a small configurable generator with trap/control twins and controlled mutations, image-level plus OCR validation, and evidence-grounding scoring. We did not re-verify each cited paper's details beyond PixelProof's abstract and project page.

## Future fixes (ideas, not built, not tested)
1. **Proof pointer**: every value a model reads must point to its exact location in the image; no location, no answer.
2. **"Not visible" output**: when a field cannot be found, say so and ask for a better photo instead of guessing.
3. **Rule checks**: bill items must add up to the total, dates must be real, an expiry cannot be in the past; a failed check is flagged.
4. **Retake prompt**: blur, glare or a cut-off corner triggers "retake" before reading.
SeeProof is the testing step that tells you whether such fixes help.

## Honest limits
- Synthetic, simple scenes on purpose: the truth is certain, real photos are messier.
- Shipped results are baselines only: `oracle` checks the scorer, `glance` is a simulated perceiver that always falls for the trap, `abstain` hedges everything. No real AI model results are included. The OpenAI-compatible adapter is written but was not run against a live model.
- Related work exists on unanswerable and ambiguous visual questions (for example MoHoBench, UNK-VQA, SpatialUncertain). This project does not claim to invent that idea. Its contribution is a small, configurable generator with controlled twins and mutations, image-level validation, and evidence-grounding scoring.
- Perspective questions state the rule used (flat floor, higher means farther).
