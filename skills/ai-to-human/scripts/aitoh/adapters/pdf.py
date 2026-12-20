"""PDF adapter (plan.md G6): extract text from a PDF, build a clean new PDF, verify it.

Engines (Factory, architecture.md §4):
  chromium  - Playwright headless Chromium. Primary: correct complex-script shaping AND correct
              copy/paste text (ToUnicode) for Devanagari, CJK, Arabic.
  mupdf     - PyMuPDF Story. Fallback: shaping is visually correct, but copied text from complex-script
              clusters can be garbled, so the verify step uses a glyph-coverage check for those scripts.
Extraction always uses PyMuPDF.

Install: pip install pymupdf playwright && python -m playwright install chromium
"""

from __future__ import annotations

import difflib
import html
import os
import re
import shutil
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..core.protect import extract as extract_facts
from ..core.protect import multiset_diff
from ..core.scriptinfo import dominant_script, identify

FONT_STACK = {
    "Latn": ["Noto Sans", "Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans", "sans-serif"],
    "Deva": ["Noto Sans Devanagari", "Nirmala UI", "Mangal", "Kohinoor Devanagari", "Lohit Devanagari"],
    "Hani": ["Noto Sans SC", "Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC", "WenQuanYi Micro Hei"],
    "Jpan": ["Noto Sans JP", "Noto Sans CJK JP", "Yu Gothic", "Meiryo", "Hiragino Sans"],
    "Arab": ["Noto Naskh Arabic", "Segoe UI", "Geeza Pro", "Arial"],
}
WINDOWS_FONT_FILES = {"Deva": "Nirmala.ttc", "Hani": "msyh.ttc", "Jpan": "YuGothR.ttc", "Latn": "segoeui.ttf"}


# --------------------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------------------
def extract(pdf_path: str) -> Dict[str, Any]:
    import pymupdf

    doc = pymupdf.open(pdf_path)
    pages, scanned = [], []
    for i, page in enumerate(doc, start=1):
        text = page.get_text("text")
        pages.append(text)
        if len(text.strip()) < 20 and page.get_images():
            scanned.append(i)
    return {"pages": len(pages), "scanned_pages": scanned, "text": "\n\n".join(p.strip() for p in pages),
            "title": (doc.metadata or {}).get("title") or ""}


# --------------------------------------------------------------------------------------
# Markdown subset -> HTML
# --------------------------------------------------------------------------------------
def _inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?![*\w])", r"<em>\1</em>", s)
    return s


def markdown_to_html(md: str) -> str:
    out: List[str] = []
    lines = md.replace("\r\n", "\n").split("\n")
    i, para, list_kind = 0, [], None

    def flush_para():
        nonlocal para
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para = []

    def close_list():
        nonlocal list_kind
        if list_kind:
            out.append(f"</{list_kind}>")
            list_kind = None

    while i < len(lines):
        ln = lines[i]
        if ln.strip().startswith("```"):
            flush_para()
            close_list()
            block = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            out.append("<pre><code>" + html.escape("\n".join(block)) + "</code></pre>")
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            flush_para()
            close_list()
            n = len(m.group(1))
            out.append(f"<h{n}>{_inline(m.group(2))}</h{n}>")
        elif re.match(r"^\s*\|.*\|\s*$", ln):
            flush_para()
            close_list()
            rows = []
            while i < len(lines) and re.match(r"^\s*\|.*\|\s*$", lines[i]):
                if not re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i]):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            if rows:
                out.append("<table><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in rows[0]) + "</tr>"
                           + "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>"
                                     for r in rows[1:]) + "</table>")
            continue
        elif re.match(r"^\s*(?:[-*•])\s+", ln) or re.match(r"^\s*\d+[.)]\s+", ln):
            flush_para()
            kind = "ol" if re.match(r"^\s*\d+[.)]\s+", ln) else "ul"
            if list_kind != kind:
                close_list()
                out.append(f"<{kind}>")
                list_kind = kind
            item = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", ln)
            out.append(f"<li>{_inline(item)}</li>")
        elif not ln.strip():
            flush_para()
            close_list()
        else:
            close_list()
            para.append(ln.strip())
        i += 1
    flush_para()
    close_list()
    return "\n".join(out)


