"""Fetch public test data into data/raw/ (gitignored). Rebuildable from scratch.

    python tools/fetch_data.py            # everything
    python tools/fetch_data.py tatoeba    # one source

Sources and licences are written to data/raw/SOURCES.json. Nothing personal is sent: requests use a
generic User-Agent and fixed public URLs.
"""

from __future__ import annotations

import bz2
import hashlib
import json
import os
import random
import re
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
    "jdk-src": {"url": "local JDK lib/src.zip (OpenJDK class library: java.base)",
                "licence": "GPL-2.0 with Classpath Exception", "use": "human-written Java for the code rules"},
    "npm-local": {"url": "node_modules folders of sibling projects (hand-written, non-compiled .js only)",
                  "licence": "per package (mostly MIT/ISC/BSD)", "use": "human-written JavaScript for the code rules"},
    "coling2025": {"url": "https://huggingface.co/datasets/Jinyan1/COLING_2025_MGT_multingual (dev split, sampled "
                          "through datasets-server.huggingface.co/filter)",
                   "licence": "Apache-2.0 (per github.com/mbzuai-nlp/COLING-2025-Workshop-on-MGT-Detection-Task1)",
                   "use": "real output of GPT-4o, Llama-3-70B, Gemma-2-9B (en) and GPT-3/3.5 (zh, Baike/Web QA) "
                          "against human text from the same tasks"},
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


COLING = "https://datasets-server.huggingface.co/filter?dataset=Jinyan1/COLING_2025_MGT_multingual&config=default"
# HC3 is already its own set, so it is left out here; English human text comes from the same M4GT tasks
# (WikiHow, Reddit, arXiv, essays) the three English models answered.
COLING_SLICES = {
    "en-gpt4o": "\"lang\"='en' AND \"model\"='gpt4o'",
    "en-llama3-70b": "\"lang\"='en' AND \"model\"='llama3-70b'",
    "en-gemma2-9b": "\"lang\"='en' AND \"model\"='gemma2-9b-it'",
    "en-human": "\"lang\"='en' AND \"label\"=0 AND \"source\"='m4gt'",
    "zh-ai": "\"lang\"='zh' AND \"label\"=1 AND \"source\"<>'hc3'",
    "zh-human": "\"lang\"='zh' AND \"label\"=0 AND \"source\"<>'hc3'",
}
COLING_N = 1000


def _coling_page(split: str, where: str, offset: int, length: int) -> dict:
    url = f"{COLING}&split={split}&where={urllib.parse.quote(where)}&offset={offset}&length={length}"
    return json.loads(_get(url, timeout=120))


def fetch_coling(split: str = "dev") -> None:
    """About 1,000 rows per slice, read as 50-row pages at random offsets so every sub-task is sampled.

    The dev split is the test set (samples/bulk). The train split goes to coling2025/train/ and is only for
    tools/mine_phrases.py, so phrases are never mined from the texts they are scored on.
    """
    out = RAW / "coling2025" / ("train" if split == "train" else "")
    out.mkdir(parents=True, exist_ok=True)
    for name, where in COLING_SLICES.items():
        dest = out / f"{name}.jsonl"
        if dest.exists():
            continue
        total = _coling_page(split, where, 0, 1)["num_rows_total"]
        pages = list(range(0, total, 50))
        random.Random(f"coling-{name}").shuffle(pages)
        rows, seen = [], set()
        for off in pages:
            for r in _coling_page(split, where, off, 50)["rows"]:
                row = r["row"]
                text = (row.get("text") or "").strip()
                if len(text) < 150 or row["id"] in seen:
                    continue
                seen.add(row["id"])
                rows.append({k: row[k] for k in ("id", "source", "sub_source", "lang", "model", "label")} | {"text": text})
            if len(rows) >= COLING_N * 1.1:
                break
            time.sleep(0.3)
        with dest.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"coling {split} {name}: {len(rows)} rows of {total}", flush=True)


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


def _jdk_src_zip() -> Path:
    homes = [os.environ.get("JAVA_HOME", "")]
    java = shutil.which("java")
    if java:
        homes.append(str(Path(java).resolve().parents[1]))
    homes += sorted((str(p) for p in Path("C:/Program Files/Java").glob("jdk*")), reverse=True)
    for h in homes:
        z = Path(h) / "lib" / "src.zip"
        if h and z.exists():
            return z
    raise SystemExit("no JDK src.zip found: install a JDK or set JAVA_HOME")


def fetch_jdk() -> None:
    import zipfile

    out = RAW / "code_human_java"
    if out.exists():
        return
    out.mkdir(parents=True)
    n = 0
    with zipfile.ZipFile(_jdk_src_zip()) as z:
        for name in sorted(z.namelist()):
            if not re.match(r"java\.base/java/(util|io|time|net|text|nio|lang|math)/.*\.java$", name):
                continue
            if name.endswith(("package-info.java", "module-info.java")):
                continue
            src = z.read(name).decode("utf-8", "ignore")
            if 20 <= src.count("\n") <= 4000:
                (out / f"{n:05d}_{Path(name).name}").write_text(src, encoding="utf-8")
                n += 1
    print(f"jdk java.base: {n} files", flush=True)


# Transpiled or bundled output is machine-written; only hand-written library code is kept.
_COMPILED_JS = re.compile(r"__esModule|__awaiter|__generator|sourceMappingURL|_interopRequire|webpackBootstrap|"
                          r"\(0, _|Object\.defineProperty\(exports|@license|/\*! ")


def fetch_npm() -> None:
    out = RAW / "code_human_js"
    if out.exists():
        return
    out.mkdir(parents=True)
    roots = [Path(p) for p in os.environ.get("AITOH_NODE_MODULES", "").split(os.pathsep) if p]
    roots = roots or sorted(p / "node_modules" for p in ROOT.parent.iterdir() if (p / "node_modules").is_dir())
    seen, n = set(), 0
    for root in roots:
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in ("test", "tests", "__tests__", "example", "examples", "benchmark")]
            for f in fn:
                if not f.endswith(".js") or f.endswith((".min.js", ".bundle.js")):
                    continue
                p = Path(dp) / f
                rel = str(p.relative_to(root)).replace("\\", "/")
                pkg = "/".join(rel.split("/")[:2]) if rel.startswith("@") else rel.split("/")[0]
                try:
                    src = p.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                if not 20 <= src.count("\n") <= 4000 or _COMPILED_JS.search(src):
                    continue
                if max(len(ln) for ln in src.splitlines()) > 300:
                    continue
                h = hashlib.sha1(src.encode("utf-8")).hexdigest()
                if h in seen:
                    continue
                seen.add(h)
                (out / f"{n:05d}__{pkg.replace('/', '+')}__{f}").write_text(src, encoding="utf-8")
                n += 1
    print(f"npm hand-written js: {n} files from {len(roots)} node_modules folders", flush=True)


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    which = sys.argv[1:] or ["tatoeba", "hc3", "wikipedia", "stdlib", "jdk", "npm", "coling", "coling-train"]
    for name in which:
        {"tatoeba": fetch_tatoeba, "hc3": fetch_hc3, "wikipedia": fetch_wikipedia, "stdlib": fetch_stdlib,
         "jdk": fetch_jdk, "npm": fetch_npm, "coling": fetch_coling,
         "coling-train": lambda: fetch_coling("train")}[name]()
    (RAW / "SOURCES.json").write_text(json.dumps(SOURCES, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
