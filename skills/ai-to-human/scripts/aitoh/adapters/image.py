"""Image adapter (plan.md G6): find text in an image, replace it with rewritten text, verify by re-OCR.

Pipeline (all local, CPU):
  1. OCR (EasyOCR) -> text regions with boxes           `aitoh image extract`
  2. Claude reads the image too, rewrites regions        (edits JSON: [{"ids": [...], "text": "..."}])
  3. Erase each region (flat fill, or OpenCV inpainting on textured backgrounds)
  4. Draw new text with headless Chromium (correct shaping for every script, fitted to the box,
     colour sampled from the original), composited as a transparent overlay
  5. Re-OCR the result and compare with the intended text -> pass / fail; before/after preview
                                                          `aitoh image build`

Why Chromium for drawing: Pillow needs libraqm for Devanagari/Arabic shaping, and the Windows wheels
ship without it (conjuncts break). Chromium shapes all scripts the same way on every OS.

Install: pip install easyocr playwright pillow opencv-python-headless && python -m playwright install chromium
(EasyOCR downloads its recognition models on first use; no GPU needed.)
"""

from __future__ import annotations

import base64
import difflib
import html
import io
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..core.protect import numbers as extract_numbers
from ..core.scriptinfo import dominant_script

EASYOCR_LANGS = {"en": ["en"], "es": ["es", "en"], "fr": ["fr", "en"], "pt": ["pt", "en"], "hi": ["hi", "en"],
                 "mr": ["mr", "en"], "zh": ["ch_sim", "en"], "ja": ["ja", "en"]}
FONT_FAMILIES = ("'Noto Sans', 'Segoe UI', Arial, 'Noto Sans Devanagari', 'Nirmala UI', Mangal, "
                 "'Noto Sans SC', 'Microsoft YaHei', 'Noto Sans JP', 'Yu Gothic', Meiryo, sans-serif")


# --------------------------------------------------------------------------------------
# OCR
# --------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def _reader(langs: Tuple[str, ...]):
    import easyocr

    return easyocr.Reader(list(langs), gpu=False, verbose=False)


def ocr(image_path: str, lang: str = "en") -> List[Dict[str, Any]]:
    base = lang.split("-")[0]
    reader = _reader(tuple(EASYOCR_LANGS.get(base, ["en"])))
    out = []
    for i, (pts, text, conf) in enumerate(reader.readtext(image_path, paragraph=False), start=1):
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append({"id": i, "text": text, "box": [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))],
                    "confidence": round(float(conf), 3)})
    return out


