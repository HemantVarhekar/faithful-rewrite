"""Script detection, digit normalisation, sentence splitting and lightweight language ID.

Standard library only. Deterministic. Designed for the languages in plan.md §3 G4:
the 10 target languages get real identification; every other script is at least
recognised so tier-C rules and the meaning check can run.
"""

from __future__ import annotations

import bisect
import re
import unicodedata
from collections import Counter
from typing import Dict, List, Optional, Tuple

# --------------------------------------------------------------------------------------
# Scripts (ISO 15924 codes). Ranges are inclusive and sorted by start.
# --------------------------------------------------------------------------------------
_RANGES: List[Tuple[int, int, str]] = sorted(
    [
        (0x0041, 0x005A, "Latn"), (0x0061, 0x007A, "Latn"), (0x00C0, 0x024F, "Latn"),
        (0x1E00, 0x1EFF, "Latn"), (0xFF21, 0xFF3A, "Latn"), (0xFF41, 0xFF5A, "Latn"),
        (0x0370, 0x03FF, "Grek"), (0x1F00, 0x1FFF, "Grek"),
        (0x0400, 0x052F, "Cyrl"),
        (0x0530, 0x058F, "Armn"),
        (0x0590, 0x05FF, "Hebr"),
        (0x0600, 0x06FF, "Arab"), (0x0750, 0x077F, "Arab"), (0x08A0, 0x08FF, "Arab"),
        (0xFB50, 0xFDFF, "Arab"), (0xFE70, 0xFEFF, "Arab"),
        (0x0780, 0x07BF, "Thaa"),
        (0x0900, 0x097F, "Deva"), (0xA8E0, 0xA8FF, "Deva"),
        (0x0980, 0x09FF, "Beng"),
        (0x0A00, 0x0A7F, "Guru"),
        (0x0A80, 0x0AFF, "Gujr"),
        (0x0B00, 0x0B7F, "Orya"),
        (0x0B80, 0x0BFF, "Taml"),
        (0x0C00, 0x0C7F, "Telu"),
        (0x0C80, 0x0CFF, "Knda"),
        (0x0D00, 0x0D7F, "Mlym"),
        (0x0D80, 0x0DFF, "Sinh"),
        (0x0E00, 0x0E7F, "Thai"),
        (0x0E80, 0x0EFF, "Laoo"),
        (0x0F00, 0x0FFF, "Tibt"),
        (0x1000, 0x109F, "Mymr"),
        (0x10A0, 0x10FF, "Geor"),
        (0x1100, 0x11FF, "Hang"), (0x3130, 0x318F, "Hang"), (0xAC00, 0xD7AF, "Hang"),
        (0x1200, 0x139F, "Ethi"),
        (0x1780, 0x17FF, "Khmr"),
        (0x1800, 0x18AF, "Mong"),
        (0x1C50, 0x1C7F, "Olck"),
        (0xABC0, 0xABFF, "Mtei"),
        (0x3040, 0x309F, "Hira"),
        (0x30A0, 0x30FF, "Kana"), (0x31F0, 0x31FF, "Kana"), (0xFF66, 0xFF9F, "Kana"),
        (0x3400, 0x4DBF, "Hani"), (0x4E00, 0x9FFF, "Hani"), (0xF900, 0xFAFF, "Hani"),
        (0x20000, 0x2A6DF, "Hani"),
    ]
)
_STARTS = [r[0] for r in _RANGES]

RTL_SCRIPTS = {"Arab", "Hebr", "Thaa"}
NO_SPACE_SCRIPTS = {"Hani", "Jpan", "Thai", "Laoo", "Khmr", "Mymr", "Tibt"}


def script_of(ch: str) -> Optional[str]:
    """Return the ISO 15924 script code of one character, or None for common/unknown."""
    cp = ord(ch)
    i = bisect.bisect_right(_STARTS, cp) - 1
    if i >= 0:
        start, end, sc = _RANGES[i]
        if start <= cp <= end:
            # Combining marks inside a script block belong to that script; digits do not.
            if unicodedata.category(ch)[0] in ("L", "M"):
                return sc
    return None


def script_profile(text: str) -> Counter:
    """Count letters per script. Hiragana/Katakana are kept separate here."""
    c: Counter = Counter()
    for ch in text:
        sc = script_of(ch)
        if sc:
            c[sc] += 1
    return c