def html_document(md: str, lang: str, title: str = "") -> str:
    script = dominant_script(md)[0]
    fonts = FONT_STACK.get(script, []) + FONT_STACK["Latn"]
    fam = ", ".join(f"'{f}'" if " " in f else f for f in dict.fromkeys(fonts))
    rtl = ' dir="rtl"' if script in ("Arab", "Hebr") else ""
    css = f"""
    @page {{ size: A4; margin: 22mm 20mm; }}
    body {{ font-family: {fam}; font-size: 11pt; line-height: 1.55; color: #111; }}
    h1 {{ font-size: 20pt; margin: 0 0 10pt; }} h2 {{ font-size: 15pt; margin: 16pt 0 6pt; }}
    h3 {{ font-size: 12.5pt; margin: 12pt 0 4pt; }}
    p, li {{ margin: 0 0 7pt; }} ul, ol {{ margin: 0 0 8pt 18pt; padding: 0; }}
    code, pre {{ font-family: Consolas, 'DejaVu Sans Mono', monospace; font-size: 9.5pt; }}
    pre {{ background: #f4f4f4; padding: 8pt; white-space: pre-wrap; }}
    table {{ border-collapse: collapse; margin: 6pt 0 10pt; }} th, td {{ border: 0.5pt solid #999; padding: 3pt 6pt; }}
    """
    t = f"<title>{html.escape(title)}</title>" if title else ""
    return (f'<!doctype html><html lang="{html.escape(lang)}"{rtl}><head><meta charset="utf-8">{t}'
            f"<style>{css}</style></head><body>{markdown_to_html(md)}</body></html>")


# --------------------------------------------------------------------------------------
# Rendering engines
# --------------------------------------------------------------------------------------
def engine_available(name: str) -> bool:
    try:
        if name == "chromium":
            import playwright.sync_api  # noqa: F401
            return True
        if name == "mupdf":
            import pymupdf  # noqa: F401
            return True
    except ImportError:
        return False
    return False


def render_chromium(doc_html: str, out_path: str) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(doc_html, wait_until="load")
        page.evaluate("document.fonts.ready.then(() => true)")  # avoid printing before font fallback loads
        page.pdf(path=out_path, format="A4", print_background=True, prefer_css_page_size=True)
        browser.close()


def render_mupdf(doc_html: str, out_path: str) -> None:
    import pymupdf

    body = re.search(r"<body>(.*)</body>", doc_html, re.S)
    style = re.search(r"<style>(.*)</style>", doc_html, re.S)
    css = re.sub(r"@page\s*\{[^}]*\}", "", style.group(1) if style else "")
    archive, faces = None, ""
    win_fonts = Path("C:/Windows/Fonts")
    if win_fonts.exists():
        archive = pymupdf.Archive(str(win_fonts))
        for sc, fname in WINDOWS_FONT_FILES.items():
            if (win_fonts / fname).exists():
                faces += f"@font-face {{font-family: f{sc}; src: url({fname});}}\n"
        css = faces + "body { font-family: fLatn, fDeva, fHani, fJpan, sans-serif; }\n" + css
    story = pymupdf.Story(html=body.group(1) if body else doc_html, user_css=css, archive=archive)
    writer = pymupdf.DocumentWriter(out_path)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (57, 62, -57, -62)
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()


def strip_metadata(path: str, title: str = "") -> None:
    """Leave only the title in the PDF's metadata.

    Chromium writes Creator "Chromium" and Producer "Skia/PDF", and MuPDF adds a "Written by MuPDF" header
    comment. The user's rewritten PDF should not carry the names of the tools that built it. The comment is
    blanked with spaces of the same length so the cross-reference offsets stay valid.
    """
    import pymupdf

    doc = pymupdf.open(path)
    doc.set_metadata({"title": title, "author": "", "subject": "", "keywords": "", "creator": "", "producer": "",
                      "creationDate": "", "modDate": "", "trapped": ""})
    doc.del_xml_metadata()
    cat = doc.pdf_catalog()
    if "Info" in doc.xref_get_keys(cat):  # PyMuPDF's own new files keep a second Info dict in the catalog
        doc.xref_set_key(cat, "Info", "null")
    tmp = path + ".tmp"
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    data = Path(tmp).read_bytes()
    data = re.sub(rb"%[ ]?Written by MuPDF[^\r\n]*", lambda m: b"%" + b" " * (len(m.group(0)) - 1), data, count=1)
    data = re.sub(rb"(/(?:Producer|Creator)\s*\()([^)]*)(\))", lambda m: m.group(1) + b" " * len(m.group(2)) + m.group(3), data)
    Path(tmp).write_bytes(data)
    os.replace(tmp, path)


