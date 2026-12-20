"""Outside check with Fast-DetectGPT (Bao et al., ICLR 2024, arXiv 2310.05130), run locally on CPU.

    python tools/fast_detectgpt.py score --model EleutherAI/gpt-neo-1.3B --in texts.jsonl --out scores.jsonl
    python tools/fast_detectgpt.py report --scores scores.jsonl --out reports/fast-detectgpt.md

Fast-DetectGPT is not part of the skill and is not trained on any of our data. It scores how much more
predictable a text is than what the same language model would sample in its place (the analytic
"sampling discrepancy", white-box setting: one model samples and scores). Higher means more machine-like.

Needs torch and transformers (not used by the skill itself). Built mainly for English: scores for other
languages are much less reliable. The threshold is set on human text only, at a 5% false-flag rate.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

MAX_TOKENS = 256


def load(model_name: str):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.set_num_threads(max(1, torch.get_num_threads()))
    tok = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=torch.float32)
    model.eval()
    return tok, model


def discrepancy(text: str, tok, model) -> float:
    """Analytic sampling discrepancy from the paper's reference code, for one text."""
    import torch

    ids = tok(text, return_tensors="pt", truncation=True, max_length=MAX_TOKENS).input_ids
    if ids.shape[1] < 16:
        return float("nan")
    with torch.no_grad():
        logits = model(ids).logits[:, :-1].float()
    labels = ids[:, 1:]
    lprobs = torch.log_softmax(logits, dim=-1)
    probs = torch.softmax(logits, dim=-1)
    ll = lprobs.gather(-1, labels.unsqueeze(-1)).squeeze(-1)
    mean_ref = (probs * lprobs).sum(-1)
    var_ref = (probs * lprobs.square()).sum(-1) - mean_ref.square()
    return float((ll.sum() - mean_ref.sum()) / var_ref.sum().sqrt())


def cmd_score(a) -> int:
    rows = [json.loads(ln) for ln in Path(a.inp).read_text(encoding="utf-8").splitlines() if ln.strip()]
    out = Path(a.out)
    done = set()
    if out.exists():
        done = {json.loads(ln)["key"] for ln in out.read_text(encoding="utf-8").splitlines() if ln.strip()}
    tok, model = load(a.model)
    t0, k = time.time(), 0
    with out.open("a", encoding="utf-8") as f:
        for row in rows:
            if row["key"] in done:
                continue
            s = discrepancy(row["text"], tok, model)
            f.write(json.dumps({"key": row["key"], "set": row["set"], "score": s}, ensure_ascii=False) + "\n")
            f.flush()
            k += 1
            if k % 10 == 0:
                print(f"{k} scored, {(time.time() - t0) / k:.1f}s each", flush=True)
    print(f"done: {k} new scores in {time.time() - t0:.0f}s")
    return 0


def auc(pos, neg) -> float:
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def cmd_report(a) -> int:
    rows = [json.loads(ln) for ln in Path(a.scores).read_text(encoding="utf-8").splitlines() if ln.strip()]
    by = {}
    for r in rows:
        if not math.isnan(r["score"]):
            by.setdefault(r["set"], []).append(r["score"])
    human = sorted(by.get(a.human_set, []))
    if not human:
        print(f"no scores for the human set {a.human_set!r}", file=sys.stderr)
        return 2
    thr = human[min(len(human) - 1, int(len(human) * 0.95))]
    lines = [f"Threshold: {thr:.3f} (95th percentile of `{a.human_set}`, so 5% of that human text is flagged).", "",
             "| Set | Texts | Judged AI | Judged human | AUC vs human |", "|---|---|---|---|---|"]
    for name in sorted(by):
        xs = by[name]
        ai = sum(x > thr for x in xs)
        au = "" if name == a.human_set else f"{auc(xs, human):.3f}"
        lines.append(f"| {name} | {len(xs)} | {100 * ai / len(xs):.1f}% | {100 * (len(xs) - ai) / len(xs):.1f}% | {au} |")
    pairs = {}
    for r in rows:
        if r["key"].startswith(("draft/", "rewrite/")) and not math.isnan(r["score"]):
            kind, key = r["key"].split("/", 1)
            pairs.setdefault(key, {})[kind] = r["score"]
    both = [v for v in pairs.values() if len(v) == 2]
    if both:
        lower = sum(v["rewrite"] < v["draft"] for v in both)
        crossed = sum(v["draft"] > thr >= v["rewrite"] for v in both)
        mean_d = sum(v["draft"] for v in both) / len(both)
        mean_r = sum(v["rewrite"] for v in both) / len(both)
        lines += ["", f"Same {len(both)} texts before and after the rewrite: score fell for {lower}; "
                      f"{crossed} went from judged AI to judged human; mean score {mean_d:.2f} -> {mean_r:.2f}."]
    text = "\n".join(lines) + "\n"
    print(text)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score")
    s.add_argument("--model", default="EleutherAI/gpt-neo-1.3B")
    s.add_argument("--in", dest="inp", required=True, help="jsonl rows with key, set, text")
    s.add_argument("--out", required=True)
    r = sub.add_parser("report")
    r.add_argument("--scores", required=True)
    r.add_argument("--human-set", default="human-en-coling")
    r.add_argument("--out", default="")
    a = ap.parse_args()
    return cmd_score(a) if a.cmd == "score" else cmd_report(a)


if __name__ == "__main__":
    sys.exit(main())