def dominant_script(text: str) -> Tuple[str, float]:
    """Dominant writing system and its share of letters.

    Japanese text (Han + kana) is reported as ``Jpan``; Korean (Hangul, possibly with Han) as ``Kore``.
    Returns ("Zyyy", 0.0) when the text has no letters.
    """
    prof = script_profile(text)
    total = sum(prof.values())
    if not total:
        return "Zyyy", 0.0
    kana = prof.get("Hira", 0) + prof.get("Kana", 0)
    han = prof.get("Hani", 0)
    if kana and kana / total >= 0.05:
        return "Jpan", (kana + han) / total
    hang = prof.get("Hang", 0)
    if hang and hang / total >= 0.3:
        return "Kore", (hang + han) / total
    sc, n = prof.most_common(1)[0]
    if sc in ("Hira", "Kana"):
        return "Jpan", (kana + han) / total
    return sc, n / total


# --------------------------------------------------------------------------------------
# Digits and numbers
# --------------------------------------------------------------------------------------
_UNI_DIGIT_RE = re.compile(r"\d")


def normalize_digits(text: str) -> str:
    """Map every Unicode decimal digit (Devanagari ०-९, Arabic-Indic, full-width, …) to ASCII 0-9."""
    if text.isascii():
        return text
    return _UNI_DIGIT_RE.sub(lambda m: m.group(0) if m.group(0) <= "9" else str(unicodedata.decimal(m.group(0))),
                             text)


_CJK_DIGITS = {"〇": 0, "零": 0, "一": 1, "二": 2, "两": 2, "兩": 2, "三": 3, "四": 4, "五": 5,
               "六": 6, "七": 7, "八": 8, "九": 9}
_CJK_SMALL = {"十": 10, "百": 100, "千": 1000}
_CJK_LARGE = {"万": 10**4, "萬": 10**4, "亿": 10**8, "億": 10**8, "兆": 10**12}
CJK_NUMERAL_RE = re.compile(r"[〇零一二两兩三四五六七八九十百千万萬亿億兆]+")


def cjk_numeral_value(s: str) -> Optional[int]:
    """Parse a Chinese/Japanese numeral such as 三百二十五 or 一万二千 or 二〇二四. None if not parseable."""
    if not s or any(ch not in _CJK_DIGITS and ch not in _CJK_SMALL and ch not in _CJK_LARGE for ch in s):
        return None
    if all(ch in _CJK_DIGITS for ch in s) and len(s) > 1:  # positional, e.g. 二〇二四
        return int("".join(str(_CJK_DIGITS[ch]) for ch in s))
    total, section, digit = 0, 0, None
    for ch in s:
        if ch in _CJK_DIGITS:
            digit = _CJK_DIGITS[ch]
        elif ch in _CJK_SMALL:
            section += (digit if digit is not None else 1) * _CJK_SMALL[ch]
            digit = None
        else:
            section += digit or 0
            total += (section or 1) * _CJK_LARGE[ch]
            section, digit = 0, None
    return total + section + (digit or 0)


# --------------------------------------------------------------------------------------
# Sentence splitting
# --------------------------------------------------------------------------------------
_ABBREV = {
    "en": {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc", "e.g", "i.e", "inc", "ltd",
           "co", "no", "fig", "approx", "dept", "est", "jan", "feb", "mar", "apr", "jun", "jul", "aug",
           "sep", "sept", "oct", "nov", "dec", "u.s", "u.k", "a.m", "p.m"},
    "es": {"sr", "sra", "srta", "dr", "dra", "ud", "uds", "etc", "pág", "núm", "aprox", "ej", "p.ej"},
    "fr": {"m", "mme", "mlle", "dr", "pr", "etc", "p.ex", "cf", "env", "av", "apr", "n°"},
    "pt": {"sr", "sra", "dr", "dra", "etc", "p.ex", "pág", "aprox", "av", "nº"},
}
_ALL_ABBREV = set().union(*_ABBREV.values())

# Terminators: Latin . ! ? … ; Devanagari danda/double danda; Urdu full stop; Arabic question mark;
# CJK full-width; Ethiopic; Myanmar; Khmer.
_TERMINATORS = ".!?…।॥۔؟。！？።၊။។"
_CJK_TERMINATORS = "。！？"
_CLOSERS = "\"'”’»)]）」』】"
_SPLIT_RE = re.compile(
    r"([" + re.escape(_TERMINATORS) + r"]+(?:[   ]?[" + re.escape(_CLOSERS) + r"])*)(\s+|(?<=["
    + _CJK_TERMINATORS + r"])"
    + r"(?=\S))"
)


