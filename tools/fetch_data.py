"""Fetch public test data into data/raw/ (gitignored). Rebuildable from scratch.

    python tools/fetch_data.py            # everything
    python tools/fetch_data.py tatoeba    # one source

Sources and licences are written to data/raw/SOURCES.json. Nothing personal is sent: requests use a
generic User-Agent and fixed public URLs.
"""

from __future__ import annotations

import bz2
import json
import random
import shutil
import sys
import sysconfig
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
UA = {"User-Agent": "ai-to-human-test-fetcher/0.1 (open-source test data; no personal data)"}
TATOEBA = {"en": "eng", "hi": "hin", "mr": "mar", "es": "spa", "fr": "fra", "pt": "por", "zh": "cmn", "ja": "jpn"}
WIKI = {"en": "en", "hi": "hi", "mr": "mr", "es": "es", "fr": "fr", "pt": "pt", "zh": "zh", "ja": "ja"}
MAX_TATOEBA = 40000
WIKI_TARGET = 700

SOURCES = {
    "tatoeba": {"url": "https://downloads.tatoeba.org/exports/per_language/", "licence": "CC BY 2.0 FR",
                "use": "human sentences: language ID, sentence splitting, meaning-trap carriers"},
    "hc3": {"url": "https://huggingface.co/datasets/Hello-SimpleAI/HC3 (+ HC3-Chinese)", "licence": "CC BY-SA 4.0",
            "use": "human vs ChatGPT answers (en, zh): detection efficacy and false positives"},
    "wikipedia": {"url": "https://<lang>.wikipedia.org/w/api.php (random article intros)", "licence": "CC BY-SA 4.0",
                  "use": "human paragraphs in all 8 languages: false-positive rate, classification"},
    "python-stdlib": {"url": "local Python installation Lib/", "licence": "PSF License",
                      "use": "human-written code: false-positive rate for code rules"},
}


def _get(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))
    return b""


def fetch_tatoeba() -> None:
    out = RAW / "tatoeba"
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    for lang, code in TATOEBA.items():
        dest = out / f"{lang}.txt"
        if dest.exists():
            continue
        raw = bz2.decompress(_get(f"https://downloads.tatoeba.org/exports/per_language/{code}/{code}_sentences.tsv.bz2",
                                  timeout=300)).decode("utf-8", errors="replace")
        sents = [ln.split("\t", 2)[2].strip() for ln in raw.splitlines() if ln.count("\t") >= 2]
        sents = [s for s in sents if 3 <= len(s) <= 300]
        rng.shuffle(sents)
        dest.write_text("\n".join(sents[:MAX_TATOEBA]) + "\n", encoding="utf-8")
        print(f"tatoeba {lang}: {min(len(sents), MAX_TATOEBA)} sentences", flush=True)


def fetch_hc3() -> None:
    out = RAW / "hc3"
    out.mkdir(parents=True, exist_ok=True)
    for lang, url in (("en", "https://huggingface.co/datasets/Hello-SimpleAI/HC3/resolve/main/all.jsonl"),
                      ("zh", "https://huggingface.co/datasets/Hello-SimpleAI/HC3-Chinese/resolve/main/all.jsonl")):
        dest = out / f"{lang}.jsonl"
        if dest.exists():
            continue
        dest.write_bytes(_get(url, timeout=600))
        print(f"hc3 {lang}: {dest.stat().st_size // 1024} KB", flush=True)


def fetch_wikipedia() -> None:
    out = RAW / "wikipedia"
    out.mkdir(parents=True, exist_ok=True)
    for lang, wl in WIKI.items():
        dest = out / f"{lang}.jsonl"
        if dest.exists():
            continue
        seen, rows = set(), []
        tries = 0
        while len(rows) < WIKI_TARGET and tries < 120:
            tries += 1
            q = urllib.parse.urlencode({"action": "query", "generator": "random", "grnnamespace": 0,
                                        "grnlimit": 20, "prop": "extracts", "explaintext": 1, "exintro": 1,
                                        "exlimit": 20, "format": "json"})
            try:
                data = json.loads(_get(f"https://{wl}.wikipedia.org/w/api.php?{q}", timeout=60))
            except Exception as e:  # noqa: BLE001
                print(f"wiki {lang}: request failed ({e}); retrying", flush=True)
                time.sleep(3)
                continue
            for page in (data.get("query", {}).get("pages", {}) or {}).values():
                text = (page.get("extract") or "").strip()
                if page["pageid"] in seen or len(text) < 200:
                    continue
                seen.add(page["pageid"])
                rows.append({"title": page.get("title"), "text": text})
            time.sleep(0.5)
        with dest.open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"wikipedia {lang}: {len(rows)} intros", flush=True)


def fetch_stdlib() -> None:
    out = RAW / "code_human"
    if out.exists():
        return
    out.mkdir(parents=True)
    lib = Path(sysconfig.get_paths()["stdlib"])
    n = 0
    for p in sorted(lib.rglob("*.py")):
        if any(part in ("test", "tests", "idlelib", "site-packages", "lib2to3") for part in p.parts):
            continue
        try:
            src = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if 20 <= src.count("\n") <= 4000:
            shutil.copyfile(p, out / f"{n:05d}_{p.name}")
            n += 1
    print(f"python stdlib: {n} files", flush=True)


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    which = sys.argv[1:] or ["tatoeba", "hc3", "wikipedia", "stdlib"]
    for name in which:
        {"tatoeba": fetch_tatoeba, "hc3": fetch_hc3, "wikipedia": fetch_wikipedia, "stdlib": fetch_stdlib}[name]()
    (RAW / "SOURCES.json").write_text(json.dumps(SOURCES, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
