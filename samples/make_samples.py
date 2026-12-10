"""Build the sample PDFs and images in samples/pdf and samples/images.

    python samples/make_samples.py

Needs the optional output dependencies (pip install -r skills/ai-to-human/scripts/requirements-output.txt,
then python -m playwright install chromium). All text is synthetic and written to sound machine-made.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "ai-to-human" / "scripts"))

PDFS = {
    "en-policy-memo": ("en", "Remote Work Policy Update", """# Remote Work Policy Update

In today's ever-evolving workplace, flexibility plays a pivotal role in attracting and retaining top talent. It is important to note that this policy aims to foster a culture of trust, collaboration, and accountability.

## Key Changes

Moving forward, employees may work remotely up to 3 days per week. Furthermore, all team members must attend the in-person planning day on the first Monday of each month. This initiative will empower teams to seamlessly balance focus time with meaningful face-to-face collaboration.

| Item | Old policy | New policy |
|---|---|---|
| Remote days per week | 2 | 3 |
| Home office allowance | $300 | $450 |
| Core hours | 9:00-17:00 | 10:00-15:00 |

## Next Steps

Managers should not approve requests above the limit without HR sign-off. The new policy takes effect on 1 September 2026.

In conclusion, this update represents a significant step forward in our journey toward a more agile and people-centric organization.
"""),
    "hi-school-notice": ("hi", "विद्यालय सूचना", """# विद्यालय सूचना

आज के डिजिटल युग में अभिभावकों और विद्यालय के बीच संवाद एक महत्वपूर्ण भूमिका निभाता है। यह ध्यान रखना महत्वपूर्ण है कि सभी अभिभावक इस सूचना को ध्यान से पढ़ें।

## मुख्य बिंदु

वार्षिक परीक्षा 15 मार्च 2026 से शुरू होगी। इसके अलावा, सभी छात्रों को परीक्षा शुल्क ₹1,500 जमा करना अनिवार्य है। बिना प्रवेश पत्र के किसी भी छात्र को परीक्षा कक्ष में प्रवेश नहीं दिया जाएगा।

## निष्कर्ष

निष्कर्ष के रूप में, हम आशा करते हैं कि सभी अभिभावक इस प्रक्रिया में हमारा पूर्ण सहयोग करेंगे।
"""),
}

SLIDES = {
    "en-poster": ("en", "Empowering Innovation Together",
                  ["Harness cutting-edge AI to seamlessly transform your workflow.",
                   "Unlock unparalleled value in today's dynamic landscape.",
                   "Workshop: 12 May 2026, Room 4B, 40 seats"]),
    "hi-banner": ("hi", "डिजिटल भविष्य की ओर",
                  ["आज के डिजिटल युग में कौशल विकास महत्वपूर्ण भूमिका निभाता है।",
                   "यह ध्यान रखना महत्वपूर्ण है कि हर छात्र को अवसर मिले।",
                   "पंजीकरण शुल्क: ₹500"]),
    "es-slide": ("es", "Impulsando el Futuro",
                 ["En el mundo actual, la innovación juega un papel fundamental.",
                  "Cabe destacar que la colaboración potencia los resultados.",
                  "Presupuesto: 9.800 €"]),
}


def build_pdfs() -> None:
    from aitoh.adapters import pdf

    out = HERE / "pdf"
    out.mkdir(exist_ok=True)
    for name, (lang, title, md) in PDFS.items():
        res = pdf.build(md, str(out / f"{name}.pdf"), lang=lang, title=title)
        print("pdf", name, res.get("engine"), res.get("verify", {}).get("status"))


def build_images() -> None:
    from playwright.sync_api import sync_playwright

    out = HERE / "images"
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1000, "height": 560})
        for name, (lang, title, bullets) in SLIDES.items():
            lis = "".join(f"<li>{t}</li>" for t in bullets)
            page.set_content(f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>
            body{{margin:0;width:1000px;height:560px;background:#eef3f8;font-family:'Segoe UI','Nirmala UI',
            sans-serif;color:#14213d}} h1{{margin:0;padding:60px 70px 20px;font-size:46px}}
            ul{{margin:0 70px;padding-left:28px;font-size:25px;line-height:1.5}} li{{margin:0 0 22px}}
            </style></head><body><h1>{title}</h1><ul>{lis}</ul></body></html>""")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(out / f"{name}.png"))
            print("image", name)
        b.close()


if __name__ == "__main__":
    build_pdfs()
    build_images()
