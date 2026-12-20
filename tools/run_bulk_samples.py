"""Run the checker over the local bulk sample set and report a % per category.

    python tools/run_bulk_samples.py                    # text categories + PDFs (minutes)
    python tools/run_bulk_samples.py --images           # also the 1,000 images (OCR: about 1-2 hours on CPU)
    python tools/run_bulk_samples.py --only pdf,image   # just some categories
    python tools/run_bulk_samples.py --limit 100        # first 100 files of each category

Reads samples/bulk/ (build it with tools/make_bulk_samples.py). Writes reports/bulk-samples.md and .json.
Image results are cached per file in samples/bulk/image/results.jsonl, so an interrupted run resumes.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
BULK = ROOT / "samples" / "bulk"
REPORT = ROOT / "reports"
sys.path.insert(0, str(ROOT / "skills" / "ai-to-human" / "scripts"))

from aitoh.core.analyze import analyze  # noqa: E402
from aitoh.core.verify import compare  # noqa: E402

TYPE_OF = {"code": "code", "plan": "plan", "slides": "slides"}


def manifest(cat: str, limit: int) -> List[dict]:
    p = BULK / cat / "manifest.jsonl"
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return rows[:limit] if limit else rows


def pct(a: int, b: int) -> float:
    return round(100.0 * a / b, 1) if b else 0.0


# ---------------- text-like categories (workers are top-level for multiprocessing) ----------------
def _analyze_job(args: Tuple[str, str]) -> dict:
    path, expected_lang = args
    text = Path(path).read_text(encoding="utf-8")
    segs = analyze(text).segments
    flagged = any(s.decision == "rewrite" for s in segs)
    main = max(segs, key=lambda s: len(s.findings) + s.score) if segs else None
    return {"flagged": flagged, "type": main.type if main else "none",
            "lang": main.language.code if main else "und",
            "rules": sorted({f.rule for s in segs for f in s.findings})}


def run_text(cat: str, rows: List[dict], workers: int) -> dict:
    d = BULK / cat
    jobs = [(str(d / r["file"]), r.get("lang", "und")) for r in rows]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_analyze_job, jobs, chunksize=20))
    expected = rows[0]["expected"]
    n = len(res)
    hit = sum(r["flagged"] for r in res) if expected == "rewrite" else sum(not r["flagged"] for r in res)
    out = {"category": cat, "n": n, "expected": expected,
           "metric": "flagged for rewrite" if expected == "rewrite" else "left alone (not flagged)",
           "score_pct": pct(hit, n)}
    want_type = next((v for k, v in TYPE_OF.items() if cat.startswith(k)), "prose")
    out["type_correct_pct"] = pct(sum(r["type"] == want_type for r in res), n)
    langs = [r.get("lang") for r in rows]
    if all(lg and lg != "und" for lg in langs):
        # Strict (en-US vs en-GB) only where the sample states a variant; HC3 and COLING just say "en".
        ok = sum(r["lang"] == lg if "-" in lg else r["lang"].split("-")[0] == lg for r, lg in zip(res, langs))
        out["language_correct_pct"] = pct(ok, n)
    rule_counts: Dict[str, int] = {}
    for r in res:
        for rule in r["rules"]:
            rule_counts[rule] = rule_counts.get(rule, 0) + 1
    out["top_rules"] = sorted(rule_counts.items(), key=lambda kv: -kv[1])[:5]
    models = sorted({r.get("model") for r in rows if r.get("model")})
    if len(models) > 1:
        flag = [r["flagged"] if expected == "rewrite" else not r["flagged"] for r in res]
        out["by_model_pct"] = {m: pct(sum(f for f, row in zip(flag, rows) if row.get("model") == m),
                                      sum(row.get("model") == m for row in rows)) for m in models}
    return out


def run_meaning(cat: str, rows: List[dict], workers: int) -> dict:
    d = BULK / cat
    with ProcessPoolExecutor(workers) as ex:
        verdicts = list(ex.map(_verify_with_lang, [(str(d / r["file"]), r["lang"]) for r in rows], chunksize=20))
    n = len(verdicts)
    if cat == "meaning-broken":
        by_kind: Dict[str, List[int]] = {}
        for r, v in zip(rows, verdicts):
            k = by_kind.setdefault(r.get("kind", "?"), [0, 0])
            k[0] += v == "FAIL"
            k[1] += 1
        return {"category": cat, "n": n, "expected": "FAIL", "metric": "broken rewrite FAILs",
                "score_pct": pct(sum(v == "FAIL" for v in verdicts), n),
                "surfaced_pct": pct(sum(v != "PASS" for v in verdicts), n),
                "by_kind": {k: pct(a, b) for k, (a, b) in sorted(by_kind.items())}}
    return {"category": cat, "n": n, "expected": "PASS", "metric": "faithful rewrite not FAILed",
            "score_pct": pct(sum(v != "FAIL" for v in verdicts), n),
            "clean_pass_pct": pct(sum(v == "PASS" for v in verdicts), n)}


def _verify_with_lang(args: Tuple[str, str]) -> str:
    path, lang = args
    row = json.loads(Path(path).read_text(encoding="utf-8"))
    return compare(row["original"], row["rewrite"], lang=lang).verdict


# ---------------- PDFs ----------------
def _pdf_job(args: Tuple[str, str, str]) -> dict:
    from aitoh.adapters import pdf

    path, src, lang = args
    md = Path(src).read_text(encoding="utf-8")
    v = pdf.verify_pdf(path, md, lang)
    text = pdf.extract(path)["text"]
    segs = analyze(text, lang=lang).segments
    return {"status": v["status"], "similarity": v["text_similarity"], "numbers_ok": not v["numbers_lost"]
            and not v["numbers_added"], "flagged": any(s.decision == "rewrite" for s in segs)}


def run_pdf(rows: List[dict], workers: int) -> dict:
    d = BULK / "pdf"
    jobs = [(str(d / r["file"]), str(d / r["source"]), r["lang"]) for r in rows]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(_pdf_job, jobs, chunksize=10))
    n = len(res)
    by_lang: Dict[str, List[int]] = {}
    for r, row in zip(res, rows):
        k = by_lang.setdefault(row["lang"], [0, 0])
        k[0] += r["status"] == "pass"
        k[1] += 1
    sims = sorted(r["similarity"] for r in res)
    return {"category": "pdf", "n": n, "expected": "pass", "metric": "text read back matches the source",
            "score_pct": pct(sum(r["status"] == "pass" for r in res), n),
            "numbers_ok_pct": pct(sum(r["numbers_ok"] for r in res), n),
            "flagged_pct": pct(sum(r["flagged"] for r in res), n),
            "min_similarity": sims[0] if sims else None,
            "by_lang_pct": {k: pct(a, b) for k, (a, b) in sorted(by_lang.items())}}


# ---------------- images (slow: OCR) ----------------
def run_images(rows: List[dict]) -> dict:
    import difflib

    from aitoh.adapters import image

    d = BULK / "image"
    cache_p = d / "results.jsonl"
    cache = {}
    if cache_p.exists():
        for ln in cache_p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                cache[r["id"]] = r
    out_dir = ROOT / "out" / "bulk-image"
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with cache_p.open("a", encoding="utf-8") as cf:
        last_lang = None
        # one language at a time, so each OCR model loads once
        for k, row in enumerate(sorted(rows, key=lambda r: (r["lang"], r["id"])), start=1):
            if row["id"] in cache:
                continue
            if row["lang"] != last_lang:
                image._reader.cache_clear()
                last_lang = row["lang"]
            path = str(d / row["file"])
            ex = image.extract(path, row["lang"])
            lines = ex["lines"]
            got = [ln["text"] for ln in lines]
            # how well OCR read each true line (best match among OCR lines)
            sims = []
            for truth in row["lines"]:
                best = max((difflib.SequenceMatcher(None, image._norm(truth), image._norm(g)).ratio() for g in got),
                           default=0.0)
                sims.append(round(best, 3))
            # give every OCR line to the true line it reads most like; each true line becomes one edit
            ids_for: Dict[int, List[int]] = {}
            for ln in lines:
                scores = [difflib.SequenceMatcher(None, image._norm(ln["text"]), image._norm(t)).ratio()
                          for t in row["lines"]]
                best = max(range(len(scores)), key=scores.__getitem__)
                if scores[best] >= 0.5:
                    ids_for.setdefault(best, []).extend(ln["ids"])
            edits = [{"ids": sorted(ids_for[i]), "text": row["rewrite"][i]} for i in sorted(ids_for)]
            status = "ocr-missed-line"
            err = None
            if len(ids_for) == len(row["lines"]):
                # Chromium can stall (the 2026-12-10 rerun died at 722 of 1,000 on a screenshot timeout, the
                # image itself built fine alone), so one stuck image must not end a four-hour run.
                for attempt in (1, 2):
                    try:
                        b = image.build(path, edits, str(out_dir / row["file"]), row["lang"], regions=ex["regions"])
                        status, err = b["status"], None
                        break
                    except Exception as e:  # noqa: BLE001 - any failure is recorded, not fatal
                        status, err = "error", f"{type(e).__name__}: {str(e).splitlines()[0][:200]}"
                        print(f"image {row['id']} attempt {attempt}: {err}", flush=True)
            rec = {"id": row["id"], "lang": row["lang"], "read_sims": sims, "status": status}
            if err:
                rec["error"] = err
            cf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            cf.flush()
            cache[row["id"]] = rec
            if k % 25 == 0:
                rate = (time.time() - t0) / max(1, k)
                print(f"image {k}/{len(rows)}  ~{rate:.1f}s each", flush=True)
    res = [cache[r["id"]] for r in rows if r["id"] in cache]
    n = len(res)
    lines_read = [s for r in res for s in r["read_sims"]]
    by_lang: Dict[str, List[int]] = {}
    for r in res:
        k = by_lang.setdefault(r["lang"], [0, 0])
        k[0] += r["status"] in ("pass", "check-numbers")
        k[1] += 1
    return {"category": "image", "n": n, "expected": "pass",
            "metric": "rewritten image passes the re-read check (pass or check-numbers)",
            "score_pct": pct(sum(r["status"] in ("pass", "check-numbers") for r in res), n),
            "strict_pass_pct": pct(sum(r["status"] == "pass" for r in res), n),
            "ocr_line_read_pct": pct(sum(s >= 0.9 for s in lines_read), len(lines_read)),
            "ocr_missed_line_pct": pct(sum(r["status"] == "ocr-missed-line" for r in res), n),
            "error_pct": pct(sum(r["status"] == "error" for r in res), n),
            "by_lang_pct": {k: pct(a, b) for k, (a, b) in sorted(by_lang.items())}}


# ---------------- report ----------------
def render_md(results: List[dict], seconds: float) -> str:
    lines = ["# Bulk sample results", "",
             f"Run on {time.strftime('%Y-%m-%d')} over the local set in `samples/bulk/` "
             f"({sum(r['n'] for r in results):,} files, {seconds / 60:.1f} min). "
             "Rebuild the set with `python tools/make_bulk_samples.py`; rerun with "
             "`python tools/run_bulk_samples.py --images`.", "",
             "Read this with the sources in mind: `*-hc3` are real ChatGPT answers (early 2023), `*-coling-*` are "
             "real model output and matching human text from the COLING 2025 MGT set (GPT-4o, Llama-3-70B, "
             "Gemma-2-9B in English; GPT-3 and GPT-3.5 in Chinese), `human-prose-*` are real human "
             "text (Wikipedia, Tatoeba, HC3 human answers). Every other `ai-*`, plan, slide and code sample is "
             "generated from templates that share vocabulary with the rule packs, so those rates check that the "
             "pipeline works end to end; they are not real-world accuracy.", "",
             "| Category | Files | Measures | Score | Type right | Language right | Notes |",
             "|---|---|---|---|---|---|---|"]
    for r in results:
        notes = []
        for key in ("surfaced_pct", "clean_pass_pct", "numbers_ok_pct", "strict_pass_pct", "ocr_line_read_pct",
                    "ocr_missed_line_pct", "error_pct"):
            if key in r:
                notes.append(f"{key.replace('_pct', '').replace('_', ' ')} {r[key]}%")
        if "flagged_pct" in r:
            notes.append(f"extracted text flagged {r['flagged_pct']}%")
        if r.get("by_lang_pct"):
            notes.append("by language: " + ", ".join(f"{k} {v}%" for k, v in r["by_lang_pct"].items()))
        if r.get("by_model_pct"):
            notes.append("by model: " + ", ".join(f"{k} {v}%" for k, v in r["by_model_pct"].items()))
        if r.get("by_kind"):
            notes.append("by trap: " + ", ".join(f"{k} {v}%" for k, v in r["by_kind"].items()))
        lines.append(f"| {r['category']} | {r['n']} | {r['metric']} | **{r['score_pct']}%** | "
                     f"{str(r.get('type_correct_pct', '')) + ('%' if 'type_correct_pct' in r else '')} | "
                     f"{str(r.get('language_correct_pct', '')) + ('%' if 'language_correct_pct' in r else '')} | "
                     f"{'; '.join(notes)} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--images", action="store_true", help="include the image category (slow)")
    ap.add_argument("--only", default="", help="comma-separated category names")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()
    if not BULK.exists():
        print("samples/bulk/ not found: run python tools/make_bulk_samples.py first", file=sys.stderr)
        return 2
    cats = sorted(p.name for p in BULK.iterdir() if (p / "manifest.jsonl").exists())
    if args.only:
        cats = [c for c in cats if c in args.only.split(",")]
    elif not args.images:
        cats = [c for c in cats if c != "image"]
    t0 = time.time()
    results = []
    for cat in cats:
        rows = manifest(cat, args.limit)
        t = time.time()
        if cat.startswith("meaning-"):
            r = run_meaning(cat, rows, args.workers)
        elif cat == "pdf":
            r = run_pdf(rows, args.workers)
        elif cat == "image":
            r = run_images(rows)
        else:
            r = run_text(cat, rows, args.workers)
        results.append(r)
        print(f"{cat:24s} {r['score_pct']:6.1f}%  ({r['n']} files, {time.time() - t:.0f}s)", flush=True)
    REPORT.mkdir(exist_ok=True)
    stem = "bulk-samples" if not args.only else "bulk-samples-partial"
    (REPORT / f"{stem}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    (REPORT / f"{stem}.md").write_text(render_md(results, time.time() - t0), encoding="utf-8")
    print(f"wrote reports/{stem}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