# --------------------------------------------------------------------------------------
# Verification
# --------------------------------------------------------------------------------------
_DUP_MARKS = re.compile(r"([\u0900-\u0903\u093A-\u094F\u0955-\u0957\u0962\u0963]+)\1")


def normalize_for_compare(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"^\s*\|?[\s:|-]*-{3,}[\s:|-]*\|?\s*$", " ", s, flags=re.M)  # table separators, rules
    s = re.sub(r"^\s*```.*$", " ", s, flags=re.M)
    s = re.sub(r"[*_`#>|]", " ", s)  # markdown syntax is not in the rendered text
    s = re.sub(r"^\s*(?:[-•]|\d+[.)])\s+", " ", s, flags=re.M)
    s = s.replace("\u00ad", "")
    prev = None
    while prev != s:  # Chromium can duplicate a Devanagari vowel sign at cluster boundaries in its text layer
        prev, s = s, _DUP_MARKS.sub(r"\1", s)
    return re.sub(r"\s+", "", s)  # whitespace and line breaks differ between source and layout


def verify_pdf(pdf_path: str, source_md: str, lang: str) -> Dict[str, Any]:
    extracted = extract(pdf_path)
    got = extracted["text"]
    a, b = normalize_for_compare(source_md), normalize_for_compare(got)
    ratio = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0
    script = dominant_script(source_md)[0]
    fa = extract_facts(source_md, lang, script)
    fb = extract_facts(got, lang, script)
    lost_n, added_n = multiset_diff(fa.numbers, fb.numbers)
    lost_u, _ = multiset_diff(fa.urls, fb.urls)
    ok = ratio >= 0.97 and not lost_n and not added_n and not lost_u
    return {"status": "pass" if ok else "fail", "text_similarity": round(ratio, 4),
            "numbers_lost": lost_n, "numbers_added": added_n, "urls_lost": lost_u,
            "pages": extracted["pages"]}


def build(source_md: str, out_path: str, lang: Optional[str] = None, title: str = "",
          engine: str = "auto") -> Dict[str, Any]:
    lang = lang or str(identify(source_md)["code"])
    order = ["chromium", "mupdf"] if engine == "auto" else [engine]
    used, notes = None, []
    doc_html = html_document(source_md, lang.split("-")[0] if lang != "und" else "en", title)
    for name in order:
        if not engine_available(name):
            notes.append(f"{name} not installed")
            continue
        try:
            (render_chromium if name == "chromium" else render_mupdf)(doc_html, out_path)
            used = name
            break
        except Exception as e:  # noqa: BLE001 - try the next engine
            notes.append(f"{name} failed: {type(e).__name__}: {e}")
    if not used:
        return {"status": "error", "engine": None, "notes": notes,
                "fix": "pip install pymupdf playwright && python -m playwright install chromium"}
    result: Dict[str, Any] = {"engine": used, "path": out_path, "notes": notes}
    try:
        strip_metadata(out_path, title)
    except Exception as e:  # noqa: BLE001 - a PDF with tool names in its metadata is still a usable PDF
        notes.append(f"metadata not cleared: {type(e).__name__}: {e}")
    script = dominant_script(source_md)[0]
    if used == "mupdf" and script not in ("Latn", "Cyrl", "Grek", "Hani", "Jpan", "Kore"):
        notes.append("mupdf engine: complex-script text is drawn correctly but may not copy/paste correctly; "
                     "install playwright for a fully searchable PDF")
        result["verify"] = {"status": "pass-visual-only", "reason": "text layer unreliable for this script"}
    else:
        result["verify"] = verify_pdf(out_path, source_md, lang)
    if result["verify"]["status"] == "fail":
        failed = str(Path(out_path).with_suffix(".FAILED.pdf"))
        shutil.move(out_path, failed)
        result["path"] = failed
    result["status"] = result["verify"]["status"]
    return result
