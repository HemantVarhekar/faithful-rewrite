"""Generate skills/ai-to-human/scripts/aitoh/data/languages.json.

Source of truth for the language registry (architecture.md §4.2). Run:
    python tools/build_registry.py          # write the file
    python tools/build_registry.py --check  # CI: fail if the committed file is stale

Scope (plan.md §3 G4): world ranks 1-38 (Ethnologue 2026), ranks 39-100 (CC-100 corpus-size proxy,
with the Fula/Lingala/Quechua override), all 22 scheduled Indian languages. The 10 target languages
agreed for v0.1 carry full data (tier "A-draft": curated but not yet reviewed by native speakers).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "skills/ai-to-human/scripts/aitoh/data/languages.json"

# Modal strength classes compared by the meaning check (see core/protect.py).
#   obligation: must / required    recommendation: should    possibility: may / can / optional
TARGETS = {
    "en": {
        "name": "English", "scripts": ["Latn"], "tier": "A-draft",
        "negation": "lexical", "negation_strength": "strong",
        "negation_words": ["not", "no", "never", "none", "nothing", "nobody", "neither", "nor", "cannot",
                           "without", "n't"],
        "modals": {
            "obligation": ["must", "shall", "have to", "has to", "need to", "needs to", "required",
                           "mandatory"],
            "recommendation": ["should", "ought to", "recommended"],
            "possibility": ["may", "might", "can", "could", "optional"],
        },
        "fonts": ["Noto Sans"], "tesseract": "eng", "corpus": ["cc100:en", "hc3:en"],
    },
    "es": {
        "name": "Spanish", "scripts": ["Latn"], "tier": "A-draft",
        "negation": "lexical", "negation_strength": "strong",
        "negation_words": ["no", "nunca", "jamás", "ni", "nada", "nadie", "ninguno", "ninguna", "tampoco",
                           "sin"],
        "modals": {
            "obligation": ["debe", "deben", "tiene que", "tienen que", "hay que", "obligatorio", "obligatoria"],
            "recommendation": ["debería", "deberían", "conviene", "recomendable"],
            "possibility": ["puede", "pueden", "podría", "podrían", "opcional"],
        },
        "fonts": ["Noto Sans"], "tesseract": "spa", "corpus": ["cc100:es"],
    },
    "fr": {
        "name": "French", "scripts": ["Latn"], "tier": "A-draft",
        "negation": "lexical", "negation_strength": "strong",
        "negation_words": ["ne", "n'", "pas", "jamais", "rien", "personne", "aucun", "aucune", "ni", "sans",
                           "non"],
        "modals": {
            "obligation": ["doit", "doivent", "il faut", "obligatoire", "est tenu de"],
            "recommendation": ["devrait", "devraient", "il convient de", "recommandé"],
            "possibility": ["peut", "peuvent", "pourrait", "pourraient", "facultatif", "facultative"],
        },
        "fonts": ["Noto Sans"], "tesseract": "fra", "corpus": ["cc100:fr"],
    },
    "pt": {
        "name": "Portuguese", "scripts": ["Latn"], "tier": "A-draft",
        "negation": "lexical", "negation_strength": "strong",
        "negation_words": ["não", "nunca", "jamais", "nem", "nada", "ninguém", "nenhum", "nenhuma", "sem"],
        "modals": {
            "obligation": ["deve", "devem", "tem que", "têm que", "tem de", "precisa", "precisam",
                           "obrigatório", "obrigatória"],
            "recommendation": ["deveria", "deveriam", "recomendável", "convém"],
            "possibility": ["pode", "podem", "poderia", "poderiam", "opcional"],
        },
        "fonts": ["Noto Sans"], "tesseract": "por", "corpus": ["cc100:pt"],
    },
    "hi": {
        "name": "Hindi", "scripts": ["Deva", "Latn-romanized"], "tier": "A-draft",
        "negation": "lexical", "negation_strength": "strong",
        "negation_words": ["नहीं", "न", "मत", "ना", "बिना", "nahi", "nahin", "mat"],
        "modals": {
            "obligation": ["अनिवार्य", "ज़रूरी", "जरूरी", "आवश्यक", "होगा", "होगी", "होंगे", "पड़ेगा", "पड़ेगी"],
            "recommendation": ["चाहिए", "उचित", "बेहतर होगा"],
            "possibility": ["सकता", "सकती", "सकते", "शायद", "वैकल्पिक"],
        },
        "fonts": ["Noto Sans Devanagari"], "tesseract": "hin", "corpus": ["cc100:hi", "cc100:hi_rom", "ct2:hi"],
    },
    "mr": {
        "name": "Marathi", "scripts": ["Deva", "Latn-romanized"], "tier": "A-draft",
        "negation": "lexical", "negation_strength": "strong",
        "negation_words": ["नाही", "नाहीत", "नको", "नये", "न", "नव्हता", "नव्हती", "नव्हते", "नसून", "विना",
                           "nahi", "nako"],
        "modals": {
            "obligation": ["अनिवार्य", "आवश्यक", "गरजेचे", "लागेल", "लागतील", "पाहिजेच"],
            "recommendation": ["पाहिजे", "हवे", "हवा", "हवी", "योग्य"],
            "possibility": ["शकतो", "शकते", "शकतात", "शकेल", "कदाचित", "ऐच्छिक"],
        },
        "fonts": ["Noto Sans Devanagari"], "tesseract": "mar", "corpus": ["cc100:mr"],
    },
    "zh": {
        "name": "Chinese (Mandarin)", "scripts": ["Hani"], "tier": "A-draft",
        "negation": "lexical", "negation_strength": "weak",
        "negation_words": ["不", "没", "沒", "无", "無", "非", "别", "別", "未", "勿", "莫"],
        "negation_exclude": ["不过", "不過", "不断", "不斷", "不仅", "不僅", "不但", "不错", "不錯", "无论",
                             "無論", "非常", "并非", "莫非", "未来", "未來", "别人", "別人", "特别", "特別",
                             "区别", "區別", "无数", "无比"],
        "modals": {
            "obligation": ["必须", "必須", "务必", "務必", "强制", "強制", "不得", "禁止"],
            "recommendation": ["应该", "應該", "应当", "應當", "建议", "建議"],
            "possibility": ["可以", "可能", "可选", "可選", "或许", "或許"],
        },
        "fonts": ["Noto Sans SC", "Noto Sans TC"], "tesseract": "chi_sim", "corpus": ["cc100:zh-Hans", "hc3:zh"],
    },
    "ja": {
        "name": "Japanese", "scripts": ["Jpan"], "tier": "A-draft",
        "negation": "morphological", "negation_strength": "weak",
        "negation_words": [],
        "modals": {
            "obligation": ["なければならない", "なければなりません", "必須", "必要があります", "義務"],
            "recommendation": ["べき", "べきです", "望ましい", "推奨"],
            "possibility": ["かもしれない", "かもしれません", "してもよい", "任意", "可能"],
        },
        "fonts": ["Noto Sans JP"], "tesseract": "jpn", "corpus": ["cc100:ja"],
    },
}
VARIANTS = {
    "en-US": {"name": "English (US)", "variant_of": "en"},
    "en-GB": {"name": "English (UK)", "variant_of": "en"},
}

# Tier-C scope: (code, name, primary script). Source: plan.md §3 G4.
WORLD_1_38 = [
    ("en", "English", "Latn"), ("zh", "Chinese (Mandarin)", "Hani"), ("hi", "Hindi", "Deva"),
    ("es", "Spanish", "Latn"), ("ar", "Arabic (MSA)", "Arab"), ("fr", "French", "Latn"),
    ("bn", "Bengali", "Beng"), ("pt", "Portuguese", "Latn"), ("id", "Indonesian", "Latn"),
    ("ur", "Urdu", "Arab"), ("ru", "Russian", "Cyrl"), ("de", "German", "Latn"), ("ja", "Japanese", "Jpan"),
    ("pcm", "Nigerian Pidgin", "Latn"), ("arz", "Egyptian Arabic", "Arab"), ("mr", "Marathi", "Deva"),
    ("vi", "Vietnamese", "Latn"), ("te", "Telugu", "Telu"), ("sw", "Swahili", "Latn"), ("ha", "Hausa", "Latn"),
    ("tr", "Turkish", "Latn"), ("pnb", "Western Punjabi", "Arab"), ("tl", "Tagalog", "Latn"),
    ("ta", "Tamil", "Taml"), ("yue", "Cantonese", "Hani"), ("wuu", "Wu Chinese", "Hani"),
    ("fa", "Persian", "Arab"), ("ko", "Korean", "Kore"), ("am", "Amharic", "Ethi"), ("th", "Thai", "Thai"),
    ("jv", "Javanese", "Latn"), ("it", "Italian", "Latn"), ("gu", "Gujarati", "Gujr"), ("kn", "Kannada", "Knda"),
    ("apc", "Levantine Arabic", "Arab"), ("apd", "Sudanese Arabic", "Arab"), ("yo", "Yoruba", "Latn"),
    ("bho", "Bhojpuri", "Deva"),
]
WORLD_39_100 = [
    ("sv", "Swedish", "Latn"), ("ro", "Romanian", "Latn"), ("fi", "Finnish", "Latn"), ("hu", "Hungarian", "Latn"),
    ("uk", "Ukrainian", "Cyrl"), ("no", "Norwegian", "Latn"), ("da", "Danish", "Latn"), ("pl", "Polish", "Latn"),
    ("bg", "Bulgarian", "Cyrl"), ("nl", "Dutch", "Latn"), ("el", "Greek", "Grek"), ("sk", "Slovak", "Latn"),
    ("he", "Hebrew", "Hebr"), ("hr", "Croatian", "Latn"), ("cs", "Czech", "Latn"), ("lt", "Lithuanian", "Latn"),
    ("sl", "Slovenian", "Latn"), ("ca", "Catalan", "Latn"), ("ms", "Malay", "Latn"), ("lv", "Latvian", "Latn"),
    ("et", "Estonian", "Latn"), ("sr", "Serbian", "Cyrl"), ("az", "Azerbaijani", "Latn"),
    ("sq", "Albanian", "Latn"), ("ka", "Georgian", "Geor"), ("kk", "Kazakh", "Cyrl"), ("is", "Icelandic", "Latn"),
    ("hy", "Armenian", "Armn"), ("gl", "Galician", "Latn"), ("mk", "Macedonian", "Cyrl"),
    ("be", "Belarusian", "Cyrl"), ("eu", "Basque", "Latn"), ("si", "Sinhala", "Sinh"), ("mn", "Mongolian", "Cyrl"),
    ("af", "Afrikaans", "Latn"), ("my", "Burmese", "Mymr"), ("cy", "Welsh", "Latn"), ("ky", "Kyrgyz", "Cyrl"),
    ("uz", "Uzbek", "Latn"), ("km", "Khmer", "Khmr"), ("ga", "Irish", "Latn"), ("ps", "Pashto", "Arab"),
    ("ku", "Kurdish", "Latn"), ("so", "Somali", "Latn"), ("lo", "Lao", "Laoo"), ("yi", "Yiddish", "Hebr"),
    ("ug", "Uyghur", "Arab"), ("fy", "Frisian", "Latn"), ("mg", "Malagasy", "Latn"), ("xh", "Xhosa", "Latn"),
    ("bs", "Bosnian", "Latn"), ("su", "Sundanese", "Latn"), ("om", "Oromo", "Latn"),
    ("ht", "Haitian Creole", "Latn"), ("tn", "Tswana", "Latn"), ("lg", "Ganda", "Latn"), ("ig", "Igbo", "Latn"),
    ("zu", "Zulu", "Latn"), ("wo", "Wolof", "Latn"), ("ff", "Fula", "Latn"), ("ln", "Lingala", "Latn"),
    ("qu", "Quechua", "Latn"),
]
INDIA_22 = [
    ("as", "Assamese", "Beng"), ("bn", "Bengali", "Beng"), ("brx", "Bodo", "Deva"), ("doi", "Dogri", "Deva"),
    ("gu", "Gujarati", "Gujr"), ("hi", "Hindi", "Deva"), ("kn", "Kannada", "Knda"), ("ks", "Kashmiri", "Arab"),
    ("kok", "Konkani", "Deva"), ("mai", "Maithili", "Deva"), ("ml", "Malayalam", "Mlym"),
    ("mni", "Manipuri (Meitei)", "Mtei"), ("mr", "Marathi", "Deva"), ("ne", "Nepali", "Deva"),
    ("or", "Odia", "Orya"), ("pa", "Punjabi", "Guru"), ("sa", "Sanskrit", "Deva"), ("sat", "Santali", "Olck"),
    ("sd", "Sindhi", "Arab"), ("ta", "Tamil", "Taml"), ("te", "Telugu", "Telu"), ("ur", "Urdu", "Arab"),
]
RTL = {"Arab", "Hebr", "Thaa"}
NO_SPACE = {"Hani", "Jpan", "Thai", "Laoo", "Khmr", "Mymr", "Tibt"}
SENTENCE_END = {
    "Deva": ["।", "॥", "?", "!", "."], "Arab": ["۔", "؟", "!", "."], "Hani": ["。", "！", "？"],
    "Jpan": ["。", "！", "？"], "Ethi": ["።", "?", "!"], "Mymr": ["။"], "Khmr": ["។"],
}


def build() -> dict:
    langs: dict = {}
    groups = [("world-1-38", WORLD_1_38), ("world-39-100", WORLD_39_100), ("india-22", INDIA_22)]
    for group, rows in groups:
        for code, name, script in rows:
            entry = langs.setdefault(code, {
                "name": name, "scripts": [script], "tier": "C",
                "negation": "unknown", "negation_strength": "none", "negation_words": [], "modals": {},
                "rtl": script in RTL, "spaces": script not in NO_SPACE,
                "sentence_end": SENTENCE_END.get(script, [".", "?", "!"]),
                "fonts": [], "tesseract": None, "corpus": [], "groups": [],
            })
            if group not in entry["groups"]:
                entry["groups"].append(group)
    for code, data in TARGETS.items():
        base = langs[code]
        base.update(data)
        script = data["scripts"][0]
        base["rtl"] = script in RTL
        base["spaces"] = script not in NO_SPACE
        base["sentence_end"] = SENTENCE_END.get(script, [".", "?", "!"])
        base.setdefault("negation_exclude", [])
    for code, data in VARIANTS.items():
        parent = langs[data["variant_of"]]
        langs[code] = {**parent, "name": data["name"], "variant_of": data["variant_of"],
                       "groups": ["target-variant"]}
    for code in langs:
        langs[code].setdefault("negation_exclude", [])
    return {
        "schema": 1,
        "description": "Language registry for ai-to-human. Generated by tools/build_registry.py; do not edit.",
        "counts": {
            "total": len(langs),
            "tier_A_draft": sum(1 for v in langs.values() if v["tier"] == "A-draft"),
            "tier_C": sum(1 for v in langs.values() if v["tier"] == "C"),
        },
        "languages": dict(sorted(langs.items())),
    }


def main() -> int:
    data = build()
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if "--check" in sys.argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print("languages.json is stale: run python tools/build_registry.py", file=sys.stderr)
            return 1
        print(f"languages.json up to date ({data['counts']})")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT} {data['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
