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
            w, h = max(4, it["w"]), max(4, it["h"])
            color = "rgb({},{},{})".format(*it["color"])
            page.set_viewport_size({"width": max(w * 3, 200), "height": max(h * 3, 60)})
            ref = it.get("ref_text") or it["text"]
            measured = {}
            for weight in (400, 700):
                page.set_content(_doc(ref, lang, color, weight, it.get("align", "left")))
                page.evaluate("document.fonts.ready.then(() => true)")
                size = page.evaluate(_FIT_JS, {"w": w, "h": h, "max": 400, "nowrap": True})
                shot = page.locator("#t").screenshot(omit_background=True)
                measured[weight] = (size, abs(_ink(shot) - it.get("ink", 0.15)))
            # Bold only on clear evidence from a confidently-read line: OCR misreads (e.g. digits) distort the
            # reference rendering, and a wrongly bold line looks worse than a wrongly regular one.
            bold_clear = measured[700][1] < 0.6 * measured[400][1] and it.get("confidence", 1.0) >= 0.6
            it["weight"] = 700 if bold_clear else 400
            it["font_px"] = measured[it["weight"]][0]
        # Lines the OCR read unreliably get their size from line height, calibrated on the reliable lines of
        # the same image (a misread "2,500" -> "250" would otherwise inflate the size).
        ratios = sorted(it["font_px"] / max(1, it["h"]) for it in items if it.get("confidence", 1.0) >= 0.7)
        if ratios:
            ratio = ratios[len(ratios) // 2]
            for it in items:
                if it.get("confidence", 1.0) < 0.7:
                    it["font_px"] = max(6, round(it["h"] * ratio))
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


def verify_image(image_path: str, edits: List[Dict[str, Any]], lang: str) -> Dict[str, Any]:
    regions = ocr(image_path, lang)
    got_all = _norm(" ".join(r["text"] for r in regions))
    per = []
    for e in edits:
        want = _norm(e["text"])
        sm = difflib.SequenceMatcher(None, want, got_all, autojunk=False)
        matched = sum(b.size for b in sm.get_matching_blocks())
        per.append({"ids": e["ids"], "coverage": round(matched / max(1, len(want)), 3)})
    want_nums = sorted(n for e in edits for n in extract_numbers(e["text"], lang, dominant_script(e["text"])[0]))
    got_nums = extract_numbers(" ".join(r["text"] for r in regions), lang, dominant_script(got_all or "a")[0])
    missing_nums = [n for n in want_nums if n not in got_nums]
    mean_cov = sum(p["coverage"] for p in per) / max(1, len(per))
    ok = mean_cov >= 0.8 and min((p["coverage"] for p in per), default=1) >= 0.6
    # OCR misreads digits often (2,500 -> 250); a missing number is a warning that calls for a visual check
    # of the before/after preview, not proof that the drawn text is wrong.
    status = ("pass" if not missing_nums else "check-numbers") if ok else "fail"
    return {"status": status, "mean_coverage": round(mean_cov, 3), "regions": per,
            "numbers_not_reread": missing_nums, "ocr_text": " | ".join(r["text"] for r in regions)}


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
    jobs, notes = [], []
    for e in edits:
        boxes = [by_id[i]["box"] for i in e["ids"] if i in by_id]
        if not boxes:
            notes.append(f"edit {e['ids']}: no matching OCR region, skipped")
            continue
        box = _union(boxes)
        bg, fg, rough = sample_colors(arr, box)
        ink = _crop_ink(arr, box, bg)
        ref_text = " ".join(by_id[i]["text"] for i in e["ids"] if i in by_id)
        arr = erase(arr, box, bg, rough)
        if rough >= 12:
            notes.append(f"region {e['ids']}: textured background, used inpainting")
        conf = min(by_id[i]["confidence"] for i in e["ids"] if i in by_id)
        jobs.append({"text": e["text"], "ref_text": ref_text, "w": box[2] - box[0], "h": box[3] - box[1],
                     "x": box[0], "y": box[1], "color": fg, "ink": ink, "confidence": conf,
                     "max_w": _free_width(arr, box, bg), "align": e.get("align", "left")})
    out = Image.fromarray(arr)
    for job, png in zip(jobs, render_text_overlays(jobs, lang)):
        layer = Image.open(io.BytesIO(png)).convert("RGBA")
        lh = layer.size[1]
        y = job["y"] + max(0, (job["h"] - lh) // 2)
        out.paste(layer, (job["x"], y), layer)
    out.save(out_path)
    result = {"path": out_path, "notes": notes, "edits": len(jobs)}
    result["verify"] = verify_image(out_path, edits, lang)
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
