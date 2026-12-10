"""Protected-fact extraction: the facts a rewrite must not change (plan.md §2 step 7, G5 layer 1).

Extracts numbers (any script's digits, CJK numerals, currency, %), month/day names, URLs, e-mails,
inline code, quoted text, named-entity candidates, negation counts and modal-verb strength classes.
Standard library only.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Tuple

from .model import Protected
from .scriptinfo import CJK_NUMERAL_RE, NO_SPACE_SCRIPTS, cjk_numeral_value, normalize_digits, split_sentences

# Word boundary for spaced scripts. Devanagari letters and vowel signs count as part of a word, but the
# danda (U+0964 ।, U+0965 ॥) is punctuation: a word that ends a Hindi or Marathi sentence must still match.
_WORD_CHARS = r"\wऀ-ॣ०-९ॱ-ॿ"
_WB_BEFORE = r"(?<![" + _WORD_CHARS + r"])"
_WB_AFTER = r"(?![" + _WORD_CHARS + r"])"

DATA = Path(__file__).resolve().parents[1] / "data" / "languages.json"
COMMA_DECIMAL = {"es", "fr", "pt", "de", "it", "nl", "ru", "pl", "tr", "id", "vi", "ro", "cs", "sv", "da", "no",
                 "fi", "hu", "uk", "bg", "el", "sk", "hr", "sl", "lt", "lv", "et", "ca", "gl", "eu"}

PLACEHOLDER_RE = re.compile(
    r"\[(?:TODO|TBD|FIXME|PENDIENTE|POR DEFINIR|À FAIRE|A DÉFINIR|A FAZER|A DEFINIR|बाकी|तय करें|ठरवायचे|"
    r"待定|待补充|要確認|未定)\b[^\]\n]*\]", re.IGNORECASE)

_URL = re.compile(r"\b(?:https?://|www\.)[^\s<>()\"'“”«»]+", re.IGNORECASE)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_CODE = re.compile(r"`([^`\n]+)`")
_QUOTES = [re.compile(p) for p in (r"\"([^\"\n]{2,200})\"", r"“([^”\n]{2,200})”", r"«\s?([^»\n]{2,200}?)\s?»",
                                   r"「([^」\n]{1,200})」", r"『([^』\n]{1,200})』", r"„([^“\n]{2,200})“")]
_UNIT = (r"(\s?%|\s?(?:€|₹|元|円|percent|por ciento|pour cent|por cento|प्रतिशत|टक्के))?(?![\d])")
_SIGN = r"(?:(?<![A-Za-z0-9_])([-\u2212])(?=[$€£₹¥]?\d))?"
# Grouping separators: "," and "." always; NBSP / narrow NBSP always; a plain space only in comma-decimal
# languages (French "2 500") and only before exactly three digits, so "In 2024 15 teams" stays two numbers.
_NUM = re.compile(_SIGN + r"(?<![A-Za-z0-9_])(?<!\d[.,])([$€£₹¥]\s?)?(\d+(?:[.,\u00a0\u202f]\d+)*)" + _UNIT,
                  re.IGNORECASE)
_NUM_SPACE_GROUPS = re.compile(_SIGN + r"(?<![A-Za-z0-9_])(?<!\d[.,])([$€£₹¥]\s?)?(\d{1,3}(?: \d{3})+(?:,\d+)?(?![\d.])"
                               r"|\d+(?:[.,\u00a0\u202f]\d+)*)" + _UNIT, re.IGNORECASE)
_CJK_COUNTERS = set("个個人年月日号號天次名项項件家元块塊米倍岁歲点點周週本台种種つ回円社枚分秒度割%％")
_MONTHS = {
    "en": ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
           "noviembre", "diciembre", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
           "novembro", "dezembro", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira",
           "sábado", "domingo"],
    "hi": ["जनवरी", "फरवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "सितम्बर",
           "अक्टूबर", "नवंबर", "नवम्बर", "दिसंबर", "दिसम्बर", "सोमवार", "मंगलवार", "बुधवार", "गुरुवार",
           "शुक्रवार", "शनिवार", "रविवार"],
    "mr": ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर",
           "नोव्हेंबर", "डिसेंबर", "सोमवार", "मंगळवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
}
# "may" (English modal) and "mai"/"मे" collide with month names; only count them as months next to a number.
_AMBIGUOUS_MONTHS = {"may", "mai", "मे", "march", "mars"}
_CAP = re.compile(r"\b([A-ZÀ-ÖØ-Þ][\w'’-]*[\w]|[A-Z]{2,})\b")


@lru_cache(maxsize=1)
def registry() -> Dict[str, dict]:
    return json.loads(DATA.read_text(encoding="utf-8"))["languages"]


def lang_entry(lang: str) -> dict:
    reg = registry()
    return reg.get(lang) or reg.get(lang.split("-")[0]) or {}


def _canon_number(sign: str, cur: str, body: str, unit: str, lang: str) -> str:
    base = lang.split("-")[0]
    s = body.replace(" ", " ").replace(" ", " ")
    if base in COMMA_DECIMAL:
        s = s.replace(" ", "").replace(".", "").replace(",", ".")
    else:
        s = s.replace(" ", "").replace(",", "")
    try:
        val = Decimal(s).normalize()
        s = format(val, "f")
    except (InvalidOperation, ValueError):
        pass
    unit = (unit or "").strip().lower()
    unit = "%" if unit in ("%", "percent", "por ciento", "pour cent", "por cento", "प्रतिशत", "टक्के") else unit
    return f"{'-' if sign else ''}{(cur or '').strip()}{s}{unit}"


def _strip_spans(text: str) -> Tuple[str, List[str], List[str], List[str]]:
    code = _CODE.findall(text)
    text = _CODE.sub(" ", text)
    urls = [u.rstrip(".,;:!?)") for u in _URL.findall(text)]
    text = _URL.sub(" ", text)
    emails = _EMAIL.findall(text)
    text = _EMAIL.sub(" ", text)
    return text, code, urls, emails


_CJK_MULT = {"十": 10, "百": 100, "千": 1000, "万": 10 ** 4, "萬": 10 ** 4, "亿": 10 ** 8, "億": 10 ** 8,
             "兆": 10 ** 12}


def _scale(canon: str, mult: int) -> str:
    """Multiply the numeric part of a canonical number ("$1.5", "-120") and keep its prefix and suffix."""
    m = re.search(r"\d+(?:\.\d+)?", canon)
    if not m:
        return canon
    value = format((Decimal(m.group(0)) * mult).normalize(), "f")
    return canon[:m.start()] + value + canon[m.end():]


def numbers(text: str, lang: str, script: str, ordered: bool = False) -> List[str]:
    """Canonical numbers in the text. Sorted by default; ``ordered=True`` keeps order of appearance."""
    norm = normalize_digits(text)  # same length as text: digits are swapped one for one
    rx = _NUM_SPACE_GROUPS if lang.split("-")[0] in COMMA_DECIMAL else _NUM
    cjk = script in ("Hani", "Jpan")
    out: List[str] = []
    consumed = set()
    for m in rx.finditer(norm):
        val = _canon_number(m.group(1), m.group(2), m.group(3), m.group(4), lang)
        if cjk and not m.group(4):
            # Arabic digits with a CJK multiplier are one number: 120万 = 1200000, 1.5亿 = 150000000, 3千万
            j = m.end()
            while j < len(norm) and j - m.end() < 2 and norm[j] in " \n\r\t":
                j += 1  # PDF text can break a line between 120 and 万
            k = j
            while k < len(norm) and k - j < 3 and norm[k] in _CJK_MULT:
                k += 1
            if k > j and norm[j] != "十":
                mult = 1
                for ch in norm[j:k]:
                    mult *= _CJK_MULT[ch]
                val = _scale(val, mult)
                while k < len(norm) and norm[k] in " \n\r\t" and k - j < 6:
                    k += 1
                if k < len(norm) and norm[k] in "元円":  # 120万元 keeps its currency, like 1,200,000元
                    val += norm[k]
                consumed.update(range(m.end(), k))
        out.append(val)
    if cjk:
        for m in CJK_NUMERAL_RE.finditer(text):
            if m.start() in consumed:
                continue  # the multiplier of a number read above, not a number of its own
            run = m.group(0)
            nxt = text[m.end():m.end() + 1]
            multi = len(run) >= 2 and (any(c in "十百千万萬亿億兆" for c in run) or len(set(run)) > 1 or len(run) >= 3)
            if multi or nxt in _CJK_COUNTERS:
                val = cjk_numeral_value(run)
                if val is not None:
                    out.append(str(val) + ("%" if nxt in "%％" else ""))
    return out if ordered else sorted(out)


def months(text: str, lang: str) -> List[str]:
    base = lang.split("-")[0]
    names = _MONTHS.get(base, [])
    if not names:
        return []
    low = text.lower()
    out = []
    for name in names:
        for m in re.finditer(_WB_BEFORE + re.escape(name) + _WB_AFTER, low):
            if name in _AMBIGUOUS_MONTHS:
                around = normalize_digits(low[max(0, m.start() - 6):m.end() + 6])
                if not re.search(r"\d", around):
                    continue
            out.append(name)
    return sorted(out)


def entities(text: str, lang: str, script: str) -> List[str]:
    """Capitalised tokens that are not sentence-initial, plus ALL-CAPS acronyms (Latin script only)."""
    if script != "Latn":
        return []
    calendar = {m for names in _MONTHS.values() for m in names}
    out = set()
    for sent in split_sentences(text, lang):
        toks = list(_CAP.finditer(sent))
        for m in toks:
            tok = m.group(1)
            if tok.lower() in calendar:
                continue  # month/day names are checked as dates
            stripped = sent[:m.start()].strip(" \"'“‘«(¿¡-–—*#>")
            initial = stripped == "" or stripped.endswith((":", "•"))
            if tok.isupper() and len(tok) >= 2:
                out.add(tok)
            elif not initial and tok not in ("I", "I'm", "I’m", "I'll", "I've", "I'd"):
                out.add(tok)
    return sorted(out)


def _count_terms(low: str, terms: List[str], spaced: bool, exclude: List[str]) -> int:
    n = 0
    for t in terms:
        t = t.lower()
        if t in ("n't", "n’t"):
            n += len(re.findall(r"n['’]t\b", low))
            continue
        if t in ("n'", "n’"):
            n += len(re.findall(r"(?<![\w])n['’](?=\w)", low))
            continue
        if spaced:
            n += len(re.findall(_WB_BEFORE + re.escape(t) + _WB_AFTER, low))
        else:
            n += low.count(t)
    if not spaced and exclude:
        for x in exclude:
            c = low.count(x.lower())
            if c:
                n -= c * sum(x.lower().count(t.lower()) for t in terms)
    return max(n, 0)


def extract(text: str, lang: str, script: str) -> Protected:
    entry = lang_entry(lang)
    spaced = script not in NO_SPACE_SCRIPTS
    quotes = []
    for rx in _QUOTES:
        quotes += [q.strip() for q in rx.findall(text)]
    body, code, urls, emails = _strip_spans(text)
    low = body.lower()
    neg_words = entry.get("negation_words", [])
    negs = _count_terms(low, neg_words, spaced, entry.get("negation_exclude", [])) if neg_words else 0
    modals: Dict[str, int] = {}
    for cls, terms in (entry.get("modals") or {}).items():
        modals[cls] = _count_terms(low, terms, spaced, [])
    return Protected(
        numbers=numbers(body, lang, script),
        dates=months(body, lang),
        urls=sorted(urls),
        emails=sorted(emails),
        quotes=sorted(quotes),
        code=sorted(code),
        entities=entities(body, lang, script),
        negations=negs,
        modals=modals,
    )


def strip_placeholders(text: str) -> Tuple[str, int]:
    n = len(PLACEHOLDER_RE.findall(text))
    return PLACEHOLDER_RE.sub(" ", text), n


def multiset_diff(a: List[str], b: List[str]) -> Tuple[List[str], List[str]]:
    ca, cb = Counter(a), Counter(b)
    return sorted((ca - cb).elements()), sorted((cb - ca).elements())


def ordered_diff(a: List[str], b: List[str]) -> Tuple[List[str], List[str]]:
    """Like multiset_diff, but keeps each side's order of appearance (so lost[i] pairs with added[i] by
    position in the text, not alphabetically)."""
    def minus(x: List[str], y: List[str]) -> List[str]:
        left = Counter(y)
        out = []
        for item in x:
            if left[item]:
                left[item] -= 1
            else:
                out.append(item)
        return out

    return minus(a, b), minus(b, a)


def ordered_numbers(text: str, lang: str, script: str) -> List[str]:
    """Numbers in order of appearance, from the same text extract() reads (code, URLs, e-mails removed)."""
    body, _, _, _ = _strip_spans(text)
    return numbers(body, lang, script, ordered=True)
