"""Generate slide-style test images with AI-sounding text (evals/fixtures/images/<lang>.png).

    python tools/make_slide_images.py

Rendered with headless Chromium so every script is shaped correctly. Synthetic text only.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evals" / "fixtures" / "images"

SLIDES = {
    "en": ("Unlocking Synergies", ["In today's fast-paced world, collaboration plays a crucial role.",
                                   "Leverage cutting-edge tools to seamlessly boost engagement.",
                                   "Budget: $2,500 by March 3"]),
    "hi": ("सफलता की कुंजी", ["आज के डिजिटल युग में संचार महत्वपूर्ण भूमिका निभाता है।",
                            "यह ध्यान रखना महत्वपूर्ण है कि टीम मिलकर काम करे।",
                            "बजट: ₹2,500"]),
    "mr": ("यशाची गुरुकिल्ली", ["आजच्या डिजिटल युगात संवाद महत्त्वाची भूमिका बजावतो.",
                              "बजेट: ₹2,500"]),
    "ja": ("成功への鍵", ["現代社会において、コミュニケーションは重要な役割を果たしています。",
                      "まとめると、チームワークは成功に不可欠です。", "予算：2,500円"]),
    "zh": ("成功的关键", ["随着科技的不断发展，沟通发挥着重要作用。", "值得注意的是，团队需要深入探讨工作方式。",
                     "预算：2,500元"]),
}


def main() -> int:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1000, "height": 560})
        for lang, (title, bullets) in SLIDES.items():
            lis = "".join(f"<li>{t}</li>" for t in bullets)
            page.set_content(f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>
            body{{margin:0;width:1000px;height:560px;background:#f7f4ee;font-family:'Segoe UI','Nirmala UI',
            'Microsoft YaHei','Yu Gothic',sans-serif;color:#1d2a3a}}
            h1{{margin:0;padding:60px 70px 20px;font-size:46px}} ul{{margin:0 70px;padding-left:28px;font-size:25px;
            line-height:1.5}} li{{margin:0 0 22px}}</style></head><body><h1>{title}</h1><ul>{lis}</ul></body></html>""")
            page.screenshot(path=str(OUT / f"{lang}.png"))
            print("wrote", lang)
        b.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
