"""Mine over-represented AI phrases from a DEVELOPMENT split (slop-forensics method, reference.md R§4).

    python tools/mine_phrases.py en      # writes skills/.../data/rules/en.mined.json
    python tools/mine_phrases.py zh
    python tools/mine_phrases.py en --coling   # writes en.mined-coling.json from newer models

Method: document frequency of word n-grams (en) or character n-grams (zh) in AI vs human answers to
the SAME questions (HC3), keep phrases that are much more frequent in AI text. Only the development
half is used here; tools/eval.py measures on the held-out half, so mined rules cannot inflate the score.

--coling mines from the COLING 2025 TRAIN split (GPT-4o, Llama-3-70B, Gemma-2-9B in English; GPT-3 and
GPT-3.5 in Chinese) against human text from the same tasks plus the HC3 human development half. The bulk
test sets use the dev split, which shares no rows with train. A phrase must show up in every model's text,
so one model's habit or one prompt's wording is not enough on its own.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen  # noqa: E402

RULES = ROOT / "skills/ai-to-human/scripts/aitoh/data/rules"
STOP_EN = set("the a an of to and or in on for with is are was were be been it this that as at by from "
              "you your i we they he she his her their our its not no but if so can will would could should "
              "do does did have has had there what which who when where how why".split())


def split(items, frac=0.5):
    k = int(len(items) * frac)
    return items[:k], items[k:]


def ngrams_en(text: str):
    toks = re.findall(r"[a-z']+", text.lower())
    out = set()
    for n in (2, 3, 4):
        for i in range(len(toks) - n + 1):
            g = toks[i:i + n]
            if all(t in STOP_EN for t in g):
                continue
            out.add(" ".join(g))
    return out


def ngrams_zh(text: str):
    out = set()
    for run in re.findall(r"[一-鿿]+", text):
        for n in (2, 3, 4):
            for i in range(len(run) - n + 1):
                out.add(run[i:i + n])
    return out


def mine(lang: str, top: int = 60, min_df: float = 0.01, min_ratio: float = 8.0):
    data = gen.hc3(lang)
    ai_dev, _ = split(data["ai"])
    hu_dev, _ = split(data["human"])
    fn = ngrams_en if lang == "en" else ngrams_zh
    ca, ch = Counter(), Counter()
    for t in ai_dev:
        ca.update(fn(t))
    for t in hu_dev:
        ch.update(fn(t))
    na, nh = len(ai_dev), len(hu_dev)
    rows = []
    for g, c in ca.items():
        dfa = c / na
        if dfa < min_df:
            continue
        dfh = ch.get(g, 0) / nh
        ratio = (dfa + 1e-4) / (dfh + 1e-4)
        if ratio >= min_ratio:
            rows.append((ratio * dfa, ratio, dfa, dfh, g))
    rows.sort(reverse=True)
    kept = []
    for row in rows:
        g = row[4]
        if any(g in k[4] or k[4] in g for k in kept):  # drop overlapping n-grams, keep the stronger one
            continue
        kept.append(row)
        if len(kept) >= top:
            break
    return kept, na, nh


COLING_TRAIN = ROOT / "data" / "raw" / "coling2025" / "train"


def _coling_rows(name: str) -> list:
    p = COLING_TRAIN / f"{name}.jsonl"
    if not p.exists():
        raise SystemExit(f"{p} missing: run python tools/fetch_data.py coling-train")
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _existing_patterns(lang: str) -> list:
    """Lexicon phrases already in the hand-written pack, so a mined phrase never counts the same words twice."""
    pack = json.loads((RULES / f"{lang}.json").read_text(encoding="utf-8"))
    return [p.lower() for r in pack["rules"] if r.get("kind") == "lexicon" for p in r.get("patterns", [])]


def _overlaps(g: str, existing: list, lang: str) -> bool:
    if lang != "en":
        return any(g in e or e in g for e in existing)
    gw = f" {g} "
    return any(f" {e.strip(' ,')} " in gw or gw in f" {e.strip(' ,')} " for e in existing)


def mine_coling(lang: str, top: int = 80, min_df: float = 0.015, min_ratio: float = 40.0,
                min_model_df: float = 0.003):
    if lang == "en":
        ai = {m: [r["text"] for r in _coling_rows(f"en-{m}")] for m in ("gpt4o", "llama3-70b", "gemma2-9b")}
        human = [r["text"] for r in _coling_rows("en-human")] + split(gen.hc3("en")["human"])[0][:3000]
        stop = STOP_EN | {"also", "more", "than", "then", "them", "these", "those", "into", "such", "some",
                          "other", "about", "just", "like", "very", "most", "many", "much", "only", "each"}

        def fn(t):
            words = {w for w in re.findall(r"[a-z']+", t.lower()) if len(w) > 4 and w not in stop}
            return ngrams_en(t) | words
    else:
        rows = _coling_rows("zh-ai")
        ai = {m: [r["text"] for r in rows if r["model"] == m] for m in sorted({r["model"] for r in rows})}
        human = [r["text"] for r in _coling_rows("zh-human")] + split(gen.hc3("zh")["human"])[0][:3000]
        fn = ngrams_zh
    ch = Counter()
    for t in human:
        ch.update(fn(t))
    cms = {}
    for m, ts in ai.items():
        cms[m] = Counter()
        for t in ts:
            cms[m].update(fn(t))
    existing = _existing_patterns(lang)
    nh = len(human)
    rows_out = []
    for g in set().union(*cms.values()):
        dfs = [cms[m][g] / len(ai[m]) for m in ai]
        dfa = sum(dfs) / len(dfs)
        if dfa < min_df or min(dfs) < min_model_df:
            continue
        dfh = ch.get(g, 0) / nh
        ratio = (dfa + 1e-4) / (dfh + 1e-4)
        if ratio >= min_ratio and not _overlaps(g, existing, lang):
            rows_out.append((ratio * dfa, ratio, dfa, dfh, g))
    rows_out.sort(reverse=True)
    kept = []
    for row in rows_out:
        g = row[4]
        if any(g in k[4] or k[4] in g for k in kept):
            continue
        kept.append(row)
        if len(kept) >= top:
            break
    return kept, sum(len(v) for v in ai.values()), nh, sorted(ai)


def main_coling(lang: str) -> int:
    kept, na, nh, models = mine_coling(lang)
    hi = [r[4] for r in kept if r[1] >= 80]
    med = [r[4] for r in kept if r[1] < 80]
    src = (f"R§4 slop-forensics method on the COLING 2025 MGT train split ({lang}): {na} texts from "
           f"{', '.join(models)} vs {nh} human texts (same tasks + HC3 human dev half); in every model's text, "
           "document-frequency ratio >= 40, df >= 1.5% (tools/mine_phrases.py --coling)")
    rules = []
    if hi:
        rules.append({"id": f"{lang}.mined-recent-strong", "kind": "lexicon", "applies_to": ["prose"],
                      "languages": [lang], "severity": "medium", "patterns": hi, "flag_only": False,
                      "fix_hint": "Wording newer chat models overuse: say the specific thing instead.", "source": src})
    if med:
        rules.append({"id": f"{lang}.mined-recent", "kind": "lexicon", "applies_to": ["prose"], "languages": [lang],
                      "severity": "low", "patterns": med, "flag_only": False,
                      "fix_hint": "Far more common in recent AI text than human text: rephrase or cut.", "source": src})
    out = RULES / f"{lang}.mined-coling.json"
    out.write_text(json.dumps({"schema": 1, "description": "Mined phrases from newer models. Generated; do not edit.",
                               "rules": rules}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{out.name}: {len(hi)} strong + {len(med)} other phrases")
    for r in kept:
        print(f"  {r[1]:6.1f}x  ai {100 * r[2]:4.1f}%  human {100 * r[3]:4.2f}%  {r[4]}")
    return 0


def main() -> int:
    lang = sys.argv[1] if len(sys.argv) > 1 else "en"
    if "--coling" in sys.argv[2:]:
        return main_coling(lang)
    kept, na, nh = mine(lang)
    hi = [r[4] for r in kept if r[1] >= 25]
    med = [r[4] for r in kept if r[1] < 25]
    src = (f"R§4 slop-forensics method applied to HC3 ({lang}) development split: {na} AI vs {nh} human answers; "
           "document-frequency ratio >= 8, df >= 1% (tools/mine_phrases.py)")
    rules = []
    if hi:
        rules.append({"id": f"{lang}.mined-strong", "kind": "lexicon", "applies_to": ["prose"], "languages": [lang],
                      "severity": "medium", "patterns": hi, "flag_only": False,
                      "fix_hint": "Stock chatbot phrasing: say it plainly or cut it.", "source": src})
    if med:
        rules.append({"id": f"{lang}.mined", "kind": "lexicon", "applies_to": ["prose"], "languages": [lang],
                      "severity": "low", "patterns": med, "flag_only": False,
                      "fix_hint": "Phrase far more common in AI answers than human ones: rephrase or cut.",
                      "source": src})
    out = RULES / f"{lang}.mined.json"
    out.write_text(json.dumps({"schema": 1, "description": "Mined phrases (tier-B method). Generated; do not edit.",
                               "rules": rules}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{out.name}: {len(hi)} strong + {len(med)} other phrases")
    for r in kept[:40]:
        print(f"  {r[1]:6.1f}x  ai {100 * r[2]:4.1f}%  human {100 * r[3]:4.2f}%  {r[4]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