def split_sentences(text: str, lang: Optional[str] = None) -> List[str]:
    """Split text into sentences without English-only assumptions.

    Handles danda (।), CJK full-width stops without spaces, Urdu ۔, decimals (3.14),
    common abbreviations (Dr., Sra., M., etc.) and closing quotes after a terminator.
    """
    text = text.strip()
    if not text:
        return []
    abbrev = _ABBREV.get((lang or "").split("-")[0], _ALL_ABBREV)
    out: List[str] = []
    start = 0
    for m in _SPLIT_RE.finditer(text):
        end = m.end(1)
        term = m.group(1)
        before = text[start:m.start(1)]
        if term.startswith(".") and len(term.rstrip(_CLOSERS)) == 1:
            last = re.split(r"\s+", before)[-1].lower() if before else ""
            last = last.lstrip("(\"'“‘«")
            if last in abbrev:
                continue
            if len(last) == 1 and last.isalpha() and before[-1:].isupper():
                continue  # initials: "J. Smith"
            nxt = text[m.end():m.end() + 1]
            if nxt and nxt.islower() and script_of(nxt) == "Latn":
                continue  # "e.g. this" style continuation
        piece = text[start:end].strip()
        if piece:
            out.append(piece)
        start = m.end()
    tail = text[start:].strip()
    if tail:
        out.append(tail)
    return out


def count_units(text: str, script: Optional[str] = None) -> int:
    """Words for spaced scripts; characters (letters) for scripts written without spaces."""
    script = script or dominant_script(text)[0]
    if script in NO_SPACE_SCRIPTS:
        return sum(1 for ch in text if script_of(ch))
    return len(re.findall(r"\w+", text))


# --------------------------------------------------------------------------------------
# Language identification (lightweight, for the 10 target languages + romanised Indic)
# --------------------------------------------------------------------------------------
_LATIN_PROFILES: Dict[str, List[str]] = {
    "en": ["the", "and", "of", "to", "is", "in", "that", "it", "for", "with", "was", "on", "are", "as",
           "this", "be", "by", "we", "you", "have", "not", "or", "from", "at", "which", "will", "can"],
    "es": ["el", "la", "los", "las", "de", "que", "y", "en", "un", "una", "es", "por", "con", "para",
           "del", "se", "no", "su", "al", "lo", "como", "más", "pero", "sus", "le", "ya", "muy", "también"],
    "fr": ["le", "la", "les", "de", "des", "et", "est", "un", "une", "que", "qui", "dans", "pour", "pas",
           "sur", "au", "du", "ce", "il", "elle", "nous", "vous", "avec", "plus", "sont", "mais", "être"],
    "pt": ["o", "a", "os", "as", "de", "que", "e", "do", "da", "em", "um", "uma", "não", "para", "com",
           "por", "é", "dos", "das", "no", "na", "se", "mais", "ao", "como", "mas", "foi", "também"],
    "hi-Latn": ["hai", "hain", "nahi", "nahin", "kya", "aur", "ki", "ka", "ke", "ko", "mein", "main",
                "se", "yeh", "ye", "woh", "tha", "thi", "bhi", "kar", "karna", "raha", "rahi", "gaya",
                "hoga", "kyunki", "lekin", "abhi", "bahut", "accha"],
    "mr-Latn": ["aahe", "ahe", "aahet", "nahi", "ani", "aani", "kay", "cha", "chi", "che", "madhe",
                "mhanun", "hota", "hoti", "pan", "karun", "tumhi", "amhi", "mala", "tula", "kasa",
                "kashi", "zala", "zali", "jhala", "ata", "khup", "sagla"],
}
_DIACRITIC_HINTS = {
    "es": set("ñ¿¡"),
    "fr": set("èêëœùûîïÿ"),
    "pt": set("ãõ"),
}
_DEVA_PROFILES: Dict[str, List[str]] = {
    "hi": ["है", "हैं", "नहीं", "और", "का", "की", "के", "को", "में", "से", "था", "थी", "यह", "वह", "भी",
           "लिए", "कर", "रहा", "रही", "गया", "होता", "किया", "क्योंकि", "लेकिन", "अगर", "मैं", "हूँ", "हूं",
           "तुम", "आप", "मेरे", "मेरी", "मेरा", "उसका", "उसकी", "उसके", "हम", "हमारे", "क्या", "कितने",
           "बहुत", "साथ", "पास", "थे", "रहे", "गई", "जाता", "जाती", "सकता", "सकते", "चाहिए", "कभी", "कुछ"],
    "mr": ["आहे", "आहेत", "नाही", "आणि", "च्या", "ला", "ची", "चे", "चा", "होते", "झाले", "करून",
           "म्हणून", "मध्ये", "तर", "पण", "हे", "ते", "या", "त्या", "केले", "असे", "आम्ही", "तुम्ही", "मला",
           "तुला", "तुम्हाला", "त्याला", "तिला", "आम्हाला", "होता", "होती", "आहोत", "आहेस", "काय", "कुठे",
           "खूप", "आता", "माझा", "माझी", "माझे", "तुझा", "तुझी", "आपण", "जाते", "जातो", "करतो", "करते"],
    "ne": ["छ", "छन्", "छु", "र", "मा", "गर्न", "भएको", "थियो", "पनि", "हुन्छ", "गरेको", "भने", "लागि",
           "मलाई", "तपाईं", "हुनुहुन्छ", "गर्छ", "थिए"],
    "sa": ["अस्ति", "च", "इति", "एव", "तस्य", "सः", "तत्", "अपि", "भवति", "यत्", "न", "हि"],
}

