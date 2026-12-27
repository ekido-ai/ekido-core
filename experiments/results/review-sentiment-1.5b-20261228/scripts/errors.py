import collections, json
from pathlib import Path
from ekido_verifier.evaluate import load_model, load_eval_set
from ekido_runtime.llm import generate_answers, load_rows
from ekido_core.recipes import passes
X = Path(__file__).parent
spec = json.loads((X / "config.json").read_text())["spec"]
ckpt = Path(r"<workspace>\ekido-core\.cache\gpu-agent\83f52fc7-a93\attempt_1\checkpoints\step_00000094")
P = ("water bottle|notebook|desk lamp|t-shirt|mug|bedsheet|running shoe|power bank|pillow|scarf|frying pan|backpack").split("|")
test = load_rows(X / "dataset.jsonl", spec["dataset"]["sha256"], split="test")
es = load_eval_set(spec, None, X)
def group(name, model):
    ans = generate_answers(model, model.ekido_tokenizer, es.prompts, max_new_tokens=4, max_prompt_tokens=es.max_prompt_tokens, device="cuda")
    pat = collections.defaultdict(list)
    for r, a in zip(test, ans):
        t = r["text"]
        for p in P: t = t.replace(p, "{p}")
        pat[(r["label"], t)].append((passes(spec["recipe_id"], a, r["label"]), a.strip()))
    print(name, "right", sum(ok for v in pat.values() for ok, _ in v), "of", len(ans))
    for (ref, t), v in sorted(pat.items()): print(f"  {ref:8} {sum(o for o, _ in v)}/{len(v)}", dict(collections.Counter(a for _, a in v)), "|", t)
m, _, _ = load_model(spec, None, "cuda"); group("ORIGINAL", m); del m
import torch; torch.cuda.empty_cache()
m, _, _ = load_model(spec, ckpt, "cuda"); group("TRAINED", m)
print("prompt example:", repr(es.prompts[0]))
