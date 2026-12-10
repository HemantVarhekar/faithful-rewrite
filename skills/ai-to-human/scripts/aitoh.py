#!/usr/bin/env python3
"""ai-to-human CLI facade (architecture.md §6.1).

    python -I aitoh.py analyze --in FILE|-  [--type auto|prose|code|plan|slides] [--lang auto|ISO]
    python -I aitoh.py verify  --original FILE --rewrite FILE [--lang ISO] [--deep: not implemented yet]
    python -I aitoh.py doctor  [--files] [--lang hi,ja]
    python -I aitoh.py --version

JSON on stdout, logs on stderr. Exit codes: 0 ok · 1 verification failed · 2 bad input · 3 missing dependency.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# `python -I` keeps the script directory off sys.path (safer); add our package directory explicitly.
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aitoh import SCHEMA_VERSION, __version__  # noqa: E402


def _emit(obj) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    except (AttributeError, ValueError):
        pass
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, indent=1) + "\n")


def _read(path: str) -> str:
    if path == "-":
        data = sys.stdin.buffer.read()
        return data.decode("utf-8-sig", errors="replace")
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(path)
    return p.read_bytes().decode("utf-8-sig", errors="replace")


def cmd_analyze(args) -> int:
    from aitoh.core.analyze import analyze

    text = _read(args.input)
    ext = os.path.splitext(args.input)[1] if args.input != "-" else None
    ctype = None if args.type == "auto" else args.type
    lang = None if args.lang == "auto" else args.lang
    report = analyze(text, ext=ext, lang=lang, content_type=ctype).to_dict()
    report["schema"] = SCHEMA_VERSION
    _emit(report)
    return 0


def cmd_verify(args) -> int:
    from aitoh.core.verify import compare

    original, rewrite = _read(args.original), _read(args.rewrite)
    verdict = compare(original, rewrite, lang=args.lang).to_dict()
    if args.deep:
        # Layer 3 (LaBSE + multilingual NLI) is planned for v0.2 and not shipped yet: say so instead of
        # pretending. Layers 1 (this script) and 2 (Claude's claim check) still apply.
        print("--deep: semantic layer 3 is not implemented yet (planned for v0.2); layers 1 and 2 apply.",
              file=sys.stderr)
        verdict["layer3"] = {"status": "not-implemented", "hint": "planned for v0.2; use the layer-2 claim check"}
    verdict["schema"] = SCHEMA_VERSION
    _emit(verdict)
    return 1 if verdict["verdict"] == "FAIL" else 0


def cmd_pdf(args) -> int:
    try:
        from aitoh.adapters import pdf
    except ImportError as e:  # pragma: no cover - depends on optional install
        print(f"PDF support needs the [files] extra: {e}. Run: python aitoh.py doctor --files", file=sys.stderr)
        return 3
    if args.action == "extract":
        try:
            result = pdf.extract(args.input)
        except ImportError as e:
            print(f"PDF support needs pymupdf: {e}. Run: python aitoh.py doctor --files", file=sys.stderr)
            return 3
        if args.out:
            Path(args.out).write_text(result["text"], encoding="utf-8")
            result["text_file"] = args.out
            result["text"] = result["text"][:500] + ("…" if len(result["text"]) > 500 else "")
        if result["scanned_pages"]:
            result["warning"] = (f"pages {result['scanned_pages']} look scanned (no text layer): OCR is needed "
                                 "and may contain errors")
        result["schema"] = SCHEMA_VERSION
        _emit(result)
        return 0
    if not args.out:
        print("pdf build needs --out", file=sys.stderr)
        return 2
    result = pdf.build(_read(args.input), args.out, lang=args.lang, title=args.title or "", engine=args.engine)
    result["schema"] = SCHEMA_VERSION
    _emit(result)
    if result["status"] == "error":
        return 3
    return 1 if result["status"] == "fail" else 0


def cmd_image(args) -> int:
    try:
        from aitoh.adapters import image
    except ImportError as e:  # pragma: no cover - optional install
        print(f"image support needs the [files] extra: {e}. Run: python aitoh.py doctor --files", file=sys.stderr)
        return 3
    lang = args.lang or "en"
    try:
        if args.action == "extract":
            result = image.extract(args.input, lang)
            if args.out:
                Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
                result["saved"] = args.out
        else:
            if not (args.edits and args.out):
                print("image build needs --edits and --out", file=sys.stderr)
                return 2
            regions = None
            if args.regions:
                regions = json.loads(Path(args.regions).read_text(encoding="utf-8"))["regions"]
            result = image.build(args.input, image.load_edits(args.edits), args.out, lang, regions=regions)
    except ImportError as e:
        print(f"image support needs: {e}. Run: python aitoh.py doctor --files", file=sys.stderr)
        return 3
    result["schema"] = SCHEMA_VERSION
    _emit(result)
    return 1 if result.get("status") == "fail" else 0


def cmd_doctor(args) -> int:
    from aitoh.doctor import run

    result = run(files=args.files, deep=args.deep, langs=[x for x in (args.lang or "").split(",") if x])
    _emit(result)
    return 0 if result["ok"] else 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="aitoh", description="ai-to-human deterministic helpers")
    ap.add_argument("--version", action="version", version=f"aitoh {__version__} (schema {SCHEMA_VERSION})")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="detect content type, language, AI tells, score, protected facts")
    a.add_argument("--in", dest="input", required=True, help="file path or - for stdin")
    a.add_argument("--type", default="auto", choices=["auto", "prose", "code", "plan", "slides"])
    a.add_argument("--lang", default="auto", help="ISO code (en, en-US, en-GB, hi, mr, es, fr, pt, zh, ja, …)")
    a.set_defaults(fn=cmd_analyze)

    v = sub.add_parser("verify", help="meaning check: compare original and rewrite")
    v.add_argument("--original", required=True)
    v.add_argument("--rewrite", required=True)
    v.add_argument("--lang", default=None)
    v.add_argument("--deep", action="store_true", help="semantic layer 3: not implemented yet (planned for v0.2)")
    v.set_defaults(fn=cmd_verify)

    p = sub.add_parser("pdf", help="extract text from a PDF, or build + verify a new PDF from Markdown/text")
    p.add_argument("action", choices=["extract", "build"])
    p.add_argument("--in", dest="input", required=True, help="PDF (extract) or Markdown/text file (build)")
    p.add_argument("--out", default=None, help="extract: write full text here · build: output PDF path")
    p.add_argument("--lang", default=None)
    p.add_argument("--title", default="")
    p.add_argument("--engine", default="auto", choices=["auto", "chromium", "mupdf"])
    p.set_defaults(fn=cmd_pdf)

    m = sub.add_parser("image", help="OCR an image, or replace its text with rewritten text and verify")
    m.add_argument("action", choices=["extract", "build"])
    m.add_argument("--in", dest="input", required=True, help="image file (png/jpg/webp)")
    m.add_argument("--lang", default="en", help="en, es, fr, pt, hi, mr, zh, ja")
    m.add_argument("--out", default=None, help="extract: save OCR JSON here · build: output image path")
    m.add_argument("--edits", default=None, help='build: JSON [{"ids": [..], "text": "..."}] (ids from extract)')
    m.add_argument("--regions", default=None, help="build: OCR JSON saved by extract (skips a second OCR pass)")
    m.set_defaults(fn=cmd_image)

    d = sub.add_parser("doctor", help="check optional dependencies and print fix commands")
    d.add_argument("--files", action="store_true", help="check PDF/image dependencies")
    d.add_argument("--deep", action="store_true", help="explain the status of the semantic layer (planned for v0.2)")
    d.add_argument("--lang", default="", help="comma-separated languages to check fonts/OCR packs for")
    d.set_defaults(fn=cmd_doctor)

    args = ap.parse_args(argv)
    out = getattr(args, "out", None)
    if out:
        Path(out).resolve().parent.mkdir(parents=True, exist_ok=True)
    try:
        return args.fn(args)
    except FileNotFoundError as e:
        print(f"input not found: {e}", file=sys.stderr)
        return 2
    except UnicodeError as e:
        print(f"could not decode input as UTF-8: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
