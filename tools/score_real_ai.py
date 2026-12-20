"""Score real AI answers collected with the prompt pack in samples/real-ai/prompts.json.

    python tools/score_real_ai.py --guide     # rewrite samples/real-ai/PROMPTS.md from prompts.json
    python tools/score_real_ai.py             # score data/real-ai/ -> reports/real-ai.md and .json

Answers stay local (data/ is gitignored). Save them as data/real-ai/<tool>/<lang>/<nn>.txt, for example
data/real-ai/chatgpt/hi/07.txt, or put all of one language in data/real-ai/<tool>/<lang>/answers.txt with a line
"=== 07 ===" before each answer. <tool> is any name you choose (chatgpt, gemini, copilot...).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "ai-to-human" / "scripts"))

from aitoh.core.analyze import analyze  # noqa: E402

PACK = ROOT / "samples" / "real-ai" / "prompts.json"
ANSWERS = ROOT / "data" / "real-ai"
REPORT = ROOT / "reports"
NAMES = {"en": "English", "es": "Spanish", "fr": "French", "pt": "Portuguese", "hi": "Hindi", "mr": "Marathi",
         "zh": "Chinese", "ja": "Japanese"}


def prompts() -> Dict[str, List[str]]:
    pack = json.loads(PACK.read_text(encoding="utf-8"))["languages"]
    return {lang: [task.format(t=topic) for topic in v["topics"] for task in v["tasks"]] for lang, v in pack.items()}


def write_guide() -> None:
    lines = ["# Real AI text: prompt pack", "",
             "The scores in `reports/bulk-samples.md` mostly come from template text. This pack measures the skill "
             "on what today's AI tools actually write.", "",
             "1. Open a fresh chat in the tool you want to test (ChatGPT, Gemini, Copilot...). No custom "
             "instructions, no memory, default settings.",
             "2. Paste each prompt below unchanged, one per chat or one after another, and copy the answer.",
             "3. Save it as `data/real-ai/<tool>/<lang>/<nn>.txt` (for example `data/real-ai/chatgpt/hi/07.txt`). "
             "Or paste all answers of one language into `data/real-ai/<tool>/<lang>/answers.txt`, each after a "
             "line like `=== 07 ===`.",
             "4. Run `python tools/score_real_ai.py`. The result goes to `reports/real-ai.md`.", "",
             "`data/` is gitignored, so the answers stay on this machine.", ""]
    for lang, ps in prompts().items():
        lines += [f"## {NAMES[lang]} (`{lang}`)", ""]
        lines += [f"{k:02d}. {p}" for k, p in enumerate(ps, start=1)]
        lines.append("")
    out = PACK.parent / "PROMPTS.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")


def collect() -> Dict[Tuple[str, str], List[Tuple[str, str]]]:
    """(tool, lang) -> [(answer id, text)]."""
    got: Dict[Tuple[str, str], List[Tuple[str, str]]] = {}
    if not ANSWERS.exists():
        return got
    for d in sorted(p for p in ANSWERS.glob("*/*") if p.is_dir()):
        tool, lang = d.parent.name, d.name
        items = []
        for f in sorted(d.glob("*.txt")):
            text = f.read_text(encoding="utf-8")
            if f.stem == "answers":
                parts = re.split(r"^===\s*(\d+)\s*===\s*$", text, flags=re.M)
                items += [(f"{int(parts[k]):02d}", parts[k + 1].strip()) for k in range(1, len(parts) - 1, 2)]
            else:
                items.append((f.stem, text.strip()))
        items = [(i, t) for i, t in items if len(t) >= 40]
        if items:
            got[(tool, lang)] = items
    return got


def score() -> int:
    got = collect()
    if not got:
        print(f"no answers under {ANSWERS.relative_to(ROOT)}; see samples/real-ai/PROMPTS.md", file=sys.stderr)
        return 2
    human = {}
    bulk = REPORT / "bulk-samples.json"
    if bulk.exists():
        for r in json.loads(bulk.read_text(encoding="utf-8")):
            if r["category"].startswith("human-prose-"):
                human[r["category"].split("-")[-1]] = round(100 - r["score_pct"], 1)
    rows = []
    for (tool, lang), items in sorted(got.items()):
        flagged, scores, rules = 0, [], {}
        for _, text in items:
            segs = analyze(text, lang=lang).segments
            flagged += any(s.decision == "rewrite" for s in segs)
            scores.append(max((s.score for s in segs), default=0.0))
            for s in segs:
                for f in s.findings:
                    rules[f.rule] = rules.get(f.rule, 0) + 1
        rows.append({"tool": tool, "lang": lang, "n": len(items), "flagged_pct": round(100 * flagged / len(items), 1),
                     "mean_score": round(sum(scores) / len(scores), 2),
                     "human_false_flag_pct": human.get(lang),
                     "top_rules": sorted(rules.items(), key=lambda kv: -kv[1])[:4]})
    REPORT.mkdir(exist_ok=True)
    (REPORT / "real-ai.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["# Real AI text", "",
          f"Scored on {time.strftime('%Y-%m-%d')} from answers collected with `samples/real-ai/prompts.json`. "
          "\"Flagged\" is the share the skill would rewrite. \"Human flagged\" is the false-alarm rate on real human "
          "text in the same language, from `reports/bulk-samples.md`.", "",
          "| Tool | Language | Answers | Flagged | Mean score | Human flagged | Rules that fired most |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        top = ", ".join(f"{k} ({v})" for k, v in r["top_rules"])
        hum = "" if r["human_false_flag_pct"] is None else f"{r['human_false_flag_pct']}%"
        md.append(f"| {r['tool']} | {r['lang']} | {r['n']} | **{r['flagged_pct']}%** | {r['mean_score']} | {hum} | {top} |")
    (REPORT / "real-ai.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    for r in rows:
        print(f"{r['tool']:10s} {r['lang']}  {r['n']:3d} answers  flagged {r['flagged_pct']:5.1f}%")
    print("wrote reports/real-ai.md")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--guide", action="store_true", help="rewrite samples/real-ai/PROMPTS.md")
    args = ap.parse_args()
    if args.guide:
        write_guide()
        return 0
    return score()


if __name__ == "__main__":
    sys.exit(main())