_US_GB_PAIRS: List[Tuple[str, str]] = [
    ("color", "colour"), ("colors", "colours"), ("colored", "coloured"), ("favor", "favour"),
    ("favorite", "favourite"), ("honor", "honour"), ("labor", "labour"), ("behavior", "behaviour"),
    ("neighbor", "neighbour"), ("flavor", "flavour"), ("humor", "humour"), ("rumor", "rumour"),
    ("center", "centre"), ("centers", "centres"), ("theater", "theatre"), ("fiber", "fibre"),
    ("liter", "litre"), ("analyze", "analyse"), ("analyzed", "analysed"), ("paralyze", "paralyse"),
    ("defense", "defence"), ("offense", "offence"), ("catalog", "catalogue"), ("dialog", "dialogue"),
    ("traveled", "travelled"), ("traveling", "travelling"), ("canceled", "cancelled"),
    ("canceling", "cancelling"), ("modeling", "modelling"), ("labeled", "labelled"),
    ("labeling", "labelling"), ("gray", "grey"), ("tire", "tyre"), ("tires", "tyres"),
    ("aluminum", "aluminium"), ("jewelry", "jewellery"), ("fulfill", "fulfil"),
    ("enrollment", "enrolment"), ("judgment", "judgement"), ("aging", "ageing"),
    ("pediatric", "paediatric"), ("maneuver", "manoeuvre"), ("plow", "plough"),
    ("check", "cheque"), ("program", "programme"), ("math", "maths"), ("mom", "mum"),
    ("apartment", "flat"), ("elevator", "lift"), ("vacation", "holiday"), ("cellphone", "mobile"),
    ("zip code", "postcode"), ("eggplant", "aubergine"), ("diaper", "nappy"), ("sidewalk", "pavement"),
    ("organization", "organisation"), ("organize", "organise"), ("realize", "realise"),
    ("recognize", "recognise"), ("apologize", "apologise"), ("license", "licence"),
]
# Words that are valid in both varieties are not used as evidence for the other variety:
# "check" (GB uses it too), "program" (GB computing), "license" (GB verb), "flat"/"lift"/"holiday"
# (common English words), "mobile". They count only in their marked direction.
_US_ONLY_WEAK = {"check", "program", "license"}
_GB_ONLY_WEAK = {"flat", "lift", "holiday", "mobile", "organise", "organisation", "realise",
                 "recognise", "apologise"}  # -ise is also used outside the UK; counts at half weight


def english_variant(text: str) -> Tuple[str, float, float]:
    """Return ("en-US" | "en-GB" | "en", us_score, gb_score) from spelling and vocabulary evidence."""
    low = text.lower()
    us = gb = 0.0
    for a, b in _US_GB_PAIRS:
        na = len(re.findall(r"\b" + re.escape(a) + r"\b", low))
        nb = len(re.findall(r"\b" + re.escape(b) + r"\b", low))
        if a not in _US_ONLY_WEAK:
            us += na
        if b in _GB_ONLY_WEAK:
            gb += nb * 0.5
        else:
            gb += nb
    if us == gb:
        return "en", us, gb
    return ("en-US" if us > gb else "en-GB"), us, gb


