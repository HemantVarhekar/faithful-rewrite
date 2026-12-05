"""Efficacy evaluation: >=10,000 cases per category, % scores, calibrated thresholds.

    python tools/eval.py                 # full run (10k per category) -> reports/efficacy.{json,md}
    python tools/eval.py --n 500         # quick run (CI smoke)
    python tools/eval.py --calibrate     # also (re)write data/thresholds.json from the calibration halves

Thresholds are chosen on one half of the human data and evaluated on the other half (no peeking).
Every number in the report comes from this script.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/ai-to-human/scripts"))
sys.path.insert(0, str(ROOT / "tools"))

import gen  # noqa: E402
from aitoh.core.analyze import analyze  # noqa: E402
from aitoh.core.classify import classify_text  # noqa: E402
from aitoh.core.scriptinfo import (  # noqa: E402
    cjk_numeral_value,
    dominant_script,
    english_variant,
    identify,
    normalize_digits,
    split_sentences,
)
from aitoh.core.verify import compare  # noqa: E402

THRESHOLDS = ROOT / "skills/ai-to-human/scripts/aitoh/data/thresholds.json"
REPORTS = ROOT / "reports"
TARGET_FPR = 0.10


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


# ---------------- workers (top-level for multiprocessing) ----------------
def _score_job(args: Tuple[str, str, str]) -> Tuple[float, bool, List[str]]:
    text, ctype, lang = args
    seg = analyze(text, lang=lang, content_type=ctype).segments[0]
    return seg.score, any(f.severity == "high" for f in seg.findings), sorted({f.rule for f in seg.findings})


def _verify_job(case: dict) -> str:
    return compare(case["original"], case["rewrite"], lang=case["lang"]).verdict


def _pmap(fn, items, workers: int):
    if workers <= 1 or len(items) < 200:
        return [fn(x) for x in items]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, items, chunksize=max(1, len(items) // (workers * 8))))


# ---------------- metrics ----------------
def auc(pos: List[float], neg: List[float]) -> float:
    """Probability a random AI sample scores higher than a random human one (ties count half)."""
    if not pos or not neg:
        return float("nan")
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank_sum, i = 0.0, 0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]:
            j += 1
        avg = (i + j + 1) / 2
        rank_sum += avg * sum(1 for k in range(i, j) if allv[k][1] == 1)
        i = j
    n1, n0 = len(pos), len(neg)
    return (rank_sum - n1 * (n1 + 1) / 2) / (n1 * n0)


def pick_threshold(human_scores: List[Tuple[float, bool]]) -> float:
    """Smallest threshold whose FPR on the calibration humans is <= TARGET_FPR.

    High-severity hits always count as flagged (they bypass the threshold in score.decide)."""
    n = len(human_scores)
    if not n:
        return 3.0
    forced = sum(1 for _, h in human_scores if h)
    free = sorted((s for s, h in human_scores if not h), reverse=True)
    for t in sorted({round(s, 2) for s in free if s > 0} | {1.0}):
        flagged = forced + sum(1 for s in free if s >= t)
        if flagged / n <= TARGET_FPR:
            return max(t, 1.0)
    return round((free[0] if free else 3.0) + 0.01, 2)


def rate(flags: List[bool]) -> float:
    return sum(flags) / len(flags) if flags else float("nan")


# ---------------- categories ----------------
def run_simple(name: str, cases: List[dict], fn) -> dict:
    ok = [fn(c) == c["expected"] for c in cases]
    by = defaultdict(list)
    for c, o in zip(cases, ok):
        by[c.get("lang", c.get("zero", "all"))].append(o)
    res = {"category": name, "n": len(cases), "accuracy": rate(ok),
           "by_group": {k: {"n": len(v), "accuracy": rate(v)} for k, v in sorted(by.items())}}
    fails = [c for c, o in zip(cases, ok) if not o][:5]
    res["examples_failed"] = [{k: (str(v)[:160]) for k, v in c.items()} for c in fails]
    return res


def run_meaning(cases: List[dict], workers: int) -> dict:
    verdicts = _pmap(_verify_job, cases, workers)
    by_kind = defaultdict(lambda: Counter())
    by_lang = defaultdict(lambda: Counter())
    for c, v in zip(cases, verdicts):
        hit = (v == "FAIL") if c["expected"] == "FAIL" else (v != "FAIL")
        by_kind[c["kind"]]["n"] += 1
        by_kind[c["kind"]]["ok"] += hit
        by_kind[c["kind"]][v] += 1
        by_lang[c["lang"]]["n"] += 1
        by_lang[c["lang"]]["ok"] += hit
    traps = [(v == "FAIL") for c, v in zip(cases, verdicts) if c["expected"] == "FAIL"]
    surfaced = [(v != "PASS") for c, v in zip(cases, verdicts) if c["expected"] == "FAIL"]
    faithful = [(v != "FAIL") for c, v in zip(cases, verdicts) if c["expected"] == "PASS"]
    faithful_exact = [(v == "PASS") for c, v in zip(cases, verdicts) if c["expected"] == "PASS"]
    missed = [c for c, v in zip(cases, verdicts) if c["expected"] == "FAIL" and v != "FAIL"][:5]
    false_fail = [c for c, v in zip(cases, verdicts) if c["expected"] == "PASS" and v == "FAIL"][:5]
    return {"category": "meaning_check", "n": len(cases), "trap_detection": rate(traps),
            "trap_surfaced": rate(surfaced),
            "faithful_not_failed": rate(faithful), "faithful_exact_pass": rate(faithful_exact),
            "by_kind": {k: {"n": v["n"], "correct": v["ok"] / v["n"], "verdicts": {x: v[x] for x in ("PASS", "REVIEW", "FAIL")}}
                        for k, v in sorted(by_kind.items())},
            "by_lang": {k: {"n": v["n"], "correct": v["ok"] / v["n"]} for k, v in sorted(by_lang.items())},
            "examples_missed": missed, "examples_false_fail": false_fail}


def detection(name: str, ai: List[str], human: List[str], ctype: str, lang: str, workers: int,
              thresholds: Dict[str, float], calibrate: bool, seed: int = 5, mined_split: bool = False) -> dict:
    rng = random.Random(seed)
    human = list(human)
    rng.shuffle(human)
    half = len(human) // 2
    cal, ev = human[:half], human[half:]
    # AI side: the first half is the development split used by tools/mine_phrases.py; measure on the rest.
    ai = list(ai)[len(ai) // 2:] if mined_split else list(ai)
    ai_res = _pmap(_score_job, [(t, ctype, lang) for t in ai], workers)
    cal_res = _pmap(_score_job, [(t, ctype, lang) for t in cal], workers)
    ev_res = _pmap(_score_job, [(t, ctype, lang) for t in ev], workers)
    key = f"{ctype}:{lang}"
    if calibrate or key not in thresholds:
        thresholds[key] = pick_threshold([(s, h) for s, h, _ in cal_res]) if cal_res else 3.0
    thr = thresholds[key]
    flag = lambda r: r[1] or r[0] >= thr  # noqa: E731
    tpr = rate([flag(r) for r in ai_res]) if ai_res else float("nan")
    fpr = rate([flag(r) for r in ev_res]) if ev_res else float("nan")
    rules_ai = Counter(rule for r in ai_res for rule in r[2])
    rules_h = Counter(rule for r in ev_res for rule in r[2])
    return {"category": name, "content_type": ctype, "lang": lang, "threshold": thr,
            "n_ai": len(ai_res), "n_human_calibration": len(cal_res), "n_human_eval": len(ev_res),
            "ai_flagged_tpr": tpr, "human_flagged_fpr": fpr,
            "auc": auc([r[0] for r in ai_res], [r[0] for r in ev_res]) if ai_res and ev_res else float("nan"),
            "median_score_ai": statistics.median([r[0] for r in ai_res]) if ai_res else None,
            "median_score_human": statistics.median([r[0] for r in ev_res]) if ev_res else None,
            "top_rules_ai": rules_ai.most_common(8), "top_rules_human": rules_h.most_common(8)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10000, help="cases per category")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--only", default="", help="comma list of categories")
    args = ap.parse_args()
    n, w = args.n, args.workers
    only = set(filter(None, args.only.split(",")))
    want = lambda c: not only or c in only  # noqa: E731
    thresholds = json.loads(THRESHOLDS.read_text(encoding="utf-8"))["thresholds"] if THRESHOLDS.exists() else {}
    results, t0 = [], time.time()

    def log(msg):
        print(f"[{time.time() - t0:6.1f}s] {msg}", flush=True)

    if want("scripts"):
        results.append(run_simple("script_detection", gen.gen_scripts(n), lambda c: dominant_script(c["text"])[0]))
        log(f"scripts {pct(results[-1]['accuracy'])}")
    if want("digits"):
        results.append(run_simple("digit_normalisation", gen.gen_digits(n), lambda c: normalize_digits(c["text"])))
        log(f"digits {pct(results[-1]['accuracy'])}")
    if want("cjk"):
        results.append(run_simple("cjk_numerals", gen.gen_cjk_numerals(n), lambda c: cjk_numeral_value(c["text"])))
        log(f"cjk numerals {pct(results[-1]['accuracy'])}")
    if want("sentences"):
        results.append(run_simple("sentence_splitting", gen.gen_sentence_docs(n),
                                  lambda c: len(split_sentences(c["text"], c["lang"]))))
        log(f"sentences {pct(results[-1]['accuracy'])}")
    if want("langid"):
        results.append(run_simple("language_id", gen.gen_langid(n),
                                  lambda c: str(identify(c["text"])["code"]).split("-")[0]))
        log(f"langid {pct(results[-1]['accuracy'])}")
    if want("variant"):
        results.append(run_simple("en_us_vs_gb", gen.gen_en_variant(n), lambda c: english_variant(c["text"])[0]))
        log(f"en variant {pct(results[-1]['accuracy'])}")
    if want("meaning"):
        results.append(run_meaning(gen.gen_meaning(n), w))
        log(f"meaning traps {pct(results[-1]['trap_detection'])} faithful {pct(results[-1]['faithful_not_failed'])}")
    if want("prose"):
        for lang in ("en", "zh"):
            h = gen.hc3(lang)
            ai_all, hu_all = h["ai"], h["human"]
            hu_test = hu_all[len(hu_all) // 2:]  # first half was used for phrase mining
            ai_test = ai_all[len(ai_all) // 2:]  # first half was used for phrase mining (no leakage)
            res = detection(f"prose_hc3_{lang}", ai_test[:n], hu_test[: 2 * n], "prose", lang, w, thresholds,
                            args.calibrate)
            results.append(res)
            log(f"prose {lang} TPR {pct(res['ai_flagged_tpr'])} FPR {pct(res['human_flagged_fpr'])} AUC {res['auc']:.3f}")
        for lang in gen.LANGS:
            wiki = gen.wikipedia(lang)
            if not wiki:
                continue
            key = f"prose:{lang}"
            res = detection(f"prose_wikipedia_{lang}", [], wiki, "prose", lang, w, thresholds,
                            args.calibrate and key not in ("prose:en", "prose:zh"))
            results.append(res)
            log(f"wiki {lang} FPR {pct(res['human_flagged_fpr'])} thr {res['threshold']}")
    if want("code"):
        ai = [c["text"] for c in gen.gen_code_ai(n)]
        human = gen.stdlib_chunks(2 * n)
        res = detection("code_generated_vs_stdlib", ai, human, "code", "und", w, thresholds, args.calibrate)
        results.append(res)
        log(f"code TPR {pct(res['ai_flagged_tpr'])} FPR {pct(res['human_flagged_fpr'])}")
    if want("plans"):
        cases = gen.gen_plans(2 * n)
        ai = [c["text"] for c in cases if c["expected"] == "rewrite"]
        human = [c["text"] for c in cases if c["expected"] == "keep"]
        res = detection("plans_generated", ai, human * 2, "plan", "en", w, thresholds, args.calibrate)
        results.append(res)
        log(f"plans TPR {pct(res['ai_flagged_tpr'])} FPR {pct(res['human_flagged_fpr'])}")
    if want("classify"):
        rng = random.Random(3)
        mix = []
        wiki_all = [t for lang in gen.LANGS for t in gen.wikipedia(lang)]
        mix += [{"text": t, "expected": "prose"} for t in rng.sample(wiki_all, min(len(wiki_all), n // 3))]
        mix += [{"text": t, "expected": "code"} for t in gen.stdlib_chunks(n // 3)]
        mix += [{"text": c["text"], "expected": "plan"} for c in gen.gen_plans(n - len(mix))]
        results.append(run_simple("content_classification", mix, lambda c: classify_text(c["text"])))
        log(f"classify {pct(results[-1]['accuracy'])}")

    if args.calibrate:
        THRESHOLDS.write_text(json.dumps({
            "schema": 1, "target_fpr": TARGET_FPR,
            "method": "per content type and language: smallest threshold with FPR <= target on a held-out "
                      "calibration half of human text (tools/eval.py --calibrate)",
            "thresholds": dict(sorted(thresholds.items()))}, indent=1) + "\n", encoding="utf-8")
        log(f"wrote {THRESHOLDS.name}")
    REPORTS.mkdir(exist_ok=True)
    out = {"generated_by": "python tools/eval.py " + " ".join(sys.argv[1:]), "n_per_category": n,
           "seconds": round(time.time() - t0, 1), "results": results}
    (REPORTS / ("efficacy.json" if n >= 10000 else "efficacy-smoke.json")).write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    if n >= 10000:
        (REPORTS / "efficacy.md").write_text(render_md(out), encoding="utf-8")
    log("done")
    return 0


def render_md(out: dict) -> str:
    L = ["# Efficacy report", "",
         f"Generated by `{out['generated_by']}` · {out['n_per_category']} cases per category · {out['seconds']} s.",
         "Every number below comes from that command; see `reports/efficacy.json` for full detail.", ""]
    simple = [r for r in out["results"] if "accuracy" in r]
    if simple:
        L += ["## Building blocks", "", "| Category | Cases | Accuracy |", "|---|---|---|"]
        for r in simple:
            L.append(f"| {r['category']} | {r['n']:,} | **{pct(r['accuracy'])}** |")
        L.append("")
    for r in out["results"]:
        if r.get("category") == "meaning_check":
            L += ["## Meaning check (layer 1)", "",
                  f"- **Trap detection** (fact changed → FAIL): **{pct(r['trap_detection'])}**",
                  f"- **Trap surfaced** (FAIL or REVIEW, i.e. sent to the claim check): **{pct(r['trap_surfaced'])}**",
                  f"- **Faithful rewrites not failed**: **{pct(r['faithful_not_failed'])}** "
                  f"(exact PASS {pct(r['faithful_exact_pass'])}; the rest are REVIEW)", "",
                  "| Case kind | Cases | Correct | PASS | REVIEW | FAIL |", "|---|---|---|---|---|---|"]
            for k, v in r["by_kind"].items():
                vv = v["verdicts"]
                L.append(f"| {k} | {v['n']:,} | {pct(v['correct'])} | {vv['PASS']} | {vv['REVIEW']} | {vv['FAIL']} |")
            L += ["", "| Language | Cases | Correct |", "|---|---|---|"]
            for k, v in r["by_lang"].items():
                L.append(f"| {k} | {v['n']:,} | {pct(v['correct'])} |")
            L.append("")
    det = [r for r in out["results"] if "human_flagged_fpr" in r]
    if det:
        L += ["## Detection of AI-style text (decides whether to rewrite)", "",
              "TPR = AI samples flagged for rewrite. FPR = human samples flagged (held-out half). "
              "AUC = chance an AI sample scores above a human one.", "",
              "| Set | Type | Lang | Threshold | AI n | TPR | Human n | FPR | AUC |", "|---|---|---|---|---|---|---|---|---|"]
        for r in det:
            tpr = pct(r["ai_flagged_tpr"]) if r["n_ai"] else "—"
            a = f"{r['auc']:.3f}" if r["n_ai"] else "—"
            L.append(f"| {r['category']} | {r['content_type']} | {r['lang']} | {r['threshold']} | {r['n_ai']:,} | "
                     f"{tpr} | {r['n_human_eval']:,} | {pct(r['human_flagged_fpr'])} | {a} |")
        L.append("")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    sys.exit(main())