def group_lines(regions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Merge OCR fragments that sit on the same visual line (vertical overlap, small horizontal gap)."""
    rs = sorted(regions, key=lambda r: ((r["box"][1] + r["box"][3]) / 2, r["box"][0]))
    lines: List[Dict[str, Any]] = []
    for r in rs:
        x0, y0, x1, y1 = r["box"]
        h = y1 - y0
        placed = False
        for ln in lines:
            lx0, ly0, lx1, ly1 = ln["box"]
            overlap = min(y1, ly1) - max(y0, ly0)
            gap = max(lx0 - x1, x0 - lx1, 0)
            if overlap >= 0.5 * min(h, ly1 - ly0) and gap <= 2.0 * max(h, ly1 - ly0):
                ln["members"].append(r)
                ln["box"] = _union([ln["box"], r["box"]])
                placed = True
                break
        if not placed:
            lines.append({"box": list(r["box"]), "members": [r]})
    # Greedy placement depends on order; merge lines until nothing more joins.
    changed = True
    while changed:
        changed = False
        for i in range(len(lines)):
            for j in range(i + 1, len(lines)):
                a, b = lines[i]["box"], lines[j]["box"]
                ha, hb = a[3] - a[1], b[3] - b[1]
                overlap = min(a[3], b[3]) - max(a[1], b[1])
                gap = max(b[0] - a[2], a[0] - b[2], 0)
                if overlap >= 0.5 * min(ha, hb) and gap <= 3.0 * max(ha, hb):
                    lines[i]["members"] += lines[j]["members"]
                    lines[i]["box"] = _union([a, b])
                    del lines[j]
                    changed = True
                    break
            if changed:
                break
    out = []
    for ln in sorted(lines, key=lambda l_: (l_["box"][1], l_["box"][0])):
        members = sorted(ln["members"], key=lambda r: r["box"][0])
        sep = "" if dominant_script("".join(m["text"] for m in members))[0] in ("Hani", "Jpan") else " "
        out.append({"ids": [m["id"] for m in members], "text": sep.join(m["text"] for m in members),
                    "box": ln["box"], "min_confidence": min(m["confidence"] for m in members)})
    return out


_SENTENCE_END = tuple(".!?。！？।॥")


def wrap_continuations(edit_regions: List[Dict[str, Any]], others: List[Dict[str, Any]]) -> List[int]:
    """Ids of unedited regions that continue an edited line on the next line (a wrapped title or bullet).

    Left unedited, the second half of a wrapped line stays in the image next to the new text. A region
    counts as a continuation when it starts at the same left edge, has about the same line height, sits
    closer below than a normal paragraph gap, and the line above does not end a sentence."""
    if not edit_regions:
        return []
    picked: List[int] = []
    tail = sorted(edit_regions, key=lambda r: (r["box"][3], r["box"][0]))
    left = min(r["box"][0] for r in edit_regions)
    pool = sorted(others, key=lambda r: r["box"][1])
    while True:
        last_bottom = max(r["box"][3] for r in tail)
        last_line = [r for r in tail if r["box"][3] >= last_bottom - 0.5 * (r["box"][3] - r["box"][1])]
        lh = max(r["box"][3] - r["box"][1] for r in last_line)
        last_text = sorted(last_line, key=lambda r: r["box"][0])[-1]["text"].rstrip()
        if last_text.endswith(_SENTENCE_END):
            return picked
        nxt = None
        for r in pool:
            if r["id"] in picked:
                continue
            x0, y0, x1, y1 = r["box"]
            h = y1 - y0
            # OCR boxes include ascenders and descenders, so two wrapped lines' boxes can overlap a little
            if (-0.4 * lh <= y0 - last_bottom <= 0.8 * lh and (y0 + y1) / 2 > last_bottom
                    and 0.75 * lh <= h <= 1.33 * lh and abs(x0 - left) <= 0.6 * lh):
                nxt = r
                break
        if nxt is None:
            return picked
        picked.append(nxt["id"])
        tail = tail + [nxt]


def extract(image_path: str, lang: str = "en") -> Dict[str, Any]:
    regions = ocr(image_path, lang)
    from PIL import Image

    w, h = Image.open(image_path).size
    lines = group_lines(regions)
    return {"size": [w, h], "lang": lang, "lines": lines, "regions": regions,
            "text": "\n".join(ln["text"] for ln in lines),
            "low_confidence": [r["id"] for r in regions if r["confidence"] < 0.5],
            "note": "OCR can misread text, especially numbers. Compare with your own reading of the image "
                    "and correct the text before rewriting."}


# --------------------------------------------------------------------------------------
# Erase
# --------------------------------------------------------------------------------------
def _union(boxes: List[List[int]]) -> List[int]:
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def _ring(arr, box, pad=4):
    import numpy as np

    h, w = arr.shape[:2]
    x0, y0, x1, y1 = max(0, box[0] - pad), max(0, box[1] - pad), min(w, box[2] + pad), min(h, box[3] + pad)
    top, bottom = arr[y0:max(y0 + 2, box[1]), x0:x1], arr[min(y1 - 2, box[3]):y1, x0:x1]
    left, right = arr[y0:y1, x0:max(x0 + 2, box[0])], arr[y0:y1, min(x1 - 2, box[2]):x1]
    parts = [p.reshape(-1, 3) for p in (top, bottom, left, right) if p.size]
    return np.concatenate(parts) if parts else arr[y0:y1, x0:x1].reshape(-1, 3)


def sample_colors(arr, box) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], float]:
    """Background colour (median of the border ring), text colour (pixels most unlike the background),
    and background roughness (std dev of the ring)."""
    import numpy as np

    ring = _ring(arr, box)
    bg = np.median(ring, axis=0)
    rough = float(ring.std(axis=0).mean())
    inside = arr[box[1]:box[3], box[0]:box[2]].reshape(-1, 3).astype(float)
    if not len(inside):
        return tuple(int(x) for x in bg), (0, 0, 0), rough
    dist = np.linalg.norm(inside - bg, axis=1)
    k = max(1, int(len(dist) * 0.08))
    fg = np.median(inside[np.argsort(dist)[-k:]], axis=0)
    return tuple(int(x) for x in bg), tuple(int(x) for x in fg), rough


def erase(arr, box, bg, rough: float):
    import cv2
    import numpy as np

    x0, y0, x1, y1 = box
    pad = 3
    h, w = arr.shape[:2]
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad)
    if rough < 12:  # flat background: fill
        arr[y0:y1, x0:x1] = bg
        return arr
    mask = np.zeros(arr.shape[:2], dtype=np.uint8)
    mask[y0:y1, x0:x1] = 255
    bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    out = cv2.inpaint(bgr, mask, 5, cv2.INPAINT_TELEA)
    return cv2.cvtColor(out, cv2.COLOR_BGR2RGB)


# --------------------------------------------------------------------------------------
# Draw (Chromium overlay)
# --------------------------------------------------------------------------------------
_FIT_JS = """
(args) => {
  // Largest font size (<= args.max) at which the text fits inside w x h.
  const el = document.getElementById('t');
  el.style.whiteSpace = args.nowrap ? 'nowrap' : 'normal';
  el.style.width = args.nowrap ? 'auto' : (args.w + 'px');
  let lo = 6, hi = Math.max(8, Math.floor(Math.min(args.max, args.h * 1.2))), best = lo;
  while (lo <= hi) {
    const mid = Math.floor((lo + hi) / 2);
    el.style.fontSize = mid + 'px';
    const r = el.getBoundingClientRect();
    if (r.height <= args.h + 2 && Math.max(r.width, el.scrollWidth) <= args.w + 2) { best = mid; lo = mid + 1; }
    else { hi = mid - 1; }
  }
  el.style.fontSize = best + 'px';
  return best;
}
"""


def _doc(text: str, lang: str, color: str, weight: int, align: str) -> str:
    rtl = ' dir="rtl"' if dominant_script(text)[0] in ("Arab", "Hebr") else ""
    return (f'<!doctype html><html lang="{html.escape(lang)}"{rtl}><head><meta charset="utf-8"><style>'
            f"html,body{{margin:0;background:transparent}}"
            f"#t{{display:inline-block;font-family:{FONT_FAMILIES};color:{color};line-height:1.18;"
            f"font-weight:{weight};text-align:{align};overflow-wrap:anywhere}}</style></head><body><div id=t>"
            f"{html.escape(text)}</div></body></html>")


_FULLWIDTH = {":": "：", ",": "，", ";": "；", "!": "！", "?": "？", "(": "（", ")": "）"}


def cjk_punct(text: str) -> str:
    """OCR returns ASCII punctuation for Chinese and Japanese text. Put the full-width forms back (not inside
    numbers such as 48,000 or 10:30) so the reference is as wide as the line in the image."""
    if dominant_script(text)[0] not in ("Hani", "Jpan"):
        return text
    out = re.sub(r"(?<![0-9])[:,;!?()]|[:,;!?()](?![0-9])", lambda m: _FULLWIDTH[m.group(0)], text)
    return re.sub(r"\s*([：，；！？（）。、])\s*", r"\1", out)


def _ink(png: bytes) -> float:
    from PIL import Image

    im = Image.open(io.BytesIO(png)).convert("RGBA")
    alpha = im.getchannel("A")
    hist = alpha.histogram()
    return sum(hist[128:]) / max(1, im.width * im.height)


def render_text_overlays(items: List[Dict[str, Any]], lang: str) -> List[bytes]:
    """Render each item {text, ref_text, w, h, color, ink, align} to a transparent PNG (Chromium).

    The ORIGINAL text (ref_text) is fitted into the box on one line to recover the original font size;
    its ink density at weight 400 vs 700 is compared with the original crop to pick the weight. The new
    text is drawn at that size, shrinking (and wrapping) only if it does not fit.
    """
    from playwright.sync_api import sync_playwright

    pngs = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(device_scale_factor=1)
        # Pass 1: recover each line's original size and weight from its OCR text.
        for it in items:
            # a wrapped original is measured on its first line only
            w, h = max(4, it.get("ref_w", it["w"])), max(4, it.get("ref_h", it["h"]))
            color = "rgb({},{},{})".format(*it["color"])
            page.set_viewport_size({"width": max(w * 3, 200), "height": max(h * 3, 60)})
            ref = cjk_punct(it.get("ref_text") or it["text"])
            measured, strokes = {}, {}
            for weight in (400, 700):
                page.set_content(_doc(ref, lang, color, weight, it.get("align", "left")))
                page.evaluate("document.fonts.ready.then(() => true)")
                size = page.evaluate(_FIT_JS, {"w": w, "h": h, "max": 400, "nowrap": True})
                shot = page.locator("#t").screenshot(omit_background=True)
                measured[weight] = (size, abs(_ink(shot) - it.get("ink", 0.15)))
                strokes[weight] = _stroke_px(_alpha_mask(shot))
            s0, s4, s7 = it.get("stroke"), strokes[400], strokes[700]
            if s0 and s4 and s7 and s7 > s4:
                # Pen width doesn't depend on which letters OCR read or how sure it was. Lean towards regular:
                # a wrongly bold line looks worse than a wrongly regular one.
                bold = s0 > s4 + 0.55 * (s7 - s4)
            else:
                # ink share is distorted by misread text, so it counts only on a confidently read line
                bold = measured[700][1] < 0.6 * measured[400][1] and it.get("confidence", 1.0) >= 0.6
            it["weight"] = 700 if bold else 400
            it["font_px"] = measured[it["weight"]][0]
        # Lines the OCR read unreliably get their size from line height, calibrated on the reliable lines of
        # the same image (a misread "2,500" -> "250" would otherwise inflate the size).
        reliable = [it for it in items if it.get("confidence", 1.0) >= 0.7]
        for it in items:
            if it.get("confidence", 1.0) >= 0.7:
                continue
            rh = it.get("ref_h", it["h"])
            # Lines with about the same box height are usually the same style, so take their size. The box
            # height itself is a poor guide ("$" and "," make a budget line's box taller than a bullet's).
            alike = sorted(o["font_px"] for o in reliable if 0.8 * rh <= o.get("ref_h", o["h"]) <= 1.25 * rh)
            # With no line like it (often the title), its own measured size beats a ratio borrowed from
            # lines of another style: that gave a 44 px Marathi title 61 px.
            if alike:
                it["font_px"] = alike[len(alike) // 2]
        # Pass 2: draw the new text.
        for it in items:
            w, h = max(4, it["w"]), max(4, it["h"])
            color = "rgb({},{},{})".format(*it["color"])
            align = it.get("align", "left")
            best_w, ref_size = it["weight"], it["font_px"]
            page.set_content(_doc(it["text"], lang, color, best_w, align))
            page.evaluate("document.fonts.ready.then(() => true)")
            # Keep the original size when the new text fits on one line in the free width to the right;
            # otherwise shrink (and wrap) inside the original box.
            room = max(w, it.get("max_w", w))
            page.set_viewport_size({"width": max(room * 2, 200), "height": max(h * 3, 60)})
            one_line = page.evaluate(_FIT_JS, {"w": room, "h": h, "max": ref_size or h, "nowrap": True})
            if one_line < (ref_size or h):
                page.evaluate(_FIT_JS, {"w": w, "h": h, "max": ref_size or h, "nowrap": False})
            pngs.append(page.locator("#t").screenshot(omit_background=True))
            it["weight"], it["font_px"] = best_w, ref_size
        browser.close()
    return pngs


def _free_width(arr, box, bg) -> int:
    """How far the text may extend to the right over plain background (keeping the left margin as the
    right margin). Stops at the first column band that is not background (e.g. another element)."""
    import numpy as np

    h, w = arr.shape[:2]
    x0, y0, x1, y1 = box
    limit = max(x1, w - x0)  # symmetric margins
    band = arr[y0:y1, x1:limit].astype(float)
    if not band.size:
        return x1 - x0
    busy = (np.linalg.norm(band - np.array(bg, dtype=float), axis=2) > 40).any(axis=0)
    stop = int(np.argmax(busy)) if busy.any() else band.shape[1]
    return (x1 - x0) + stop


def _stroke_px(mask) -> Optional[float]:
    """Typical pen width in pixels: twice the median distance-to-edge along the middle of the strokes."""
    import cv2
    import numpy as np

    if mask is None or not mask.any():
        return None
    m = mask.astype(np.uint8)
    dist = cv2.distanceTransform(m, cv2.DIST_L2, 3)
    ridge = (dist > 0) & (dist >= cv2.dilate(dist, np.ones((3, 3), np.uint8)))
    vals = dist[ridge]
    return float(2 * np.median(vals)) if vals.size >= 20 else None


def _alpha_mask(png: bytes):
    import numpy as np
    from PIL import Image

    return np.array(Image.open(io.BytesIO(png)).convert("RGBA").getchannel("A")) >= 128


def _text_mask(arr, box, bg, fg):
    """Pixels at least halfway from the background colour to the text colour (as alpha >= 128 is for a render)."""
    import numpy as np

    crop = arr[box[1]:box[3], box[0]:box[2]].astype(float)
    if not crop.size:
        return None
    span = max(1.0, float(np.linalg.norm(np.array(fg, dtype=float) - np.array(bg, dtype=float))))
    return np.linalg.norm(crop - np.array(bg, dtype=float), axis=2) >= 0.5 * span


def _crop_ink(arr, box, bg) -> float:
    """Share of pixels in the box that differ clearly from the background (ink density of the original).

    Measured over the tight bounding box of the ink, to match how the reference rendering is measured."""
    import numpy as np

    crop = arr[box[1]:box[3], box[0]:box[2]].astype(float)
    if not crop.size:
        return 0.0
    ink = np.linalg.norm(crop - np.array(bg, dtype=float), axis=2) > 80
    ys, xs = np.where(ink)
    if not len(xs):
        return 0.0
    tight = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return float(tight.mean())


# --------------------------------------------------------------------------------------
# Verify
# --------------------------------------------------------------------------------------
def _norm(s: str) -> str:
    from ..core.scriptinfo import normalize_digits

    s = normalize_digits(unicodedata.normalize("NFC", s)).lower()
    return re.sub(r"[\s\W_]+", "", s)


# Letters OCR returns for zeros when they sit inside a number ("48 00O", "48,OOO").
_DIGITISH = re.compile(r"[0-9०-९OoQ][0-9०-९OoQ,.]*")
# Seen in the 1,000-slide run: ₹ read as २/2, as ३/3 (Hindi) and as the letter र (Marathi).
_RUPEE_MISREAD = re.compile(r"(?<![0-9०-९.,])[२2३3र](?=[0-9०-९])")


def fix_ocr_digits(text: str) -> str:
    """Turn O/o/Q into 0 inside tokens that already hold a real digit; leave words alone."""
    def fix(m: re.Match[str]) -> str:
        tok = m.group(0)
        return re.sub(r"[OoQ]", "0", tok) if re.search(r"[0-9०-९]", tok) else tok

    return _DIGITISH.sub(fix, text)


def missing_numbers(want_text: str, got_text: str, lang: str) -> List[str]:
    """Numbers in want_text that got_text (OCR output) does not contain, after undoing common OCR
    confusions: O read for 0, a ₹ sign read as 2, २, 3, ३ or र (which then joins the number), and "," read
    as "." before a three-digit group."""
    want = sorted(extract_numbers(want_text, lang, dominant_script(want_text)[0]))
    if not want:
        return []

    def nums(t: str) -> List[str]:
        return extract_numbers(t, lang, dominant_script(_norm(t) or "a")[0])

    fixed = fix_ocr_digits(got_text)
    # OCR often reads a thousands comma as a space ("२७ ५००" for ₹7,500). Kept as a second reading: in
    # French and Spanish the space is the real separator and a comma would turn it into a decimal.
    variants = [got_text, fixed, re.sub(r"(?<=[0-9०-९]) (?=[0-9०-९]{2,3}(?![0-9०-९]))", ",", fixed)]
    # OCR also mixes up "," and "." in front of a three-digit group ("7.250元" or "7,.250元" for 7,250元).
    # This checks that the renderer drew the text it was given, and it cannot swap a separator, so both
    # readings are allowed. Digit changes are still caught.
    for sep in (",", "."):
        variants.append(re.sub(r"(?<=[0-9०-९])[.,]+(?=[0-9०-९]{3}(?![0-9०-९]))", sep, fixed))
    got = {n for v in variants for n in nums(v)}
    missing = [n for n in want if n not in got]
    if missing and "₹" in want_text:
        for v in variants[1:]:
            for m in _RUPEE_MISREAD.finditer(v):
                got |= set(nums(v[:m.start()] + "₹" + v[m.end():]))
        missing = [n for n in want if n not in got]
    return missing


def _reread_upscaled(image_path: str, regions: List[Dict[str, Any]], lang: str) -> str:
    """Read the lines that hold digits again at twice the size; small digits are where OCR slips most."""
    import numpy as np
    from PIL import Image

    im = Image.open(image_path).convert("RGB")
    reader = _reader(tuple(EASYOCR_LANGS.get(lang.split("-")[0], ["en"])))
    texts = []
    for r in regions:
        if not re.search(r"[0-9०-९OoQ?₹]", r["text"]):
            continue
        x0, y0, x1, y1 = r["box"]
        h = max(1, y1 - y0)
        crop = im.crop((max(0, x0 - h), max(0, y0 - h // 2), min(im.width, x1 + h), min(im.height, y1 + h // 2)))
        crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
        texts.append(" ".join(t for _, t, _ in reader.readtext(np.array(crop), paragraph=False)))
    return " | ".join(texts)


def leftover_text(replaced: List[str], new_texts: List[str], got_regions: List[str]) -> List[str]:
    """Original text that should have been replaced but OCR still finds in the result."""
    new_all = _norm(" ".join(new_texts))
    news = [_norm(t) for t in new_texts]
    out = []
    for old in replaced:
        o = _norm(old)
        if len(o) < 5 or o in new_all:
            continue
        for g in map(_norm, got_regions):
            # a lightly edited line reads like its old self too; only text closer to the old than to
            # anything new counts as left over
            if not g or g in new_all:
                continue
            s_old = difflib.SequenceMatcher(None, o, g, autojunk=False).ratio()
            s_new = max(difflib.SequenceMatcher(None, n, g, autojunk=False).ratio() for n in news) if news else 0
            if s_old >= 0.85 and s_old > s_new + 0.1:
                out.append(old)
                break
    return out


def verify_image(image_path: str, edits: List[Dict[str, Any]], lang: str,
                 replaced: Optional[List[str]] = None) -> Dict[str, Any]:
    regions = ocr(image_path, lang)
    ocr_text = " | ".join(r["text"] for r in regions)
    got_all = _norm(" ".join(r["text"] for r in regions))
    per = []
    for e in edits:
        want = _norm(e["text"])
        sm = difflib.SequenceMatcher(None, want, got_all, autojunk=False)
        matched = sum(b.size for b in sm.get_matching_blocks())
        per.append({"ids": e["ids"], "coverage": round(matched / max(1, len(want)), 3)})
    want_text = " | ".join(e["text"] for e in edits)
    missing_nums = missing_numbers(want_text, ocr_text, lang)
    reread = ""
    if missing_nums:
        reread = _reread_upscaled(image_path, regions, lang)
        missing_nums = missing_numbers(want_text, ocr_text + " | " + reread, lang)
    leftover = leftover_text(replaced or [], [e["text"] for e in edits], [r["text"] for r in regions])
    mean_cov = sum(p["coverage"] for p in per) / max(1, len(per))
    ok = mean_cov >= 0.8 and min((p["coverage"] for p in per), default=1) >= 0.6 and not leftover
    # OCR misreads digits often (2,500 -> 250); a missing number is a warning that calls for a visual check
    # of the before/after preview, not proof that the drawn text is wrong.
    status = ("pass" if not missing_nums else "check-numbers") if ok else "fail"
    res = {"status": status, "mean_coverage": round(mean_cov, 3), "regions": per,
           "numbers_not_reread": missing_nums, "old_text_left": leftover, "ocr_text": ocr_text}
    if reread:
        res["ocr_reread_2x"] = reread
    return res


# --------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------
def build(image_path: str, edits: List[Dict[str, Any]], out_path: str, lang: str = "en",
          regions: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    import numpy as np
    from PIL import Image

    regions = regions or ocr(image_path, lang)
    by_id = {r["id"]: r for r in regions}
    img = Image.open(image_path).convert("RGB")
    arr = np.array(img)
    jobs, notes, replaced = [], [], []
    claimed = {i for e in edits for i in e["ids"]}
    for e in edits:
        ids = [i for i in e["ids"] if i in by_id]
        if not ids:
            notes.append(f"edit {e['ids']}: no matching OCR region, skipped")
            continue
        free = [r for r in regions if r["id"] not in claimed]
        cont = wrap_continuations([by_id[i] for i in ids], free)
        if cont:
            notes.append(f"edit {e['ids']}: also replaced region(s) {cont}, the next line of the same text")
            claimed.update(cont)
            ids = ids + cont
        members = [by_id[i] for i in ids]
        replaced += [m["text"] for m in members]
        box = _union([m["box"] for m in members])
        first = group_lines(members)[0]  # top visual line: sets font size, weight and colour
        bg, fg, rough = sample_colors(arr, first["box"])
        ink = _crop_ink(arr, first["box"], bg)
        stroke = _stroke_px(_text_mask(arr, first["box"], bg, fg))
        arr = erase(arr, box, bg, rough)
        if rough >= 12:
            notes.append(f"region {e['ids']}: textured background, used inpainting")
        conf = first["min_confidence"]  # size and weight are read from the first line only
        multi = bool(cont) or first["box"][3] < box[3] - 0.5 * (first["box"][3] - first["box"][1])
        jobs.append({"text": e["text"], "ref_text": first["text"], "w": box[2] - box[0], "h": box[3] - box[1],
                     "ref_w": first["box"][2] - first["box"][0], "ref_h": first["box"][3] - first["box"][1],
                     "x": box[0], "y": box[1], "color": fg, "ink": ink, "stroke": stroke, "confidence": conf, "top": multi,
                     "max_w": _free_width(arr, box, bg), "align": e.get("align", "left")})
    out = Image.fromarray(arr)
    for job, png in zip(jobs, render_text_overlays(jobs, lang)):
        layer = Image.open(io.BytesIO(png)).convert("RGBA")
        lh = layer.size[1]
        # text that wrapped in the original starts where its first line was
        y = job["y"] if job["top"] else job["y"] + max(0, (job["h"] - lh) // 2)
        out.paste(layer, (job["x"], y), layer)
    out.save(out_path)
    result = {"path": out_path, "notes": notes, "edits": len(jobs)}
    result["verify"] = verify_image(out_path, edits, lang, replaced=replaced)
    # before/after preview
    before = Image.open(image_path).convert("RGB")
    prev = Image.new("RGB", (before.width * 2 + 20, before.height), "white")
    prev.paste(before, (0, 0))
    prev.paste(out, (before.width + 20, 0))
    preview = str(Path(out_path).with_suffix("")) + ".before-after.png"
    prev.save(preview)
    result["preview"] = preview
    if result["verify"]["status"] == "fail":
        failed = str(Path(out_path).with_suffix(".FAILED.png"))
        Path(out_path).replace(failed)
        result["path"] = failed
    result["status"] = result["verify"]["status"]
    return result


def load_edits(path: str) -> List[Dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    edits = data["edits"] if isinstance(data, dict) else data
    for e in edits:
        if "id" in e and "ids" not in e:
            e["ids"] = [e.pop("id")]
    return edits


def data_uri(png_bytes: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png_bytes).decode()
