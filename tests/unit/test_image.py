"""Image pipeline tests. The OCR end-to-end test is slow (model load) and runs only with AITOH_SLOW=1."""

import importlib.util
import os
from pathlib import Path

import pytest

HAS_CV = importlib.util.find_spec("cv2") is not None and importlib.util.find_spec("PIL") is not None
HAS_OCR = importlib.util.find_spec("easyocr") is not None
HAS_PW = importlib.util.find_spec("playwright") is not None
FIX = Path(__file__).resolve().parents[2] / "evals" / "fixtures" / "images"

pytestmark = pytest.mark.skipif(not HAS_CV, reason="needs the [files] extra (pillow, opencv)")


def test_group_lines_merges_fragments():
    from aitoh.adapters.image import group_lines

    regs = [{"id": 5, "text": "है कि टीम", "box": [341, 199, 637, 240], "confidence": 0.4},
            {"id": 4, "text": "यह ध्यान रखना", "box": [94, 207, 250, 239], "confidence": 0.7},
            {"id": 8, "text": "महत्वपूर्ण", "box": [245, 199, 348, 249], "confidence": 0.6},
            {"id": 1, "text": "Title", "box": [60, 60, 300, 120], "confidence": 0.9}]
    lines = group_lines(regs)
    assert [ln["ids"] for ln in lines] == [[1], [4, 8, 5]]
    assert lines[1]["text"].startswith("यह ध्यान रखना")


def test_sample_colors_and_flat_erase():
    import numpy as np
    from aitoh.adapters.image import erase, sample_colors

    arr = np.full((60, 200, 3), 240, dtype=np.uint8)
    arr[20:40, 30:150] = 20  # dark "text"
    bg, fg, rough = sample_colors(arr, [30, 20, 150, 40])
    assert bg == (240, 240, 240) and fg == (20, 20, 20) and rough < 12
    out = erase(arr.copy(), [30, 20, 150, 40], bg, rough)
    assert int(out[30, 90, 0]) == 240


def test_stroke_width_tells_thin_from_thick():
    import numpy as np
    from aitoh.adapters.image import _stroke_px, _text_mask

    thin = np.zeros((60, 200), bool)
    thick = np.zeros((60, 200), bool)
    for x in range(10, 190, 20):  # vertical bars, 3 px vs 7 px wide
        thin[10:50, x:x + 3] = True
        thick[10:50, x:x + 7] = True
    s_thin, s_thick = _stroke_px(thin), _stroke_px(thick)
    assert 2 <= s_thin <= 4 and 6 <= s_thick <= 8
    assert _stroke_px(np.zeros((10, 10), bool)) is None

    # the image-side mask uses the halfway point between background and text colour
    arr = np.full((60, 200, 3), 30, dtype=np.uint8)
    arr[10:50, 20:27] = 230
    mask = _text_mask(arr, [0, 0, 200, 60], (30, 30, 30), (230, 230, 230))
    assert mask.sum() == 40 * 7


@pytest.mark.skipif(not (HAS_OCR and HAS_PW) or os.environ.get("AITOH_SLOW") != "1",
                    reason="slow OCR test: set AITOH_SLOW=1 (needs easyocr + playwright)")
@pytest.mark.parametrize("lang", ["en", "ja", "hi"])
def test_end_to_end_image(tmp_path, lang):
    from aitoh.adapters.image import build, extract, load_edits

    ex = extract(str(FIX / f"{lang}.png"), lang)
    res = build(str(FIX / f"{lang}.png"), load_edits(str(FIX / f"{lang}.edits.json")), str(tmp_path / "o.png"),
                lang, regions=ex["regions"])
    assert res["status"] in ("pass", "check-numbers"), res["verify"]
    assert res["verify"]["mean_coverage"] >= 0.9
    assert Path(res["preview"]).exists()