def _profile_scores(tokens: List[str], profiles: Dict[str, List[str]]) -> Dict[str, float]:
    if not tokens:
        return {k: 0.0 for k in profiles}
    counts = Counter(tokens)
    scores = {}
    for lang, words in profiles.items():
        hit = sum(counts[w] for w in words)
        scores[lang] = hit / len(tokens)
    return scores


def identify(text: str) -> Dict[str, object]:
    """Identify language, script, romanisation and confidence.

    Returns a dict: code, script, confidence (0-1), romanized, candidates (ranked codes).
    ``code`` is "und" when the language cannot be determined within the script.
    """
    script, share = dominant_script(text)
    result: Dict[str, object] = {"code": "und", "script": script, "confidence": 0.0,
                                 "romanized": False, "candidates": []}
    if script == "Zyyy":
        return result
    if script == "Jpan":
        result.update(code="ja", confidence=round(min(1.0, 0.6 + share * 0.4), 3), candidates=["ja"])
        return result
    if script == "Hani":
        result.update(code="zh", confidence=round(min(1.0, 0.6 + share * 0.4), 3), candidates=["zh"])
        return result
    if script == "Kore":
        result.update(code="ko", confidence=round(share, 3), candidates=["ko"])
        return result

    if script == "Deva":
        # Letters and vowel signs only: danda (।॥) and Devanagari digits are not part of words.
        tokens = re.findall(r"[ऀ-ॣॱ-ॿ]+", text)
        scores = _profile_scores(tokens, _DEVA_PROFILES)
        if tokens:
            lla = text.count("ळ")  # retroflex lateral: common in Marathi, rare in Hindi
            scores["mr"] += min(0.05, lla / len(tokens))
            # Marathi attaches postpositions to the noun (घरामध्ये, त्याला, शाळेच्या); Hindi writes them apart.
            agglut = sum(1 for t in tokens if len(t) > 3 and re.search(r"(मध्ये|च्या|ाला|ाचा|ाची|ाचे|ांना|ांची|ाने|ात)$", t))
            scores["mr"] += 0.5 * agglut / len(tokens)
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        best, top = ranked[0]
        second = ranked[1][1] if len(ranked) > 1 else 0.0
        conf = 0.0 if top == 0 else min(1.0, 0.5 + (top - second) * 4 + min(len(tokens), 40) / 160)
        result.update(code=best if top > 0 else "und", confidence=round(conf, 3),
                      candidates=[k for k, v in ranked if v > 0] or ["hi", "mr", "ne", "sa"])
        return result

    if script == "Latn":
        tokens = re.findall(r"[a-zA-ZÀ-ÿœŒ']+", text.lower())
        scores = _profile_scores(tokens, _LATIN_PROFILES)
        chars = set(text.lower())
        for lang, marks in _DIACRITIC_HINTS.items():
            if chars & marks:
                scores[lang] += 0.03
        if "ç" in chars:
            scores["fr"] += 0.01
            scores["pt"] += 0.01
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        best, top = ranked[0]
        second = ranked[1][1] if len(ranked) > 1 else 0.0
        if top < 0.04:  # too few function words: some other Latin-script language
            result.update(code="und", confidence=0.2, candidates=[k for k, _ in ranked[:3]])
            return result
        conf = min(1.0, 0.5 + (top - second) * 3 + min(len(tokens), 40) / 160)
        code = best
        romanized = best.endswith("-Latn")
        if code == "en":
            code = english_variant(text)[0]
        result.update(code=code, confidence=round(conf, 3), romanized=romanized,
                      candidates=[k for k, v in ranked if v > 0])
        return result

    # Any other script: we know the writing system, not necessarily the language.
    script_default = {"Arab": "ar", "Cyrl": "ru", "Grek": "el", "Hebr": "he", "Thai": "th", "Beng": "bn",
                      "Taml": "ta", "Telu": "te", "Knda": "kn", "Mlym": "ml", "Gujr": "gu", "Guru": "pa",
                      "Orya": "or", "Sinh": "si", "Mymr": "my", "Khmr": "km", "Laoo": "lo", "Ethi": "am",
                      "Geor": "ka", "Armn": "hy", "Olck": "sat", "Mtei": "mni", "Tibt": "bo"}
    guess = script_default.get(script, "und")
    result.update(code=guess, confidence=0.4 if guess != "und" else 0.0, candidates=[guess])
    return result
